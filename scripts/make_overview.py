"""生成服装与场景参考图总览（contact sheet）。

用法（在仓库根目录执行）：
    python scripts/make_overview.py

产物：
    assets/overview/outfits_overview.jpg
    assets/overview/scenes_overview.jpg
仅用于人工挑选与评审，不参与推理链路。
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import catalog, config  # noqa: E402

OUT_DIR = ROOT / "assets" / "overview"

BG = "#F6F2EA"
INK = "#2B2622"
MUTED = "#7A7168"
ACCENT = "#9E2A2B"
FULL_BORDER = "#C0392B"

FONT_REGULAR = "C:/Windows/Fonts/msyh.ttc"
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"

PAD = 56
GAP_X = 28
GAP_Y = 32
LABEL_H = 66


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def _thumb(path: Path, width: int, height: int) -> Image.Image:
    with Image.open(path) as src:
        src = src.convert("RGB")
        scale = max(width / src.width, height / src.height)
        fitted = src.resize(
            (round(src.width * scale), round(src.height * scale)), Image.LANCZOS
        )
        left = (fitted.width - width) // 2
        top = (fitted.height - height) // 2
        return fitted.crop((left, top, left + width, top + height))


def _draw_header(draw, width: int, title: str, subtitle: str) -> int:
    draw.text((PAD, PAD - 8), title, font=_font(FONT_BOLD, 44), fill=INK)
    draw.text((PAD, PAD + 56), subtitle, font=_font(FONT_REGULAR, 21), fill=MUTED)
    draw.line((PAD, PAD + 100, width - PAD, PAD + 100), fill="#DED5C6", width=2)
    return PAD + 130


def _draw_card(
    sheet: Image.Image,
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    cw: int,
    ch: int,
    image_path: Path,
    line1: str,
    line2: str,
    badge: str | None = None,
    border: str | None = None,
    overlay: str | None = None,
) -> None:
    thumb = _thumb(image_path, cw, ch)
    sheet.paste(thumb, (x, y))

    if border:
        draw.rectangle((x - 3, y - 3, x + cw + 3, y + ch + 3), outline=border, width=5)

    if overlay:
        bar_h = 40
        band = Image.new("RGBA", (cw, bar_h), (60, 16, 16, 205))
        sheet.paste(band, (x, y + ch - bar_h), band)
        draw.text(
            (x + 12, y + ch - bar_h + 7),
            overlay,
            font=_font(FONT_BOLD, 18),
            fill="#FFFFFF",
        )

    if badge:
        bw = draw.textlength(badge, font=_font(FONT_BOLD, 17)) + 20
        draw.rounded_rectangle((x + 8, y + 8, x + 8 + bw, y + 38), radius=7, fill=ACCENT)
        draw.text((x + 18, y + 11), badge, font=_font(FONT_BOLD, 17), fill="#FFFFFF")

    draw.text((x + 2, y + ch + 8), line1, font=_font(FONT_BOLD, 21), fill=INK)
    if line2:
        draw.text((x + 2, y + ch + 36), line2, font=_font(FONT_REGULAR, 18), fill=MUTED)


def build_outfits() -> Path:
    data = []
    for gender, label in (("male", "男装"), ("female", "女装")):
        ids = [k for k in catalog.OUTFITS if catalog.OUTFIT_GENDER[k] == gender]
        data.append((label, ids))

    cols = 5
    cw = 344
    ch = round(cw * 16 / 9)  # 服装参考图统一为 9:16
    width = PAD * 2 + cols * cw + (cols - 1) * GAP_X

    full_ids = sorted(k for k, v in catalog.OUTFIT_COVERAGE.items() if v == "full")
    half_count = sum(1 for v in catalog.OUTFIT_COVERAGE.values() if v == "half")
    gender_counts = {title: len(ids) for title, ids in data}
    subtitle = (
        f"男装 {gender_counts.get('男装', 0)} 套 · 女装 {gender_counts.get('女装', 0)} 套 ｜ "
        f"半身 {half_count} 套 · 全身 {len(full_ids)} 套"
        f"（{ '、'.join(full_ids) } 现有参考图仅半身，待补全身）"
    )

    content_h = 0
    for _, ids in data:
        rows = (len(ids) + cols - 1) // cols
        content_h += 52 + rows * (ch + LABEL_H + GAP_Y)
    height = PAD + 130 + content_h + PAD

    sheet = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(sheet)
    y = _draw_header(
        draw, width, "拜年视频生成 · 服装参考图总览", subtitle
    )

    for group_title, ids in data:
        draw.text((PAD, y + 4), f"{group_title} · {len(ids)} 套", font=_font(FONT_BOLD, 24), fill=ACCENT)
        y += 52
        for idx, key in enumerate(ids):
            row, col = divmod(idx, cols)
            x = PAD + col * (cw + GAP_X)
            cy = y + row * (ch + LABEL_H + GAP_Y)
            coverage = catalog.OUTFIT_COVERAGE[key]
            is_full = coverage == "full"
            _draw_card(
                sheet,
                draw,
                x,
                cy,
                cw,
                ch,
                config.OUTFIT_ASSET_DIR / catalog.OUTFIT_REFS[key],
                line1=f"{key} · {'全身' if is_full else '半身'}",
                line2=catalog.OUTFITS[key],
                badge="全身" if is_full else None,
                border=FULL_BORDER if is_full else None,
                overlay="参考图仅半身 · 待补全身图" if is_full else None,
            )
        rows = (len(ids) + cols - 1) // cols
        y += rows * (ch + LABEL_H + GAP_Y)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "outfits_overview.jpg"
    sheet.save(out_path, quality=90, optimize=True)
    return out_path


def build_scenes() -> Path:
    scene_ids = list(catalog.SCENES)
    cols = 4
    cw = 300
    ch = round(cw * 16 / 9)  # 场景图为 9:16
    width = PAD * 2 + cols * cw + (cols - 1) * GAP_X

    rows = (len(scene_ids) + cols - 1) // cols
    height = PAD * 2 + 130 + rows * (ch + LABEL_H + GAP_Y)
    sheet = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(sheet)
    y = _draw_header(
        draw,
        width,
        "拜年视频生成 · 场景背景图总览",
        f"共 {len(scene_ids)} 省，每省 1 处 ｜ 9:16 竖屏空景（1440×2560）",
    )

    for idx, key in enumerate(scene_ids):
        row, col = divmod(idx, cols)
        x = PAD + col * (cw + GAP_X)
        cy = y + row * (ch + LABEL_H + GAP_Y)
        meta = catalog.SCENES[key]
        _draw_card(
            sheet,
            draw,
            x,
            cy,
            cw,
            ch,
            config.SCENE_ASSET_DIR / catalog.SCENE_REFS[key],
            line1=f"{meta['province']} · {meta['city']}",
            line2=meta["name"],
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "scenes_overview.jpg"
    sheet.save(out_path, quality=90, optimize=True)
    return out_path


def main() -> None:
    for path in (build_outfits(), build_scenes()):
        print(path)


if __name__ == "__main__":
    main()
