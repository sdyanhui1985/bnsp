# 场景图归档

本目录存放已从首批场景中移除的背景图，不参与 `catalog.SCENES` 查找、校验与总览图生成。

## sn_yanan_yaogu.jpg

- 原场景：陕西 · 延安 · 安塞腰鼓与黄土高原年俗（FR-03 首批场景）。
- 移除日期：2026-12-15（需求文档决策记录第 16 轮）。
- 移除原因：现有图只有窑洞、梯田与空鼓架，缺乏腰鼓表演者；经确认不补表演者、不改名，直接移除该场景。
- 备查元数据（原 `catalog.SCENES` 条目）：

```python
"sn_yanan_yaogu": {
    "province": "陕西",
    "city": "延安",
    "name": "安塞腰鼓与黄土高原年俗",
    "prompt": "陕北黄土高原的春节场景，层层梯田与窑洞为背景，"
    "红绸与红鼓点在画面远处虚化，天空高远，黄土暖褐色调",
}
```

如需恢复，把图片移回 `assets/scenes/`，在 `app/catalog.py` 的 `SCENES` 与 `PROVINCES` 中恢复上述条目，同步更新需求文档并重跑 `python scripts/make_overview.py`。
