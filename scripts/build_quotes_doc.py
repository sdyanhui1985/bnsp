"""根据 app/quotes.py 生成 docs/拜年寄语模板.md，并校验字数与时长。

用法（仓库根目录）：
    python scripts/build_quotes_doc.py

不满足规则时以非零状态退出。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import quotes  # noqa: E402

OUT = ROOT / "docs" / "拜年寄语模板.md"

TIER_SHORT = {"short": "短版", "standard": "长版"}

SOURCES = [
    ("除夕春节拜年祝福语100句，送给长辈、朋友、领导、同事等10大类（微信公众号）",
     "http://mp.weixin.qq.com/s?__biz=MzUyMDA1Nzk4OA==&mid=2247616590&idx=3&sn=83c501db8949c2386d6c4ec56c5973ab"),
    ("职场人最舒服的拜年方式：真诚，不油腻（微信公众号）",
     "http://mp.weixin.qq.com/s?__biz=MzcwNzA5NTcxMw==&mid=2247483821&idx=1&sn=9d87e75eefd53968fb8d20d360a38991"),
    ("收藏!拜年文案指南来啦!（知乎）",
     "https://zhuanlan.zhihu.com/p/2006852001774986704"),
    ("除夕必看｜送给爸妈的100条红包暖心短句（微信公众号）",
     "http://mp.weixin.qq.com/s?__biz=Mzk1Nzk2MzA3OA==&mid=2247485496&idx=1&sn=c3b81de86bceaddbea84d25686ca62f6"),
    ("新年祝福孩子成长的话",
     "http://www.qumingkan.com/jingyan_1721336/"),
    ("30句除夕祝福，无论发给男朋友还是女朋友（今日头条）",
     "https://www.toutiao.com/article/7607008082094342675/"),
    ("2026 马年除夕祝福文案速查（微信公众号）",
     "http://mp.weixin.qq.com/s?__biz=MzY5NzAxMzA1OA==&mid=2247483759&idx=1&sn=792417848dc69d353cb0a620e64c3d68"),
    ("2027羊年吉祥話（104職場力）",
     "https://blog.104.com.tw/2027-year-of-goat-greeting/"),
]


def build_markdown() -> str:
    problems = quotes.validate()
    if problems:
        raise SystemExit("寄语校验失败：\n" + "\n".join(f"- {p}" for p in problems))

    total = sum(len(c["items"]) for c in quotes.QUOTE_CATEGORIES)
    lines = [
        "# 拜年寄语模板（10 类 × 8 条）",
        "",
        "更新日期：2026-12-15 ｜ 对应需求：FR-02（预置文案库、按关系分类、填空、硬限字数）、O-07",
        "",
        "## 概览",
        "",
        f"- 共 **{len(quotes.QUOTE_CATEGORIES)} 类人群**、**{total} 条**寄语："
        "父母、长辈、爱人、孩子、领导、同事、客户、朋友、老师、同学。",
        "- 每类 8 条：**4 条短版**（总字数 ≤ 40，适配当前 `MAX_LINE_CHARS = 40` 与 10 秒口径）"
        "+ **4 条长版**（总字数 ≤ 60，按 15 秒预算）。",
        "- 字数按**含标点**的总字符数统计（与接口 `len(text)` 一致）；口播时长按需求文档 FR-02 的"
        "口径 **4 字/秒** 估算，不含额外停顿。",
        "",
        "## 使用说明",
        "",
        "1. **填空**：带 `{称呼}`、`{名字}`、`{小名}` 的模板由用户替换后再提交；"
        "每类下方给出了示例称呼。例句字数按每类第一个示例称呼计算。",
        "2. **长度**：当前 `app/config.py` 的 `MAX_LINE_CHARS` 默认是 40（对应 10 秒口径）；"
        "短版可直接用，长版需要把上限调到 60 并与视频时长/口播预算同步确认（本次未改代码配置）。",
        "3. **语气**：对领导、客户、老师、长辈用“您”；对同事、朋友、同学、孩子用“你”，"
        "如果实际关系更亲近，可以自行把“您”换成“你”。",
        "4. **称呼长度**：示例称呼按 2-3 个字计；填入的名字或职务更长时，请注意剩余字数额度。",
        "5. **通用性**：所有模板都不绑定年份与生肖，可跨年复用；如产品需要羊年/马年等生肖版，"
        "可在每条开头或结尾追加对应的生肖吉祥话，但需重新检查字数。",
        "6. **来源**：分类与常见表达参考了公开网络内容（见文末），具体句子为改写整理，"
        "不直接复制长段落。",
        "",
        "## 分类与模板",
        "",
    ]

    for index, category in enumerate(quotes.QUOTE_CATEGORIES, start=1):
        lines.append(f"### {index}. {category['name']}")
        lines.append("")
        lines.append(f"- 适用关系：{category['relation']}")
        lines.append(f"- 语气：{category['tone']}")
        if category.get("placeholder"):
            examples = "、".join(category["examples"])
            lines.append(f"- 填空：`{category['placeholder']}`（如 {examples}）")
        else:
            lines.append("- 填空：无需填空")
        lines.append("")
        lines.append("| 编号 | 档位 | 寄语 | 总字数 | 约口播 |")
        lines.append("|---|---|---|---:|---:|")
        for item in category["items"]:
            filled = quotes.fill_example(item, category)
            seconds = quotes.estimate_seconds(filled)
            text = item["text"].replace("|", "\\|")
            lines.append(
                f"| {item['id']} | {TIER_SHORT.get(item['tier'], item['tier'])} | "
                f"{text} | {len(filled)} | {seconds:g} 秒 |"
            )
        lines.append("")

    lines.append("## 校验规则")
    lines.append("")
    lines.append("- 分类数 = 10；每类条数在 5-10 之间。")
    lines.append("- 短版总字数 ≤ 40；长版总字数 ≤ 60；每条按 4 字/秒估算 ≤ 15 秒。")
    lines.append("- 带占位符的分类必须提供示例称呼，用于字数校验与展示。")
    lines.append("- 以上规则已写成 `app/quotes.py` 的 `validate()`，"
                 "并可通过 `python scripts/build_quotes_doc.py` 重新校验与生成本文档。")
    lines.append("")
    lines.append("## 参考来源")
    lines.append("")
    for title, url in SOURCES:
        lines.append(f"- [{title}]({url})")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    markdown = build_markdown()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(markdown, encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
