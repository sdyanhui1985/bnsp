"""生成人物与场景图册（自包含 HTML，缩略图以 data URI 内嵌）。

用法（仓库根目录）：
    python scripts/build_gallery.py

产物：
    docs/人物与场景图册.html

图片数据来自 app/catalog.py 与 assets/；已移除场景从 assets/scenes/_archive 读取。
"""

from __future__ import annotations

import base64
import html
import io
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import catalog, config  # noqa: E402

OUT = ROOT / "docs" / "人物与场景图册.html"

# 模特形象与备注（与 docs/人物与场景清单.md 保持一致）
OUTFIT_INFO = {
    "m01": ("黑色偏分短发，浅笑", "与 m06、m08 同为红色织锦类，款式相近"),
    "m02": ("黑色短发，表情端正", "与 m09 同为深色立领，款式相近"),
    "m03": ("黑色短发带刘海", ""),
    "m04": ("黑色偏分短发", ""),
    "m05": ("黑色中分短发", ""),
    "m06": ("黑色短发", "与 m01、m08 相近"),
    "m07": ("黑色中分短发", "仅上衣，配白色内领"),
    "m08": ("黑色短发带刘海", "与 m01、m06 相近"),
    "m09": ("黑色偏分短发", "与 m02 相近"),
    "m10": ("黑色短发", ""),
    "f01": ("盘发，浅笑", "与 f02、f09 相近"),
    "f02": ("高盘发", "与 f01、f09 相近"),
    "f03": ("长发半扎、金色发簪", "参考图仅为半身，待补全身图"),
    "f04": ("盘发", "与 f03 同属红底金绣立领，款式相近"),
    "f05": ("高盘发髻、金色发饰", "参考图仅为半身，待补全身图"),
    "f06": ("盘发", ""),
    "f07": ("黑色长直发", ""),
    "f08": ("黑色束发", "下装裤腰可见，整体按半身处理"),
    "f09": ("盘发", "与 f01、f02 相近"),
    "f10": ("黑色束发，浅笑", "米白底红滚边"),
}

SCENE_INFO = {
    "gd_guangzhou_huashi": {
        "desc": "除夕前夜花街：竹木花棚、桃花、金桔、年宵花卉、红灯笼与灯串、青石板路，纵深街景。",
        "status": "待重出",
        "level": "warn",
        "note": "红幅上有 AI 伪书法字，需重出无字版本。",
    },
    "sc_zigong_denghui": {
        "desc": "夜间巨型彩灯组：丝绸扎制花鸟与宫灯、红金主色、灯面透光、远处灯组层层递进。",
        "status": "可用",
        "level": "ok",
        "note": "",
    },
    "sx_jinzhong_shehuo": {
        "desc": "白天：青砖城墙与城楼、红灯笼、高跷与秧歌队伍虚化在背景、暖阳石板街。",
        "status": "可用",
        "level": "ok",
        "note": "",
    },
    "he_zhangjiakou_dashuhua": {
        "desc": "夜间：古城墙、1600 度铁水泼墙形成的金色火花瀑布、深蓝夜空。",
        "status": "可用",
        "level": "ok",
        "note": "",
    },
    "hlj_haerbin_bingxuedashijie": {
        "desc": "冬夜：巨型冰雕城堡与冰墙、蓝白与暖黄灯光、冰雕塔楼、雪地灯带。",
        "status": "已定稿",
        "level": "done",
        "note": "已按第 16 轮决策改为冰雪大世界，沿用现有图。",
    },
    "jl_jilinshi_wusong": {
        "desc": "清晨：松花江畔长堤、垂柳与松树雾凇、江面浓白雾气、淡金晨光。",
        "status": "待重出",
        "level": "warn",
        "note": "提示词已加入红灯笼等年味元素，现有图尚未更新。",
    },
}

ARCHIVED_SCENE = {
    "key": "sn_yanan_yaogu",
    "province": "陕西",
    "city": "延安",
    "name": "安塞腰鼓与黄土高原年俗",
    "desc": "黄土高原、梯田与窑洞，前景空场与架子上挂/放的几面鼓。",
    "note": "第 16 轮决策移除；原图归档留档。",
    "file": ROOT / "assets" / "scenes" / "_archive" / "sn_yanan_yaogu.jpg",
}


