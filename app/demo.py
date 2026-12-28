"""本地网页演示：4 步生成拜年视频。

流程：
1. 上传个人照片，可选换成预设服装（Qwen Image Edit 2511），展示换装后的角色；
2. 选择/上传场景图；
3. 选择或编辑寄语，选择/录制声音并试听；
4. 选择拜年动作与成片时长，生成视频，提供下载与转发。

演示使用现成的人物参考图和本地资产；主 /jobs 链路中的换装低清/高清工作流仍是占位模板。
"""

from __future__ import annotations

import io
import html
import json
import logging
import math
import queue
import random
import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import soundfile as sf
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from PIL import Image, ImageOps

from . import catalog, config, quotes, workflows
from .audio import AudioError, probe_duration
from .comfy_client import ComfyClient, pick_output
from .demo_store import DemoStore

router = APIRouter()
log = logging.getLogger(__name__)

_STATIC_DIR = Path(__file__).resolve().parent / "static"
# 页面模板不放进 static，避免被 /demo-static 直接静态暴露未渲染的 {{TOKEN}}
_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
_VOICE_DIR = Path(config.ROOT) / "assets" / "voices"
_ROLE_DIR = Path(config.OUTPUT_DIR) / "demo" / "roles"
_DEMO_OUT_DIR = Path(config.OUTPUT_DIR) / "demo"

_JOBS: Dict[str, Dict[str, Any]] = {}
_ROLE_JOBS: Dict[str, Dict[str, Any]] = {}
_ROLE_HD_JOBS: Dict[str, Dict[str, Any]] = {}
_LOCK = threading.Lock()
_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_STORE = DemoStore(config.DEMO_DB_PATH)
_MAINTENANCE_STARTED = False
_MAINTENANCE_LOCK = threading.Lock()
_VIDEO_QUEUE: "queue.Queue[Tuple[str, Tuple[Any, ...]]]" = queue.Queue()
_VIDEO_PENDING: List[str] = []
_VIDEO_ACTIVE: Optional[str] = None
_VIDEO_QUEUE_LOCK = threading.Lock()
_VIDEO_WORKER_STARTED = False

_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp")
_IMAGE_MAX_BYTES = 20 * 1024 * 1024
# 角色生成与二次高清共用同一张推理卡：并发上限由配置控制，超限直接拒绝而不是排队
_ROLE_SLOTS = threading.BoundedSemaphore(max(1, config.ROLE_MAX_CONCURRENT))

# 所有输入参考图统一为 9:16；H3 默认输出沿用当前已验证的 480×864 竖屏。
# H3 的宽高必须是 32 的倍数；下面三档均为 32 的倍数，后两档为精确 9:16。
# 10 秒档仍保持已验证的 243 帧（17k+5 网格，约 10.125 秒）。
_TARGET_ASPECT = 9 / 16
_DEFAULT_RESOLUTION = "480x864"
_THEMES = {"newyear", "christmas"}
_H3_RESOLUTIONS = {
    "480x864": {
        "width": 480,
        "height": 864,
        "label": "480 × 864",
        "badge": "当前规格 · 默认",
        "avg_job_seconds": 420,
        "wait_hint": "10 秒成片通常需要 5–8 分钟",
    },
    "576x1024": {
        "width": 576,
        "height": 1024,
        "label": "576 × 1024",
        "badge": "更清晰 · 约 10 分钟",
        "avg_job_seconds": 660,
        "wait_hint": "10 秒成片约需 10–11 分钟",
    },
    "864x1536": {
        "width": 864,
        "height": 1536,
        "label": "864 × 1536",
        "badge": "高清 · 约 40 分钟",
        "avg_job_seconds": 2400,
        "wait_hint": "10 秒成片约需 40 分钟",
    },
}
_RESOLUTION_OPTIONS = [
    {
        "id": key,
        "width": value["width"],
        "height": value["height"],
        "label": value["label"],
        "badge": value["badge"],
        "wait_hint": value["wait_hint"],
        "enabled": True,
        "default": key == _DEFAULT_RESOLUTION,
    }
    for key, value in _H3_RESOLUTIONS.items()
]
_H3_FPS = 24
_H3_TAIL_SECONDS = 0.3
_DURATION_FRAMES = {10: 243}
_SUPPORTED_DURATIONS = tuple(
    seconds for seconds, meta in quotes.DURATION_CHAR_RANGES.items() if meta["enabled"]
)
_DURATION_OPTIONS = [
    {
        "seconds": seconds,
        "enabled": bool(meta["enabled"]),
        "label": f"{seconds} 秒" + ("" if meta["enabled"] else "（待开放）"),
        "char_min": meta["min"],
        "char_max": meta["max"],
    }
    for seconds, meta in quotes.DURATION_CHAR_RANGES.items()
]

ACTIONS: List[Dict[str, Any]] = [
    {
        "id": "gongshou",
        "name": "拱手拜年",
        "emoji": "🤲",
        "group": "basic",
        "prompt": "a traditional Chinese New Year cupped-hand greeting (both hands clasped in front of the chest, with a slight friendly bow of the head)",
    },
    {
        "id": "zuoyi",
        "name": "作揖行礼",
        "emoji": "🙏",
        "group": "basic",
        "prompt": "a traditional Chinese fist-and-palm salute (right fist covered by the left palm, raised to chest height) with a slight bow",
    },
    {
        "id": "wave",
        "name": "挥手致意",
        "emoji": "👋",
        "group": "basic",
        "prompt": "a warm wave with one hand at shoulder height",
    },
    {
        "id": "heart",
        "name": "双手比心",
        "emoji": "🫶",
        "group": "basic",
        "prompt": "a small heart gesture with both hands in front of the chest",
    },
    {
        "id": "thumbsup",
        "name": "竖大拇指",
        "emoji": "👍",
        "group": "basic",
        "prompt": "an encouraging thumbs-up gesture",
    },
    {
        "id": "pray",
        "name": "合掌祝福",
        "emoji": "🙏",
        "group": "basic",
        "prompt": "pressing both palms together at chest level in a blessing gesture",
    },
    {
        "id": "nod",
        "name": "点头微笑",
        "emoji": "😊",
        "group": "basic",
        "prompt": "a gentle nod with a warm, friendly smile",
    },
    {
        "id": "openarm",
        "name": "张开双臂",
        "emoji": "🤗",
        "group": "basic",
        "prompt": "opening both arms slightly in a welcoming New Year greeting",
    },
    {
        "id": "approach_gongshou",
        "name": "走近拱手",
        "emoji": "🤲",
        "group": "advanced",
        "description": "从远处走到镜头前，站定后拱手拜年",
        "entrance": "starts several paces away in the center, walks directly toward the camera with three relaxed steps and comes to a stop",
        "prompt": "a cupped-hand New Year greeting at chest height with a gentle bow after stopping",
    },
    {
        "id": "approach_wave",
        "name": "边走边挥手",
        "emoji": "👋",
        "group": "advanced",
        "description": "微笑着迎面走来，边走边向镜头挥手",
        "entrance": "starts several paces away, approaches the camera with three light steps and stops with a bright smile",
        "prompt": "a friendly one-handed wave at shoulder height while walking, lowering the hand naturally upon arrival",
    },
    {
        "id": "enter_zuoyi",
        "name": "入画作揖",
        "emoji": "🙏",
        "group": "advanced",
        "description": "从画面左侧斜走到中央，面向镜头作揖",
        "entrance": "starts near the left edge of the frame, walks diagonally forward into the center and stops facing the camera",
        "prompt": "a traditional Chinese fist-and-palm salute with a slight bow after reaching the center",
    },
    {
        "id": "turn_heart",
        "name": "转身比心",
        "emoji": "🫶",
        "group": "advanced",
        "description": "从侧身转向镜头，走近两步后双手比心",
        "entrance": "starts in a three-quarter pose with the face visible, turns toward the camera, takes two steps closer and stops",
        "prompt": "a two-handed heart gesture at chest height after stopping, smiling at the viewer",
    },
    {
        "id": "turn_wave_settle",
        "name": "转身挥手定格",
        "emoji": "👋",
        "group": "advanced",
        "description": "侧身转正并上前一步，挥手两次后定格",
        "entrance": "starts in a three-quarter pose with the face visible near the left of the frame, turns squarely toward the camera and takes one step closer, stopping in a waist-up medium shot",
        "prompt": "two relaxed shoulder-height waves with the right hand after stopping, the hand then lowers to the chest, the head tilts slightly and the person holds a calm smile until the end of the clip",
    },
    {
        "id": "gongshou_three",
        "name": "三揖拱手",
        "emoji": "🤲",
        "group": "etiquette",
        "description": "胸前合抱后向镜头三揖，第三次颔首，收势定格",
        "prompt": "a formal Chinese cupped-hand salute in three even beats: the hands rise to chest height with the left palm over the right fist, then press forward toward the camera twice by about ten centimetres, followed by a third press with a ten-degree nod, after which the hands settle calmly at the waist and stay there",
    },
    {
        "id": "wanfu",
        "name": "万福礼（女）",
        "emoji": "🌸",
        "group": "etiquette",
        "description": "右脚后撤半步，双手叠于腹前，微屈膝颔首，适合裙装角色",
        "prompt": "a traditional Chinese women's wanfu greeting: the right foot steps half a pace back, the right palm rests over the left hand at the centre of the waist, the knees bend slightly with a gentle bow of the head, then the body rises smoothly while the hands stay folded in front",
    },
    {
        "id": "shiyi_bow",
        "name": "时揖磬折",
        "emoji": "🙇",
        "group": "etiquette",
        "description": "抱拳向镜头水平前推，再俯身约三十度，缓慢起身",
        "prompt": "a Chinese yi salute for elders: clasped hands at the chest are pushed level toward the camera to about thirty centimetres, pause, then the upper body bows about thirty degrees while the hands stay level, before the person slowly rises and draws the hands back to the chest",
    },
    {
        "id": "heart_wink",
        "name": "比心眨眼",
        "emoji": "😉",
        "group": "advanced",
        "description": "单手在脸侧小比心并眨一次眼",
        "prompt": "a small finger-heart held beside the cheek with one slow wink, a slight head tilt, then the hand lowers and the person keeps a warm smile facing the camera",
    },
    {
        "id": "lantern_sway",
        "name": "提灯摆步",
        "emoji": "🏮",
        "group": "prop",
        "description": "双手提灯上举，左右摆动三次后收回胸前",
        "prompt": "both hands lift a small red lantern to chest height, raise it above the forehead, sway it left and right twice in time with a gentle shift of body weight, then bring it back to the chest and keep a light rhythmic sway while smiling",
    },
]
# 圣诞专题沿用部分中性节日动作，避免出现拱手、作揖等春节专属动作。
_CHRISTMAS_ACTION_IDS = {
    "wave",
    "heart",
    "thumbsup",
    "nod",
    "openarm",
    "approach_wave",
    "turn_heart",
}
for _action in ACTIONS:
    _action["themes"] = (
        ["newyear", "christmas"] if _action["id"] in _CHRISTMAS_ACTION_IDS else ["newyear"]
    )
