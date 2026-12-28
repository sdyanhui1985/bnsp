"""示例声音的基础探测。

只做时长解析，不做转码、降噪或格式归一化；这些工作交给实际 TTS / 音色克隆节点。
优先使用 mutagen 读取时长，读取失败时对 WAV 用标准库 wave 兜底。
"""

from __future__ import annotations

import io
import wave
from typing import Optional

try:  # mutagen 在 requirements.txt 中声明
    from mutagen import File as MutagenFile
except ImportError:  # pragma: no cover - 缺依赖时至少还能校验 WAV
    MutagenFile = None


class AudioError(ValueError):
    """音频文件无法识别或无法读取时长。"""


def probe_duration(data: bytes, suffix: str) -> float:
    """返回音频时长（秒）；无法解析时抛 AudioError。"""
    if not data:
        raise AudioError("音频文件为空")

    if MutagenFile is not None:
        try:
            info = MutagenFile(io.BytesIO(data))
        except Exception:
            info = None
        if info is not None and info.info is not None:
            length: Optional[float] = getattr(info.info, "length", None)
            if length and length > 0:
                return float(length)

    if suffix.lower() == ".wav":
        try:
            with wave.open(io.BytesIO(data), "rb") as wf:
                rate = wf.getframerate()
                frames = wf.getnframes()
                if rate > 0 and frames > 0:
                    return frames / rate
        except Exception as exc:
            raise AudioError("无法解析 WAV 音频") from exc

    raise AudioError("无法识别音频文件，请上传有效的 WAV/MP3/M4A/OGG/FLAC 文件")
