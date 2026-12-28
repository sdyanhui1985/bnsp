"""拜年寄语模板库。

按关系分为 10 类，每类 8 条：4 条短版（总字数 ≤ 40）+ 4 条 15 秒版
（总字数 ≤ 60）。字数按含标点统计；旧版按 4 字/秒估算，实际页面
的推荐字数以 DURATION_CHAR_RANGES 中 Qwen3-TTS 的实测区间为准。

占位符 `{称呼}` / `{名字}` / `{小名}` 由用户填空替换；
`fill_example()` 用每类第一个示例称呼替换，供长度校验与文档展示。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import config

TIER_LIMITS = {"short": 40, "standard": 60}
TIER_LABELS = {
    "short": "短版（≤40 字）",
    "standard": "长版（≤60 字）",
}
SECONDS_PER_CHAR = 4.0  # 旧版 4 字/秒估算口径；实际提示以 DURATION_CHAR_RANGES 为准

# 按当前 Qwen3-TTS 预置音色实测（含标点，男声）：
# 24 字约 6.1 秒、37 字约 8.5 秒、40 字约 9.5 秒、54 字约 11.4 秒、76 字约 16.3 秒。
# 推荐区间以尽量填满目标时长为目标；当前仅 10 秒档开放，15/20 秒档为后续参考。
DURATION_CHAR_RANGES = {
    10: {"min": 36, "max": 40, "enabled": True},
    15: {"min": 64, "max": 70, "enabled": False},
    20: {"min": 86, "max": 94, "enabled": False},
}

QUOTE_CATEGORIES: List[Dict[str, Any]] = [
    {
        "id": "parent",
        "name": "父母",
        "relation": "爸爸妈妈",
        "tone": "贴心、朴实、报平安",
        "placeholder": "",
        "examples": [],
        "items": [
            {"id": "parent-01", "tier": "short", "text": "爸妈，新年快乐！愿你们身体健康，少操心，多享福。"},
            {"id": "parent-02", "tier": "short", "text": "爸妈，给您二老拜年了！愿你们平安顺遂、笑口常开。"},
            {"id": "parent-03", "tier": "short", "text": "爸妈，新年好！你们健康就是我们最大的福气。"},
            {"id": "parent-04", "tier": "short", "text": "爸妈，过年好！愿你们吃得香、睡得好，天天开心。"},
            {"id": "parent-05", "tier": "standard", "text": "爸妈，新年快乐！愿你们身体健康，少操点心，多享点福。我们在外都好，别挂念。"},
            {"id": "parent-06", "tier": "standard", "text": "爸妈，给你们拜年了！新的一年，只愿你们吃得香、睡得好，身体硬朗，天天开心。"},
            {"id": "parent-07", "tier": "standard", "text": "爸、妈，谢谢你们这一年的操劳。新年里愿你们平安顺遂、笑容常在，我们会常回家看看。"},
            {"id": "parent-08", "tier": "standard", "text": "爸妈，新年快乐！这一年辛苦了，新的一年换我们多分担，愿你们轻松一点、快乐一点，日子越过越舒心。"},
        ],
    },
    {
        "id": "elder",
        "name": "长辈",
        "relation": "爷爷奶奶、外公外婆、叔伯姨舅、岳父母/公婆等",
        "tone": "尊敬、祝愿健康长寿",
        "placeholder": "{称呼}",
        "examples": ["爷爷", "外婆", "二叔"],
        "items": [
            {"id": "elder-01", "tier": "short", "text": "{称呼}，新年好！祝您身体硬朗、笑口常开，天天都有好心情。"},
            {"id": "elder-02", "tier": "short", "text": "{称呼}，给您拜年了！愿您平安康健，福气满满，万事顺心。"},
            {"id": "elder-03", "tier": "short", "text": "{称呼}，新春吉祥！祝您福寿安康，家庭和睦，喜乐常伴。"},
            {"id": "elder-04", "tier": "short", "text": "{称呼}，新年快乐！愿您吃好睡好、腿脚有劲，日子越过越舒坦。"},
            {"id": "elder-05", "tier": "standard", "text": "{称呼}，新年好！感谢您一直以来的关心和照顾，愿您身体康健、笑口常开，家里和和美美，年年顺心如意。"},
            {"id": "elder-06", "tier": "standard", "text": "{称呼}，给您拜年！祝您福如东海、寿比南山，愿您岁岁平安、年年康健，儿孙绕膝，日子舒心。"},
            {"id": "elder-07", "tier": "standard", "text": "{称呼}，新年快乐！感谢您一直记挂着我，愿您少操劳、多享福，身体硬朗，平安喜乐常相伴。"},
            {"id": "elder-08", "tier": "standard", "text": "{称呼}，新春吉祥！愿新的一年您精神矍铄、诸事顺遂，儿孙都在身边，家里热热闹闹、团团圆圆。"},
        ],
    },
    {
        "id": "partner",
        "name": "爱人",
        "relation": "丈夫、妻子、恋人",
        "tone": "亲密、温柔、感谢陪伴",
        "placeholder": "",
        "examples": [],
        "items": [
            {"id": "partner-01", "tier": "short", "text": "亲爱的，新年快乐！这一年辛苦你了，愿我们一直牵手，日子越过越甜。"},
            {"id": "partner-02", "tier": "short", "text": "亲爱的，新年好！谢谢你一直陪在我身边，愿我们平安喜乐，爱意如初。"},
            {"id": "partner-03", "tier": "short", "text": "新的一年，有你在就是最好的年。愿我们岁岁相伴，永远恩爱。"},
            {"id": "partner-04", "tier": "short", "text": "亲爱的，给你拜年了！愿你健康顺遂、笑口常开，我们的日子越来越甜。"},
            {"id": "partner-05", "tier": "standard", "text": "亲爱的，新年快乐！这一年辛苦你了，新的一年愿我们继续牵手，把日子过成想要的样子，平安喜乐，爱意如初。"},
            {"id": "partner-06", "tier": "standard", "text": "亲爱的，新年好！感谢这一年的包容和陪伴，新的一年愿我们少些争吵、多些拥抱，一起把日子过得越来越甜。"},
            {"id": "partner-07", "tier": "standard", "text": "新的一年，最想对你说：有你在，家就在。愿我们岁岁相伴、朝朝暮暮，也愿你的每个愿望都慢慢实现。"},
            {"id": "partner-08", "tier": "standard", "text": "这一年有你，真好。新的一年，我继续做你的依靠，你继续做我的欢喜。新年快乐，我的爱人，愿岁岁年年都有你。"},
        ],
    },
    {
        "id": "child",
        "name": "孩子",
        "relation": "儿子、女儿、孙辈",
        "tone": "温暖、鼓励、陪伴成长",
        "placeholder": "{小名}",
        "examples": ["乐乐", "朵朵", "小宝"],
        "items": [
            {"id": "child-01", "tier": "short", "text": "{小名}，新年快乐！愿你健康快乐地长大，每天开开心心。"},
            {"id": "child-02", "tier": "short", "text": "{小名}，新年好！愿你学习进步，勇敢善良，我们永远支持你。"},
            {"id": "child-03", "tier": "short", "text": "{小名}，给你拜年了！愿你长高一点、懂事一点，多笑一笑。"},
            {"id": "child-04", "tier": "short", "text": "{小名}，新年快乐！愿你多读书、多运动，健康快乐地成长。"},
            {"id": "child-05", "tier": "standard", "text": "{小名}，新年快乐！愿你健康快乐地长大，眼里有光，心里有爱，每天都开开心心，勇敢做自己喜欢的事。"},
            {"id": "child-06", "tier": "standard", "text": "{小名}，新年好！愿你学习进步、勇敢善良，遇到困难不害怕，我们永远支持你，愿你被世界温柔以待。"},
            {"id": "child-07", "tier": "standard", "text": "{小名}，给你拜年了！新的一年愿你长高一点、懂事一点，也别忘了多笑一笑，开开心心过好每一天。"},
            {"id": "child-08", "tier": "standard", "text": "{小名}，新年快乐！你不必成为最厉害的人，只要健康、快乐、善良，就是我们最大的骄傲，勇敢去追热爱吧。"},
        ],
    },
    {
        "id": "leader",
        "name": "领导",
        "relation": "上级、分管领导、部门负责人",
        "tone": "稳重得体，感谢信任与指导",
        "placeholder": "{称呼}",
        "examples": ["王总", "李经理", "张主任"],
        "items": [
            {"id": "leader-01", "tier": "short", "text": "{称呼}，新年好！感谢您这一年的信任与指导，祝您事业顺利、阖家幸福！"},
            {"id": "leader-02", "tier": "short", "text": "{称呼}，给您拜年了！谢谢您的关照，愿您新岁平安喜乐、万事顺心。"},
            {"id": "leader-03", "tier": "short", "text": "{称呼}，新春吉祥！祝您事业步步高升，身体健康，阖家欢乐！"},
            {"id": "leader-04", "tier": "short", "text": "{称呼}，新年好！愿您新的一年工作顺遂、家庭美满，所求皆如愿。"},
            {"id": "leader-05", "tier": "standard", "text": "{称呼}，新年好！过去一年跟着您学到很多，新的一年我会继续努力，祝您带领团队再创佳绩，也祝您身体健康、阖家幸福。"},
            {"id": "leader-06", "tier": "standard", "text": "{称呼}，新年快乐！感谢您的信任与包容，新的一年我们继续并肩前行，愿您运筹帷幄、再攀高峰，家人平安喜乐。"},
            {"id": "leader-07", "tier": "standard", "text": "{称呼}，给您拜年！感谢您这一年的悉心指导，祝您事业红火、身体安康、家庭幸福，新的一年我们继续跟着您好好干。"},
            {"id": "leader-08", "tier": "standard", "text": "{称呼}，新春吉祥！感谢您的关照和提携，愿您新岁平安顺遂、宏图大展、事事称心，也祝您和家人团圆美满。"},
        ],
    },
    {
        "id": "colleague",
        "name": "同事",
        "relation": "平级同事、搭档、跨部门伙伴",
        "tone": "平等、真诚、轻松",
        "placeholder": "{名字}",
        "examples": ["小李", "芳姐", "阿杰"],
        "items": [
            {"id": "colleague-01", "tier": "short", "text": "{名字}，新年快乐！感谢这一年的并肩作战，祝你工作顺利、笑口常开！"},
            {"id": "colleague-02", "tier": "short", "text": "{名字}，新年好！愿我们新的一年配合更默契，项目顺利，奖金多多。"},
            {"id": "colleague-03", "tier": "short", "text": "{名字}，给你拜年了！祝你新年快乐、身体健康，生活甜甜美美。"},
            {"id": "colleague-04", "tier": "short", "text": "{名字}，新年快乐！祝你在新一年里少加班、多休息，工作有成就。"},
            {"id": "colleague-05", "tier": "standard", "text": "{名字}，新年好！愿新的一年我们配合更默契，项目都顺利，加班少一点，奖金多一点，也祝你身体健康、家庭和睦。"},
            {"id": "colleague-06", "tier": "standard", "text": "{名字}，新年快乐！这一年辛苦了，新的一年愿我们继续并肩前行，各自精彩，都有好收成，记得常联系。"},
            {"id": "colleague-07", "tier": "standard", "text": "{名字}，新春吉祥！感谢这一年的互相帮助，愿你在新的一年里事业稳步向前，心情放松自在，家庭幸福美满。"},
            {"id": "colleague-08", "tier": "standard", "text": "{名字}，给你拜年！祝新的一年升职加薪、诸事顺遂，也愿我们合作愉快、业绩长虹。"},
        ],
    },
    {
        "id": "client",
        "name": "客户",
        "relation": "客户、合作伙伴、供应商",
        "tone": "专业、感恩、重视合作",
        "placeholder": "{称呼}",
        "examples": ["王总", "刘经理", "陈老板"],
        "items": [
            {"id": "client-01", "tier": "short", "text": "{称呼}，新年好！感谢您过去一年的信任与支持，祝您事业兴旺、阖家安康！"},
            {"id": "client-02", "tier": "short", "text": "{称呼}，给您拜年了！感谢一路相伴，祝您生意兴隆、财源广进！"},
            {"id": "client-03", "tier": "short", "text": "{称呼}，新春吉祥！愿新的一年我们合作更紧密，祝您万事顺遂、家庭幸福。"},
            {"id": "client-04", "tier": "short", "text": "{称呼}，新年快乐！感谢您的支持与托付，祝您新的一年订单满满、财源滚滚。"},
            {"id": "client-05", "tier": "standard", "text": "{称呼}，新年好！感谢您过去一年的信任与支持，愿新的一年我们继续携手、合作共赢，祝您事业兴旺、阖家安康。"},
            {"id": "client-06", "tier": "standard", "text": "{称呼}，给您拜年！感谢您一直以来的关照，新的一年我们会继续用心服务，祝您财源广进、万事胜意。"},
            {"id": "client-07", "tier": "standard", "text": "{称呼}，新春吉祥！感谢您的信任，愿新的一年我们合作更顺、相知更深，祝您公司蒸蒸日上、家庭美满。"},
            {"id": "client-08", "tier": "standard", "text": "{称呼}，新年快乐！愿您新的一年事业长虹、订单满满，也祝您身体健康、家人平安喜乐，期待我们继续同行。"},
        ],
    },
    {
        "id": "friend",
        "name": "朋友",
        "relation": "好友、闺蜜、兄弟、发小",
        "tone": "轻松、真诚、自在",
        "placeholder": "{名字}",
        "examples": ["小林", "阿杰", "琪琪"],
        "items": [
            {"id": "friend-01", "tier": "short", "text": "{名字}，新年快乐！愿你钱包鼓鼓，烦恼少少，笑口常开！"},
            {"id": "friend-02", "tier": "short", "text": "{名字}，新年好！感谢这一年有你，愿我们友谊长长久久。"},
            {"id": "friend-03", "tier": "short", "text": "{名字}，给你拜年了！愿你快乐多一点，压力少一点，日子红红火火。"},
            {"id": "friend-04", "tier": "short", "text": "{名字}，新年快乐！愿你所求皆如愿，所行皆坦途，万事胜意。"},
            {"id": "friend-05", "tier": "standard", "text": "{名字}，新年快乐！愿你钱包越来越鼓，烦恼越来越少，想见的人都能见到，想做的事都能做成。"},
            {"id": "friend-06", "tier": "standard", "text": "{名字}，新年好！感谢这一年有你，愿新的一年平安健康、万事顺心，我们的友谊长长久久，常联系、常相见。"},
            {"id": "friend-07", "tier": "standard", "text": "{名字}，给你拜年了！祝你在新的一年里快乐多一点、压力少一点，生活有光有爱有希望，日子红红火火。"},
            {"id": "friend-08", "tier": "standard", "text": "{名字}，新春快乐！愿我们各自努力又彼此牵挂，愿你事业顺风顺水，爱情甜甜蜜蜜，生活幸福美满。"},
        ],
    },
    {
        "id": "teacher",
        "name": "老师",
        "relation": "在校老师、孩子的老师、导师",
        "tone": "尊敬、感恩",
        "placeholder": "{称呼}",
        "examples": ["王老师", "李老师", "张教授"],
        "items": [
            {"id": "teacher-01", "tier": "short", "text": "{称呼}，新年好！感谢您这一年的教导和关心，祝您身体健康、工作顺利！"},
            {"id": "teacher-02", "tier": "short", "text": "{称呼}，给您拜年了！感谢您的耐心与付出，愿您桃李满园、平安喜乐。"},
            {"id": "teacher-03", "tier": "short", "text": "{称呼}，新年快乐！感谢您的悉心教导，祝您身体康健、阖家幸福。"},
            {"id": "teacher-04", "tier": "short", "text": "{称呼}，新年好！愿您少操劳、多休息，身体健康、笑口常开。"},
            {"id": "teacher-05", "tier": "standard", "text": "{称呼}，新年好！感谢您这一年的教导和关心，祝您身体健康、工作顺利、阖家幸福，新的一年万事顺心。"},
            {"id": "teacher-06", "tier": "standard", "text": "{称呼}，给您拜年了！感谢您的耐心与付出，愿您新的一年桃李满园、平安喜乐，工作舒心、生活幸福。"},
            {"id": "teacher-07", "tier": "standard", "text": "{称呼}，新年快乐！感谢您的教导，祝您身体康健、家庭美满、新年吉祥，愿您眼里常有笑意。"},
            {"id": "teacher-08", "tier": "standard", "text": "{称呼}，新春吉祥！感谢您一路的指引，祝您新岁平安顺遂、桃李芬芳，愿您的每一份付出都有温暖的回响。"},
        ],
    },
    {
        "id": "classmate",
        "name": "同学",
        "relation": "小学到大学同学、老同学",
        "tone": "亲切、怀旧、轻松",
        "placeholder": "{名字}",
        "examples": ["小明", "阿芳", "老周"],
        "items": [
            {"id": "classmate-01", "tier": "short", "text": "{名字}，新年快乐！愿你工作顺利、生活开心，老同学常联系。"},
            {"id": "classmate-02", "tier": "short", "text": "{名字}，新年好！愿你新的一年有钱有闲有欢喜，万事胜意。"},
            {"id": "classmate-03", "tier": "short", "text": "{名字}，给你拜年了！愿我们各自努力，也别忘了有空聚一聚。"},
            {"id": "classmate-04", "tier": "short", "text": "{名字}，新年快乐！祝你事业步步高、生活甜如蜜，身体健康！"},
            {"id": "classmate-05", "tier": "standard", "text": "{名字}，新年快乐！一晃又是一年，愿你工作顺利、生活开心，钱多事少离家近，老同学常联系。"},
            {"id": "classmate-06", "tier": "standard", "text": "{名字}，新年好！愿你新的一年有钱有闲有欢喜，所求皆如愿，所行皆坦途，也祝你和家人平安健康。"},
            {"id": "classmate-07", "tier": "standard", "text": "{名字}，给你拜年了！愿我们各自努力、顶峰相见，也别忘了有空聚一聚，聊聊这些年的变化和想念。"},
            {"id": "classmate-08", "tier": "standard", "text": "{名字}，新年好！想起从前一起上学的日子，愿你一切都好，新的一年平安喜乐、万事顺心，常联系。"},
        ],
    },
]

# 圣诞专题使用独立的寄语库，避免把“新年快乐”“给您拜年”等春节话术带进圣诞页。
CHRISTMAS_QUOTE_CATEGORIES: List[Dict[str, Any]] = [
    {
        "id": "xmas_family",
        "name": "家人",
        "relation": "父母、孩子、亲人",
        "tone": "温暖、团圆、平安",
        "placeholder": "",
        "examples": [],
        "items": [
            {"id": "xmas-family-01", "tier": "standard", "text": "爸、妈，圣诞快乐！愿这个冬天平安温暖，我们一家人常相聚、常欢笑。"},
            {"id": "xmas-family-02", "tier": "standard", "text": "亲爱的家人，圣诞快乐！愿平安夜的灯光，照亮我们每一个团圆的日子。"},
            {"id": "xmas-family-03", "tier": "standard", "text": "圣诞快乐！愿这一年的辛苦都被冬日的温暖融化，愿家人平安喜乐。"},
            {"id": "xmas-family-04", "tier": "standard", "text": "平安夜快乐！谢谢你们一直在我身边，愿冬夜很暖，愿我们岁岁平安。"},
            {"id": "xmas-family-05", "tier": "standard", "text": "亲爱的家人，圣诞快乐！愿新的日子里有热汤、有好梦，也有我们彼此相伴。"},
            {"id": "xmas-family-06", "tier": "standard", "text": "圣诞快乐！愿你们身体健康、心情明亮，愿每一个平凡日子都闪着温暖的光。"},
        ],
    },
    {
        "id": "xmas_friend",
        "name": "朋友",
        "relation": "好友、同学、老朋友",
        "tone": "真诚、轻松、祝福",
        "placeholder": "",
        "examples": [],
        "items": [
            {"id": "xmas-friend-01", "tier": "standard", "text": "圣诞快乐！谢谢你一直都在，愿你的冬天有暖阳，愿你的每一天都有好心情。"},
            {"id": "xmas-friend-02", "tier": "standard", "text": "平安夜快乐！愿圣诞的星光和我的祝福一起，陪你度过温暖又闪亮的一夜。"},
            {"id": "xmas-friend-03", "tier": "standard", "text": "圣诞快乐，老朋友！愿我们常联系、常相聚，愿你的生活永远有惊喜和笑声。"},
            {"id": "xmas-friend-04", "tier": "standard", "text": "愿这个圣诞，所有的美好都如期而至，愿你被世界温柔以待，天天开心！"},
            {"id": "xmas-friend-05", "tier": "standard", "text": "圣诞快乐！谢谢这一年有你的陪伴，愿来年我们继续分享快乐、分担忧愁。"},
            {"id": "xmas-friend-06", "tier": "standard", "text": "把平安夜的祝福送给你：愿你平安顺遂、心想事成，圣诞快乐，常联系！"},
        ],
    },
    {
        "id": "xmas_love",
        "name": "爱人",
        "relation": "恋人、伴侣、丈夫、妻子",
        "tone": "亲密、温柔、感谢陪伴",
        "placeholder": "",
        "examples": [],
        "items": [
            {"id": "xmas-love-01", "tier": "standard", "text": "亲爱的，圣诞快乐！谢谢你这一年的陪伴，愿我们一直牵手，把日子过得温暖又甜。"},
            {"id": "xmas-love-02", "tier": "standard", "text": "圣诞快乐，我的爱人！愿平安夜的星光和我的心意，陪你度过每一个温柔的冬夜。"},
            {"id": "xmas-love-03", "tier": "standard", "text": "这个圣诞，最想和你一起看雪、吃热乎的晚餐，然后慢慢变老。平安夜快乐！"},
            {"id": "xmas-love-04", "tier": "standard", "text": "亲爱的，愿这个冬天有我有你，有热汤有笑声，有我们想要的小日子。圣诞快乐！"},
            {"id": "xmas-love-05", "tier": "standard", "text": "平安夜快乐！谢谢你来到我的世界，愿往后每一个圣诞，我们都陪在彼此身边。"},
            {"id": "xmas-love-06", "tier": "standard", "text": "圣诞快乐，我的宝贝！愿你的愿望都被听见，愿我们的爱在每一个冬天都温暖如初。"},
        ],
    },
    {
        "id": "xmas_work",
        "name": "同事与客户",
        "relation": "领导、同事、合作伙伴、客户",
        "tone": "得体、感谢、祝愿",
        "placeholder": "",
        "examples": [],
        "items": [
            {"id": "xmas-work-01", "tier": "standard", "text": "圣诞快乐！感谢这一年的支持与信任，愿您节日愉快、阖家平安，新的一年顺顺利利。"},
            {"id": "xmas-work-02", "tier": "standard", "text": "圣诞快乐！谢谢您的关照与指导，愿您事业顺遂、家人平安喜乐，节日温暖愉快。"},
            {"id": "xmas-work-03", "tier": "standard", "text": "圣诞快乐！感谢一路同行，愿我们在新的一年继续并肩努力，收获更多好消息。"},
            {"id": "xmas-work-04", "tier": "standard", "text": "圣诞快乐！愿这个节日为您带来轻松与温暖，祝您和家人平安喜乐，万事顺心。"},
            {"id": "xmas-work-05", "tier": "standard", "text": "平安夜快乐！感谢您一直以来的信任，愿您和家人温暖相伴，愿合作愉快、万事顺意。"},
            {"id": "xmas-work-06", "tier": "standard", "text": "圣诞快乐！愿您的付出都有回报，愿您的事业稳步向前，也愿您和家人的日子温暖明亮。"},
        ],
    },
]


def categories_for_theme(theme: str = "newyear") -> List[Dict[str, Any]]:
    return CHRISTMAS_QUOTE_CATEGORIES if theme == "christmas" else QUOTE_CATEGORIES


def fill_example(item: Dict[str, Any], category: Dict[str, Any]) -> str:
    """用该类第一个示例称呼替换占位符，返回可直接统计的文本。"""
    text = item["text"]
    placeholder = category.get("placeholder") or ""
    examples = category.get("examples") or []
    if placeholder and examples:
        text = text.replace(placeholder, examples[0])
    return text


def filled_length(item: Dict[str, Any], category: Dict[str, Any]) -> int:
    """按占位符替换后的文本计长，作为前后端统一的字数口径。"""
    return len(fill_example(item, category))


def unavailable_reason(length: int, max_chars: int) -> Optional[str]:
    """超限模板的明确处置：留在库中但标为不可用，并说明原因。"""
    if length <= max_chars:
        return None
    return f"超过当前 {max_chars} 字硬限，需等更长时长档开放"


def public_categories(theme: str, max_chars: int) -> List[Dict[str, Any]]:
    """给前端的寄语数据：每条附带替换后文本、字数与是否可用。"""
    out: List[Dict[str, Any]] = []
    for category in categories_for_theme(theme):
        entry = {k: v for k, v in category.items() if k != "items"}
        items: List[Dict[str, Any]] = []
        for item in category["items"]:
            filled = fill_example(item, category)
            length = len(filled)
            detail = dict(item)
            detail["filled"] = filled
            detail["length"] = length
            detail["available"] = length <= max_chars
            detail["unavailable_reason"] = unavailable_reason(length, max_chars)
            items.append(detail)
        entry["items"] = items
        out.append(entry)
    return out


def spoken_chars(text: str) -> int:
    """可发音字符数（汉字、数字、拉丁字母），不含标点与空格。"""
    return sum(1 for ch in text if ch.isalnum())


def estimate_seconds(text: str) -> float:
    """按 4 字/秒估算口播时长，保留一位小数。"""
    return round(spoken_chars(text) / SECONDS_PER_CHAR, 1)


def validate() -> List[str]:
    """校验分类、条数、字数与时长；返回问题列表，空列表表示通过。

    字数口径：占位符按示例称呼替换后统计，与接口 `len(text)` 和前端计数一致。
    硬限 `config.MAX_LINE_CHARS` 是"当前开放时长档的上限"：短版必须落在硬限内；
    长版超出硬限时按"预留模板"处置（保留数据、接口标为不可用），不算错误。
    """
    problems: List[str] = []
    hard_limit = config.MAX_LINE_CHARS
    if len(QUOTE_CATEGORIES) != 10:
        problems.append(f"分类数应为 10，当前 {len(QUOTE_CATEGORIES)}")
    if TIER_LIMITS["short"] > hard_limit:
        problems.append(
            f"短版档位上限 {TIER_LIMITS['short']} 高于硬限 MAX_LINE_CHARS={hard_limit}"
        )
    for seconds, meta in DURATION_CHAR_RANGES.items():
        if meta["enabled"] and meta["max"] > hard_limit:
            problems.append(
                f"{seconds} 秒档推荐上限 {meta['max']} 超过硬限 MAX_LINE_CHARS={hard_limit}"
            )
    for category in [*QUOTE_CATEGORIES, *CHRISTMAS_QUOTE_CATEGORIES]:
        items = category["items"]
        placeholder = category.get("placeholder") or ""
        if placeholder and not category.get("examples"):
            problems.append(f"{category['id']}: 有占位符但缺少示例称呼")
        if not (5 <= len(items) <= 10):
            problems.append(f"{category['id']}: 条数 {len(items)} 不在 5-10 之间")
        for item in items:
            tier = item.get("tier")
            if tier not in TIER_LIMITS:
                problems.append(f"{item.get('id')}: 未知档位 {tier!r}")
                continue
            filled = fill_example(item, category)
            length = len(filled)
            if length > TIER_LIMITS[tier]:
                problems.append(
                    f"{item['id']}: {tier} 总字数 {length} 超过上限 {TIER_LIMITS[tier]}"
                )
            elif length > hard_limit and tier != "standard":
                problems.append(
                    f"{item['id']}: {tier} 总字数 {length} 超过硬限 {hard_limit}，"
                    "需改写或改标为长版预留"
                )
            if estimate_seconds(filled) > 15:
                problems.append(
                    f"{item['id']}: 预计口播 {estimate_seconds(filled)} 秒超过 15 秒"
                )
    return problems
