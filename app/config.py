"""运行期配置。所有项都可由环境变量覆盖，默认值面向单机部署。"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


# ---- ComfyUI 推理端 ----
COMFY_BASE_URL = os.getenv("COMFY_BASE_URL", "http://127.0.0.1:8188").rstrip("/")
# 公网部署时设为 1：关闭 FastAPI 自带的 /docs、/redoc 与 openapi 暴露
PUBLIC_SITE = os.getenv("PUBLIC_SITE", "0").strip().lower() in {"1", "true", "yes"}
# 单步工作流的最长等待时间，超过即判失败并进入重试
COMFY_STEP_TIMEOUT_S = _float("COMFY_STEP_TIMEOUT_S", 3600.0)
COMFY_POLL_S = _float("COMFY_POLL_S", 2.0)

# ---- 存储 ----
DATA_DIR = Path(os.getenv("DATA_DIR", str(ROOT / "data")))
UPLOAD_DIR = DATA_DIR / "uploads"
OUTPUT_DIR = DATA_DIR / "outputs"
DB_PATH = Path(os.getenv("DB_PATH", str(DATA_DIR / "jobs.db")))
# 演示链路的角色/视频任务元数据；用于“我的作品”、任务恢复和归属校验。
DEMO_DB_PATH = Path(os.getenv("DEMO_DB_PATH", str(DATA_DIR / "demo.sqlite3")))

# ---- 工作流模板 ----
WORKFLOW_DIR = ROOT / "workflows"
OUTFIT_DRAFT_WF = os.getenv("OUTFIT_DRAFT_WF", "outfit_draft.json")
OUTFIT_FINAL_WF = os.getenv("OUTFIT_FINAL_WF", "outfit_final.json")
TALKING_VIDEO_WF = os.getenv("TALKING_VIDEO_WF", "talking_video.json")
# 自定义音色（上传示例声音）使用的口播工作流模板
TALKING_VIDEO_CUSTOM_WF = os.getenv(
    "TALKING_VIDEO_CUSTOM_WF", "talking_video_custom.json"
)
# 已验证的 MiniMax H3 R2V 模板（人物+场景，可选配音）
H3_R2V_VIDEO_WF = os.getenv("H3_R2V_VIDEO_WF", "h3_r2v_video.json")
H3_R2V_AUDIO_WF = os.getenv("H3_R2V_AUDIO_WF", "h3_r2v_audio.json")
# Qwen3-TTS 自定义音色克隆模板
TTS_VOICE_CLONE_WF = os.getenv("TTS_VOICE_CLONE_WF", "tts_voice_clone.json")
# Qwen Image Edit 2511 人物换装模板（个人照片 + 服装参考图）
OUTFIT_SWAP_WF = os.getenv("OUTFIT_SWAP_WF", "outfit_swap_qwen.json")
# 生成角色的二次高清（Real-ESRGAN 4× 超分后缩放到 2×）
ROLE_UPSCALE_WF = os.getenv("ROLE_UPSCALE_WF", "role_upscale.json")

# ---- 资产 ----
# 每套服装一张标准参考图，文件名与 catalog.OUTFIT_REFS 对应
OUTFIT_ASSET_DIR = Path(os.getenv("OUTFIT_ASSET_DIR", str(ROOT / "assets" / "outfits")))
# 换装时传给模型的“去头”服装参考图目录；只保留服装、领口和身体，不保留模特脸部
OUTFIT_GARMENT_DIR = Path(
    os.getenv("OUTFIT_GARMENT_DIR", str(ROOT / "assets" / "outfits_garment"))
)
# 每个场景一张 9:16 竖屏背景图，文件名与 catalog.SCENE_REFS 对应
SCENE_ASSET_DIR = Path(os.getenv("SCENE_ASSET_DIR", str(ROOT / "assets" / "scenes")))

# ---- 业务参数（对齐需求文档 NFR） ----
RETENTION_DAYS = _int("RETENTION_DAYS", 7)            # NFR-03 人脸照片留存 7 天
DEMO_RETENTION_DAYS = _int("DEMO_RETENTION_DAYS", RETENTION_DAYS)
# 主链路 jobs.db 的周期清理间隔（秒）：与演示链路的每小时清理同频
PURGE_INTERVAL_S = _float("PURGE_INTERVAL_S", 3600.0)
# 单张输入照片上限，/jobs 与演示链路统一按 20MB 拦截
MAX_PHOTO_BYTES = _int("MAX_PHOTO_BYTES", 20 * 1024 * 1024)
DEMO_AVG_JOB_SECONDS = _float("DEMO_AVG_JOB_SECONDS", 420.0)
# 角色生成与二次高清同时占用的推理并发上限，避免打满单卡推理端
ROLE_MAX_CONCURRENT = _int("ROLE_MAX_CONCURRENT", 2)
MAX_FIRST_FRAME_REDRAWS = _int("MAX_FIRST_FRAME_REDRAWS", 3)  # FR-05 首帧重出上限
MAX_RETRIES = _int("MAX_RETRIES", 2)                  # NFR-10 失败重试上限
MAX_LINE_CHARS = _int("MAX_LINE_CHARS", 40)           # FR-02 硬限字数
MIN_PHOTOS = _int("MIN_PHOTOS", 3)
MAX_PHOTOS = _int("MAX_PHOTOS", 5)
VOICE_SAMPLE_MAX_BYTES = _int("VOICE_SAMPLE_MAX_BYTES", 10 * 1024 * 1024)
VOICE_SAMPLE_MIN_SECONDS = _float("VOICE_SAMPLE_MIN_SECONDS", 5.0)
VOICE_SAMPLE_MAX_SECONDS = _float("VOICE_SAMPLE_MAX_SECONDS", 30.0)
VOICE_SAMPLE_SUFFIXES = (".wav", ".mp3", ".m4a", ".ogg", ".flac")
WORKER_IDLE_SLEEP_S = _float("WORKER_IDLE_SLEEP_S", 1.0)
WORKER_ERROR_SLEEP_S = _float("WORKER_ERROR_SLEEP_S", 2.0)


def ensure_dirs() -> None:
    for path in (DATA_DIR, UPLOAD_DIR, OUTPUT_DIR):
        path.mkdir(parents=True, exist_ok=True)
