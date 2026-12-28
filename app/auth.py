"""手机号免密登录，独立于生成任务数据库。"""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from . import config

router = APIRouter()
COOKIE = "nianying_session"
THEME_PENDING = "bnsp_theme_pending"
LIFETIME = 7 * 86400
GATEWAY = os.getenv("SMS_GATEWAY_URL", "").strip()
TOKEN = os.getenv("SMS_GATEWAY_TOKEN", "").strip()
MODE = os.getenv("SMS_MODE", "gateway" if config.PUBLIC_SITE else "local").strip()
# 临时体验验证码：只能显式配置，并且必须带过期时间；短信网关接通后自动失效。
DEFAULT_CODE = os.getenv("SMS_DEFAULT_CODE", "").strip()
DEFAULT_CODE_EXPIRES_AT = os.getenv("SMS_DEFAULT_CODE_EXPIRES_AT", "").strip()
DB = config.DATA_DIR / ("accounts.local.sqlite3" if MODE == "local" and not config.PUBLIC_SITE else "accounts.sqlite3")
LOCAL = {"localhost", "127.0.0.1", "::1"}


class Phone(BaseModel):
    phone: str


class Verification(Phone):
    code: str


class DeleteAccount(BaseModel):
    confirm: str


@contextmanager
def database():
    db = sqlite3.connect(DB, timeout=5)
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with database() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users(phone TEXT PRIMARY KEY, created INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS sessions(
                digest TEXT PRIMARY KEY, phone TEXT NOT NULL, expires INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS challenges(
                phone TEXT PRIMARY KEY, salt TEXT, digest TEXT, expires INTEGER, tries INTEGER);
            CREATE TABLE IF NOT EXISTS sends(phone TEXT, ip TEXT, sent INTEGER);
            CREATE INDEX IF NOT EXISTS sends_time ON sends(sent);
        """)


def local(request):
    return (not config.PUBLIC_SITE and MODE == "local" and request.client is not None
            and request.client.host in LOCAL and request.url.hostname in LOCAL)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def _default_code_expiry() -> Optional[float]:
    value = DEFAULT_CODE_EXPIRES_AT
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        pass
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return parsed.timestamp()


def default_code_active(now: Optional[float] = None) -> bool:
    """只有未配置短信网关、显式配置了体验码且未过期时才启用体验码。"""
    if not DEFAULT_CODE:
        return False
    if MODE == "gateway" and urlsplit(GATEWAY).scheme == "https" and TOKEN:
        return False
    expiry = _default_code_expiry()
    if expiry is None:
        return False
    return (time.time() if now is None else now) < expiry


def session(request):
    if MODE == "local" and not local(request):
        return None
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    with database() as db:
        row = db.execute("SELECT phone FROM sessions WHERE digest=? AND expires>?",
                         (digest(token), time.time())).fetchone()
    return row[0] if row else None


async def access(request: Request, call_next):
    path = request.url.path.rstrip("/") or "/"
    if path.startswith("/files/demo"):
        return JSONResponse({"detail": "文件不存在"}, status_code=404)
    page = path in {
        "/",
        "/themes",
        "/demo",
        "/demo/christmas",
        "/demo-static/themes.html",
    }
    protected = page or (
        path.startswith(("/demo/", "/jobs", "/files", "/ledger"))
        and not path.startswith(("/demo/share/", "/demo/meta/"))
    )
    delete_account = path == "/auth/delete-account"
    if request.method == "POST" and (protected or path.startswith("/auth/")):
        origin = request.headers.get("origin")
        if origin and origin != str(request.base_url).rstrip("/"):
            return JSONResponse({"detail": "请在本站重新操作"}, status_code=403)
    if protected or path in {"/login", "/auth/me", "/auth/delete-account"}:
        request.state.phone = await run_in_threadpool(session, request)
        if path == "/login" and request.state.phone:
            return RedirectResponse("/themes", status_code=303)
        if protected and not request.state.phone:
            if page:
                return RedirectResponse("/login", status_code=303, headers={"Cache-Control": "no-store"})
            return JSONResponse({"detail": "请先登录"}, status_code=401)
        if delete_account and not request.state.phone:
            return JSONResponse({"detail": "请先登录"}, status_code=401)
    theme_pending = request.cookies.get(THEME_PENDING) == "1"
    if theme_pending and request.method == "GET" and path == "/demo":
        # 兼容部署前缓存的登录页脚本：旧脚本登录后仍会跳到 /demo，这里兜底送到专题页。
        response = RedirectResponse("/themes", status_code=303, headers={"Cache-Control": "no-store"})
        response.delete_cookie(THEME_PENDING, path="/")
        return response
    response = await call_next(request)
    if theme_pending and path in {"/themes", "/demo/christmas"}:
        response.delete_cookie(THEME_PENDING, path="/")
    if protected or path.startswith("/auth/") or path == "/login":
        response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/login")
def login_page():
    return FileResponse(Path(__file__).parent / "static" / "login.html")


@router.get("/auth/me")
def me(request: Request):
    phone = request.state.phone
    return {"phone": phone[:3] + "****" + phone[-4:] if phone else None, "local": local(request)}


def check_phone(phone):
    if not re.fullmatch(r"1[3-9][0-9]{9}", phone):
        raise HTTPException(422, "请输入正确的中国大陆手机号")


def code_hash(code, salt):
    return hashlib.pbkdf2_hmac("sha256", code.encode(), bytes.fromhex(salt), 120000).hex()


@router.post("/auth/code")
def send_code(body: Phone, request: Request):
    phone = body.phone
    check_phone(phone)
    test = local(request)
    gateway_ready = MODE == "gateway" and urlsplit(GATEWAY).scheme == "https" and bool(TOKEN)
    use_default = False
    if not test and not gateway_ready:
        if not default_code_active():
            raise HTTPException(503, "短信服务暂未开通或体验验证码已过期，请稍后再试")
        use_default = True
    ip = request.client.host if request.client else "unknown"
    now = int(time.time())
    code = DEFAULT_CODE if use_default else f"{secrets.randbelow(1000000):06d}"
    salt = secrets.token_hex(16)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM sends WHERE sent<=?", (now - 86400,))
        db.execute("DELETE FROM challenges WHERE expires<=?", (now,))
        db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
        last, total = db.execute("SELECT MAX(sent), COUNT(*) FROM sends WHERE phone=?", (phone,)).fetchone()
        if last and last + 60 > now:
            raise HTTPException(429, f"请在 {last + 60 - now} 秒后重新获取")
        recent = db.execute("SELECT COUNT(*) FROM sends WHERE ip=? AND sent>?", (ip, now - 3600)).fetchone()[0]
        if total >= 10 or recent >= 30:
            raise HTTPException(429, "请求过于频繁，请稍后再试")
        db.execute("INSERT INTO sends VALUES(?,?,?)", (phone, ip, now))
        db.execute("INSERT OR REPLACE INTO challenges VALUES(?,?,?,?,5)",
                   (phone, salt, code_hash(code, salt), now + 300))
    if test:
        return {"test_code": code}
    if use_default:
        return {"success": True}
    try:
        response = httpx.post(GATEWAY, headers={"Authorization": "Bearer " + TOKEN},
                              json={"phone": phone, "code": code, "ttl": 300}, timeout=8)
        response.raise_for_status()
        if response.json().get("success") is not True:
            raise ValueError()
    except (httpx.HTTPError, ValueError, AttributeError):
        with database() as db:
            db.execute("DELETE FROM challenges WHERE phone=? AND salt=?", (phone, salt))
        raise HTTPException(502, "短信发送失败，请稍后重试") from None
    return {"success": True}


@router.post("/auth/login")
def login(body: Verification, request: Request):
    if MODE == "local" and not local(request):
        raise HTTPException(403, "本地测试仅限本机访问")
    phone = body.phone
    check_phone(phone)
    if not re.fullmatch("[0-9]{6}", body.code):
        raise HTTPException(422, "请输入 6 位验证码")
    now = int(time.time())
    token = secrets.token_urlsafe(32)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT salt,digest FROM challenges WHERE phone=? AND expires>? AND tries>0",
            (phone, now),
        ).fetchone()
        if not row:
            raise HTTPException(400, "验证码已失效，请重新获取")
        valid = hmac.compare_digest(row[1], code_hash(body.code, row[0]))
        if valid:
            db.execute("DELETE FROM challenges WHERE phone=?", (phone,))
            db.execute("INSERT OR IGNORE INTO users VALUES(?,?)", (phone, now))
            db.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token), phone, now + LIFETIME))
        else:
            db.execute("UPDATE challenges SET tries=tries-1 WHERE phone=?", (phone,))
    if not valid:
        raise HTTPException(400, "验证码不正确，请核对后再试")
    response = JSONResponse({"success": True})
    response.set_cookie(COOKIE, token, max_age=LIFETIME, httponly=True, samesite="lax",
                        secure=config.PUBLIC_SITE or request.url.scheme == "https")
    response.set_cookie(THEME_PENDING, "1", max_age=300, httponly=True, samesite="lax",
                        secure=config.PUBLIC_SITE or request.url.scheme == "https")
    return response


@router.post("/auth/logout")
def logout(request: Request):
    with database() as db:
        db.execute("DELETE FROM sessions WHERE digest=?", (digest(request.cookies.get(COOKIE, "")),))
    response = JSONResponse({"success": True})
    response.delete_cookie(COOKIE)
    return response


@router.post("/auth/delete-account")
def delete_account(body: DeleteAccount, request: Request):
    phone = request.state.phone
    if not phone:
        raise HTTPException(status_code=401, detail="请先登录")
    if body.confirm.strip().upper() != "DELETE":
        raise HTTPException(status_code=422, detail="请输入 DELETE 确认注销")
    from . import demo
    from . import main as api

    if demo.owner_has_active(phone) or api.owner_has_active(phone):
        raise HTTPException(status_code=409, detail="仍有角色或视频任务在生成，请完成后再注销")
    roles, jobs = demo.delete_owner_data(phone)
    # 主链路（/jobs）的任务、上传照片与产出文件一并清理
    main_jobs = api.purge_owner(phone)
    with database() as db:
        db.execute("DELETE FROM users WHERE phone=?", (phone,))
        db.execute("DELETE FROM sessions WHERE phone=?", (phone,))
        db.execute("DELETE FROM challenges WHERE phone=?", (phone,))
        db.execute("DELETE FROM sends WHERE phone=?", (phone,))
    response = JSONResponse(
        {
            "success": True,
            "deleted_roles": roles,
            "deleted_jobs": jobs,
            "deleted_main_jobs": len(main_jobs),
        }
    )
    response.delete_cookie(COOKIE)
    return response
