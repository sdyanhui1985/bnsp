"""SQLite 任务存储。整个任务以 JSON 存一列，status/owner 单独成列用于查询与领取。

并发写入策略：save() 不再是整条覆盖，而是按字段增量合并。调用方拿到的任务字典
会附带一份加载时的基线快照（BASELINE_KEY），save() 只把「相对基线有变化」的
字段写回数据库。这样 worker 在执行长任务期间持有的旧快照，不会覆盖期间由
HTTP 接口写入的评分、备注等字段。
"""

from __future__ import annotations

import copy
import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

# 加载基线快照用私有键；写入数据库和对外返回前必须剔除
BASELINE_KEY = "_base"

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id          TEXT PRIMARY KEY,
    owner       TEXT,
    status      TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    payload     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs (status, created_at);
"""


def _merge_value(old: Any, new: Any) -> Any:
    """字典类字段（timings、comfy_prompt_ids）按键合并，避免抹掉并发写入的键。"""
    if isinstance(old, dict) and isinstance(new, dict):
        merged = dict(old)
        merged.update(new)
        return merged
    return new


class Store:
    def __init__(self, db_path: Path) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False：worker 线程与 FastAPI 线程共用连接，由锁串行化
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._migrate()
            self._conn.commit()

    def _migrate(self) -> None:
        """历史库没有 owner 列：补列并回填归属，旧数据缺 owner 时保持 NULL。"""
        columns = {row["name"] for row in self._conn.execute("PRAGMA table_info(jobs)")}
        if "owner" in columns:
            return
        self._conn.execute("ALTER TABLE jobs ADD COLUMN owner TEXT")
        rows = self._conn.execute("SELECT id, payload FROM jobs").fetchall()
        for row in rows:
            owner = json.loads(row["payload"]).get("owner")
            if owner:
                self._conn.execute(
                    "UPDATE jobs SET owner = ? WHERE id = ?", (owner, row["id"])
                )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_jobs_owner ON jobs (owner, created_at)"
        )

    @staticmethod
    def _attach(job: Dict[str, Any]) -> Dict[str, Any]:
        job[BASELINE_KEY] = copy.deepcopy(job)
        return job

    @staticmethod
    def _payload(job: Dict[str, Any]) -> str:
        return json.dumps(
            {k: v for k, v in job.items() if k != BASELINE_KEY}, ensure_ascii=False
        )

    def create(self, job: Dict[str, Any]) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO jobs (id, owner, status, created_at, updated_at, payload) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    job["id"],
                    job.get("owner"),
                    job["status"],
                    job["created_at"],
                    job["updated_at"],
                    self._payload(job),
                ),
            )
            self._conn.commit()
        self._attach(job)

    def save(self, job: Dict[str, Any]) -> bool:
        """按字段增量更新。返回 False 表示任务已不存在（被留存清理删除）。"""
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM jobs WHERE id = ?", (job["id"],)
            ).fetchone()
            if row is None:
                return False
            current = json.loads(row["payload"])
            base = job.get(BASELINE_KEY)
            merged = dict(current)
            if isinstance(base, dict):
                for key, value in job.items():
                    if key == BASELINE_KEY:
                        continue
                    if key not in base or base[key] != value:
                        merged[key] = _merge_value(current.get(key), value)
            else:
                # 没有基线（例如旧调用方直接构造的字典）时退化为整条写入
                merged = {
                    k: v for k, v in job.items() if k != BASELINE_KEY
                }
            # updated_at 取较新值，避免后写的旧快照把时间戳拉回去
            merged["updated_at"] = max(
                str(current.get("updated_at") or ""),
                str(merged.get("updated_at") or ""),
            )
            self._conn.execute(
                "UPDATE jobs SET owner = ?, status = ?, updated_at = ?, payload = ? "
                "WHERE id = ?",
                (
                    merged.get("owner"),
                    merged["status"],
                    merged["updated_at"],
                    json.dumps(merged, ensure_ascii=False),
                    job["id"],
                ),
            )
            self._conn.commit()
        job[BASELINE_KEY] = copy.deepcopy(merged)
        return True

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
        return self._attach(json.loads(row["payload"])) if row else None

    def next_compute(self, statuses: Sequence[str]) -> Optional[Dict[str, Any]]:
        """领取最早创建、且属于计算态的任务。单槽位，一次只领一条。"""
        placeholders = ",".join("?" for _ in statuses)
        with self._lock:
            row = self._conn.execute(
                f"SELECT payload FROM jobs WHERE status IN ({placeholders}) "
                "ORDER BY created_at ASC LIMIT 1",
                tuple(statuses),
            ).fetchone()
        return self._attach(json.loads(row["payload"])) if row else None

    def list(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        owner: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        sql = "SELECT payload FROM jobs"
        conditions: List[str] = []
        args: List[Any] = []
        if status:
            conditions.append("status = ?")
            args.append(status)
        if owner is not None:
            conditions.append("owner = ?")
            args.append(owner)
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY created_at DESC LIMIT ?"
        args.append(limit)
        with self._lock:
            rows = self._conn.execute(sql, tuple(args)).fetchall()
        return [json.loads(r["payload"]) for r in rows]

    def purge_expired(self, days: int) -> List[str]:
        """删除超过留存期的任务，返回被删除的 id，供调用方清理文件。"""
        cutoff = (
            datetime.now(timezone.utc) - timedelta(days=days)
        ).isoformat(timespec="seconds")
        with self._lock:
            rows = self._conn.execute(
                "SELECT id FROM jobs WHERE updated_at < ?", (cutoff,)
            ).fetchall()
            ids = [r["id"] for r in rows]
            if ids:
                placeholders = ",".join("?" for _ in ids)
                self._conn.execute(
                    f"DELETE FROM jobs WHERE id IN ({placeholders})", tuple(ids)
                )
                self._conn.commit()
        return ids

    def purge_owner(self, owner: str) -> List[str]:
        """删除某归属的全部任务，返回被删除的 id，供调用方清理上传与产出文件。"""
        with self._lock:
            rows = self._conn.execute(
                "SELECT id FROM jobs WHERE owner = ?", (owner,)
            ).fetchall()
            ids = [r["id"] for r in rows]
            if ids:
                placeholders = ",".join("?" for _ in ids)
                self._conn.execute(
                    f"DELETE FROM jobs WHERE id IN ({placeholders})", tuple(ids)
                )
                self._conn.commit()
        return ids

    def owner_has_compute(self, owner: str, statuses: Sequence[str]) -> bool:
        """该归属是否还有占用推理槽位的任务。"""
        placeholders = ",".join("?" for _ in statuses)
        with self._lock:
            row = self._conn.execute(
                f"SELECT 1 FROM jobs WHERE owner = ? AND status IN ({placeholders}) "
                "LIMIT 1",
                (owner, *statuses),
            ).fetchone()
        return row is not None

    def close(self) -> None:
        with self._lock:
            self._conn.close()
