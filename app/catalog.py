"""服装与场景目录。

服装 28 套（男 14、女 14，含汉族服饰、民族服饰与地方年俗服饰）；
场景 31 处，按省级行政区组织，每省 1 处。
参考图为本地生成的 9:16 模特图与竖屏空景背景图，无第三方版权素材。

场景定位为过年。当前覆盖中国大陆 31 个省级行政区，每处 1 个典型场景，
后续按"每省至少 1 个典型场景、可细到地市"继续扩展。
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from . import config

# 场景按省份组织（FR-03、S4）。设计目标是每省至少 1 个典型场景，
# 场景可细到地市。当前覆盖 31 个省级行政区，每处 1 个，全部定位为过年。
SCENES: Dict[str, Dict[str, str]] = {
    "gd_guangzhou_huashi": {
        "province": "广东",
        "city": "广州",
        "name": "迎春花市（行花街）",
        "prompt": "除夕前夜的广州迎春花市，成排花棚摆满桃花、金桔与年宵花卉，"
        "红灯笼与春联高挂，暖黄灯光洒在花街上，人流虚化作背景",
    },
    "sc_zigong_denghui": {
        "province": "四川",
        "city": "自贡",
        "name": "自贡灯会",
        "prompt": "自贡灯会的巨型彩灯组，丝绸扎制的花鸟与宫灯铺满夜色，"
        "红金主色，灯面透光亮起，远处灯组层层递进",
    },
    "sx_jinzhong_shehuo": {
        "province": "山西",
        "city": "晋中",
        "name": "平遥古城社火",
        "prompt": "平遥古城墙下的春节社火，青砖城墙与红灯笼，"
        "高跷与秧歌队伍在背景虚化，暖阳照在石板街上",
    },
    "he_zhangjiakou_dashuhua": {
        "province": "河北",
        "city": "张家口",
        "name": "蔚县打树花",
        "prompt": "蔚县暖泉古镇的夜间打树花，一千六百度铁水泼向古城墙，"
        "迸溅成金色花雨如瀑布倾泻，夜空深蓝，火花炽亮",
    },
    "hlj_haerbin_bingxuedashijie": {
        "province": "黑龙江",
        "city": "哈尔滨",
        "name": "哈尔滨冰雪大世界",
        "prompt": "哈尔滨冬夜的冰雪大世界，巨型冰雕城堡与冰墙在彩灯映照下"
        "透出蓝白与暖黄光芒，冰雕塔楼层层递进，雪地上铺着灯带，"
        "夜空深蓝，寒气微起",
    },
    "jl_jilinshi_wusong": {
        "province": "吉林",
        "city": "吉林市",
        "name": "松花江畔雾凇",
        "prompt": "吉林市松花江畔的清晨雾凇，十里长堤上柳枝与松枝挂满洁白冰晶，"
        "江面腾起浓白雾气，淡金色晨光穿过树枝，天空清透淡蓝，"
        "江堤护栏与远处点缀少量红灯笼，增添春节年味",
    },
    "bj_gugong": {
        "province": "北京",
        "city": "北京",
        "name": "故宫",
        "prompt": "北京故宫的春节清晨，红墙金瓦覆盖薄雪，檐下挂起红灯笼，"
        "暖阳照在空旷的石板广场上，飞檐斗拱倒映着红金色年味",
    },
    "tj_tianjinyan": {
        "province": "天津",
        "city": "天津",
        "name": "天津之眼摩天轮",
        "prompt": "天津海河之上的天津之眼摩天轮夜景，桥面与河水映着城市灯火，"
        "河岸红灯笼连成一片，冬夜清冷而喜庆，前景留空",
    },
    "sh_waitan": {
        "province": "上海",
        "city": "上海",
        "name": "外滩",
        "prompt": "上海外滩的春节夜景，万国建筑群与东方明珠塔灯火通明，"
        "黄浦江面映着红金色灯光，滨江步道留空，"
        "远处楼宇点缀春节灯饰",
    },
    "cq_hongyadong": {
        "province": "重庆",
        "city": "重庆",
        "name": "洪崖洞",
        "prompt": "重庆洪崖洞的春节夜景，依山而建的吊脚楼层层亮起暖黄灯光，"
        "红灯笼点缀檐角，江面薄雾轻笼，前景留有石板空地",
    },
    "nm_hulunbeier": {
        "province": "内蒙古",
        "city": "呼伦贝尔",
        "name": "呼伦贝尔大草原",
        "prompt": "内蒙古呼伦贝尔的冬季草原，白雪覆盖的旷野上立着蒙古包，"
        "彩色经幡在寒风中展开，远处有马群剪影，"
        "晴空湛蓝，蒙古包旁点起红灯笼，添上春节年味",
    },
    "ln_shenyang_gugong": {
        "province": "辽宁",
        "city": "沈阳",
        "name": "沈阳故宫",
        "prompt": "辽宁沈阳故宫的春节景象，红色宫墙与金色琉璃瓦顶着薄雪，"
        "檐下高挂红灯笼，暖阳照在开阔的石板院落上，"
        "前景留空",
    },
    "js_nanjing_fuzimiao": {
        "province": "江苏",
        "city": "南京",
        "name": "夫子庙秦淮灯会",
        "prompt": "南京夫子庙秦淮灯会的春节夜景，秦淮河两岸传统楼阁挂满花灯，"
        "画舫灯影倒映在水中，文德桥与石板岸边留空，"
        "红金色灯火层层铺开",
    },
    "zj_hangzhou_xihu": {
        "province": "浙江",
        "city": "杭州",
        "name": "西湖",
        "prompt": "杭州西湖的冬日清晨，湖面平静，远处雷峰塔与群山笼在薄雾中，"
        "岸边柳枝覆雪，红灯笼沿湖点起，淡金色晨光洒在水面，"
        "前景湖岸留空",
    },
    "ah_huangshan": {
        "province": "安徽",
        "city": "黄山",
        "name": "黄山",
        "prompt": "安徽黄山的冬日云海，花岗岩奇峰与迎客松覆着新雪，"
        "一轮金色朝阳从云海升起，山谷间云雾流动，"
        "前景松枝与山石点缀红灯笼",
    },
    "fj_fujian_tulou": {
        "province": "福建",
        "city": "龙岩",
        "name": "福建土楼",
        "prompt": "福建永定土楼的春节景象，圆形土楼围合出开阔院落，"
        "木构回廊挂满红灯笼，瓦檐与土墙上贴着春联年画，"
        "院落中央留空，暖阳斜照",
    },
    "jx_lushan": {
        "province": "江西",
        "city": "九江",
        "name": "庐山",
        "prompt": "江西庐山的冬日云雾，群峰与松林笼在薄雾里，远处瀑布如白练垂落，"
        "山道旁点起红灯笼，清冷山水与春节暖色相映",
    },
    "sd_taishan": {
        "province": "山东",
        "city": "泰安",
        "name": "泰山",
        "prompt": "山东泰山的春节日出，古老石阶与山门立于雪后岩壁之间，"
        "红灯笼和祈福红绸沿石栏展开，金色云海铺满山巅，"
        "前景石阶留空",
    },
    "ha_longmen": {
        "province": "河南",
        "city": "洛阳",
        "name": "龙门石窟",
        "prompt": "河南洛阳龙门石窟的春节黄昏，伊河两岸崖壁上雕刻着巨大佛像，"
        "暖金色夕阳照亮石壁，河面倒映山影，"
        "石窟前石阶点缀红灯笼，前景留空",
    },
    "hb_huanghelou": {
        "province": "湖北",
        "city": "武汉",
        "name": "黄鹤楼",
        "prompt": "湖北武汉黄鹤楼的春节夜景，蛇山之上的楼阁亮起金色灯火，"
        "长江大桥与江面城市灯光延展，楼檐红灯笼高挂，"
        "山脚广场留空",
    },
    "hn_zhangjiajie": {
        "province": "湖南",
        "city": "张家界",
        "name": "张家界",
        "prompt": "湖南张家界的冬日奇峰，石英砂岩峰柱从云海中拔起，"
        "峰顶松树覆雪，清晨薄雾流动，山间点缀少量春节红灯笼，"
        "前景观景台留空",
    },
    "gx_guilin_lijiang": {
        "province": "广西",
        "city": "桂林",
        "name": "桂林漓江",
        "prompt": "广西桂林漓江的春节黄昏，喀斯特峰林倒映在清澈江面，"
        "一叶竹筏浮在近处，远山笼着薄雾，"
        "江岸红灯笼与落日暖光相映，前景水面留空",
    },
    "hi_sanya_tianyahaijiao": {
        "province": "海南",
        "city": "三亚",
        "name": "天涯海角",
        "prompt": "海南三亚天涯海角的春节海岸，椰林与礁石面向碧蓝大海，"
        "沙滩上挂着红灯笼，阳光温暖明亮，前景沙滩留空",
    },
    "gz_huangguoshu": {
        "province": "贵州",
        "city": "安顺",
        "name": "黄果树瀑布",
        "prompt": "贵州黄果树瀑布的壮阔水景，宽幅瀑布从翠绿山崖倾泻而下，"
        "水雾中浮现彩虹，四周植被葱郁，"
        "观景台边点起红灯笼，添上春节气氛",
    },
    "yn_lijiang_gucheng": {
        "province": "云南",
        "city": "丽江",
        "name": "丽江古城",
        "prompt": "云南丽江古城的春节景象，纳西族木楼与青瓦屋顶沿水渠铺开，"
        "红灯笼挂满街巷，远处玉龙雪山覆雪，"
        "石板路与流水前景留空，暖阳照进古城",
    },
    "xz_budala": {
        "province": "西藏",
        "city": "拉萨",
        "name": "布达拉宫",
        "prompt": "西藏拉萨布达拉宫的春节晴日，红白宫殿依山而立，"
        "背后雪山与湛蓝天空相映，宫前经幡飘扬，"
        "广场留空，阳光明亮而神圣",
    },
    "sn_datangbuyecheng": {
        "province": "陕西",
        "city": "西安",
        "name": "大唐不夜城",
        "prompt": "陕西西安大唐不夜城的春节夜景，仿唐楼阁与牌楼亮起金色灯光，"
        "街道上空悬着红灯笼与灯组，灯火辉煌，"
        "步行街前景留空",
    },
    "gs_dunhuang_mogao": {
        "province": "甘肃",
        "city": "敦煌",
        "name": "敦煌莫高窟",
        "prompt": "甘肃敦煌莫高窟的春节傍晚，鸣沙山崖壁上的九层楼阁沐浴在金色夕阳里，"
        "沙漠起伏，远处驼队剪影缓缓行进，"
        "洞窟前栈道与沙地留空",
    },
    "qh_qinghaihu": {
        "province": "青海",
        "city": "海北",
        "name": "青海湖",
        "prompt": "青海湖的冬季景象，湖面结着厚冰并覆盖白雪，"
        "远处雪山连绵，湖边经幡随风展开，天空湛蓝通透，"
        "冰面前景留空，阳光清冷明亮",
    },
    "nx_shapotou": {
        "province": "宁夏",
        "city": "中卫",
        "name": "沙坡头",
        "prompt": "宁夏中卫沙坡头的冬日黄昏，金色沙丘与黄河在此交汇，"
        "远处有驼队缓缓走过，沙脊线柔美，"
        "前景沙地留空，暖阳映照",
    },
    "xj_kashigu": {
        "province": "新疆",
        "city": "喀什",
        "name": "喀什古城",
        "prompt": "新疆喀什古城的春节景象，土黄色维吾尔风格建筑与雕花木门相间，"
        "彩色门窗和红灯笼点缀街巷，屋顶覆着薄雪，"
        "暖阳照进空旷的街角，前景留空",
    },
    "xmas_tree_room": {
        "province": "圣诞",
        "city": "圣诞",
        "name": "圣诞树客厅",
        "theme": "christmas",
        "prompt": "温馨的圣诞节客厅，一棵挂满金色灯串和红色装饰球的圣诞树，"
        "石砌壁炉燃着暖火，红绿礼盒堆在树旁，窗外飘雪，前景中央留空",
    },
    "xmas_snow_street": {
        "province": "圣诞",
        "city": "圣诞",
        "name": "雪夜圣诞街",
        "theme": "christmas",
        "prompt": "圣诞夜的欧洲小镇雪街，暖黄色橱窗灯光、圣诞树与花环沿街排列，"
        "细雪飘落，石板路前景中央留空",
    },
    "xmas_fireplace": {
        "province": "圣诞",
        "city": "圣诞",
        "name": "壁炉圣诞夜",
        "theme": "christmas",
        "prompt": "温暖的圣诞壁炉客厅，石壁炉火光映照着红色圣诞袜、松枝花环与礼盒，"
        "一侧有挂满灯串的圣诞树，前景中央留空",
    },
    "xmas_red_room": {
        "province": "圣诞",
        "city": "圣诞",
        "name": "红绿圣诞屋",
        "theme": "christmas",
        "prompt": "红绿配色的优雅圣诞客厅，高大的圣诞树挂满暖灯和红色装饰，"
        "红色丝绒扶手椅、礼盒与窗外雪景相映，烛光柔和，前景中央留空",
    },
}

# 供前端按省份分组展示
PROVINCES: Dict[str, str] = {
    "广东": "gd_guangzhou_huashi",
    "四川": "sc_zigong_denghui",
    "山西": "sx_jinzhong_shehuo",
    "河北": "he_zhangjiakou_dashuhua",
    "黑龙江": "hlj_haerbin_bingxuedashijie",
    "吉林": "jl_jilinshi_wusong",
    "北京": "bj_gugong",
    "天津": "tj_tianjinyan",
    "上海": "sh_waitan",
    "重庆": "cq_hongyadong",
    "内蒙古": "nm_hulunbeier",
    "辽宁": "ln_shenyang_gugong",
    "江苏": "js_nanjing_fuzimiao",
    "浙江": "zj_hangzhou_xihu",
    "安徽": "ah_huangshan",
    "福建": "fj_fujian_tulou",
    "江西": "jx_lushan",
    "山东": "sd_taishan",
    "河南": "ha_longmen",
    "湖北": "hb_huanghelou",
    "湖南": "hn_zhangjiajie",
    "广西": "gx_guilin_lijiang",
    "海南": "hi_sanya_tianyahaijiao",
    "贵州": "gz_huangguoshu",
    "云南": "yn_lijiang_gucheng",
    "西藏": "xz_budala",
    "陕西": "sn_datangbuyecheng",
    "甘肃": "gs_dunhuang_mogao",
    "青海": "qh_qinghaihu",
    "宁夏": "nx_shapotou",
    "新疆": "xj_kashigu",
}

# 男装 14 套
MALE_OUTFITS: Dict[str, str] = {
    "m01": "唐装（立领对襟盘扣·织锦缎）",
    "m02": "中山装（立翻领·四贴袋）",
    "m03": "新中式立领衬衫（绛红）",
    "m04": "盘扣棉马甲",
    "m05": "中式立领棉服",
    "m06": "改良马褂",
    "m07": "明制圆领袍",
    "m08": "织锦缎中式外套",
    "m09": "中式立领西装",
    "m10": "红色针织衫",
    "m11": "蒙古族男袍（蓝缎·金边腰带）",
    "m12": "维吾尔族男装（艾德莱斯袷袢）",
    "m13": "东北大花棉袄（男款）",
    "m14": "山东省服花棉袄（男款）",
    "m15": "圣诞红针织毛衣（雪花驯鹿提花）",
    "m16": "圣诞绿丝绒礼服（红领结）",
}

# 女装 14 套
FEMALE_OUTFITS: Dict[str, str] = {
    "f01": "改良旗袍（酒红）",
    "f02": "传统旗袍（正红丝缎）",
    "f03": "新中式上衣配马面裙",
    "f04": "刺绣新中式马甲",
    "f05": "明制琵琶袖汉服上衣",
    "f06": "云肩上衣",
    "f07": "立领针织开衫",
    "f08": "加绒新中式套装",
    "f09": "旗袍两件套",
    "f10": "盘扣衬衫",
    "f11": "蒙古族女袍（红缎·头饰）",
    "f12": "维吾尔族女装（艾德莱斯绸裙）",
    "f13": "东北大花棉袄（女款）",
    "f14": "山东省服花棉袄（女款）",
    "f15": "圣诞红针织裙（白色毛领）",
    "f16": "圣诞绿丝绒礼服裙",
}

OUTFITS: Dict[str, str] = {**MALE_OUTFITS, **FEMALE_OUTFITS}

# 服装分类（用于服装库检索和筛选）。一套服装只归入一个主分类。
OUTFIT_CATEGORY: Dict[str, str] = {
    "m01": "传统",
    "m02": "传统",
    "m03": "新中式",
    "m04": "新中式",
    "m05": "新中式",
    "m06": "传统",
    "m07": "传统",
    "m08": "传统",
    "m09": "新中式",
    "m10": "新中式",
    "m11": "民族",
    "m12": "民族",
    "m13": "地方年俗",
    "m14": "地方年俗",
    "f01": "传统",
    "f02": "传统",
    "f03": "新中式",
    "f04": "新中式",
    "f05": "传统",
    "f06": "新中式",
    "f07": "新中式",
    "f08": "新中式",
    "f09": "传统",
    "f10": "新中式",
    "f11": "民族",
    "f12": "民族",
    "f13": "地方年俗",
    "f14": "地方年俗",
    "m15": "圣诞",
    "m16": "圣诞",
    "f15": "圣诞",
    "f16": "圣诞",
}
OUTFIT_CATEGORIES = ["传统", "新中式", "民族", "地方年俗", "圣诞"]
OUTFIT_THEME: Dict[str, str] = {
    key: ("christmas" if key in {"m15", "m16", "f15", "f16"} else "newyear")
    for key in OUTFITS
}

# 综合条目，便于按性别筛选
OUTFIT_GENDER: Dict[str, str] = {
    **{key: "male" for key in MALE_OUTFITS},
    **{key: "female" for key in FEMALE_OUTFITS},
}

# 覆盖范围：上衣类为半身，含裙装的整套形制为全身
# f03 新中式上衣配马面裙、f05 明制琵琶袖汉服上衣，下装是该形制的核心，
# 只做上半身会把这套服装的辨识度抽掉，因此这两套标记为全身。
# 注意：现有参考图仅为半身，尚未补齐全身参考图（见 assets/outfits/MANIFEST.md）。
FULL_BODY_OUTFITS = {"f03", "f05"}

OUTFIT_COVERAGE: Dict[str, str] = {
    **{key: ("full" if key in FULL_BODY_OUTFITS else "half") for key in MALE_OUTFITS},
    **{key: ("full" if key in FULL_BODY_OUTFITS else "half") for key in FEMALE_OUTFITS},
}

# 音色（FR-04，具体音色须待 O-03 实测后确定，当前仍为占位）
# custom 表示用户上传示例声音的自定义音色，需配合 voice_sample 文件使用。
CUSTOM_VOICE_ID = "custom"

VOICES: Dict[str, str] = {
    "male_std": "男声·普通话（占位）",
    "female_std": "女声·普通话（占位）",
    "male_dialect": "男声·方言（占位，待核实）",
    "female_dialect": "女声·方言（占位，待核实）",
    CUSTOM_VOICE_ID: "我的声音（上传示例音频）",
}


def is_custom_voice(voice_id: str) -> bool:
    """是否为上传示例声音的自定义音色。"""
    return voice_id == CUSTOM_VOICE_ID

# 服装参考图文件名（FR-10：每套一张标准服装图驱动换装）
OUTFIT_REFS: Dict[str, str] = {
    **{key: f"outfit_{key}.jpg" for key in MALE_OUTFITS},
    **{key: f"outfit_{key}.jpg" for key in FEMALE_OUTFITS},
}

# 去掉模特脸部的服装参考图。供换装模型只读取服装；完整人物参考图仍用于前端展示与穿搭指引。
GARMENT_REFS: Dict[str, str] = {
    **{key: f"outfit_{key}.jpg" for key in MALE_OUTFITS},
    **{key: f"outfit_{key}.jpg" for key in FEMALE_OUTFITS},
}

# 场景背景图文件名
SCENE_REFS: Dict[str, str] = {key: f"{key}.jpg" for key in SCENES}
SCENE_THEME: Dict[str, str] = {
    key: meta.get("theme", "newyear") for key, meta in SCENES.items()
}

# 景点所属地区（用于景点库筛选）
SCENE_REGION_BY_PROVINCE: Dict[str, str] = {
    "广东": "华南",
    "四川": "西南",
    "山西": "华北",
    "河北": "华北",
    "黑龙江": "东北",
    "吉林": "东北",
    "北京": "华北",
    "天津": "华北",
    "上海": "华东",
    "重庆": "西南",
    "内蒙古": "华北",
    "辽宁": "东北",
    "江苏": "华东",
    "浙江": "华东",
    "安徽": "华东",
    "福建": "华东",
    "江西": "华东",
    "山东": "华东",
    "河南": "华中",
    "湖北": "华中",
    "湖南": "华中",
    "广西": "华南",
    "海南": "华南",
    "贵州": "西南",
    "云南": "西南",
    "西藏": "西南",
    "陕西": "西北",
    "甘肃": "西北",
    "青海": "西北",
    "宁夏": "西北",
    "新疆": "西北",
    "圣诞": "圣诞",
}
SCENE_REGIONS = ["华北", "东北", "华东", "华中", "华南", "西南", "西北", "圣诞"]

# 场景提示词从场景条目里取，避免名称与提示词两处维护
SCENE_PROMPTS: Dict[str, str] = {key: meta["prompt"] for key, meta in SCENES.items()}


def validate(scene_id: str, outfit_id: str, voice_id: str) -> None:
    """三个 id 必须都在白名单里，避免任意字符串被注入到工作流。"""
    if scene_id not in SCENES:
        raise ValueError(f"未知场景: {scene_id}")
    if outfit_id not in OUTFITS:
        raise ValueError(f"未知服装: {outfit_id}")
    if voice_id not in VOICES:
        raise ValueError(f"未知音色: {voice_id}")


def outfit_ref_path(outfit_id: str) -> Path:
    name = OUTFIT_REFS.get(outfit_id)
    if not name:
        raise ValueError(f"服装 {outfit_id} 没有配置参考图")
    path = Path(config.OUTFIT_ASSET_DIR) / name
    if not path.exists():
        raise FileNotFoundError(f"服装参考图缺失: {path}")
    return path


def garment_ref_path(outfit_id: str) -> Path:
    """换装模型使用的去头服装参考图。"""
    name = GARMENT_REFS.get(outfit_id)
    if not name:
        raise ValueError(f"服装 {outfit_id} 没有配置去头服装参考图")
    path = Path(config.OUTFIT_GARMENT_DIR) / name
    if not path.exists():
        raise FileNotFoundError(f"去头服装参考图缺失: {path}")
    return path


def scene_ref_path(scene_id: str) -> Path:
    name = SCENE_REFS.get(scene_id)
    if not name:
        raise ValueError(f"场景 {scene_id} 没有配置背景图")
    path = Path(config.SCENE_ASSET_DIR) / name
    if not path.exists():
        raise FileNotFoundError(f"场景背景图缺失: {path}")
    return path


def scene_prompt(scene_id: str) -> str:
    return SCENE_PROMPTS.get(scene_id, "")


def outfit_coverage(outfit_id: str) -> str:
    """返回 half 或 full。全身形制需要用户提供全身照。"""
    return OUTFIT_COVERAGE.get(outfit_id, "half")