_ACTIONS_BY_ID = {a["id"]: a for a in ACTIONS}

# 演示用音色（参考声音 + 试听样音）。正式音色包替换 assets/voices 下对应文件即可。
VOICE_PRESETS: List[Dict[str, str]] = [
    {
        "id": "male_std",
        "name": "男声·稳重",
        "description": "示例音色（普通话）",
        "ref": "preset_male_ref.wav",
        "preview": "preview_male_std.wav",
    },
    {
        "id": "female_std",
        "name": "女声·温柔",
        "description": "示例音色（普通话）",
        "ref": "preset_female_ref.wav",
        "preview": "preview_female_std.wav",
    },
]
_VOICE_BY_ID = {v["id"]: v for v in VOICE_PRESETS}


def _update(table: Dict[str, Dict[str, Any]], key: str, **fields: Any) -> None:
    with _LOCK:
        job = table.get(key)
        if job is not None:
            job.update(fields)
            try:
                if table is _JOBS:
                    _STORE.save_job(dict(job))
                elif table is _ROLE_JOBS:
                    _STORE.save_role(dict(job))
            except Exception:  # noqa: BLE001
                log.exception("保存演示任务元数据失败")


def _update_job(job_id: str, **fields: Any) -> None:
    _update(_JOBS, job_id, **fields)


def _update_role(job_id: str, **fields: Any) -> None:
    _update(_ROLE_JOBS, job_id, **fields)


def _owner(request: Request) -> Optional[str]:
    return getattr(request.state, "phone", None)


def _role_owner(role_id: str) -> Optional[str]:
    with _LOCK:
        job = _ROLE_JOBS.get(role_id)
        if job is not None:
            return job.get("owner")
    stored = _STORE.get_role(role_id)
    return stored.get("owner") if stored else None


def _job_owner(job_id: str) -> Optional[str]:
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is not None:
            return job.get("owner")
    stored = _STORE.get_job(job_id)
    return stored.get("owner") if stored else None


def _role_image_url(role_id: str, hd: bool = False) -> str:
    return f"/demo/roles/{role_id}/image" + ("?hd=1" if hd else "")


def _job_video_url(job_id: str) -> str:
    return f"/demo/jobs/{job_id}/video"


def _job_voice_url(job_id: str) -> str:
    return f"/demo/jobs/{job_id}/voice"


def _rel_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(config.ROOT.resolve()).as_posix()
    except ValueError:
        return str(path)


def _abs_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else config.ROOT / path


def _friendly_failure(exc: Exception, kind: str) -> str:
    """对用户隐藏模型服务/连接细节，保留可直接行动的业务提示。"""
    text = str(exc)
    if kind == "video" and "寄语配音约" in text and "超过 10 秒" in text:
        return text
    return {
        "role": "角色生成失败，请稍后重试",
        "hd": "二次高清失败，请稍后重试",
        "video": "视频生成失败，请稍后重试；如持续失败，请稍后再试",
    }.get(kind, "生成失败，请稍后重试")


def _ensure_video_worker() -> None:
    global _VIDEO_WORKER_STARTED
    with _VIDEO_QUEUE_LOCK:
        if _VIDEO_WORKER_STARTED:
            return
        _VIDEO_WORKER_STARTED = True
    threading.Thread(target=_video_worker, name="bnsp-video-queue", daemon=True).start()


def _video_worker() -> None:
    global _VIDEO_ACTIVE
    while True:
        job_id, args = _VIDEO_QUEUE.get()
        with _VIDEO_QUEUE_LOCK:
            if job_id in _VIDEO_PENDING:
                _VIDEO_PENDING.remove(job_id)
            _VIDEO_ACTIVE = job_id
        try:
            _demo_thread(*args)
        except Exception:  # noqa: BLE001
            log.exception("视频任务执行异常: %s", job_id)
        finally:
            with _VIDEO_QUEUE_LOCK:
                _VIDEO_ACTIVE = None


def _enqueue_video(job_id: str, args: Tuple[Any, ...]) -> None:
    _ensure_video_worker()
    with _VIDEO_QUEUE_LOCK:
        _VIDEO_PENDING.append(job_id)
    _VIDEO_QUEUE.put((job_id, args))


def _job_remaining(job: Optional[Dict[str, Any]]) -> float:
    if job is None:
        return 0.0
    if job.get("phase") in ("done", "failed"):
        return 0.0
    progress = max(0, min(99, int(job.get("progress") or 0)))
    resolution = str(job.get("resolution") or _DEFAULT_RESOLUTION)
    avg_seconds = _H3_RESOLUTIONS.get(resolution, {}).get(
        "avg_job_seconds", config.DEMO_AVG_JOB_SECONDS
    )
    return max(30.0, avg_seconds * (100 - progress) / 100.0)


def _queue_info(job: Dict[str, Any]) -> Dict[str, Any]:
    if job.get("phase") not in ("queued", "uploading", "tts", "video", "working"):
        return {"queue_position": 0, "eta_seconds": 0}
    job_id = job.get("id", "")
    with _VIDEO_QUEUE_LOCK:
        active = _VIDEO_ACTIVE
        pending = list(_VIDEO_PENDING)
    if job_id == active:
        return {"queue_position": 0, "eta_seconds": round(_job_remaining(job))}
    if job_id in pending:
        position = pending.index(job_id) + 1
        active_job = None
        if active:
            with _LOCK:
                active_job = _JOBS.get(active)
            if active_job is None:
                active_job = _STORE.get_job(active)
        active_remaining = _job_remaining(active_job) if active_job else 0.0
        eta = active_remaining + position * config.DEMO_AVG_JOB_SECONDS
        return {"queue_position": position, "eta_seconds": round(eta)}
    return {"queue_position": 0, "eta_seconds": round(_job_remaining(job))}


