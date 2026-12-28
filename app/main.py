"""HTTP 接口层。

第一阶段做服务端闭环（S1-S12），并提供本地 H5 演示入口；不含小程序登录、
支付、订阅消息与分享。所有对外产出通过 /files 静态目录直接可取。
"""

from __future__ import annotations

import io
import logging
import os
import secrets
import shutil
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

from . import auth, catalog, config, demo, ledger, models, quotes
from .audio import AudioError, probe_duration
from .comfy_client import ComfyClient
from .models import Status
from .store import BASELINE_KEY, Store
from .worker import Worker

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
)
log = logging.getLogger("api")

ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
# 后缀名不可靠时按 Pillow 识别出的真实格式补全
FORMAT_SUFFIXES = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
# 清理接口的管理令牌：不配置就视为关闭该接口，配置后需用 X-Admin-Token 请求头调用
ADMIN_PURGE_TOKEN = os.getenv("ADMIN_PURGE_TOKEN", "").strip()


@asynccontextmanager
async def lifespan(app: FastAPI):
    config.ensure_dirs()
    store = Store(config.DB_PATH)
    client = ComfyClient(
        config.COMFY_BASE_URL, config.COMFY_STEP_TIMEOUT_S, config.COMFY_POLL_S
    )
    worker = Worker(store, client)

    # 启动时清一次过期数据（NFR-03）
    _purge(store, config.RETENTION_DAYS)
    purge_stop = threading.Event()
    threading.Thread(
        target=_purge_loop,
        args=(store, purge_stop),
        name="jobs-purge",
        daemon=True,
    ).start()

    worker.start()
    demo.start_maintenance()
    app.state.store = store
    app.state.client = client
    app.state.worker = worker
    log.info(
        "启动完成，ComfyUI=%s，留存 %d 天，清理间隔 %g 秒",
        config.COMFY_BASE_URL,
        config.RETENTION_DAYS,
        config.PURGE_INTERVAL_S,
    )
    try:
        yield
    finally:
        purge_stop.set()
        worker.stop()
        worker.join(timeout=10)
        client.close()
        store.close()


app = FastAPI(
    title="拜年视频生成 · 服务端闭环",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None if config.PUBLIC_SITE else "/docs",
    redoc_url=None if config.PUBLIC_SITE else "/redoc",
    openapi_url=None if config.PUBLIC_SITE else "/openapi.json",
)

# StaticFiles 在挂载时就会检查目录，所以先建目录
config.ensure_dirs()
auth.initialize()
app.middleware("http")(auth.access)
app.include_router(auth.router)
app.mount("/files", StaticFiles(directory=str(config.OUTPUT_DIR)), name="files")
app.mount("/assets", StaticFiles(directory=str(config.ROOT / "assets")), name="assets")
app.mount(
    "/demo-static",
    StaticFiles(directory=str(Path(__file__).resolve().parent / "static")),
    name="demo-static",
)
app.include_router(demo.router)


# ---------------- 请求体 ----------------


class ScoreBody(BaseModel):
    score: int = Field(ge=1, le=5)
    notes: Optional[str] = None


# ---------------- 工具 ----------------


def _store() -> Store:
    return app.state.store