def data_uri(path: Path, max_width: int) -> str:
    with Image.open(path) as im:
        im = im.convert("RGB")
        if im.width > max_width:
            height = round(im.height * max_width / im.width)
            im = im.resize((max_width, height), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=82, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def outfit_card(key: str) -> str:
    name = catalog.OUTFITS[key]
    coverage = "全身" if catalog.OUTFIT_COVERAGE[key] == "full" else "半身"
    gender = "男装" if catalog.OUTFIT_GENDER[key] == "male" else "女装"
    face, note = OUTFIT_INFO[key]
    image = config.OUTFIT_ASSET_DIR / catalog.OUTFIT_REFS[key]
    uri = data_uri(image, 720)
    caption = f"{key} · {name}（{gender}·{coverage}）— {face}"
    note_html = f'<p class="note">{esc(note)}</p>' if note else ""
    full_badge = " full" if coverage == "全身" else ""
    return f"""
      <article class="card outfit" data-key="{esc(key)}">
        <div class="imgbox" data-caption="{esc(caption)}" title="点击放大">
          <img src="{uri}" alt="{esc(key)} {esc(name)}" loading="eager">
          <span class="badge{full_badge}">{coverage}</span>
          <span class="id-tag">{esc(key)}</span>
        </div>
        <div class="body">
          <div class="kicker">{gender} · {coverage}</div>
          <h3>{esc(name)}</h3>
          <p class="face">模特形象：{esc(face)}</p>
          {note_html}
          <div class="chips">
            <span class="chip">1680×2240</span>
            <span class="chip">3:4</span>
            <a class="chip link" href="../assets/outfits/{esc(catalog.OUTFIT_REFS[key])}" target="_blank" rel="noopener">原图</a>
          </div>
        </div>
      </article>"""


def scene_card(key: str) -> str:
    meta = catalog.SCENES[key]
    info = SCENE_INFO[key]
    image = config.SCENE_ASSET_DIR / catalog.SCENE_REFS[key]
    uri = data_uri(image, 600)
    caption = f"{meta['province']}·{meta['city']} · {meta['name']}（{info['status']}）"
    note_html = f'<p class="note">{esc(info["note"])}</p>' if info["note"] else ""
    return f"""
      <article class="card scene" data-key="{esc(key)}">
        <div class="imgbox" data-caption="{esc(caption)}" title="点击放大">
          <img src="{uri}" alt="{esc(key)} {esc(meta['name'])}" loading="eager">
          <span class="status {info['level']}">{esc(info['status'])}</span>
        </div>
        <div class="body">
          <div class="kicker">{esc(meta['province'])} · {esc(meta['city'])}</div>
          <h3>{esc(meta['name'])}</h3>
          <p class="face">{esc(info['desc'])}</p>
          <details class="prompt">
            <summary>场景提示词</summary>
            <p>{esc(meta['prompt'])}</p>
          </details>
          {note_html}
          <div class="chips">
            <span class="chip">1440×2560</span>
            <span class="chip">9:16</span>
            <code class="key">{esc(key)}</code>
            <a class="chip link" href="../assets/scenes/{esc(catalog.SCENE_REFS[key])}" target="_blank" rel="noopener">原图</a>
          </div>
        </div>
      </article>"""


def archived_card() -> str:
    info = ARCHIVED_SCENE
    uri = data_uri(info["file"], 600)
    caption = f"{info['province']}·{info['city']} · {info['name']}（已移除）"
    return f"""
      <article class="card scene removed" data-key="{esc(info['key'])}">
        <div class="imgbox" data-caption="{esc(caption)}" title="点击放大">
          <img src="{uri}" alt="{esc(info['name'])}" loading="eager">
          <span class="status removed">已移除</span>
        </div>
        <div class="body">
          <div class="kicker">{esc(info['province'])} · {esc(info['city'])}</div>
          <h3>{esc(info['name'])}</h3>
          <p class="face">{esc(info['desc'])}</p>
          <p class="note">{esc(info['note'])}</p>
          <div class="chips">
            <span class="chip">1440×2560</span>
            <span class="chip">9:16</span>
            <code class="key">{esc(info['key'])}</code>
          </div>
        </div>
      </article>"""


def build_html() -> str:
    male = [k for k in catalog.OUTFITS if catalog.OUTFIT_GENDER[k] == "male"]
    female = [k for k in catalog.OUTFITS if catalog.OUTFIT_GENDER[k] == "female"]
    scenes = list(catalog.SCENES.keys())

    male_cards = "\n".join(outfit_card(k) for k in male)
    female_cards = "\n".join(outfit_card(k) for k in female)
    scene_cards = "\n".join(scene_card(k) for k in scenes)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>拜年视频生成 · 人物与场景图册</title>
<style>
  :root {{
    --bg: #f6f2ea; --card: #fffdf9; --ink: #2b2622; --muted: #766c61;
    --line: #e6dfd2; --accent: #9e2a2b; --warn: #b45309; --ok: #2f6f4e; --done: #355c7d;
  }}
  * {{ box-sizing: border-box; }}
  html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  body {{ margin: 0; background: var(--bg); color: var(--ink);
    font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", ui-sans-serif, system-ui, sans-serif; }}
  .wrap {{ max-width: 1480px; margin: 0 auto; padding: 34px 28px 60px; }}
  header h1 {{ font-size: 30px; margin: 0 0 8px; letter-spacing: .5px; }}
  header .sub {{ color: var(--muted); font-size: 14px; line-height: 1.7; margin: 2px 0; }}
  nav {{ display: flex; flex-wrap: wrap; gap: 8px; margin: 18px 0 6px; }}
  nav a {{ color: var(--ink); text-decoration: none; font-size: 13px; padding: 5px 12px;
    border: 1px solid var(--line); border-radius: 999px; background: var(--card); }}
  nav a:hover {{ border-color: var(--accent); color: var(--accent); }}
  .legend {{ color: var(--muted); font-size: 12px; margin: 10px 0 0; }}
  h2 {{ font-size: 22px; margin: 40px 0 4px; color: var(--accent); border-left: 6px solid var(--accent);
    padding-left: 12px; }}
  .section-note {{ color: var(--muted); font-size: 13px; margin: 0 0 16px; padding-left: 18px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(232px, 1fr)); gap: 22px; }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 14px; overflow: hidden;
    box-shadow: 0 2px 10px rgba(70, 48, 24, .06); display: flex; flex-direction: column; }}
  .imgbox {{ position: relative; background: #e7e1d6; aspect-ratio: 3 / 4; overflow: hidden; cursor: zoom-in; }}
  .card.scene .imgbox {{ aspect-ratio: 9 / 16; }}
  .imgbox img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
  .imgbox:hover img {{ transform: scale(1.015); transition: transform .15s ease; }}
  .badge, .status, .id-tag {{ position: absolute; font-size: 11px; font-weight: 700; border-radius: 999px;
    padding: 3px 9px; line-height: 1.2; }}
  .badge {{ top: 9px; left: 9px; background: rgba(43, 38, 34, .78); color: #fff; }}
  .badge.full {{ background: var(--accent); }}
  .id-tag {{ right: 9px; top: 9px; background: rgba(255, 253, 249, .92); color: var(--ink);
    border: 1px solid var(--line); }}
  .status {{ top: 9px; left: 9px; color: #fff; }}
  .status.warn {{ background: var(--warn); }}
  .status.ok {{ background: var(--ok); }}
  .status.done {{ background: var(--done); }}
  .status.removed {{ background: #6b6258; }}
  .body {{ padding: 12px 14px 14px; display: flex; flex-direction: column; gap: 5px; flex: 1; }}
  .kicker {{ color: var(--muted); font-size: 12px; letter-spacing: .3px; }}
  h3 {{ font-size: 16px; line-height: 1.35; margin: 0; }}
  .face {{ font-size: 12.5px; color: #4b433b; line-height: 1.6; margin: 0; }}
  .note {{ font-size: 12px; color: var(--warn); line-height: 1.55; margin: 0; }}
  .chips {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: auto; padding-top: 6px; align-items: center; }}
  .chip {{ font-size: 11px; color: var(--muted); border: 1px solid var(--line); border-radius: 999px;
    padding: 2px 8px; white-space: nowrap; }}
  .chip.link {{ text-decoration: none; color: var(--accent); }}
  .chip.link:hover {{ border-color: var(--accent); }}
  code.key {{ font-size: 10.5px; color: var(--muted); background: #f3eee5; padding: 2px 6px; border-radius: 5px; }}
  details.prompt {{ font-size: 11.5px; color: var(--muted); }}
  details.prompt summary {{ cursor: pointer; }}
  details.prompt p {{ margin: 5px 0 0; line-height: 1.6; color: #4b433b; }}
  .removed .imgbox img {{ filter: grayscale(.85); opacity: .85; }}
  .removed h3 {{ color: var(--muted); }}
  footer {{ margin-top: 44px; color: var(--muted); font-size: 12px; line-height: 1.8; border-top: 1px solid var(--line);
    padding-top: 14px; }}
  #lightbox {{ position: fixed; inset: 0; background: rgba(22, 18, 14, .88); display: none; z-index: 100;
    align-items: center; justify-content: center; flex-direction: column; padding: 24px; cursor: zoom-out; }}
  #lightbox.open {{ display: flex; }}
  #lightbox img {{ max-width: min(92vw, 640px); max-height: 82vh; border-radius: 10px;
    box-shadow: 0 18px 50px rgba(0, 0, 0, .55); }}
  #lightbox .cap {{ color: #fff; font-size: 13px; margin-top: 12px; max-width: 80vw; text-align: center; }}
  @media (max-width: 640px) {{
    .wrap {{ padding: 20px 14px 40px; }}
    .grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }}
    h3 {{ font-size: 14px; }}
    .face {{ font-size: 11.5px; }}
  }}
  @media print {{
    body {{ background: #fff; }}
    .wrap {{ max-width: none; padding: 8mm 8mm 0; }}
    nav, #lightbox {{ display: none !important; }}
    h2 {{ margin-top: 7mm; break-after: avoid; page-break-after: avoid; }}
    .section-note {{ break-after: avoid; page-break-after: avoid; }}
    .grid {{ grid-template-columns: repeat(3, 1fr); gap: 4mm; }}
    .card {{ box-shadow: none; break-inside: avoid; }}
    .face, .note, .kicker {{ font-size: 8.5pt; }}
    h3 {{ font-size: 11pt; }}
    details.prompt {{ display: none; }}
    footer {{ font-size: 8pt; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>拜年视频生成 · 人物与场景图册</h1>
    <p class="sub">人物 20 套（男 10 / 女 10，来自服装参考图模特）｜ 场景 6 省各 1 处 + 1 张已移除留档</p>
    <p class="sub">数据源：app/catalog.py（需求文档 v1.2）｜ 更新：2026-12-15 ｜ 点击任意图片可放大查看</p>
    <nav>
      <a href="#male">男装 10</a>
      <a href="#female">女装 10</a>
      <a href="#scenes">场景 6</a>
      <a href="#removed">已移除留档 1</a>
      <a href="../assets/overview/outfits_overview.jpg" target="_blank" rel="noopener">服装总览图</a>
      <a href="../assets/overview/scenes_overview.jpg" target="_blank" rel="noopener">场景总览图</a>
    </nav>
    <p class="legend">说明：当前没有独立的人物资产，人物来自 20 套服装参考图中的模特；场景图为不含主角的空景，背景人物均虚化。半身/全身以角标标注，全身两套（f03、f05）现有参考图仅半身，待补全身图。</p>
  </header>

  <h2 id="male">男装 · 10 套</h2>
  <p class="section-note">均为青年成年中国人形象，浅暖灰白棚拍底，正面站姿，1680×2240（3:4）。</p>
  <div class="grid">{male_cards}
  </div>

  <h2 id="female">女装 · 10 套</h2>
  <p class="section-note">均为青年成年中国人形象，浅暖灰白棚拍底，正面站姿，1680×2240（3:4）。</p>
  <div class="grid">{female_cards}
  </div>

  <h2 id="scenes">场景 · 6 个省份</h2>
  <p class="section-note">每省 1 处，9:16 竖屏空景（1440×2560），中央与下方留空用于合成人物。</p>
  <div class="grid">{scene_cards}
  </div>

  <h2 id="removed">已移除留档 · 1 个</h2>
  <p class="section-note">不在首批 6 省内，仅留档备查。</p>
  <div class="grid">{archived_card()}
  </div>

  <footer>
    相关资料：docs/人物与场景清单.md（文字清单）、docs/场景图修正清单.md（待重出项）、docs/服装全身参考图规范-f03-f05.md（全身参考图规范）。
    <br>图片均来自本地资产，无第三方版权素材；本页为离线自包含文件，不依赖网络或外部脚本。
  </footer>
</div>

<div id="lightbox" role="dialog" aria-modal="true" aria-label="图片预览">
  <img id="lightbox-img" src="" alt="">
  <div class="cap" id="lightbox-cap"></div>
</div>

<script>
(function () {{
  var box = document.getElementById('lightbox');
  var img = document.getElementById('lightbox-img');
  var cap = document.getElementById('lightbox-cap');
  document.querySelectorAll('.imgbox').forEach(function (el) {{
    el.addEventListener('click', function () {{
      img.src = el.querySelector('img').src;
      cap.textContent = el.getAttribute('data-caption') || '';
      box.classList.add('open');
    }});
  }});
  box.addEventListener('click', function () {{ box.classList.remove('open'); }});
  document.addEventListener('keydown', function (ev) {{
    if (ev.key === 'Escape') box.classList.remove('open');
  }});
}})();
</script>
</body>
</html>
"""


def main() -> None:
    html_text = build_html()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html_text, encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
