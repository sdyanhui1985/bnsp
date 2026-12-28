"""演示链路任务元数据存储。

角色/视频生成进度原本只保存在进程内存中，刷新或重启后会丢失。这里用独立
SQLite 文件保存任务信息，供“我的作品”、刷新恢复、归属校验和留存清理使用。
进程内的任务字典仍保留，用于实时进度和 ComfyUI 事件回调。
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import config


class DemoStore:
    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path or config.DEMO_DB_PATH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._connection() as db:
            db.executescript(
                """
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS roles(
                    id TEXT PRIMARY KEY,
                    owner TEXT,
                    created REAL NOT NULL,
                    data TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS roles_owner_created
                    ON roles(owner, created DESC);
                CREATE TABLE IF NOT EXISTS jobs(
                    id TEXT PRIMARY KEY,
                    owner TEXT,
                    created REAL NOT NULL,
                    data TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS jobs_owner_created
                    ON jobs(owner, created DESC);
                """
            )

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            yield db
        finally:
            db.close()

    @staticmethod
    def _created(record: Dict[str, Any]) -> float:
        value = record.get("created_at") or record.get("started_at") or time.time()
        try:
            return float(value)
        except (TypeError, ValueError):
            return time.time()

    def save_role(self, role: Dict[str, Any]) -> None:
        self._save("roles", role)

    def save_job(self, job: Dict[str, Any]) -> None:
        self._save("jobs", job)

    def _save(self, table: str, record: Dict[str, Any]) -> None:
        data = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
        owner = record.get("owner")
        created = self._created(record)
        with self._lock, self._connection() as db:
            db.execute(
                f"INSERT INTO {table}(id, owner, created, data) VALUES(?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET owner=excluded.owner, "
                "created=excluded.created, data=excluded.data",
                (record["id"], owner, created, data),
            )
            db.commit()

    def _get(self, table: str, record_id: str, owner: Optional[str] = None) -> Optional[Dict[str, Any]]:
        with self._connection() as db:
            row = db.execute(
                f"SELECT data FROM {table} WHERE id=?", (record_id,)
            ).fetchone()
        if row is None:
            return None
        try:
            record = json.loads(row["data"])
        except (TypeError, ValueError):
            return None
        if owner is not None and record.get("owner") != owner:
            return None
        return record

    def get_role(self, role_id: str, owner: Optional[str] = None) -> Optional[Dict[str, Any]]:
        return self._get("roles", role_id, owner)

    def get_job(self, job_id: str, owner: Optional[str] = None) -> Optional[Dict[str, Any]]:
        return self._get("jobs", job_id, owner)

    def _list(self, table: str, owner: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        limit = max(1, min(int(limit), 500))
        query = f"SELECT data FROM {table}"
        params: List[Any] = []
        if owner is not None:
            query += " WHERE owner=?"
            params.append(owner)
        query += " ORDER BY created DESC LIMIT ?"
        params.append(limit)
        with self._connection() as db:
            rows = db.execute(query, params).fetchall()
        out: List[Dict[str, Any]] = []
        for row in rows:
            try:
                out.append(json.loads(row["data"]))
            except (TypeError, ValueError):
                continue
        return out

    def list_roles(self, owner: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        return self._list("roles", owner, limit)

    def list_jobs(self, owner: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        return self._list("jobs", owner, limit)

    def delete_role(self, role_id: str) -> None:
        with self._lock, self._connection() as db:
            db.execute("DELETE FROM roles WHERE id=?", (role_id,))
            db.commit()

    def delete_job(self, job_id: str) -> None:
        with self._lock, self._connection() as db:
            db.execute("DELETE FROM jobs WHERE id=?", (job_id,))
            db.commit()

    def delete_owner_data(self, owner: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        roles = self.list_roles(owner, limit=500)
        jobs = self.list_jobs(owner, limit=500)
        with self._lock, self._connection() as db:
            db.execute("DELETE FROM roles WHERE owner=?", (owner,))
            db.execute("DELETE FROM jobs WHERE owner=?", (owner,))
            db.commit()
        return roles, jobs

    def recover_interrupted(self) -> int:
        """服务重启后，上一进程里的执行线程已不存在，把未完成任务标记为失败。"""
        changed = 0
        active = {"queued", "uploading", "tts", "video", "working"}
        now = time.time()
        for table, label in (("roles", "角色生成"), ("jobs", "视频生成")):
            rows = self._list(table, limit=500)
            for record in rows:
                if record.get("phase") not in active:
                    continue
                record["phase"] = "failed"
                record["message"] = f"服务重启，{label}任务已中断，请重试"
                record["finished_at"] = now
                self._save(table, record)
                changed += 1
        return changed

    def expired(self, days: int) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        cutoff = time.time() - max(1, int(days)) * 86400
        roles: List[Dict[str, Any]] = []
        jobs: List[Dict[str, Any]] = []
        with self._connection() as db:
            role_rows = db.execute(
                "SELECT data FROM roles WHERE created<?", (cutoff,)
            ).fetchall()
            job_rows = db.execute(
                "SELECT data FROM jobs WHERE created<?", (cutoff,)
            ).fetchall()
        for row in role_rows:
            try:
                roles.append(json.loads(row["data"]))
            except (TypeError, ValueError):
                pass
        for row in job_rows:
            try:
                jobs.append(json.loads(row["data"]))
            except (TypeError, ValueError):
                pass
        return roles, jobs