def _public(job: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(job)
    # 归属手机号与内部基线快照不对外返回
    out.pop("owner", None)
    out.pop(BASELINE_KEY, None)
    urls = {}
    for key in ("draft_image", "first_frame", "video"):
        rel = job.get(key)
        urls[key] = f"/files/{rel}" if rel else None
    out["urls"] = urls
    return out


def _phone(request: Request) -> str:
    phone = getattr(request.state, "phone", None)
    if not phone:
        raise HTTPException(status_code=401, detail="请先登录")
    return phone


def _load(job_id: str, phone: str) -> Dict[str, Any]:
    """按归属加载任务：不存在与不属于本人都返回 404，避免探测他人任务 id。"""
    job = _store().get(job_id)
    if not job or job.get("owner") != phone:
        raise HTTPException(status_code=404, detail="任务不存在")
    return job


def _require(job: Dict[str, Any], expected: str, action: str) -> None:
    if job["status"] != expected:
        raise HTTPException(
            status_code=409,
            detail=f"当前状态 {job['status']} 不能执行「{action}」，需要 {expected}",
        )


def _purge(store: Store, days: int) -> List[str]:
    removed = store.purge_expired(days)
    for job_id in removed:
        shutil.rmtree(Path(config.UPLOAD_DIR) / job_id, ignore_errors=True)
        shutil.rmtree(Path(config.OUTPUT_DIR) / job_id, ignore_errors=True)
    if removed:
        log.info("留存清理：删除 %d 条任务", len(removed))
    return removed


def _purge_loop(store: Store, stop: threading.Event) -> None:
    """与演示链路同频的周期清理：每小时清一次，保证 7 天留存。"""
    while not stop.wait(config.PURGE_INTERVAL_S):
        try:
            _purge(store, config.RETENTION_DAYS)
        except Exception:  # noqa: BLE001
            log.exception("主链路留存清理失败")


def owner_has_active(phone: str) -> bool:
    """该手机号是否还有占用推理槽位的主链路任务。"""
    return _store().owner_has_compute(phone, models.COMPUTE_STATUSES)


def purge_owner(phone: str) -> List[str]:
    """注销账号：删除该用户在主链路的任务、上传照片与产出文件。"""
    removed = _store().purge_owner(phone)
    for job_id in removed:
        shutil.rmtree(Path(config.UPLOAD_DIR) / job_id, ignore_errors=True)
        shutil.rmtree(Path(config.OUTPUT_DIR) / job_id, ignore_errors=True)
    if removed:
        log.info("注销清理：删除 %d 条主链路任务", len(removed))
    return removed


# ---------------- 路由 ----------------


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "ok": True,
        "comfy_base_url": config.COMFY_BASE_URL,
        "retention_days": config.RETENTION_DAYS,
        "purge_interval_seconds": config.PURGE_INTERVAL_S,
        "max_line_chars": config.MAX_LINE_CHARS,
        "max_photo_bytes": config.MAX_PHOTO_BYTES,
        "role_max_concurrent": config.ROLE_MAX_CONCURRENT,
        "max_first_frame_redraws": config.MAX_FIRST_FRAME_REDRAWS,
    }


@app.get("/catalog")
def get_catalog() -> Dict[str, Any]:
    return {
        "scenes": catalog.SCENES,
        "provinces": catalog.PROVINCES,
        "outfits": catalog.OUTFITS,
        "outfit_gender": catalog.OUTFIT_GENDER,
        "outfit_coverage": catalog.OUTFIT_COVERAGE,
        "voices": catalog.VOICES,
        "voice_sample": {
            "suffixes": list(config.VOICE_SAMPLE_SUFFIXES),
            "max_bytes": config.VOICE_SAMPLE_MAX_BYTES,
            "min_seconds": config.VOICE_SAMPLE_MIN_SECONDS,
            "max_seconds": config.VOICE_SAMPLE_MAX_SECONDS,
            "requires_consent": True,
        },
    }


@app.get("/quotes")
def get_quotes(theme: str = "newyear") -> Dict[str, Any]:
    return {
        "categories": quotes.public_categories(theme, config.MAX_LINE_CHARS),
        "tier_labels": quotes.TIER_LABELS,
        "tier_limits": quotes.TIER_LIMITS,
        "seconds_per_char": quotes.SECONDS_PER_CHAR,
        "duration_char_ranges": [
            {"seconds": seconds, **meta}
            for seconds, meta in quotes.DURATION_CHAR_RANGES.items()
        ],
        "max_line_chars": config.MAX_LINE_CHARS,
    }


