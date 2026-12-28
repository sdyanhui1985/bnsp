"""生成链路编排。

三步对应需求文档 S12 的工作流模板：
    1. 换装低清草稿  -> draft.png
    2. 换装高清定稿  -> 同时完成场景合成，因此产物即首帧 first_frame_{n}.png
    3. 口播视频      -> video.mp4
       - 预置音色：talking_video.json
       - 自定义音色（上传示例声音）：talking_video_custom.json

每一步都是"提交工作流 -> 等待 -> 取件落盘"，失败直接抛错，
由 worker 统一记账与重试。
"""

from __future__ import annotations

import random
from pathlib import Path
from typing import Any, Dict, Tuple

from . import catalog, comfy_client, config, workflows

# 占位提示词，必须按服务器实际模型改写（见需求文档 O-15）
POSITIVE_BASE = (
    "保持人物面部特征与身份不变，换装为参考图中的服装，{scene}，"
    "{framing}构图，节日喜庆氛围，真实摄影质感（占位提示词，须按实际模型改写）"
)
NEGATIVE_BASE = (
    "面部畸变，五官错位，多余手指，肢体变形，服装纹样错乱，低清晰度（占位提示词）"
)

# 构图按服装覆盖范围切换：含裙装的整套形制为全身，上衣类为半身
FRAMING = {"half": "竖屏半身", "full": "竖屏全身"}


def positive_prompt(job: Dict[str, Any]) -> str:
    return POSITIVE_BASE.format(
        scene=catalog.scene_prompt(job["scene_id"]),
        framing=FRAMING[catalog.outfit_coverage(job["outfit_id"])],
    )


def photo_path(job: Dict[str, Any], index: int) -> Path:
    return Path(config.UPLOAD_DIR) / job["photos"][index]


def _dest(job: Dict[str, Any], filename: str) -> Path:
    return Path(config.OUTPUT_DIR) / job["id"] / filename


def _rel(path: Path) -> str:
    return path.relative_to(Path(config.OUTPUT_DIR)).as_posix()


def _upload_photo(client: comfy_client.ComfyClient, job: Dict[str, Any], index: int) -> str:
    src = photo_path(job, index)
    return client.upload_image(src, remote_name=f"{job['id']}_p{index}{src.suffix}")


def _run(
    client: comfy_client.ComfyClient,
    workflow_name: str,
    tokens: Dict[str, Any],
    dest: Path,
) -> Tuple[str, str]:
    prompt = workflows.build(workflow_name, tokens)
    prompt_id = client.submit(prompt)
    entry = client.wait(prompt_id)
    ref = comfy_client.pick_output(entry)
    data = client.download(ref)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return _rel(dest), prompt_id


def step_outfit_draft(
    client: comfy_client.ComfyClient, job: Dict[str, Any]
) -> Tuple[str, str]:
    """换装低清草稿。用 index 0 的照片作为主图（FR-01 约定）。"""
    tokens = {
        workflows.TOK_PHOTO: _upload_photo(client, job, 0),
        workflows.TOK_OUTFIT_REF: client.upload_image(
            catalog.outfit_ref_path(job["outfit_id"]),
            remote_name=f"{job['id']}_outfit{Path(catalog.OUTFIT_REFS[job['outfit_id']]).suffix}",
        ),
        workflows.TOK_POSITIVE: positive_prompt(job),
        workflows.TOK_NEGATIVE: NEGATIVE_BASE,
        workflows.TOK_PREFIX: f"{job['id']}_draft",
        workflows.TOK_SEED: random.randint(0, 2**31 - 1),
    }
    return _run(client, config.OUTFIT_DRAFT_WF, tokens, _dest(job, "draft.png"))


def step_outfit_final(
    client: comfy_client.ComfyClient, job: Dict[str, Any]
) -> Tuple[str, str]:
    """换装高清定稿并合成场景，产物即首帧。"""
    seq = job["first_frame_redraws"]
    tokens = {
        workflows.TOK_PHOTO: _upload_photo(client, job, 0),
        workflows.TOK_OUTFIT_REF: client.upload_image(
            catalog.outfit_ref_path(job["outfit_id"]),
            remote_name=f"{job['id']}_outfit{Path(catalog.OUTFIT_REFS[job['outfit_id']]).suffix}",
        ),
        workflows.TOK_SCENE_REF: client.upload_image(
            catalog.scene_ref_path(job["scene_id"]),
            remote_name=f"{job['id']}_scene{Path(catalog.SCENE_REFS[job['scene_id']]).suffix}",
        ),
        workflows.TOK_POSITIVE: positive_prompt(job),
        workflows.TOK_NEGATIVE: NEGATIVE_BASE,
        workflows.TOK_PREFIX: f"{job['id']}_ff{seq}",
        workflows.TOK_SEED: random.randint(0, 2**31 - 1),
    }
    return _run(
        client, config.OUTFIT_FINAL_WF, tokens, _dest(job, f"first_frame_{seq}.png")
    )


def step_video(
    client: comfy_client.ComfyClient, job: Dict[str, Any]
) -> Tuple[str, str]:
    """口播视频。首帧作为驱动图，文案与音色交给模板内的 TTS 节点。"""
    if not job.get("first_frame"):
        raise RuntimeError("缺少首帧，无法生成视频")
    first_frame = Path(config.OUTPUT_DIR) / job["first_frame"]
    tokens: Dict[str, Any] = {
        workflows.TOK_FIRST_FRAME: client.upload_image(
            first_frame, remote_name=f"{job['id']}_ff{first_frame.suffix}"
        ),
        workflows.TOK_TEXT: job["text"],
        workflows.TOK_NEGATIVE: NEGATIVE_BASE,
        workflows.TOK_PREFIX: f"{job['id']}_video",
        workflows.TOK_SEED: random.randint(0, 2**31 - 1),
    }
    if catalog.is_custom_voice(job["voice_id"]):
        sample_rel = job.get("voice_sample")
        if not sample_rel:
            raise RuntimeError("自定义声音缺少示例音频")
        sample_path = Path(config.UPLOAD_DIR) / sample_rel
        if not sample_path.exists():
            raise FileNotFoundError(f"示例声音缺失: {sample_path}")
        tokens[workflows.TOK_VOICE_SAMPLE] = client.upload_audio(
            sample_path,
            remote_name=f"{job['id']}_voice{sample_path.suffix}",
        )
        workflow_name = config.TALKING_VIDEO_CUSTOM_WF
    else:
        tokens[workflows.TOK_VOICE] = job["voice_id"]
        workflow_name = config.TALKING_VIDEO_WF
    return _run(client, workflow_name, tokens, _dest(job, "video.mp4"))
