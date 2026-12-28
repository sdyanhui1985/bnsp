"""工作流模板加载与参数注入（NFR-11）。

模板以 ComfyUI 的 API 格式 JSON 存放，运行时不拼装图结构，只替换占位值：
    tokens     字符串占位，用于图片名、提示词、文件名前缀
    overrides  按节点 id 精确覆盖字段，用于 seed 等必须保持数值类型的参数
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict

from . import config

# 模板中的字符串占位符
TOK_PHOTO = "__PHOTO__"
TOK_OUTFIT_REF = "__OUTFIT_REF__"
TOK_SCENE_REF = "__SCENE_REF__"
TOK_POSITIVE = "__POSITIVE__"
TOK_NEGATIVE = "__NEGATIVE__"
TOK_PREFIX = "__PREFIX__"
TOK_FIRST_FRAME = "__FIRST_FRAME__"
TOK_TEXT = "__TEXT__"
TOK_VOICE = "__VOICE__"
TOK_VOICE_SAMPLE = "__VOICE_SAMPLE__"
TOK_PERSON_REF = "__PERSON_REF__"
TOK_PERSON_PHOTO = "__PERSON_PHOTO__"
TOK_OUTFIT_REF = "__OUTFIT_REF__"
TOK_OUTFIT_PROMPT = "__OUTFIT_PROMPT__"
TOK_VOICE_AUDIO = "__VOICE_AUDIO__"
TOK_PROMPT = "__PROMPT__"
TOK_REF_AUDIO = "__REF_AUDIO__"
TOK_REF_TEXT = "__REF_TEXT__"
TOK_TARGET_TEXT = "__TARGET_TEXT__"
TOK_WIDTH = "__WIDTH__"
TOK_HEIGHT = "__HEIGHT__"
TOK_LENGTH = "__LENGTH__"
TOK_SEED = "__SEED__"

_cache: Dict[str, Dict[str, Any]] = {}


def load(name: str) -> Dict[str, Any]:
    if name not in _cache:
        path = Path(config.WORKFLOW_DIR) / name
        if not path.exists():
            raise FileNotFoundError(f"工作流模板缺失: {path}")
        _cache[name] = json.loads(path.read_text(encoding="utf-8"))
    return copy.deepcopy(_cache[name])


def build(
    name: str,
    tokens: Dict[str, Any] | None = None,
    overrides: Dict[str, Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    """构造待提交的工作流。

    占位值可以是字符串，也可以是数字（例如 seed），替换后保持原类型。
    替换完成后若仍有 "__XXX__" 形态的占位残留，直接报错，
    避免把非法值提交给 ComfyUI 后在节点上失败。
    """
    wf = load(name)
    if tokens:
        _substitute(wf, tokens)
    if overrides:
        for node_id, fields in overrides.items():
            node = wf.get(node_id)
            if node is None:
                raise KeyError(f"模板 {name} 中不存在节点 {node_id}")
            node.setdefault("inputs", {}).update(fields)
    leftovers = _leftover_tokens(wf)
    if leftovers:
        raise KeyError(f"模板 {name} 存在未注入的占位符: {sorted(leftovers)}")
    return wf


def _substitute(obj: Any, tokens: Dict[str, Any]) -> None:
    """就地替换所有与占位符完全相等的字符串值。"""
    if isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(value, str) and value in tokens:
                obj[key] = tokens[value]
            else:
                _substitute(value, tokens)
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            if isinstance(value, str) and value in tokens:
                obj[index] = tokens[value]
            else:
                _substitute(value, tokens)


def _leftover_tokens(obj: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(obj, dict):
        for value in obj.values():
            found |= _leftover_tokens(value)
    elif isinstance(obj, list):
        for value in obj:
            found |= _leftover_tokens(value)
    elif isinstance(obj, str) and len(obj) > 4 and obj.startswith("__") and obj.endswith("__"):
        found.add(obj)
    return found