def _public_job(job: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(job)
    out.pop("owner", None)
    for key in ("scene_file", "voice_file", "voice_ref_text", "voice_consent"):
        out.pop(key, None)
    resolution = str(out.get("resolution") or _DEFAULT_RESOLUTION)
    if resolution not in _H3_RESOLUTIONS:
        resolution = _DEFAULT_RESOLUTION
    out["resolution"] = resolution
    out["resolution_label"] = _H3_RESOLUTIONS[resolution]["label"]
    out["width"] = _H3_RESOLUTIONS[resolution]["width"]
    out["height"] = _H3_RESOLUTIONS[resolution]["height"]
    out["theme"] = (
        out.get("theme") if out.get("theme") in _THEMES else "newyear"
    )
    out.update(_queue_info(out))
    return out


def _delete_role_files(role_id: str) -> None:
    for path in _ROLE_DIR.glob(f"{role_id}*"):
        if path.is_file():
            try:
                path.unlink()
            except OSError:
                pass
    for path in (Path(config.UPLOAD_DIR) / "demo" / "roles").glob(f"{role_id}*"):
        if path.is_file():
            try:
                path.unlink()
            except OSError:
                pass


def _delete_job_files(job_id: str) -> None:
    shutil.rmtree(_DEMO_OUT_DIR / job_id, ignore_errors=True)


def _purge_expired() -> None:
    roles, jobs = _STORE.expired(config.DEMO_RETENTION_DAYS)
    for job in jobs:
        job_id = job.get("id", "")
        _delete_job_files(job_id)
        _STORE.delete_job(job_id)
        with _LOCK:
            _JOBS.pop(job_id, None)
    for role in roles:
        role_id = role.get("id", "")
        _delete_role_files(role_id)
        _STORE.delete_role(role_id)
        with _LOCK:
            _ROLE_JOBS.pop(role_id, None)
            _ROLE_HD_JOBS.pop(role_id, None)
    # 清理历史遗留的孤立上传文件/角色文件（新任务的输入会放在任务目录中）。
    cutoff = time.time() - max(1, int(config.DEMO_RETENTION_DAYS)) * 86400
    for base in (
        Path(config.UPLOAD_DIR) / "demo" / "roles",
        Path(config.UPLOAD_DIR) / "demo" / "scenes",
        Path(config.UPLOAD_DIR) / "demo" / "voices",
        _ROLE_DIR,
    ):
        if not base.is_dir():
            continue
        for path in base.iterdir():
            if not path.is_file():
                continue
            try:
                if path.stat().st_mtime < cutoff:
                    path.unlink()
            except OSError:
                pass
    # 清理没有元数据记录的遗留任务目录（新任务目录随任务记录一起清理）。
    if _DEMO_OUT_DIR.is_dir():
        for child in _DEMO_OUT_DIR.iterdir():
            if not child.is_dir() or child.name == "roles":
                continue
            try:
                if child.stat().st_mtime >= cutoff:
                    continue
                record = _STORE.get_job(child.name)
                if record and record.get("phase") in ("queued", "uploading", "tts", "video", "working"):
                    continue
                shutil.rmtree(child, ignore_errors=True)
            except OSError:
                pass


def _maintenance_loop() -> None:
    while True:
        time.sleep(3600)
        try:
            _purge_expired()
        except Exception:  # noqa: BLE001
            log.exception("演示任务留存清理失败")


def start_maintenance() -> None:
    global _MAINTENANCE_STARTED
    with _MAINTENANCE_LOCK:
        if _MAINTENANCE_STARTED:
            return
        _MAINTENANCE_STARTED = True
    try:
        recovered = _STORE.recover_interrupted()
        if recovered:
            log.info("启动恢复：%d 个未完成演示任务标记为失败", recovered)
    except Exception:  # noqa: BLE001
        log.exception("恢复演示任务状态失败")
    try:
        _purge_expired()
    except Exception:  # noqa: BLE001
        log.exception("演示任务留存清理失败")
    _ensure_video_worker()
    threading.Thread(target=_maintenance_loop, name="bnsp-demo-maintenance", daemon=True).start()


def owner_has_active(owner: str) -> bool:
    active = {"queued", "uploading", "tts", "video", "working"}
    return any(job.get("phase") in active for job in _STORE.list_jobs(owner, limit=500)) or any(
        role.get("phase") in active for role in _STORE.list_roles(owner, limit=500)
    )


def delete_owner_data(owner: str) -> Tuple[int, int]:
    """注销账号时删除该用户的作品、文件和元数据。"""
    roles, jobs = _STORE.delete_owner_data(owner)
    for job in jobs:
        _delete_job_files(job.get("id", ""))
        with _LOCK:
            _JOBS.pop(job.get("id", ""), None)
    for role in roles:
        _delete_role_files(role.get("id", ""))
        with _LOCK:
            _ROLE_JOBS.pop(role.get("id", ""), None)
            _ROLE_HD_JOBS.pop(role.get("id", ""), None)
    return len(roles), len(jobs)


def _raise_progress(table: Dict[str, Dict[str, Any]], key: str, pct: int) -> None:
    """只向前更新进度，避免多个进度来源（采样事件、加载估算）互相回退。"""
    pct = max(0, min(100, int(pct)))
    with _LOCK:
        job = table.get(key)
        if job is not None and pct > int(job.get("progress") or 0):
            job["progress"] = pct
            try:
                if table is _JOBS:
                    _STORE.save_job(dict(job))
                elif table is _ROLE_JOBS:
                    _STORE.save_role(dict(job))
            except Exception:  # noqa: BLE001
                log.exception("保存演示任务进度失败")


def _start_progress_ramp(
    table: Dict[str, Dict[str, Any]],
    key: str,
    start: int,
    end: int,
    duration_s: float,
) -> Tuple[threading.Event, threading.Thread]:
    """在模型加载等没有采样事件的时间段，按耗时缓慢推进进度。"""
    stop = threading.Event()

    def runner() -> None:
        started = time.monotonic()
        while not stop.wait(2):
            elapsed = time.monotonic() - started
            if elapsed >= duration_s:
                break
            pct = int(start + (end - start) * min(1.0, elapsed / duration_s))
            _raise_progress(table, key, pct)

    thread = threading.Thread(
        target=runner, name=f"progress-ramp-{key[:8]}", daemon=True
    )
    thread.start()
    return stop, thread


def _client() -> ComfyClient:
    return ComfyClient(config.COMFY_BASE_URL, config.COMFY_STEP_TIMEOUT_S, config.COMFY_POLL_S)


def _run_workflow(
    client: ComfyClient,
    workflow_name: str,
    tokens: Dict[str, Any],
    overrides: Optional[Dict[str, Dict[str, Any]]] = None,
    on_progress: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Tuple[str, Dict[str, Any], bytes]:
    prompt = workflows.build(workflow_name, tokens, overrides=overrides)
    prompt_id = client.submit(prompt)
    entry = client.wait(prompt_id, on_progress=on_progress)
    ref = pick_output(entry)
    return prompt_id, ref, client.download(ref)


def _progress_percent(
    event: Dict[str, Any], start: int, span: int
) -> Optional[int]:
    """把 ComfyUI progress 事件映射成整体百分比。"""
    data = event.get("data") or {}
    try:
        value = float(data.get("value"))
        maximum = float(data.get("max"))
    except (TypeError, ValueError):
        return None
    if maximum <= 0:
        return None
    ratio = max(0.0, min(1.0, value / maximum))
    return int(start + span * ratio)


def _suffix(name: str) -> str:
    return Path(name or "").suffix.lower()


def _crop_to_aspect(
    im: Image.Image,
    aspect: float,
    focus_x: float = 0.5,
    focus_y: float = 0.5,
) -> Image.Image:
    """把图片自动裁到目标比例；横图按水平焦点，竖图按垂直焦点。"""
    width, height = im.size
    if width <= 0 or height <= 0:
        return im
    current = width / height
    if abs(current - aspect) < 0.002:
        return im
    if current > aspect:
        new_width = max(1, int(round(height * aspect)))
        left = int(round((width - new_width) * max(0.0, min(1.0, focus_x))))
        return im.crop((left, 0, left + new_width, height))
    new_height = max(1, int(round(width / aspect)))
    top = int(round((height - new_height) * max(0.0, min(1.0, focus_y))))
    return im.crop((0, top, width, top + new_height))


async def _read_image(
    upload: UploadFile,
    label: str,
    aspect: Optional[float] = None,
    focus_x: float = 0.5,
    focus_y: float = 0.5,
) -> Image.Image:
    suffix = _suffix(upload.filename or "")
    if suffix not in _IMAGE_SUFFIXES:
        raise HTTPException(status_code=422, detail=f"{label}仅支持 JPG、PNG、WebP")
    raw = await upload.read(_IMAGE_MAX_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=422, detail=f"{label}文件为空")
    if len(raw) > _IMAGE_MAX_BYTES:
        raise HTTPException(status_code=422, detail=f"{label}超过 20MB 上限")
    try:
        with Image.open(io.BytesIO(raw)) as im:
            im = ImageOps.exif_transpose(im)
            im = im.convert("RGB")
            if max(im.size) > 2048:
                im.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
            if aspect:
                im = _crop_to_aspect(im, aspect, focus_x=focus_x, focus_y=focus_y)
            return im.copy()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"{label}不是有效图片") from exc


def _save_jpeg(im: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, "JPEG", quality=92, optimize=True)


async def _read_voice(upload: UploadFile) -> Tuple[bytes, str, float]:
    suffix = _suffix(upload.filename or "")
    if suffix not in config.VOICE_SAMPLE_SUFFIXES:
        allowed = "、".join(config.VOICE_SAMPLE_SUFFIXES)
        raise HTTPException(status_code=422, detail=f"示例声音格式仅支持 {allowed}")
    raw = await upload.read(config.VOICE_SAMPLE_MAX_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=422, detail="示例声音文件为空")
    if len(raw) > config.VOICE_SAMPLE_MAX_BYTES:
        raise HTTPException(status_code=422, detail="示例声音超过大小上限")
    try:
        seconds = probe_duration(raw, suffix)
    except AudioError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not (config.VOICE_SAMPLE_MIN_SECONDS <= seconds <= config.VOICE_SAMPLE_MAX_SECONDS):
        raise HTTPException(
            status_code=422,
            detail=(
                f"声音样本时长须在 {config.VOICE_SAMPLE_MIN_SECONDS:g}-"
                f"{config.VOICE_SAMPLE_MAX_SECONDS:g} 秒之间，当前 {seconds:.1f} 秒"
            ),
        )
    return raw, suffix, seconds


def _role_original_image_path(role_id: str) -> Optional[Path]:
    if not _ID_RE.fullmatch(role_id):
        return None
    for suffix in (".png", ".jpg", ".jpeg", ".webp"):
        candidate = _ROLE_DIR / f"{role_id}{suffix}"
        if candidate.exists():
            return candidate
    return None


def _role_hd_image_path(role_id: str) -> Optional[Path]:
    if not _ID_RE.fullmatch(role_id):
        return None
    for suffix in (".png", ".jpg", ".jpeg", ".webp"):
        candidate = _ROLE_DIR / f"{role_id}_hd{suffix}"
        if candidate.exists():
            return candidate
    return None


def _role_image_path(role_id: str) -> Optional[Path]:
    """视频生成等下游优先使用二次高清后的角色图。"""
    return _role_hd_image_path(role_id) or _role_original_image_path(role_id)


def _role_job_public(job: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(job)
    out.pop("owner", None)
    hd_path = _role_hd_image_path(out.get("id", ""))
    if hd_path:
        out["image_url"] = _role_image_url(out.get("id", ""), hd=True)
        out["hd_done"] = True
    elif out.get("image_url") is None:
        path = _role_original_image_path(out.get("id", ""))
        if path:
            out["image_url"] = _role_image_url(out.get("id", ""))
    return out


def _outfit_prompt(outfit_id: str) -> str:
    name = catalog.OUTFITS.get(outfit_id, "the selected Chinese New Year outfit")
    return (
        "Use image 1 as the only person and the only identity source. "
        "Image 2 is a headless clothing reference; use only the garment from image 2, not the person. "
        f"Change the clothing of the person in image 1 to the target outfit in image 2 ({name}), "
        "keeping its fabric, color, pattern, collar, buttons and sleeves. "
        "Keep image 1's face, eyes, eyebrows, nose, lips, skin tone, hairstyle, ears, expression, "
        "head pose, lighting and background unchanged. "
        "Do not copy or invent the face, hair, body or background of the model in image 2. "
        "Do not replace the person in image 1 with another person. "
        "If hands or accessories are visible in image 1, keep them unchanged. "
        "Generate a natural upper body wearing the garment, with realistic fabric folds, "
        "in a 9:16 vertical frame. "
        "No text, no watermark."
    )


def _role_worker(role_id: str, source_path: Path, outfit_id: Optional[str]) -> None:
    """执行角色生成，退出时释放并发占位。"""
    try:
        _role_thread(role_id, source_path, outfit_id)
    finally:
        _ROLE_SLOTS.release()


def _role_hd_worker(role_id: str) -> None:
    """执行二次高清，退出时释放并发占位。"""
    try:
        _role_hd_thread(role_id)
    finally:
        _ROLE_SLOTS.release()


def _role_thread(job_id: str, source_path: Path, outfit_id: Optional[str]) -> None:
    client: Optional[ComfyClient] = None
    try:
        _ROLE_DIR.mkdir(parents=True, exist_ok=True)
        if not outfit_id:
            out_path = _ROLE_DIR / f"{job_id}.jpg"
            shutil.copyfile(source_path, out_path)
            _update_role(
                job_id,
                phase="done",
                message="已使用原照片",
                progress=100,
                image_url=_role_image_url(job_id),
                finished_at=time.time(),
            )
            return
        _update_role(
            job_id,
            phase="working",
            message="正在生成换装角色（Qwen Image Edit）…",
            progress=5,
        )
        client = _client()
        source_remote = client.upload_image(
            source_path, remote_name=f"role_{job_id}_source.jpg"
        )
        outfit_path = catalog.garment_ref_path(outfit_id)
        outfit_remote = client.upload_image(
            outfit_path, remote_name=f"role_{job_id}_outfit{outfit_path.suffix}"
        )
        _update_role(job_id, progress=10)

        def _on_role_progress(event: Dict[str, Any]) -> None:
            pct = _progress_percent(event, 10, 85)
            if pct is not None:
                _raise_progress(_ROLE_JOBS, job_id, pct)

        tokens = {
            workflows.TOK_PERSON_PHOTO: source_remote,
            workflows.TOK_OUTFIT_REF: outfit_remote,
            workflows.TOK_OUTFIT_PROMPT: _outfit_prompt(outfit_id),
            workflows.TOK_SEED: random.randint(0, 2**31 - 1),
            workflows.TOK_PREFIX: f"bnsp_demo/roles/{job_id}",
        }
        ramp_stop, ramp_thread = _start_progress_ramp(_ROLE_JOBS, job_id, 10, 20, 40)
        try:
            _pid, ref, data = _run_workflow(
                client, config.OUTFIT_SWAP_WF, tokens, on_progress=_on_role_progress
            )
        finally:
            ramp_stop.set()
            ramp_thread.join(timeout=2)
        # Qwen 输出尺寸会按模型分辨率取整（例如 1360×768，约 1.77:1）。
        # 这里裁掉 1-3 像素，保证落盘和后续 H3 参考图是精确 9:16。
        with Image.open(io.BytesIO(data)) as role_image:
            role_image = ImageOps.exif_transpose(role_image).convert("RGB")
            role_image = _crop_to_aspect(role_image, _TARGET_ASPECT, focus_y=0.5)
            out_path = _ROLE_DIR / f"{job_id}.png"
            role_image.save(out_path, "PNG", optimize=True)
        _update_role(
            job_id,
            phase="done",
            message="角色生成完成",
            progress=100,
            image_url=_role_image_url(job_id),
            finished_at=time.time(),
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("角色生成失败: %s", job_id)
        _update_role(job_id, phase="failed", message=_friendly_failure(exc, "role"))
    finally:
        if client is not None:
            client.close()
        try:
            source_path.unlink(missing_ok=True)
        except OSError:
            pass


def _role_hd_thread(role_id: str) -> None:
    client: Optional[ComfyClient] = None
    try:
        source_path = _role_original_image_path(role_id)
        if source_path is None:
            raise RuntimeError("角色原图不存在，无法二次高清")
        with Image.open(source_path) as im:
            orig_w, orig_h = ImageOps.exif_transpose(im).size
        scale = 2.0
        if max(orig_w, orig_h) * scale > 4096:
            scale = 4096 / max(orig_w, orig_h)
        target_w = max(1, int(round(orig_w * scale)))
        target_h = max(1, int(round(orig_h * scale)))
        _update(
            _ROLE_HD_JOBS,
            role_id,
            phase="working",
            message="正在二次高清（Real-ESRGAN 2×）…",
            progress=5,
        )
        client = _client()
        source_remote = client.upload_image(
            source_path, remote_name=f"role_{role_id}_hd_source{source_path.suffix}"
        )
        tokens = {
            workflows.TOK_PERSON_REF: source_remote,
            workflows.TOK_WIDTH: target_w,
            workflows.TOK_HEIGHT: target_h,
            workflows.TOK_PREFIX: f"bnsp_demo/roles/{role_id}_hd",
        }
        ramp_stop, ramp_thread = _start_progress_ramp(
            _ROLE_HD_JOBS, role_id, 5, 90, 25
        )
        try:
            _pid, _ref, data = _run_workflow(
                client, config.ROLE_UPSCALE_WF, tokens
            )
        finally:
            ramp_stop.set()
            ramp_thread.join(timeout=2)
        with Image.open(io.BytesIO(data)) as hd_image:
            hd_image = ImageOps.exif_transpose(hd_image).convert("RGB")
            hd_path = _ROLE_DIR / f"{role_id}_hd.jpg"
            hd_image.save(hd_path, "JPEG", quality=94, optimize=True)
        for suffix in (".png", ".jpeg", ".webp"):
            (_ROLE_DIR / f"{role_id}_hd{suffix}").unlink(missing_ok=True)
        image_url = _role_image_url(role_id, hd=True)
        _update(
            _ROLE_HD_JOBS,
            role_id,
            phase="done",
            message="二次高清完成",
            progress=100,
            image_url=image_url,
            finished_at=time.time(),
        )
        _update_role(role_id, image_url=image_url)
    except Exception as exc:  # noqa: BLE001
        log.exception("二次高清失败: %s", role_id)
        _update(
            _ROLE_HD_JOBS,
            role_id,
            phase="failed",
            message=_friendly_failure(exc, "hd"),
        )
    finally:
        if client is not None:
            client.close()


def _valid_role_id(role_id: str) -> None:
    if not _ID_RE.fullmatch(role_id) or _role_image_path(role_id) is None:
        raise HTTPException(status_code=422, detail="角色尚未生成或不存在")


def _action_prompt(action_id: str) -> str:
    action = _ACTIONS_BY_ID.get(action_id)
    if not action:
        raise HTTPException(status_code=422, detail=f"未知拜年动作: {action_id}")
    return action["prompt"]


def _ensure_theme_match(
    theme: str, action_id: str, scene_id: Optional[str] = None
) -> None:
    """服务端交叉校验：动作与预设场景必须属于当前节日专题。"""
    action = _ACTIONS_BY_ID.get(action_id)
    if action is None:
        raise HTTPException(status_code=422, detail=f"未知节日动作: {action_id}")
    if theme not in action.get("themes", ["newyear"]):
        raise HTTPException(
            status_code=422,
            detail=f"动作「{action['name']}」不属于当前节日专题，请重新选择",
        )
    if scene_id and catalog.SCENE_THEME.get(scene_id, "newyear") != theme:
        raise HTTPException(
            status_code=422, detail="所选场景不属于当前节日专题，请重新选择"
        )


def _h3_prompt(scene_description: str, text: str, action_id: str) -> str:
    preset = _ACTIONS_BY_ID.get(action_id, ACTIONS[0])
    action = preset["prompt"]
    entrance = preset.get("entrance")
    pose = "moving" if entrance else "standing"
    preserve = "outfit and lighting" if entrance else "outfit, framing and lighting"
    shot = "medium shot of <Subject 1> standing in the scene of <Picture 2>, facing the camera"
    if entrance:
        shot = (
            "locked-off shot in the scene of <Picture 2>. Start in a wide shot. "
            f"<Subject 1> {entrance} within the first half of the clip, ending in a waist-up medium shot. "
            "Keep the face visible throughout. The person moves naturally, no camera zoom or cuts"
        )
    return f"""subject_definitions:
<Subject 1> is the person shown in <Picture 1>, wearing the exact outfit shown in <Picture 1>.
<Picture 2> is the background scene: {scene_description}.
<Audio 1> is the complete spoken Chinese vocal track of <Subject 1>.

summary:
[reference generation + audio reuse] The target video is a single continuous 9:16 vertical greeting video of <Subject 1> {pose} in the scene of <Picture 2>, with lip movements precisely synchronized to <Audio 1>, which is reused as the complete final audio track.

retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved - face, hairstyle, {preserve} stay identical to <Picture 1>.
<Picture 2> (appears in [Shot 1]): fully_preserved - the background, lighting and atmosphere stay identical to <Picture 2>.
<Audio 1>: fully_copy - <Audio 1> is reused 1:1 as the target video's complete final audio track, and every syllable drives the matching mouth shape of <Subject 1>.

detailed_description:
[Shot 1] Vertical {shot}. <Subject 1> speaks Chinese with lips, jaw and tongue clearly lip-synced to every syllable of <Audio 1>: <d>[zh] {text}</d>. While speaking, <Subject 1> performs {action}. Natural, warm New Year atmosphere, realistic live-action cinematic style. No subtitles, no captions, no on-screen text.

overall_soundscape: Only <Audio 1> is heard, with quiet ambient room tone underneath; no added sound effects.
non_diegetic_music: None."""


def _pad_audio(data: bytes, suffix: str, target_seconds: float) -> bytes:
    audio, rate = sf.read(io.BytesIO(data), always_2d=True, dtype="float32")
    if audio.shape[1] > 1:
        audio = audio.mean(axis=1, keepdims=True)
    target_n = int(round(target_seconds * rate))
    if audio.shape[0] > target_n:
        # 调用方已按 probe_duration 做过校验，这里再兜底。
        raise RuntimeError(
            f"配音时长约 {audio.shape[0] / rate:.1f} 秒，超过当前 10 秒成片上限"
        )
    if audio.shape[0] < target_n:
        audio = np.vstack(
            [audio, np.zeros((target_n - audio.shape[0], audio.shape[1]), dtype=np.float32)]
        )
    buf = io.BytesIO()
    sf.write(buf, audio, rate, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def _demo_thread(
    job_id: str,
    role_path: Path,
    scene_path: Path,
    scene_description: str,
    scene_is_upload: bool,
    text: str,
    voice_kind: str,
    voice_ref_path: Path,
    voice_ref_text: str,
    voice_label: str,
    action_id: str,
    duration: int,
    resolution: str = _DEFAULT_RESOLUTION,
    theme: str = "newyear",
) -> None:
    out_dir = _DEMO_OUT_DIR / job_id
    if resolution not in _H3_RESOLUTIONS:
        resolution = _DEFAULT_RESOLUTION
    resolution_meta = _H3_RESOLUTIONS[resolution]
    if theme not in _THEMES:
        theme = "newyear"
    out_dir.mkdir(parents=True, exist_ok=True)
    client: Optional[ComfyClient] = None
    try:
        _update_job(
            job_id,
            phase="uploading",
            message="上传素材到 ComfyUI…",
            progress=2,
        )
        client = _client()
        role_remote = client.upload_image(role_path, remote_name=f"{job_id}_role{role_path.suffix}")
        scene_remote = client.upload_image(
            scene_path, remote_name=f"{job_id}_scene{scene_path.suffix}"
        )
        ref_remote = client.upload_audio(
            voice_ref_path, remote_name=f"{job_id}_ref{voice_ref_path.suffix}"
        )

        _update_job(
            job_id,
            phase="tts",
            message="Qwen3-TTS 正在生成配音…",
            progress=5,
        )

        def _on_tts_progress(event: Dict[str, Any]) -> None:
            pct = _progress_percent(event, 5, 10)
            if pct is not None:
                _raise_progress(_JOBS, job_id, pct)

        tts_tokens = {
            workflows.TOK_REF_AUDIO: ref_remote,
            workflows.TOK_REF_TEXT: voice_ref_text,
            workflows.TOK_TARGET_TEXT: text,
            workflows.TOK_SEED: random.randint(0, 2**31 - 1),
            workflows.TOK_PREFIX: f"bnsp_demo/{job_id}/tts",
        }
        tts_overrides = (
            {"2": {"x_vector_only": True}} if not voice_ref_text.strip() else None
        )
        tts_pid, tts_ref, tts_bytes = _run_workflow(
            client,
            config.TTS_VOICE_CLONE_WF,
            tts_tokens,
            tts_overrides,
            on_progress=_on_tts_progress,
        )
        audio_suffix = Path(tts_ref.get("filename") or "voice.flac").suffix or ".flac"
        try:
            audio_seconds = probe_duration(tts_bytes, audio_suffix)
        except AudioError as exc:
            raise RuntimeError(f"无法读取 TTS 输出时长: {exc}") from exc

        frames = _DURATION_FRAMES[duration]
        target_audio_seconds = frames / _H3_FPS - _H3_TAIL_SECONDS
        if audio_seconds > target_audio_seconds + 0.15:
            raise RuntimeError(
                f"寄语配音约 {audio_seconds:.1f} 秒，超过 10 秒成片可容纳的时长，请精简寄语"
            )
        voice_path = out_dir / "voice.wav"
        voice_path.write_bytes(_pad_audio(tts_bytes, audio_suffix, target_audio_seconds))
        audio_remote = client.upload_audio(voice_path, remote_name=f"{job_id}_voice.wav")

        _update_job(
            job_id,
            phase="video",
            message=f"MiniMax H3 正在按配音对口型并生成动作（{resolution_meta['wait_hint']}）…",
            progress=15,
            tts_prompt_id=tts_pid,
            voice_seconds=round(audio_seconds, 2),
            voice_url=_job_voice_url(job_id),
        )

        def _on_video_progress(event: Dict[str, Any]) -> None:
            pct = _progress_percent(event, 15, 80)
            if pct is not None:
                _raise_progress(_JOBS, job_id, pct)

        h3_tokens = {
            workflows.TOK_PERSON_REF: role_remote,
            workflows.TOK_SCENE_REF: scene_remote,
            workflows.TOK_VOICE_AUDIO: audio_remote,
            workflows.TOK_PROMPT: _h3_prompt(scene_description, text, action_id),
            workflows.TOK_WIDTH: resolution_meta["width"],
            workflows.TOK_HEIGHT: resolution_meta["height"],
            workflows.TOK_LENGTH: frames,
            workflows.TOK_SEED: random.randint(0, 2**31 - 1),
            workflows.TOK_PREFIX: f"bnsp_demo/{job_id}/video",
        }
        ramp_stop, ramp_thread = _start_progress_ramp(_JOBS, job_id, 15, 22, 60)
        try:
            h3_pid, h3_ref, h3_bytes = _run_workflow(
                client, config.H3_R2V_AUDIO_WF, h3_tokens, on_progress=_on_video_progress
            )
        finally:
            ramp_stop.set()
            ramp_thread.join(timeout=2)
        video_suffix = Path(h3_ref.get("filename") or "video.mp4").suffix or ".mp4"
        video_path = out_dir / f"video{video_suffix}"
        video_path.write_bytes(h3_bytes)
        _update_job(job_id, progress=98)
        meta = {
            "job_id": job_id,
            "text": text,
            "scene_description": scene_description,
            "scene_uploaded": bool(scene_is_upload),
            "voice_label": voice_label,
            "action_id": action_id,
            "action_name": _ACTIONS_BY_ID[action_id]["name"],
            "duration": duration,
            "resolution": resolution,
            "resolution_label": resolution_meta["label"],
            "width": resolution_meta["width"],
            "height": resolution_meta["height"],
            "theme": theme,
            "video_url": _job_video_url(job_id),
            "voice_url": _job_voice_url(job_id),
            "share_url": f"/demo/share/{job_id}",
            "created_at": time.time(),
            "h3_prompt_id": h3_pid,
        }
        (out_dir / "meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        _update_job(
            job_id,
            phase="done",
            message="生成完成",
            progress=100,
            video_url=meta["video_url"],
            share_url=meta["share_url"],
            voice_url=meta["voice_url"],
            video_prompt_id=h3_pid,
            finished_at=time.time(),
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("视频生成失败: %s", job_id)
        _update_job(job_id, phase="failed", message=_friendly_failure(exc, "video"))
    finally:
        if client is not None:
            client.close()


@router.get("/", include_in_schema=False)
def home_page() -> FileResponse:
    return FileResponse(_STATIC_DIR / "themes.html", media_type="text/html")


# 双节日工作台共用同一份模板 templates/demo.html：结构只有一份，主题只替换文案。
# 模板放在 templates/ 而不是 static/，避免被 /demo-static 直接静态暴露未渲染的 {{TOKEN}}。
# 模板里的 {{TOKEN}} 由 _render_demo_page 填充；新增文案时在下面两套字典里同时补全。
_THEME_COPY: Dict[str, Dict[str, str]] = {
    "newyear": {
        "THEME": "newyear",
        "THEME_ATTR": "",
        "THEME_COLOR": "#8e1518",
        "TITLE_IMG": "/demo-static/title.png",
        "PAGE_TITLE": "拜年视频生成",
        "PAGE_DESC": "上传一张个人照片，换上中式新装，选场景、写寄语、选声音，生成你的 AI 拜年视频。",
        "OG_TITLE": "AI 拜年视频",
        "OG_DESC": "一张照片，一句祝福，生成你的拜年视频。",
        "H1_ALT": "AI 拜年视频",
        "STAMP": "新春",
        "HELP_1": "上传单人正面半身照，或直接用电脑摄像头拍照；之后可手动裁切为 9:16 竖屏"
        "（适合微信发送）。可保留原装，或选择新装后生成角色。AI 换装通常需要约 1 分钟。",
        "HELP_2": "确认角色后，选择年味场景，也可以上传自己的背景图。",
        "HELP_3": "挑选或编写寄语，试听预置声音，或录制、上传已获授权的声音样本。",
        "HELP_4": "选择动作、时长与分辨率，生成视频后即可下载或分享。",
        "FIG_ROLE": "生成的拜年角色（点击放大）",
        "ROLE_ALT": "生成的拜年角色",
        "STEP2_DESC": "挑一处年味风景，或上传自己的照片作为背景。",
        "VOICE_LABEL": "拜年声音",
        "STEP4_DESC": "确认最后几个细节，准备送出新年祝福。",
        "ACTION_HEAD": "拜年动作",
        "GENERATE_LABEL": "生成拜年视频",
        "PROGRESS_LABEL": "拜年视频生成进度",
        "RESULT_TITLE": "你的拜年视频",
        "DOWNLOAD_NAME": "拜年视频.mp4",
    },
    "christmas": {
        "THEME": "christmas",
        "THEME_ATTR": ' data-theme="christmas"',
        "THEME_COLOR": "#0a4b32",
        "TITLE_IMG": "/demo-static/christmas-title.png",
        "PAGE_TITLE": "圣诞祝福视频生成",
        "PAGE_DESC": "上传一张个人照片，换上圣诞新装，选场景、写寄语、选声音，"
        "生成你的 AI 圣诞祝福视频。",
        "OG_TITLE": "AI 圣诞祝福视频",
        "OG_DESC": "一张照片，一句祝福，生成你的圣诞祝福视频。",
        "H1_ALT": "AI 圣诞祝福视频",
        "STAMP": "圣诞",
        "HELP_1": "上传单人正面半身照，或直接用电脑摄像头拍照；之后可手动裁切为 9:16 竖屏"
        "（适合微信发送）。可保留原装，或选择圣诞新装后生成角色。AI 换装通常需要约 1 分钟。",
        "HELP_2": "确认角色后，选择圣诞场景，也可以上传自己的背景图。",
        "HELP_3": "挑选或编写圣诞祝福寄语，试听预置声音，或录制、上传已获授权的声音样本。",
        "HELP_4": "选择节日动作、时长与分辨率，生成圣诞祝福视频后即可下载或分享。",
        "FIG_ROLE": "生成的圣诞祝福角色（点击放大）",
        "ROLE_ALT": "生成的圣诞祝福角色",
        "STEP2_DESC": "挑一处圣诞风景，或上传自己的照片作为背景。",
        "VOICE_LABEL": "圣诞祝福声音",
        "STEP4_DESC": "确认最后几个细节，准备送出圣诞祝福。",
        "ACTION_HEAD": "节日动作",
        "GENERATE_LABEL": "生成圣诞祝福视频",
        "PROGRESS_LABEL": "圣诞祝福视频生成进度",
        "RESULT_TITLE": "你的圣诞祝福视频",
        "DOWNLOAD_NAME": "圣诞祝福视频.mp4",
    },
}


def _render_demo_page(theme: str) -> HTMLResponse:
    copy = _THEME_COPY["christmas" if theme == "christmas" else "newyear"]
    page = (_TEMPLATE_DIR / "demo.html").read_text(encoding="utf-8")
    for token, value in copy.items():
        page = page.replace("{{" + token + "}}", value)
    return HTMLResponse(page, headers={"Cache-Control": "no-store"})


@router.get("/demo")
def demo_page() -> HTMLResponse:
    return _render_demo_page("newyear")


@router.get("/themes")
def themes_page() -> FileResponse:
    return FileResponse(_STATIC_DIR / "themes.html", media_type="text/html")


@router.get("/demo/christmas")
def christmas_page() -> HTMLResponse:
    return _render_demo_page("christmas")


@router.get("/demo/share/{job_id}")
def demo_share_page(job_id: str, request: Request) -> HTMLResponse:
    if not _ID_RE.fullmatch(job_id):
        raise HTTPException(status_code=404, detail="分享的视频不存在")
    meta_path = _DEMO_OUT_DIR / job_id / "meta.json"
    if not meta_path.exists():
        raise HTTPException(status_code=404, detail="分享的视频不存在")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    quote = str(meta.get("text") or "").strip()
    is_christmas = meta.get("theme") == "christmas"
    short = (
        quote[:24] + ("…" if len(quote) > 24 else "")
        if quote
        else ("圣诞祝福视频" if is_christmas else "新春拜年视频")
    )
    title = short + " · 年映"
    description = (
        f"来自年映的 AI {'圣诞祝福' if is_christmas else '拜年'}视频，"
        f"时长 {int(meta.get('duration') or 10)} 秒。"
        + (f" 寄语：{quote[:70]}" if quote else "")
    )
    base = str(request.base_url).rstrip("/")
    image_path = (
        "/demo-static/share-cover-christmas.jpg"
        if is_christmas
        else "/demo-static/share-cover.png"
    )
    replacements = {
        "{{TITLE}}": html.escape(title, quote=True),
        "{{DESCRIPTION}}": html.escape(description, quote=True),
        "{{IMAGE}}": html.escape(base + image_path, quote=True),
        "{{URL}}": html.escape(base + f"/demo/share/{job_id}", quote=True),
    }
    page = (_STATIC_DIR / "share.html").read_text(encoding="utf-8")
    for token, value in replacements.items():
        page = page.replace(token, value)
    return HTMLResponse(page, headers={"Cache-Control": "no-store"})


@router.get("/demo/share/{job_id}/video")
def demo_share_video(job_id: str) -> FileResponse:
    if not _ID_RE.fullmatch(job_id):
        raise HTTPException(status_code=404, detail="分享的视频不存在")
    meta_path = _DEMO_OUT_DIR / job_id / "meta.json"
    if not meta_path.exists():
        raise HTTPException(status_code=404, detail="分享的视频不存在")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    video_rel = str(meta.get("video_url") or "")
    if video_rel.startswith("/demo/jobs/"):
        video_path = _job_video_path(job_id)
    elif video_rel.startswith("/files/"):
        video_path = Path(config.OUTPUT_DIR) / video_rel.removeprefix("/files/")
    else:
        video_path = None
    if video_path is None or not video_path.exists():
        raise HTTPException(status_code=404, detail="分享的视频不存在")
    return FileResponse(video_path, media_type="video/mp4")


@router.get("/demo/meta/{job_id}")
def demo_meta(job_id: str) -> Dict[str, Any]:
    if not _ID_RE.fullmatch(job_id):
        raise HTTPException(status_code=404, detail="分享的视频不存在")
    path = _DEMO_OUT_DIR / job_id / "meta.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="分享的视频不存在")
    meta = json.loads(path.read_text(encoding="utf-8"))
    meta["video_url"] = f"/demo/share/{job_id}/video"
    meta["voice_url"] = None
    return meta


def _job_video_path(job_id: str) -> Optional[Path]:
    if not _ID_RE.fullmatch(job_id):
        return None
    out_dir = _DEMO_OUT_DIR / job_id
    for candidate in out_dir.glob("video.*"):
        if candidate.is_file():
            return candidate
    return None


def _job_voice_path(job_id: str) -> Optional[Path]:
    path = _DEMO_OUT_DIR / job_id / "voice.wav"
    return path if path.exists() else None


def _owned_job(job_id: str, owner: Optional[str]) -> Optional[Dict[str, Any]]:
    if owner is None:
        return None
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is not None and job.get("owner") == owner:
            return dict(job)
    return _STORE.get_job(job_id, owner=owner)


@router.get("/demo/roles/{role_id}/image")
def demo_role_image(role_id: str, request: Request, hd: int = 0) -> FileResponse:
    if not _ID_RE.fullmatch(role_id) or _role_owner(role_id) != _owner(request):
        raise HTTPException(status_code=404, detail="角色图片不存在")
    path = _role_hd_image_path(role_id) if hd else _role_original_image_path(role_id)
    if path is None:
        raise HTTPException(status_code=404, detail="角色图片不存在")
    return FileResponse(path, media_type="image/jpeg" if path.suffix.lower() in (".jpg", ".jpeg") else "image/png")


@router.get("/demo/jobs/{job_id}/video")
def demo_job_video(job_id: str, request: Request) -> FileResponse:
    if not _ID_RE.fullmatch(job_id) or _owned_job(job_id, _owner(request)) is None:
        raise HTTPException(status_code=404, detail="视频不存在")
    path = _job_video_path(job_id)
    if path is None:
        raise HTTPException(status_code=404, detail="视频不存在")
    return FileResponse(path, media_type="video/mp4")


@router.get("/demo/jobs/{job_id}/voice")
def demo_job_voice(job_id: str, request: Request) -> FileResponse:
    if not _ID_RE.fullmatch(job_id) or _owned_job(job_id, _owner(request)) is None:
        raise HTTPException(status_code=404, detail="声音不存在")
    path = _job_voice_path(job_id)
    if path is None:
        raise HTTPException(status_code=404, detail="声音不存在")
    return FileResponse(path, media_type="audio/wav")


@router.get("/demo/works")
def demo_works(request: Request, limit: int = 30) -> Dict[str, Any]:
    owner = _owner(request)
    jobs: List[Dict[str, Any]] = []
    if owner is not None:
        for job in _STORE.list_jobs(owner, limit=limit):
            jobs.append(_public_job(job))
    return {"jobs": jobs}


@router.delete("/demo/jobs/{job_id}")
def demo_job_delete(job_id: str, request: Request) -> Dict[str, Any]:
    owner = _owner(request)
    job = _owned_job(job_id, owner)
    if job is None:
        raise HTTPException(status_code=404, detail="作品不存在")
    if job.get("phase") in ("queued", "uploading", "tts", "video", "working"):
        raise HTTPException(status_code=409, detail="任务正在生成，完成后再删除")
    shutil.rmtree(_DEMO_OUT_DIR / job_id, ignore_errors=True)
    _STORE.delete_job(job_id)
    with _LOCK:
        _JOBS.pop(job_id, None)
    return {"success": True}


@router.get("/demo/options")
def demo_options(theme: str = "newyear") -> Dict[str, Any]:
    theme = theme.strip().lower()
    if theme not in _THEMES:
        raise HTTPException(status_code=422, detail="未知的节日专题")
    outfits = [
        {
            "id": oid,
            "name": name,
            "gender": catalog.OUTFIT_GENDER.get(oid, ""),
            "category": catalog.OUTFIT_CATEGORY.get(oid, ""),
            "coverage": catalog.OUTFIT_COVERAGE.get(oid, "half"),
            "image_url": f"/assets/outfits/{catalog.OUTFIT_REFS[oid]}",
        }
        for oid, name in catalog.OUTFITS.items()
        if catalog.OUTFIT_THEME.get(oid, "newyear") == theme
    ]
    scenes = [
        {
            "id": sid,
            "province": meta["province"],
            "city": meta["city"],
            "name": meta["name"],
            "region": catalog.SCENE_REGION_BY_PROVINCE.get(meta["province"], ""),
            "image_url": f"/assets/scenes/{catalog.SCENE_REFS[sid]}",
        }
        for sid, meta in catalog.SCENES.items()
        if catalog.SCENE_THEME.get(sid, "newyear") == theme
    ]
    outfit_categories = [
        category
        for category in catalog.OUTFIT_CATEGORIES
        if any(item["category"] == category for item in outfits)
    ]
    scene_regions = [
        region
        for region in catalog.SCENE_REGIONS
        if any(item["region"] == region for item in scenes)
    ]
    return {
        "theme": theme,
        "outfits": outfits,
        "scenes": scenes,
        "outfit_categories": outfit_categories,
        "scene_regions": scene_regions,
        "voices": [
            {
                "id": v["id"],
                "name": v["name"],
                "description": v["description"],
                "preview_url": "/assets/voices/"
                + (v["preview"] if (_VOICE_DIR / v["preview"]).exists() else v["ref"]),
            }
            for v in VOICE_PRESETS
        ],
        "actions": [
            action for action in ACTIONS if theme in action.get("themes", ["newyear"])
        ],
        "durations": _DURATION_OPTIONS,
        "resolutions": _RESOLUTION_OPTIONS,
        "default_resolution": _DEFAULT_RESOLUTION,
        "max_line_chars": config.MAX_LINE_CHARS,
        "voice_sample": {
            "suffixes": list(config.VOICE_SAMPLE_SUFFIXES),
            "max_bytes": config.VOICE_SAMPLE_MAX_BYTES,
            "min_seconds": config.VOICE_SAMPLE_MIN_SECONDS,
            "max_seconds": config.VOICE_SAMPLE_MAX_SECONDS,
            "requires_consent": True,
        },
    }


@router.post("/demo/role")
async def demo_role(
    request: Request,
    person_photo: UploadFile = File(...),
    outfit_id: str = Form(""),
) -> Dict[str, Any]:
    if outfit_id in ("", "none", "original"):
        outfit: Optional[str] = None
    elif outfit_id in catalog.OUTFITS:
        outfit = outfit_id
    else:
        raise HTTPException(status_code=422, detail=f"未知服装: {outfit_id}")

    image = await _read_image(
        person_photo,
        "人物照片",
        aspect=_TARGET_ASPECT,
        focus_y=0.4,
    )
    role_id = uuid.uuid4().hex
    source_path = Path(config.UPLOAD_DIR) / "demo" / "roles" / f"{role_id}_source.jpg"
    _save_jpeg(image, source_path)
    if not _ROLE_SLOTS.acquire(blocking=False):
        source_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=429,
            detail=(
                f"当前角色生成任务已达并发上限（{config.ROLE_MAX_CONCURRENT}），"
                "请稍后重试"
            ),
        )
    try:
        with _LOCK:
            _ROLE_JOBS[role_id] = {
                "id": role_id,
                "owner": _owner(request),
                "phase": "queued",
                "message": "任务已创建…",
                "progress": 0,
                "outfit_id": outfit,
                "image_url": None,
                "started_at": time.time(),
            }
        _STORE.save_role(dict(_ROLE_JOBS[role_id]))
    except Exception:
        _ROLE_SLOTS.release()
        source_path.unlink(missing_ok=True)
        raise
    threading.Thread(
        target=_role_worker,
        args=(role_id, source_path, outfit),
        daemon=True,
    ).start()
    return {"id": role_id, "phase": "queued"}


@router.get("/demo/roles/{role_id}")
def demo_role_status(role_id: str, request: Request) -> Dict[str, Any]:
    if not _ID_RE.fullmatch(role_id):
        raise HTTPException(status_code=404, detail="角色任务不存在")
    owner = _owner(request)
    with _LOCK:
        job = _ROLE_JOBS.get(role_id)
        if job is not None:
            if job.get("owner") != owner:
                raise HTTPException(status_code=404, detail="角色任务不存在")
            return _role_job_public(job)
    stored = _STORE.get_role(role_id, owner=owner)
    if stored is not None:
        return _role_job_public(stored)
    raise HTTPException(status_code=404, detail="角色任务不存在")


@router.post("/demo/roles/{role_id}/hd")
def demo_role_hd(role_id: str, request: Request) -> Dict[str, Any]:
    if not _ID_RE.fullmatch(role_id) or _role_original_image_path(role_id) is None:
        raise HTTPException(status_code=422, detail="角色尚未生成或不存在")
    if _role_owner(role_id) != _owner(request):
        raise HTTPException(status_code=404, detail="角色任务不存在")
    with _LOCK:
        current = _ROLE_HD_JOBS.get(role_id)
        if current is not None and current.get("phase") in ("queued", "working"):
            public = dict(current)
            public["id"] = role_id
            return public
        hd_path = _role_hd_image_path(role_id)
        if hd_path is not None:
            return {
                "id": role_id,
                "phase": "done",
                "progress": 100,
                "message": "二次高清已完成",
                "image_url": _role_image_url(role_id, hd=True),
            }
        _ROLE_HD_JOBS[role_id] = {
            "id": role_id,
            "phase": "queued",
            "progress": 0,
            "message": "任务已创建…",
            "image_url": None,
            "started_at": time.time(),
        }
        if not _ROLE_SLOTS.acquire(blocking=False):
            _ROLE_HD_JOBS.pop(role_id, None)
            raise HTTPException(
                status_code=429,
                detail=(
                    f"当前角色处理任务已达并发上限（{config.ROLE_MAX_CONCURRENT}），"
                    "请稍后再试二次高清"
                ),
            )
    try:
        threading.Thread(
            target=_role_hd_worker,
            args=(role_id,),
            daemon=True,
        ).start()
    except Exception:
        _ROLE_SLOTS.release()
        raise
    return {"id": role_id, "phase": "queued", "progress": 0}


@router.get("/demo/roles/{role_id}/hd")
def demo_role_hd_status(role_id: str, request: Request) -> Dict[str, Any]:
    if not _ID_RE.fullmatch(role_id):
        raise HTTPException(status_code=404, detail="角色任务不存在")
    if _role_owner(role_id) != _owner(request):
        raise HTTPException(status_code=404, detail="角色任务不存在")
    with _LOCK:
        job = _ROLE_HD_JOBS.get(role_id)
        if job is not None:
            return dict(job)
    hd_path = _role_hd_image_path(role_id)
    if hd_path is not None:
        return {
            "id": role_id,
            "phase": "done",
            "progress": 100,
            "message": "二次高清已完成",
            "image_url": _role_image_url(role_id, hd=True),
        }
    if _role_original_image_path(role_id) is not None:
        return {"id": role_id, "phase": "idle", "progress": 0}
    raise HTTPException(status_code=404, detail="角色任务不存在")


@router.post("/demo/generate")
async def demo_generate(
    request: Request,
    role_id: str = Form(...),
    text: str = Form(...),
    scene_id: str = Form(""),
    voice_id: str = Form("male_std"),
    scene_photo: Optional[UploadFile] = File(None),
    voice_sample: Optional[UploadFile] = File(None),
    voice_ref_text: str = Form(""),
    voice_consent: bool = Form(False),
    action_id: str = Form("gongshou"),
    duration: int = Form(10),
    resolution: str = Form(_DEFAULT_RESOLUTION),
    theme: str = Form("newyear"),
) -> Dict[str, Any]:
    _valid_role_id(role_id)
    owner = _owner(request)
    if _role_owner(role_id) != owner:
        raise HTTPException(status_code=404, detail="角色不存在")
    role_path = _role_image_path(role_id)
    assert role_path is not None

    text = text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="寄语不能为空")
    if len(text) > config.MAX_LINE_CHARS:
        raise HTTPException(
            status_code=422,
            detail=f"寄语超过 {config.MAX_LINE_CHARS} 字上限，当前 {len(text)} 字",
        )
    if duration not in _SUPPORTED_DURATIONS:
        raise HTTPException(status_code=422, detail="当前仅支持 10 秒视频")
    if action_id not in _ACTIONS_BY_ID:
        raise HTTPException(status_code=422, detail=f"未知节日动作: {action_id}")
    theme = theme.strip().lower()
    if theme not in _THEMES:
        raise HTTPException(status_code=422, detail="未知的节日专题")
    _ensure_theme_match(theme, action_id)
    resolution = resolution.strip().lower()
    if resolution not in _H3_RESOLUTIONS:
        raise HTTPException(status_code=422, detail="不支持的分辨率选项")
    resolution_meta = _H3_RESOLUTIONS[resolution]

    # 场景：上传优先，其次预设场景
    if scene_photo is not None and scene_photo.filename:
        scene_im = await _read_image(
            scene_photo,
            "场景图片",
            aspect=_TARGET_ASPECT,
            focus_y=0.5,
        )
        upload_dir = Path(config.UPLOAD_DIR) / "demo" / "scenes"
        scene_path = upload_dir / f"{uuid.uuid4().hex}_scene.jpg"
        _save_jpeg(scene_im, scene_path)
        scene_description = "the uploaded background scene"
        scene_is_upload = True
    else:
        if scene_id not in catalog.SCENES:
            raise HTTPException(status_code=422, detail="请选择或上传一个场景")
        _ensure_theme_match(theme, action_id, scene_id)
        scene_path = catalog.scene_ref_path(scene_id)
        scene = catalog.SCENES[scene_id]
        place = scene["province"] if scene["province"] == scene["city"] else f"{scene['province']} {scene['city']}"
        scene_description = f"{place} {scene['name']}"
        scene_is_upload = False

    # 声音：预置音色，或上传/录制的自定义声音
    if voice_id in _VOICE_BY_ID:
        preset = _VOICE_BY_ID[voice_id]
        voice_ref_path = _VOICE_DIR / preset["ref"]
        if not voice_ref_path.exists():
            raise HTTPException(status_code=422, detail="预置音色文件缺失")
        voice_ref_text_value = ""
        voice_label = preset["name"]
        voice_kind = "preset"
    elif voice_id == "custom":
        if voice_sample is None or not voice_sample.filename:
            raise HTTPException(status_code=422, detail="请上传或录制声音")
        if not voice_consent:
            raise HTTPException(status_code=422, detail="上传/录制声音前须确认声音授权")
        raw, suffix, _seconds = await _read_voice(voice_sample)
        upload_dir = Path(config.UPLOAD_DIR) / "demo" / "voices"
        upload_dir.mkdir(parents=True, exist_ok=True)
        voice_ref_path = upload_dir / f"{uuid.uuid4().hex}{suffix}"
        voice_ref_path.write_bytes(raw)
        voice_ref_text_value = voice_ref_text.strip()
        voice_label = "我的声音"
        voice_kind = "custom"
    else:
        raise HTTPException(status_code=422, detail=f"未知音色: {voice_id}")

    job_id = uuid.uuid4().hex
    out_dir = _DEMO_OUT_DIR / job_id
    out_dir.mkdir(parents=True, exist_ok=True)
    scene_file_value = ""
    if scene_is_upload:
        target = out_dir / "input_scene.jpg"
        shutil.move(str(scene_path), str(target))
        scene_path = target
        scene_file_value = _rel_path(target)
    voice_file_value = ""
    if voice_kind == "custom":
        target = out_dir / f"input_voice{voice_ref_path.suffix}"
        shutil.move(str(voice_ref_path), str(target))
        voice_ref_path = target
        voice_file_value = _rel_path(target)
    with _LOCK:
        _JOBS[job_id] = {
            "id": job_id,
            "owner": owner,
            "phase": "queued",
            "message": "任务已创建，等待执行…",
            "progress": 0,
            "role_id": role_id,
            "text": text,
            "scene_id": scene_id if not scene_is_upload else "",
            "scene_uploaded": scene_is_upload,
            "scene_file": scene_file_value,
            "scene_description": scene_description,
            "voice_id": voice_id,
            "voice_file": voice_file_value,
            "voice_ref_text": voice_ref_text_value,
            "voice_consent": bool(voice_consent),
            "voice_label": voice_label,
            "voice_kind": voice_kind,
            "action_id": action_id,
            "action_name": _ACTIONS_BY_ID[action_id]["name"],
            "duration": duration,
            "resolution": resolution,
            "resolution_label": resolution_meta["label"],
            "width": resolution_meta["width"],
            "height": resolution_meta["height"],
            "theme": theme,
            "video_url": None,
            "voice_url": None,
            "share_url": f"/demo/share/{job_id}",
            "started_at": time.time(),
        }
    _STORE.save_job(dict(_JOBS[job_id]))
    _enqueue_video(
        job_id,
        (
            job_id,
            role_path,
            scene_path,
            scene_description,
            scene_is_upload,
            text,
            voice_kind,
            voice_ref_path,
            voice_ref_text_value,
            voice_label,
            action_id,
            duration,
            resolution,
            theme,
        ),
    )
    return {"id": job_id, "phase": "queued"}


@router.post("/demo/jobs/{job_id}/retry")
def demo_job_retry(job_id: str, request: Request) -> Dict[str, Any]:
    owner = _owner(request)
    job = _owned_job(job_id, owner)
    if job is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if job.get("phase") != "failed":
        raise HTTPException(status_code=409, detail="只有失败的任务可以重试")
    role_id = str(job.get("role_id") or "")
    if not _ID_RE.fullmatch(role_id) or _role_owner(role_id) != owner:
        raise HTTPException(status_code=422, detail="原角色已失效，请重新制作")
    role_path = _role_image_path(role_id)
    if role_path is None:
        raise HTTPException(status_code=422, detail="原角色图片不存在，请重新制作")

    new_id = uuid.uuid4().hex
    out_dir = _DEMO_OUT_DIR / new_id
    out_dir.mkdir(parents=True, exist_ok=True)
    scene_uploaded = bool(job.get("scene_uploaded"))
    scene_path: Path
    scene_file_value = ""
    scene_id = str(job.get("scene_id") or "")
    if scene_uploaded:
        source = _abs_path(str(job.get("scene_file") or ""))
        if not source.is_file():
            shutil.rmtree(out_dir, ignore_errors=True)
            raise HTTPException(status_code=410, detail="原始场景文件已过期，请重新制作")
        target = out_dir / "input_scene.jpg"
        shutil.copyfile(source, target)
        scene_path = target
        scene_file_value = _rel_path(target)
    else:
        if scene_id not in catalog.SCENES:
            shutil.rmtree(out_dir, ignore_errors=True)
            raise HTTPException(status_code=422, detail="原场景已失效，请重新选择")
        scene_path = catalog.scene_ref_path(scene_id)

    voice_id = str(job.get("voice_id") or "")
    voice_file_value = ""
    voice_ref_path: Path
    if voice_id in _VOICE_BY_ID:
        preset = _VOICE_BY_ID[voice_id]
        voice_ref_path = _VOICE_DIR / preset["ref"]
        if not voice_ref_path.exists():
            shutil.rmtree(out_dir, ignore_errors=True)
            raise HTTPException(status_code=422, detail="预置音色文件缺失")
        voice_label = preset["name"]
        voice_kind = "preset"
    elif voice_id == "custom":
        source = _abs_path(str(job.get("voice_file") or ""))
        if not source.is_file():
            shutil.rmtree(out_dir, ignore_errors=True)
            raise HTTPException(status_code=410, detail="原始声音文件已过期，请重新制作")
        target = out_dir / f"input_voice{source.suffix}"
        shutil.copyfile(source, target)
        voice_ref_path = target
        voice_file_value = _rel_path(target)
        voice_label = str(job.get("voice_label") or "我的声音")
        voice_kind = "custom"
    else:
        shutil.rmtree(out_dir, ignore_errors=True)
        raise HTTPException(status_code=422, detail="原音色已失效，请重新选择")

    text = str(job.get("text") or "")
    action_id = str(job.get("action_id") or "")
    duration = int(job.get("duration") or 10)
    resolution = str(job.get("resolution") or _DEFAULT_RESOLUTION).strip().lower()
    theme = str(job.get("theme") or "newyear").strip().lower()
    if action_id not in _ACTIONS_BY_ID or duration not in _SUPPORTED_DURATIONS:
        shutil.rmtree(out_dir, ignore_errors=True)
        raise HTTPException(status_code=422, detail="原任务参数已失效，请重新制作")
    if resolution not in _H3_RESOLUTIONS:
        shutil.rmtree(out_dir, ignore_errors=True)
        raise HTTPException(status_code=422, detail="原任务分辨率已失效，请重新生成")
    if theme not in _THEMES:
        theme = "newyear"
    try:
        _ensure_theme_match(
            theme, action_id, None if scene_uploaded else scene_id or None
        )
    except HTTPException:
        shutil.rmtree(out_dir, ignore_errors=True)
        raise
    resolution_meta = _H3_RESOLUTIONS[resolution]
    scene_description = str(job.get("scene_description") or "")
    voice_ref_text = str(job.get("voice_ref_text") or "")
    new_job = {
        "id": new_id,
        "owner": owner,
        "phase": "queued",
        "message": "任务已重新提交，等待排队…",
        "progress": 0,
        "role_id": role_id,
        "text": text,
        "scene_id": scene_id if not scene_uploaded else "",
        "scene_uploaded": scene_uploaded,
        "scene_file": scene_file_value,
        "scene_description": scene_description,
        "voice_id": voice_id,
        "voice_file": voice_file_value,
        "voice_ref_text": voice_ref_text,
        "voice_consent": bool(job.get("voice_consent")),
        "voice_label": voice_label,
        "voice_kind": voice_kind,
        "action_id": action_id,
        "action_name": _ACTIONS_BY_ID[action_id]["name"],
        "duration": duration,
        "resolution": resolution,
        "resolution_label": resolution_meta["label"],
        "width": resolution_meta["width"],
        "height": resolution_meta["height"],
        "theme": theme,
        "video_url": None,
        "voice_url": None,
        "share_url": f"/demo/share/{new_id}",
        "retry_of": job_id,
        "started_at": time.time(),
    }
    with _LOCK:
        _JOBS[new_id] = new_job
    _STORE.save_job(dict(new_job))
    _enqueue_video(
        new_id,
        (
            new_id,
            role_path,
            scene_path,
            scene_description,
            scene_uploaded,
            text,
            voice_kind,
            voice_ref_path,
            voice_ref_text,
            voice_label,
            action_id,
            duration,
            resolution,
            theme,
        ),
    )
    return {"id": new_id, "phase": "queued", "retry_of": job_id}


@router.get("/demo/jobs/{job_id}")
def demo_job(job_id: str, request: Request) -> Dict[str, Any]:
    if not _ID_RE.fullmatch(job_id):
        raise HTTPException(status_code=404, detail="演示任务不存在")
    job = _owned_job(job_id, _owner(request))
    if job is not None:
        return _public_job(job)
    raise HTTPException(status_code=404, detail="演示任务不存在")
