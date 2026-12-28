"""单槽位 worker（NFR-02）。

只有计算态的任务会占用槽位；等待用户确认的闸门不占用，
所以一个用户卡在确认页不会阻塞别人的排队。
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Dict

from . import config, models, pipeline
from .comfy_client import ComfyClient
from .models import COMPUTE_STATUSES, Status
from .store import Store

log = logging.getLogger("worker")


class Worker(threading.Thread):
    def __init__(self, store: Store, client: ComfyClient) -> None:
        super().__init__(name="comfy-worker", daemon=True)
        self.store = store
        self.client = client
        # 不能叫 _stop：Thread 内部用 Thread._stop() 收尾，同名属性会覆盖该方法导致 join() 报错
        self._stop_event = threading.Event()

    def run(self) -> None:
        log.info("worker 启动，并发上限 1")
        while not self._stop_event.is_set():
            processed = self._tick()
            if not processed:
                self._stop_event.wait(config.WORKER_IDLE_SLEEP_S)
        log.info("worker 退出")

    def stop(self) -> None:
        self._stop_event.set()

    def _tick(self) -> bool:
        job = self.store.next_compute(COMPUTE_STATUSES)
        if not job:
            return False
        try:
            self._advance(job)
        except Exception as exc:  # 单条失败不拖垮整个 worker
            log.warning("任务 %s 失败: %s", job["id"], exc)
            self._fail_or_retry(job, exc)
            self._stop_event.wait(config.WORKER_ERROR_SLEEP_S)
        return True

    def _advance(self, job: Dict[str, Any]) -> None:
        status = job["status"]

        if status in (Status.QUEUED, Status.OUTFIT_DRAFT_RUNNING):
            job["status"] = Status.OUTFIT_DRAFT_RUNNING
            models.touch(job)
            self.store.save(job)

            path, pid = self._timed(
                job, "outfit_draft", lambda: pipeline.step_outfit_draft(self.client, job)
            )
            job["draft_image"] = path
            job["comfy_prompt_ids"]["outfit_draft"] = pid
            job["status"] = Status.AWAIT_OUTFIT
            models.touch(job)
            self.store.save(job)
            return

        if status == Status.OUTFIT_FINAL_RUNNING:
            path, pid = self._timed(
                job, "outfit_final", lambda: pipeline.step_outfit_final(self.client, job)
            )
            job["first_frame"] = path
            job["comfy_prompt_ids"]["outfit_final"] = pid
            job["status"] = Status.AWAIT_FIRST_FRAME
            models.touch(job)
            self.store.save(job)
            return

        if status == Status.VIDEO_RUNNING:
            path, pid = self._timed(
                job, "video", lambda: pipeline.step_video(self.client, job)
            )
            job["video"] = path
            job["comfy_prompt_ids"]["video"] = pid
            job["status"] = Status.DONE
            models.touch(job)
            self.store.save(job)
            return

        log.error("worker 领到了不该领的状态: %s", status)

    def _timed(self, job: Dict[str, Any], key: str, fn):
        """记录单步耗时，失败也记，便于台账分析（NFR-09）。"""
        start = time.monotonic()
        try:
            return fn()
        finally:
            job["timings"][key] = round(time.monotonic() - start, 1)

    def _fail_or_retry(self, job: Dict[str, Any], exc: Exception) -> None:
        job["retries"] = int(job.get("retries", 0)) + 1
        job["error"] = f"{type(exc).__name__}: {exc}"
        if job["retries"] > config.MAX_RETRIES:
            job["status"] = Status.FAILED
        models.touch(job)
        self.store.save(job)