@app.post("/jobs", status_code=201)
async def create_job(
    request: Request,
    photos: List[UploadFile] = File(..., description="3-5 张照片，第 1 张为主图"),
    text: str = Form(..., description="祝福语，硬限字数"),
    scene_id: str = Form(...),
    outfit_id: str = Form(...),
    voice_id: str = Form(...),
    voice_sample: Optional[UploadFile] = File(
        None, description="示例声音，voice_id=custom 时必填"
    ),
    voice_consent: bool = Form(
        False, description="确认上传的是本人或已获明确授权使用的声音"
    ),
) -> JSONResponse:
    if not (config.MIN_PHOTOS <= len(photos) <= config.MAX_PHOTOS):
        raise HTTPException(
            status_code=422,
            detail=f"照片数量须在 {config.MIN_PHOTOS}-{config.MAX_PHOTOS} 张之间",
        )
    if not text.strip():
        raise HTTPException(status_code=422, detail="祝福语不能为空")
    if len(text) > config.MAX_LINE_CHARS:
        raise HTTPException(
            status_code=422,
            detail=f"祝福语超过 {config.MAX_LINE_CHARS} 字上限，当前 {len(text)} 字",
        )
    try:
        catalog.validate(scene_id, outfit_id, voice_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    voice_bytes: Optional[bytes] = None
    voice_suffix = ""
    voice_seconds: Optional[float] = None
    if catalog.is_custom_voice(voice_id):
        if voice_sample is None:
            raise HTTPException(
                status_code=422, detail="选择自定义声音时必须上传示例声音"
            )
        if not voice_consent:
            raise HTTPException(
                status_code=422,
                detail="上传示例声音前须确认该声音为本人所有或已获明确授权",
            )
        voice_suffix = Path(voice_sample.filename or "").suffix.lower()
        if voice_suffix not in config.VOICE_SAMPLE_SUFFIXES:
            allowed = "、".join(config.VOICE_SAMPLE_SUFFIXES)
            raise HTTPException(
                status_code=422, detail=f"示例声音格式仅支持 {allowed}"
            )
        # 只读到上限 +1 字节，避免超大文件整个读入内存
        voice_bytes = await voice_sample.read(config.VOICE_SAMPLE_MAX_BYTES + 1)
        if not voice_bytes:
            raise HTTPException(status_code=422, detail="示例声音文件为空")
        if len(voice_bytes) > config.VOICE_SAMPLE_MAX_BYTES:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"示例声音超过 {config.VOICE_SAMPLE_MAX_BYTES // (1024 * 1024)} MB 上限"
                ),
            )
        try:
            voice_seconds = probe_duration(voice_bytes, voice_suffix)
        except AudioError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if not (
            config.VOICE_SAMPLE_MIN_SECONDS
            <= voice_seconds
            <= config.VOICE_SAMPLE_MAX_SECONDS
        ):
            raise HTTPException(
                status_code=422,
                detail=(
                    f"示例声音时长须在 {config.VOICE_SAMPLE_MIN_SECONDS:g}-"
                    f"{config.VOICE_SAMPLE_MAX_SECONDS:g} 秒之间，"
                    f"当前 {voice_seconds:.1f} 秒"
                ),
            )
    elif voice_sample is not None:
        raise HTTPException(
            status_code=422,
            detail="只有选择自定义声音（voice_id=custom）时才上传示例声音",
        )

    job = models.new_job(
        owner=_phone(request),
        photos=[],
        text=text,
        scene_id=scene_id,
        outfit_id=outfit_id,
        voice_id=voice_id,
    )

    # 先逐张校验（单文件上限 + Pillow 解码），全部合格后再落盘，避免留下半套文件
    prepared: List[tuple[str, bytes]] = []
    for index, upload in enumerate(photos, start=1):
        raw = await upload.read(config.MAX_PHOTO_BYTES + 1)
        if not raw:
            raise HTTPException(status_code=422, detail=f"第 {index} 张照片是空文件")
        if len(raw) > config.MAX_PHOTO_BYTES:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"第 {index} 张照片超过 "
                    f"{config.MAX_PHOTO_BYTES // (1024 * 1024)} MB 单文件上限"
                ),
            )
        try:
            with Image.open(io.BytesIO(raw)) as image:
                image_format = (image.format or "").upper()
                image.verify()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(
                status_code=422, detail=f"第 {index} 张照片不是有效图片"
            ) from exc
        declared = Path(upload.filename or "").suffix.lower()
        suffix = (
            declared if declared in ALLOWED_SUFFIXES
            else FORMAT_SUFFIXES.get(image_format)
        )
        if suffix is None:
            raise HTTPException(
                status_code=422, detail=f"第 {index} 张照片仅支持 JPG、PNG、WebP"
            )
        prepared.append((suffix, raw))

    # 照片保存在 uploads/{job_id}/ 下，路径相对 UPLOAD_DIR 记录
    job_dir = Path(config.UPLOAD_DIR) / job["id"]
    job_dir.mkdir(parents=True, exist_ok=True)
    saved: List[str] = []
    for index, (suffix, raw) in enumerate(prepared):
        name = f"photo_{index}{suffix}"
        (job_dir / name).write_bytes(raw)
        saved.append(f"{job['id']}/{name}")

    job["photos"] = saved
    if voice_bytes is not None:
        voice_name = f"voice{voice_suffix}"
        (job_dir / voice_name).write_bytes(voice_bytes)
        job["voice_sample"] = f"{job['id']}/{voice_name}"
        job["voice_sample_seconds"] = round(voice_seconds or 0.0, 1)
        job["voice_consent_confirmed"] = True
    _store().create(job)
    log.info(
        "新建任务 %s，照片 %d 张，自定义声音：%s",
        job["id"],
        len(saved),
        "是" if voice_bytes is not None else "否",
    )
    return JSONResponse(status_code=201, content=_public(job))


