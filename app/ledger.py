"""样本评测台账（FR-08）。

不另建表，直接从任务记录派生，避免两处数据打架。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .models import Status
from .store import Store


def rows(
    store: Store, limit: int = 200, owner: Optional[str] = None
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for job in store.list(limit=limit, owner=owner):
        timings = job.get("timings") or {}
        out.append(
            {
                "job_id": job["id"],
                "status": job["status"],
                "success": job["status"] == Status.DONE,
                "photos": len(job.get("photos") or []),
                "text_len": len(job.get("text") or ""),
                "scene_id": job.get("scene_id"),
                "outfit_id": job.get("outfit_id"),
                "voice_id": job.get("voice_id"),
                "first_frame_redraws": job.get("first_frame_redraws", 0),
                "retries": job.get("retries", 0),
                "timings_s": timings,
                "compute_s": round(sum(timings.values()), 1),
                "error": job.get("error"),
                "score": job.get("score"),
                "notes": job.get("notes"),
                "created_at": job.get("created_at"),
            }
        )
    return out
