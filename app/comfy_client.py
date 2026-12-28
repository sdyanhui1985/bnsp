"""ComfyUI HTTP 客户端。

用到的接口与语义：
    POST /upload/image   上传输入图/音频，返回服务端文件名
    POST /prompt         提交工作流 JSON，返回 prompt_id
    GET  /history/{id}   查询执行结果，到齐后返回 outputs
    GET  /view           按 filename/subfolder/type 取回产出文件

模板里以 "_" 开头的顶层键是本地注释，提交前会剥掉，避免被 ComfyUI 当作节点。
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import httpx

try:
    from websockets.sync.client import connect as _ws_connect
except Exception:  # pragma: no cover - 可选依赖，缺失时退化为纯轮询
    _ws_connect = None


class ComfyError(RuntimeError):
    """ComfyUI 调用失败。"""


def _strip_local_keys(prompt: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in prompt.items() if not k.startswith("_")}


class ComfyClient:
    def __init__(self, base_url: str, timeout_s: float = 600.0, poll_s: float = 2.0) -> None:
        self.base_url = base_url
        self.timeout_s = timeout_s
        self.poll_s = poll_s
        self.client_id = uuid.uuid4().hex
        self._http = httpx.Client(base_url=base_url, timeout=timeout_s)

    # ---- 输入 ----
    def _upload(self, path: Path, remote_name: Optional[str] = None) -> str:
        name = remote_name or path.name
        with path.open("rb") as fh:
            resp = self._http.post(
                "/upload/image",
                files={"image": (name, fh, "application/octet-stream")},
                data={"overwrite": "true", "type": "input"},
            )
        if resp.status_code >= 400:
            raise ComfyError(f"上传失败 {resp.status_code}: {resp.text[:300]}")
        body = resp.json()
        # ComfyUI 返回 name 与 subfolder，subfolder 非空时需要拼回相对路径
        sub = body.get("subfolder") or ""
        got = body.get("name") or name
        return f"{sub}/{got}" if sub else got

    def upload_image(self, path: Path, remote_name: Optional[str] = None) -> str:
        return self._upload(path, remote_name)

    def upload_audio(self, path: Path, remote_name: Optional[str] = None) -> str:
        """上传音频作为工作流输入。

        ComfyUI 的 LoadAudio 读取 input 目录下的文件，文件通过通用上传接口送入；
        这里复用 /upload/image，与图片上传返回同样的服务端文件名。
        """
        return self._upload(path, remote_name)

    # ---- 提交与等待 ----
    def submit(self, prompt: Dict[str, Any]) -> str:
        payload = {"prompt": _strip_local_keys(prompt), "client_id": self.client_id}
        resp = self._http.post("/prompt", json=payload)
        if resp.status_code >= 400:
            raise ComfyError(f"提交失败 {resp.status_code}: {resp.text[:500]}")
        body = resp.json()
        prompt_id = body.get("prompt_id")
        if not prompt_id:
            raise ComfyError(f"提交响应缺少 prompt_id: {body}")
        return str(prompt_id)

    def wait(
        self,
        prompt_id: str,
        timeout_s: Optional[float] = None,
        on_progress: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> Dict[str, Any]:
        """轮询到任务结束，返回 history 中的单条记录。超时抛错。

        传了 ``on_progress`` 时会额外监听 ComfyUI 的 /ws，接收
        KSampler 等节点的 progress 事件；WebSocket 不可用时不影响任务本身。
        """
        deadline = time.monotonic() + (timeout_s or self.timeout_s)
        stop = threading.Event()
        watcher: Optional[threading.Thread] = None
        if on_progress is not None:
            watcher = threading.Thread(
                target=self._watch_progress,
                args=(prompt_id, on_progress, stop),
                name=f"comfy-progress-{prompt_id[:8]}",
                daemon=True,
            )
            watcher.start()
        try:
            while True:
                entry = self._history_entry(prompt_id)
                if entry is not None:
                    self._raise_if_failed(entry)
                    return entry
                if time.monotonic() > deadline:
                    raise ComfyError(f"等待超时: prompt_id={prompt_id}")
                time.sleep(self.poll_s)
        finally:
            stop.set()
            if watcher is not None:
                watcher.join(timeout=2)

    def _watch_progress(
        self,
        prompt_id: str,
        on_progress: Callable[[Dict[str, Any]], None],
        stop: threading.Event,
    ) -> None:
        """用与提交任务相同的 client_id 监听 ComfyUI WebSocket 进度。"""
        if _ws_connect is None:
            return
        if self.base_url.startswith("https://"):
            ws_base = "wss://" + self.base_url[len("https://"):]
        elif self.base_url.startswith("http://"):
            ws_base = "ws://" + self.base_url[len("http://"):]
        else:
            return
        ws_url = f"{ws_base.rstrip('/')}/ws?clientId={self.client_id}"
        try:
            with _ws_connect(ws_url, max_size=8 * 1024 * 1024, open_timeout=5) as ws:
                while not stop.is_set():
                    try:
                        raw = ws.recv(timeout=1)
                    except TimeoutError:
                        continue
                    except Exception:
                        break
                    try:
                        event = json.loads(raw)
                    except (TypeError, ValueError):
                        continue
                    if event.get("type") != "progress":
                        continue
                    data = event.get("data") or {}
                    if data.get("prompt_id") != prompt_id:
                        continue
                    try:
                        on_progress(event)
                    except Exception:
                        pass
        except Exception:
            return

    def _history_entry(self, prompt_id: str) -> Optional[Dict[str, Any]]:
        resp = self._http.get(f"/history/{prompt_id}")
        if resp.status_code >= 400:
            return None
        body = resp.json()
        if not isinstance(body, dict):
            return None
        entry = body.get(prompt_id)
        # 有记录但 outputs 还没落盘时，继续等
        if entry and entry.get("outputs"):
            return entry
        return None

    @staticmethod
    def _raise_if_failed(entry: Dict[str, Any]) -> None:
        status = entry.get("status") or {}
        if status.get("status_str") == "error":
            detail = status.get("messages") or "未知执行错误"
            raise ComfyError(f"ComfyUI 执行报错: {str(detail)[:500]}")

    # ---- 取件 ----
    def download(self, ref: Dict[str, Any]) -> bytes:
        params = {
            "filename": ref.get("filename"),
            "subfolder": ref.get("subfolder", ""),
            "type": ref.get("type", "output"),
        }
        resp = self._http.get("/view", params=params)
        if resp.status_code >= 400:
            raise ComfyError(f"取件失败 {resp.status_code}: {resp.text[:300]}")
        return resp.content

    def close(self) -> None:
        self._http.close()


def pick_output(entry: Dict[str, Any]) -> Dict[str, Any]:
    """从 outputs 里挑出第一个可下载产物。

    ComfyUI 核心的图片输出在 images 下，视频类扩展常见于 gifs 或 videos，
    音频类输出在 audio 下；都试一遍，避免绑定某一种输出节点。
    """
    outputs = entry.get("outputs") or {}
    for node_out in outputs.values():
        for key in ("images", "gifs", "videos", "audio"):
            items = node_out.get(key)
            if items:
                return items[0]
    raise ComfyError("工作流没有任何可下载产出，请检查输出节点是否已连接并启用")