@app.get("/jobs")
def list_jobs(
    request: Request, status: Optional[str] = None, limit: int = 50
) -> Dict[str, Any]:
    if status and status not in models.ALL_STATUSES:
        raise HTTPException(status_code=422, detail=f"未知状态: {status}")
    jobs = [
        _public(j)
        for j in _store().list(status=status, limit=limit, owner=_phone(request))
    ]
    return {"count": len(jobs), "items": jobs}


@app.get("/jobs/{job_id}")
def get_job(job_id: str, request: Request) -> Dict[str, Any]:
    return _public(_load(job_id, _phone(request)))


@app.post("/jobs/{job_id}/outfit/confirm")
def confirm_outfit(job_id: str, request: Request) -> Dict[str, Any]:
    """确认换装草稿，进入高清定稿（同时合成场景，产出首帧）。"""
    job = _load(job_id, _phone(request))
    _require(job, Status.AWAIT_OUTFIT, "确认换装")
    job["status"] = Status.OUTFIT_FINAL_RUNNING
    models.touch(job)
    _store().save(job)
    return _public(job)


@app.post("/jobs/{job_id}/first-frame/confirm")
def confirm_first_frame(job_id: str, request: Request) -> Dict[str, Any]:
    """确认首帧，进入口播视频生成。"""
    job = _load(job_id, _phone(request))
    _require(job, Status.AWAIT_FIRST_FRAME, "确认首帧")
    job["status"] = Status.VIDEO_RUNNING
    models.touch(job)
    _store().save(job)
    return _public(job)


@app.post("/jobs/{job_id}/first-frame/redraw")
def redraw_first_frame(job_id: str, request: Request) -> Dict[str, Any]:
    """首帧不满意，重出一次，累计不超过 3 次（FR-05）。"""
    job = _load(job_id, _phone(request))
    _require(job, Status.AWAIT_FIRST_FRAME, "重出首帧")
    if job["first_frame_redraws"] >= config.MAX_FIRST_FRAME_REDRAWS:
        raise HTTPException(
            status_code=409,
            detail=f"首帧重出已达上限 {config.MAX_FIRST_FRAME_REDRAWS} 次",
        )
    job["first_frame_redraws"] += 1
    job["status"] = Status.OUTFIT_FINAL_RUNNING
    models.touch(job)
    _store().save(job)
    return _public(job)


@app.post("/jobs/{job_id}/score")
def score_job(job_id: str, body: ScoreBody, request: Request) -> Dict[str, Any]:
    """人工评分，写进台账，用于后续反推验收阈值。"""
    job = _load(job_id, _phone(request))
    job["score"] = body.score
    job["notes"] = body.notes
    models.touch(job)
    _store().save(job)
    return _public(job)


@app.get("/ledger")
def get_ledger(request: Request, limit: int = 200) -> Dict[str, Any]:
    items = ledger.rows(_store(), limit=limit, owner=_phone(request))
    return {"count": len(items), "items": items}


@app.post("/admin/purge")
def purge(request: Request) -> Dict[str, Any]:
    """留存清理。未配置 ADMIN_PURGE_TOKEN 时接口关闭；配置后只认请求头令牌。"""
    if not ADMIN_PURGE_TOKEN:
        raise HTTPException(status_code=404, detail="接口未启用")
    token = request.headers.get("x-admin-token", "")
    if not token or not secrets.compare_digest(
        token.encode("utf-8"), ADMIN_PURGE_TOKEN.encode("utf-8")
    ):
        raise HTTPException(status_code=401, detail="管理令牌无效")
    removed = _purge(_store(), config.RETENTION_DAYS)
    return {"removed": len(removed), "job_ids": removed}
