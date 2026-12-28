"""任务模型与状态机。

状态流转（对齐需求文档 FR-01 至 FR-09）：

    queued
      -> outfit_draft_running    换装低清草稿
      -> await_outfit_confirm    用户确认服装
      -> outfit_final_running    换装高清 + 场景合成，产出首帧
      -> await_first_frame_confirm  用户确认首帧，可重出
      -> video_running           口播视频
      -> done

    任一步失败且重试耗尽 -> failed

并发约束（NFR-02）：只有 COMPUTE_STATUSES 里的状态会占用唯一的推理槽位，
等待用户确认的两个闸门不占槽位。
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List


class Status:
    QUEUED = "queued"
    OUTFIT_DRAFT_RUNNING = "outfit_draft_running"
    AWAIT_OUTFIT = "await_outfit_confirm"
    OUTFIT_FINAL_RUNNING = "outfit_final_running"
    AWAIT_FIRST_FRAME = "await_first_frame_confirm"
    VIDEO_RUNNING = "video_running"
    DONE = "done"
    FAILED = "failed"


# 占用推理槽位的状态
COMPUTE_STATUSES = (
    Status.QUEUED,
    Status.OUTFIT_DRAFT_RUNNING,
    Status.OUTFIT_FINAL_RUNNING,
    Status.VIDEO_RUNNING,
)

ALL_STATUSES = (
    Status.QUEUED,
    Status.OUTFIT_DRAFT_RUNNING,
    Status.AWAIT_OUTFIT,
    Status.OUTFIT_FINAL_RUNNING,
    Status.AWAIT_FIRST_FRAME,
    Status.VIDEO_RUNNING,
    Status.DONE,
    Status.FAILED,
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_job(
    *,
    owner: str,
    photos: List[str],
    text: str,
    scene_id: str,
    outfit_id: str,
    voice_id: str,
) -> Dict[str, Any]:
    stamp = now_iso()
    return {
        "id": uuid.uuid4().hex,
        # 任务归属（登录手机号），/jobs 的读写都按此字段校验
        "owner": owner,
        "status": Status.QUEUED,
        "created_at": stamp,
        "updated_at": stamp,
        # 输入
        "photos": photos,
        "text": text,
        "scene_id": scene_id,
        "outfit_id": outfit_id,
        "voice_id": voice_id,
        # 自定义音色：示例声音的相对路径、时长与授权确认（非自定义音色为空）
        "voice_sample": None,
        "voice_sample_seconds": None,
        "voice_consent_confirmed": False,
        # 产出（相对 OUTPUT_DIR 的路径，空表示尚未生成）
        "draft_image": None,
        "first_frame": None,
        "video": None,
        # 统计
        "first_frame_redraws": 0,
        "retries": 0,
        "timings": {},          # 各步耗时秒数
        "comfy_prompt_ids": {}, # 各步 ComfyUI prompt_id，便于回溯
        "error": None,
        # 人工评分（台账用）
        "score": None,
        "notes": None,
    }


def touch(job: Dict[str, Any]) -> None:
    job["updated_at"] = now_iso()
