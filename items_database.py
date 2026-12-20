"""
Albion Online 黑市套利雷達 - 裝備與材料資料庫
包含 4.0 ~ 8.3 所有無神器裝備（獵人小屋、法師之塔、戰士鐵匠鋪、冒險者配件）
"""

# 支援的階級與附魔等級 (擴充至 4.0 ~ 8.3 全系列)
TIERS = [
    "4.0", "4.1", "4.2", "4.3",
    "5.0", "5.1", "5.2", "5.3",
    "6.0", "6.1", "6.2", "6.3",
    "7.0", "7.1", "7.2", "7.3",
    "8.0", "8.1", "8.2", "8.3"
]

QUALITY_MAP = {
    1: "一般 (Normal)",
    2: "優良 (Good)",
    3: "出眾 (Outstanding)",
    4: "卓越 (Excellent)",
    5: "傑作 (Masterpiece)"
}

# 基礎裝備定義 (80 項無神器裝備)
EQUIPMENT_DEFINITIONS = [
    # ================== 🏹 獵人小屋 (Hunter's Lodge) ==================
    # 弓箭
    {"id": "2H_BOW", "name": "弓箭", "cat": "獵人小屋", "subcat": "弓箭", "recipe": {"PLANKS": 32}},
    {"id": "2H_WARBOW", "name": "戰弓", "cat": "獵人小屋", "subcat": "弓箭", "recipe": {"PLANKS": 32}},
    {"id": "2H_LONGBOW", "name": "長弓", "cat": "獵人小屋", "subcat": "弓箭", "recipe": {"PLANKS": 32}},
    # 長矛
    {"id": "MAIN_SPEAR", "name": "長矛", "cat": "獵人小屋", "subcat": "長矛", "recipe": {"PLANKS": 16, "METALBAR": 8}},
    {"id": "2H_SPEAR", "name": "長槍", "cat": "獵人小屋", "subcat": "長矛", "recipe": {"PLANKS": 20, "METALBAR": 12}},
    {"id": "2H_GLAIVE", "name": "長刀", "cat": "獵人小屋", "subcat": "長矛", "recipe": {"PLANKS": 12, "METALBAR": 20}},
    # 匕首
    {"id": "MAIN_DAGGER", "name": "匕首", "cat": "獵人小屋", "subcat": "匕首", "recipe": {"METALBAR": 12, "LEATHER": 12}},
    {"id": "2H_DAGGERPAIR", "name": "雙匕首", "cat": "獵人小屋", "subcat": "匕首", "recipe": {"METALBAR": 16, "LEATHER": 16}},
    {"id": "2H_CLAWPAIR", "name": "鉤爪", "cat": "獵人小屋", "subcat": "匕首", "recipe": {"METALBAR": 12, "LEATHER": 20}},
    # 鐵頭棍
    {"id": "2H_QUARTERSTAFF", "name": "鐵頭棍", "cat": "獵人小屋", "subcat": "鐵頭棍", "recipe": {"METALBAR": 12, "LEATHER": 20}},
    {"id": "2H_IRONCLADEDSTAFF", "name": "鐵甲棍", "cat": "獵人小屋", "subcat": "鐵頭棍", "recipe": {"METALBAR": 12, "LEATHER": 20}},
    {"id": "2H_DOUBLEBLADEDSTAFF", "name": "雙刃棍", "cat": "獵人小屋", "subcat": "鐵頭棍", "recipe": {"METALBAR": 12, "LEATHER": 20}},
    # 自然法杖
    {"id": "MAIN_NATURESTAFF", "name": "自然法杖", "cat": "獵人小屋", "subcat": "自然法杖", "recipe": {"PLANKS": 16, "CLOTH": 8}},
    {"id": "2H_NATURESTAFF", "name": "自然長杖", "cat": "獵人小屋", "subcat": "自然法杖", "recipe": {"PLANKS": 20, "CLOTH": 12}},
    {"id": "2H_WILDSTAFF", "name": "荒野法杖", "cat": "獵人小屋", "subcat": "自然法杖", "recipe": {"PLANKS": 20, "CLOTH": 12}},
    # 皮甲防具 (各部位獨立星盤大師與單品專精)
    {"id": "HEAD_LEATHER_SET1", "name": "傭兵兜帽", "cat": "獵人小屋", "subcat": "皮甲兜帽", "recipe": {"LEATHER": 8}},
    {"id": "HEAD_LEATHER_SET2", "name": "獵人兜帽", "cat": "獵人小屋", "subcat": "皮甲兜帽", "recipe": {"LEATHER": 8}},
    {"id": "HEAD_LEATHER_SET3", "name": "刺客兜帽", "cat": "獵人小屋", "subcat": "皮甲兜帽", "recipe": {"LEATHER": 8}},
    {"id": "ARMOR_LEATHER_SET1", "name": "傭兵外套", "cat": "獵人小屋", "subcat": "皮外套", "recipe": {"LEATHER": 16}},
    {"id": "ARMOR_LEATHER_SET2", "name": "獵人外套", "cat": "獵人小屋", "subcat": "皮外套", "recipe": {"LEATHER": 16}},
    {"id": "ARMOR_LEATHER_SET3", "name": "刺客外套", "cat": "獵人小屋", "subcat": "皮外套", "recipe": {"LEATHER": 16}},
    {"id": "SHOES_LEATHER_SET1", "name": "傭兵鞋子", "cat": "獵人小屋", "subcat": "皮鞋", "recipe": {"LEATHER": 8}},
    {"id": "SHOES_LEATHER_SET2", "name": "獵人鞋子", "cat": "獵人小屋", "subcat": "皮鞋", "recipe": {"LEATHER": 8}},
    {"id": "SHOES_LEATHER_SET3", "name": "刺客鞋子", "cat": "獵人小屋", "subcat": "皮鞋", "recipe": {"LEATHER": 8}},
    # 副手
    {"id": "OFF_TORCH", "name": "火炬", "cat": "獵人小屋", "subcat": "副手", "recipe": {"PLANKS": 4, "CLOTH": 4}},

    # ================== 🔮 法師之塔 (Mage's Tower) ==================
    # 火焰法杖
    {"id": "MAIN_FIRESTAFF", "name": "火焰法杖", "cat": "法師之塔", "subcat": "火焰法杖", "recipe": {"PLANKS": 16, "METALBAR": 8}},
    {"id": "2H_FIRESTAFF", "name": "火焰長杖", "cat": "法師之塔", "subcat": "火焰法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}},
    {"id": "2H_INFERNOSTAFF", "name": "地獄法杖", "cat": "法師之塔", "subcat": "火焰法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}},
    # 神聖法杖
    {"id": "MAIN_HOLYSTAFF", "name": "神聖法杖", "cat": "法師之塔", "subcat": "神聖法杖", "recipe": {"PLANKS": 16, "CLOTH": 8}},
    {"id": "2H_HOLYSTAFF", "name": "神聖長杖", "cat": "法師之塔", "subcat": "神聖法杖", "recipe": {"PLANKS": 20, "CLOTH": 12}},
    {"id": "2H_DIVINESTAFF", "name": "神性法杖", "cat": "法師之塔", "subcat": "神聖法杖", "recipe": {"PLANKS": 20, "CLOTH": 12}},
    # 祕術法杖
    {"id": "MAIN_ARCANESTAFF", "name": "祕術法杖", "cat": "法師之塔", "subcat": "祕術法杖", "recipe": {"PLANKS": 16, "METALBAR": 8}},
    {"id": "2H_ARCANESTAFF", "name": "祕術長杖", "cat": "法師之塔", "subcat": "祕術法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}},
    {"id": "2H_ENIGMATICSTAFF", "name": "謎團法杖", "cat": "法師之塔", "subcat": "祕術法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}},
    # 寒冰法杖
    {"id": "MAIN_FROSTSTAFF", "name": "寒冰法杖", "cat": "法師之塔", "subcat": "寒冰法杖", "recipe": {"PLANKS": 16, "METALBAR": 8}},
    {"id": "2H_FROSTSTAFF", "name": "寒冰長杖", "cat": "法師之塔", "subcat": "寒冰法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}},
    {"id": "2H_GLACIALSTAFF", "name": "冰川法杖", "cat": "法師之塔", "subcat": "寒冰法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}},
    # 詛咒法杖
    {"id": "MAIN_CURSEDSTAFF", "name": "詛咒法杖", "cat": "法師之塔", "subcat": "詛咒法杖", "recipe": {"PLANKS": 16, "METALBAR": 8}},
    {"id": "2H_CURSEDSTAFF", "name": "詛咒長杖", "cat": "法師之塔", "subcat": "詛咒法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}},
    {"id": "2H_DEMONICSTAFF", "name": "惡魔法杖", "cat": "法師之塔", "subcat": "詛咒法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}},
    # 布甲防具 (各部位獨立星盤大師與單品專精)
    {"id": "HEAD_CLOTH_SET1", "name": "學者風帽", "cat": "法師之塔", "subcat": "布甲風帽", "recipe": {"CLOTH": 8}},
    {"id": "HEAD_CLOTH_SET2", "name": "牧師風帽", "cat": "法師之塔", "subcat": "布甲風帽", "recipe": {"CLOTH": 8}},
    {"id": "HEAD_CLOTH_SET3", "name": "法師風帽", "cat": "法師之塔", "subcat": "布甲風帽", "recipe": {"CLOTH": 8}},
    {"id": "ARMOR_CLOTH_SET1", "name": "學者長袍", "cat": "法師之塔", "subcat": "布長袍", "recipe": {"CLOTH": 16}},
    {"id": "ARMOR_CLOTH_SET2", "name": "牧師長袍", "cat": "法師之塔", "subcat": "布長袍", "recipe": {"CLOTH": 16}},
    {"id": "ARMOR_CLOTH_SET3", "name": "法師長袍", "cat": "法師之塔", "subcat": "布長袍", "recipe": {"CLOTH": 16}},
    {"id": "SHOES_CLOTH_SET1", "name": "學者便鞋", "cat": "法師之塔", "subcat": "布便鞋", "recipe": {"CLOTH": 8}},
    {"id": "SHOES_CLOTH_SET2", "name": "牧師便鞋", "cat": "法師之塔", "subcat": "布便鞋", "recipe": {"CLOTH": 8}},
    {"id": "SHOES_CLOTH_SET3", "name": "法師便鞋", "cat": "法師之塔", "subcat": "布便鞋", "recipe": {"CLOTH": 8}},
    # 副手
    {"id": "OFF_BOOK", "name": "咒法之書", "cat": "法師之塔", "subcat": "副手", "recipe": {"CLOTH": 4, "LEATHER": 4}},

    # ================== ⚔️ 戰士鐵匠鋪 (Warrior's Forge) ==================
    # 劍
    {"id": "MAIN_SWORD", "name": "闊劍", "cat": "戰士鐵匠鋪", "subcat": "劍", "recipe": {"METALBAR": 16, "LEATHER": 8}},
    {"id": "2H_CLAYMORE", "name": "闊刃大劍", "cat": "戰士鐵匠鋪", "subcat": "劍", "recipe": {"METALBAR": 20, "LEATHER": 12}},
    {"id": "2H_DUALSWORD", "name": "雙劍", "cat": "戰士鐵匠鋪", "subcat": "劍", "recipe": {"METALBAR": 20, "LEATHER": 12}},
    # 斧
    {"id": "MAIN_AXE", "name": "戰斧", "cat": "戰士鐵匠鋪", "subcat": "斧", "recipe": {"PLANKS": 8, "METALBAR": 16}},
    {"id": "2H_AXE", "name": "大斧", "cat": "戰士鐵匠鋪", "subcat": "斧", "recipe": {"PLANKS": 12, "METALBAR": 20}},
    {"id": "2H_HALBERD", "name": "長柄斧", "cat": "戰士鐵匠鋪", "subcat": "斧", "recipe": {"PLANKS": 20, "METALBAR": 12}},
    # 鎚
    {"id": "MAIN_HAMMER", "name": "戰鎚", "cat": "戰士鐵匠鋪", "subcat": "鎚", "recipe": {"METALBAR": 24}},
    {"id": "2H_POLEHAMMER", "name": "長柄鎚", "cat": "戰士鐵匠鋪", "subcat": "鎚", "recipe": {"METALBAR": 20, "CLOTH": 12}},
    {"id": "2H_HAMMER", "name": "大鎚", "cat": "戰士鐵匠鋪", "subcat": "鎚", "recipe": {"METALBAR": 20, "CLOTH": 12}},
    # 釘頭槌
    {"id": "MAIN_MACE", "name": "錘矛", "cat": "戰士鐵匠鋪", "subcat": "錘矛", "recipe": {"METALBAR": 16, "CLOTH": 8}},
    {"id": "2H_MACE", "name": "重型錘矛", "cat": "戰士鐵匠鋪", "subcat": "錘矛", "recipe": {"METALBAR": 20, "CLOTH": 12}},
    {"id": "2H_FLAIL", "name": "連枷/晨星", "cat": "戰士鐵匠鋪", "subcat": "錘矛", "recipe": {"METALBAR": 20, "CLOTH": 12}},
    # 十字弓
    {"id": "MAIN_1HCROSSBOW", "name": "輕型十字弓", "cat": "戰士鐵匠鋪", "subcat": "十字弓", "recipe": {"PLANKS": 16, "METALBAR": 8}},
    {"id": "2H_CROSSBOW", "name": "十字弓", "cat": "戰士鐵匠鋪", "subcat": "十字弓", "recipe": {"PLANKS": 20, "METALBAR": 12}},
    {"id": "2H_CROSSBOWLARGE", "name": "重型十字弓", "cat": "戰士鐵匠鋪", "subcat": "十字弓", "recipe": {"PLANKS": 20, "METALBAR": 12}},
    # 拳套 / 戰拳
    {"id": "2H_KNUCKLES_SET1", "name": "格鬥家手套", "cat": "戰士鐵匠鋪", "subcat": "戰拳", "recipe": {"METALBAR": 12, "LEATHER": 20}},
    {"id": "2H_KNUCKLES_SET2", "name": "戰鬥手套", "cat": "戰士鐵匠鋪", "subcat": "戰拳", "recipe": {"METALBAR": 12, "LEATHER": 20}},
    {"id": "2H_KNUCKLES_SET3", "name": "刺刃手套", "cat": "戰士鐵匠鋪", "subcat": "戰拳", "recipe": {"METALBAR": 12, "LEATHER": 20}},
    # 板甲防具 (各部位獨立星盤大師與單品專精)
    {"id": "HEAD_PLATE_SET1", "name": "士兵頭盔", "cat": "戰士鐵匠鋪", "subcat": "板甲頭盔", "recipe": {"METALBAR": 8}},
    {"id": "HEAD_PLATE_SET2", "name": "騎士頭盔", "cat": "戰士鐵匠鋪", "subcat": "板甲頭盔", "recipe": {"METALBAR": 8}},
    {"id": "HEAD_PLATE_SET3", "name": "守護者頭盔", "cat": "戰士鐵匠鋪", "subcat": "板甲頭盔", "recipe": {"METALBAR": 8}},
    {"id": "ARMOR_PLATE_SET1", "name": "士兵護甲", "cat": "戰士鐵匠鋪", "subcat": "板甲護甲", "recipe": {"METALBAR": 16}},
    {"id": "ARMOR_PLATE_SET2", "name": "騎士護甲", "cat": "戰士鐵匠鋪", "subcat": "板甲護甲", "recipe": {"METALBAR": 16}},
    {"id": "ARMOR_PLATE_SET3", "name": "守護者護甲", "cat": "戰士鐵匠鋪", "subcat": "板甲護甲", "recipe": {"METALBAR": 16}},
    {"id": "SHOES_PLATE_SET1", "name": "士兵長靴", "cat": "戰士鐵匠鋪", "subcat": "板甲長靴", "recipe": {"METALBAR": 8}},
    {"id": "SHOES_PLATE_SET2", "name": "騎士長靴", "cat": "戰士鐵匠鋪", "subcat": "板甲長靴", "recipe": {"METALBAR": 8}},
    {"id": "SHOES_PLATE_SET3", "name": "守護者長靴", "cat": "戰士鐵匠鋪", "subcat": "板甲長靴", "recipe": {"METALBAR": 8}},
    # 副手
    {"id": "OFF_SHIELD", "name": "盾牌", "cat": "戰士鐵匠鋪", "subcat": "副手", "recipe": {"PLANKS": 4, "METALBAR": 4}},

    # ================== 🎒 工匠 / 冒險者配件 (Toolmaker / Accessories) ==================
    {"id": "BAG", "name": "背包", "cat": "工匠", "subcat": "背包", "recipe": {"CLOTH": 8, "LEATHER": 8}},
    {"id": "CAPE", "name": "披風", "cat": "工匠", "subcat": "披風", "recipe": {"CLOTH": 4, "LEATHER": 4}},
]

# 三階常規神器裝備定義 (84 項：符文 Rune / 魂石 Soul / 遺跡 Relic 全系列武器、防具與副手)
ARTIFACT_EQUIPMENT_DEFINITIONS = [
    # ================== ✨ 獵人小屋 三階神器裝備 ==================
    {"id": "OFF_HORN_KEEPER", "name": "喚霧者", "cat": "獵人小屋", "subcat": "副手", "recipe": {"PLANKS": 4, "CLOTH": 4}, "is_artifact": True, "artifact_id": "ARTEFACT_OFF_HORN_KEEPER", "artifact_name": "符文號角", "artifact_tier": "rune"},
    {"id": "OFF_JESTERCANE_HELL", "name": "睨視手杖", "cat": "獵人小屋", "subcat": "副手", "recipe": {"PLANKS": 4, "CLOTH": 4}, "is_artifact": True, "artifact_id": "ARTEFACT_OFF_JESTERCANE_HELL", "artifact_name": "地獄手柄", "artifact_tier": "soul"},
    {"id": "OFF_LAMP_UNDEAD", "name": "地窖燭光", "cat": "獵人小屋", "subcat": "副手", "recipe": {"PLANKS": 4, "CLOTH": 4}, "is_artifact": True, "artifact_id": "ARTEFACT_OFF_LAMP_UNDEAD", "artifact_name": "驚魂蠟燭", "artifact_tier": "relic"},
    {"id": "MAIN_RAPIER_MORGANA", "name": "血刃", "cat": "獵人小屋", "subcat": "匕首", "recipe": {"METALBAR": 16, "LEATHER": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_RAPIER_MORGANA", "artifact_name": "硬化柔刃", "artifact_tier": "rune"},
    {"id": "MAIN_DAGGER_HELL", "name": "惡魔之牙", "cat": "獵人小屋", "subcat": "匕首", "recipe": {"METALBAR": 12, "LEATHER": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_DAGGER_HELL", "artifact_name": "破碎惡魔之牙", "artifact_tier": "soul"},
    {"id": "2H_DUALSICKLE_UNDEAD", "name": "賜死者", "cat": "獵人小屋", "subcat": "匕首", "recipe": {"METALBAR": 16, "LEATHER": 16}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_DUALSICKLE_UNDEAD", "artifact_name": "驚魂碎刃", "artifact_tier": "relic"},
    {"id": "2H_LONGBOW_UNDEAD", "name": "低語之弓", "cat": "獵人小屋", "subcat": "弓箭", "recipe": {"PLANKS": 32}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_LONGBOW_UNDEAD", "artifact_name": "驚魂箭矢", "artifact_tier": "rune"},
    {"id": "2H_BOW_HELL", "name": "哀嘯之弓", "cat": "獵人小屋", "subcat": "弓箭", "recipe": {"PLANKS": 32}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_BOW_HELL", "artifact_name": "惡魔箭鏃", "artifact_tier": "soul"},
    {"id": "2H_BOW_KEEPER", "name": "巴頓之弓", "cat": "獵人小屋", "subcat": "弓箭", "recipe": {"PLANKS": 32}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_BOW_KEEPER", "artifact_name": "雕飾白骨", "artifact_tier": "relic"},
    {"id": "ARMOR_LEATHER_MORGANA", "name": "潛行者外套", "cat": "獵人小屋", "subcat": "皮外套", "recipe": {"LEATHER": 16}, "is_artifact": True, "artifact_id": "ARTEFACT_ARMOR_LEATHER_MORGANA", "artifact_name": "注魔皮革襯裡", "artifact_tier": "rune"},
    {"id": "ARMOR_LEATHER_HELL", "name": "惡棍外套", "cat": "獵人小屋", "subcat": "皮外套", "recipe": {"LEATHER": 16}, "is_artifact": True, "artifact_id": "ARTEFACT_ARMOR_LEATHER_HELL", "artifact_name": "潛魔皮革", "artifact_tier": "soul"},
    {"id": "ARMOR_LEATHER_UNDEAD", "name": "幽魂外套", "cat": "獵人小屋", "subcat": "皮外套", "recipe": {"LEATHER": 16}, "is_artifact": True, "artifact_id": "ARTEFACT_ARMOR_LEATHER_UNDEAD", "artifact_name": "驚魂皮革", "artifact_tier": "relic"},
    {"id": "HEAD_LEATHER_MORGANA", "name": "潛行者兜帽", "cat": "獵人小屋", "subcat": "皮甲兜帽", "recipe": {"LEATHER": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_HEAD_LEATHER_MORGANA", "artifact_name": "注魔面甲", "artifact_tier": "rune"},
    {"id": "HEAD_LEATHER_HELL", "name": "惡棍兜帽", "cat": "獵人小屋", "subcat": "皮甲兜帽", "recipe": {"LEATHER": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_HEAD_LEATHER_HELL", "artifact_name": "潛魔襯墊", "artifact_tier": "soul"},
    {"id": "HEAD_LEATHER_UNDEAD", "name": "幽魂兜帽", "cat": "獵人小屋", "subcat": "皮甲兜帽", "recipe": {"LEATHER": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_HEAD_LEATHER_UNDEAD", "artifact_name": "驚魂面甲", "artifact_tier": "relic"},
    {"id": "SHOES_LEATHER_MORGANA", "name": "潛行者鞋子", "cat": "獵人小屋", "subcat": "皮鞋", "recipe": {"LEATHER": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_SHOES_LEATHER_MORGANA", "artifact_name": "注魔鞋底", "artifact_tier": "rune"},
    {"id": "SHOES_LEATHER_HELL", "name": "惡棍鞋子", "cat": "獵人小屋", "subcat": "皮鞋", "recipe": {"LEATHER": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_SHOES_LEATHER_HELL", "artifact_name": "潛魔綁帶", "artifact_tier": "soul"},
    {"id": "SHOES_LEATHER_UNDEAD", "name": "幽魂鞋子", "cat": "獵人小屋", "subcat": "皮鞋", "recipe": {"LEATHER": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_SHOES_LEATHER_UNDEAD", "artifact_name": "驚魂綁帶", "artifact_tier": "relic"},
    {"id": "MAIN_NATURESTAFF_KEEPER", "name": "德魯伊法杖", "cat": "獵人小屋", "subcat": "自然法杖", "recipe": {"PLANKS": 16, "CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_NATURESTAFF_KEEPER", "artifact_name": "德魯伊碑文", "artifact_tier": "rune"},
    {"id": "2H_NATURESTAFF_HELL", "name": "瘟疫法杖", "cat": "獵人小屋", "subcat": "自然法杖", "recipe": {"PLANKS": 20, "CLOTH": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_NATURESTAFF_HELL", "artifact_name": "瘟疫象徵", "artifact_tier": "soul"},
    {"id": "2H_NATURESTAFF_KEEPER", "name": "災禍法杖", "cat": "獵人小屋", "subcat": "自然法杖", "recipe": {"PLANKS": 20, "CLOTH": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_NATURESTAFF_KEEPER", "artifact_name": "防腐原木", "artifact_tier": "relic"},
    {"id": "2H_COMBATSTAFF_MORGANA", "name": "黑僧棍", "cat": "獵人小屋", "subcat": "鐵頭棍", "recipe": {"METALBAR": 12, "LEATHER": 20}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_COMBATSTAFF_MORGANA", "artifact_name": "摩根娜強化槍首", "artifact_tier": "rune"},
    {"id": "2H_TWINSCYTHE_HELL", "name": "靈魂之鐮", "cat": "獵人小屋", "subcat": "鐵頭棍", "recipe": {"METALBAR": 12, "LEATHER": 20}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_TWINSCYTHE_HELL", "artifact_name": "地獄雙鐮刃", "artifact_tier": "soul"},
    {"id": "2H_ROCKSTAFF_KEEPER", "name": "平衡棍", "cat": "獵人小屋", "subcat": "鐵頭棍", "recipe": {"METALBAR": 12, "LEATHER": 20}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_ROCKSTAFF_KEEPER", "artifact_name": "防腐原石", "artifact_tier": "relic"},
    {"id": "MAIN_SPEAR_KEEPER", "name": "蒼鷺長矛", "cat": "獵人小屋", "subcat": "長矛", "recipe": {"PLANKS": 16, "METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_SPEAR_KEEPER", "artifact_name": "看守者矛首", "artifact_tier": "rune"},
    {"id": "2H_HARPOON_HELL", "name": "獵魂者", "cat": "獵人小屋", "subcat": "長矛", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_HARPOON_HELL", "artifact_name": "煉獄叉槍首", "artifact_tier": "soul"},
    {"id": "2H_TRIDENT_UNDEAD", "name": "三叉戟", "cat": "獵人小屋", "subcat": "長矛", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_TRIDENT_UNDEAD", "artifact_name": "詛咒戟刃", "artifact_tier": "relic"},
    # ================== ✨ 法師之塔 三階神器裝備 ==================
    {"id": "OFF_ORB_MORGANA", "name": "祕密之眼", "cat": "法師之塔", "subcat": "副手", "recipe": {"CLOTH": 4, "LEATHER": 4}, "is_artifact": True, "artifact_id": "ARTEFACT_OFF_ORB_MORGANA", "artifact_name": "迷惑水晶", "artifact_tier": "rune"},
    {"id": "OFF_DEMONSKULL_HELL", "name": "怨靈", "cat": "法師之塔", "subcat": "副手", "recipe": {"CLOTH": 4, "LEATHER": 4}, "is_artifact": True, "artifact_id": "ARTEFACT_OFF_DEMONSKULL_HELL", "artifact_name": "惡魔顎骨", "artifact_tier": "soul"},
    {"id": "OFF_TOTEM_KEEPER", "name": "祭祀環", "cat": "法師之塔", "subcat": "副手", "recipe": {"CLOTH": 4, "LEATHER": 4}, "is_artifact": True, "artifact_id": "ARTEFACT_OFF_TOTEM_KEEPER", "artifact_name": "烙印石環", "artifact_tier": "relic"},
    {"id": "MAIN_FROSTSTAFF_KEEPER", "name": "白霜法杖", "cat": "法師之塔", "subcat": "寒冰法杖", "recipe": {"PLANKS": 16, "METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_FROSTSTAFF_KEEPER", "artifact_name": "白霜寶珠", "artifact_tier": "rune"},
    {"id": "2H_ICEGAUNTLETS_HELL", "name": "冰柱法杖", "cat": "法師之塔", "subcat": "寒冰法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_ICEGAUNTLETS_HELL", "artifact_name": "冰柱寶珠", "artifact_tier": "soul"},
    {"id": "2H_ICECRYSTAL_UNDEAD", "name": "永凍稜鏡", "cat": "法師之塔", "subcat": "寒冰法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_ICECRYSTAL_UNDEAD", "artifact_name": "詛咒永凍水晶", "artifact_tier": "relic"},
    {"id": "SHOES_CLOTH_KEEPER", "name": "德魯伊便鞋", "cat": "法師之塔", "subcat": "布便鞋", "recipe": {"CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_SHOES_CLOTH_KEEPER", "artifact_name": "德魯伊綁帶", "artifact_tier": "rune"},
    {"id": "SHOES_CLOTH_HELL", "name": "邪魔便鞋", "cat": "法師之塔", "subcat": "布便鞋", "recipe": {"CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_SHOES_CLOTH_HELL", "artifact_name": "煉獄布質綁帶", "artifact_tier": "soul"},
    {"id": "SHOES_CLOTH_MORGANA", "name": "邪教徒便鞋", "cat": "法師之塔", "subcat": "布便鞋", "recipe": {"CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_SHOES_CLOTH_MORGANA", "artifact_name": "迷惑綁帶", "artifact_tier": "relic"},
    {"id": "HEAD_CLOTH_KEEPER", "name": "德魯伊風帽", "cat": "法師之塔", "subcat": "布甲風帽", "recipe": {"CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_HEAD_CLOTH_KEEPER", "artifact_name": "德魯伊防腐鳥喙", "artifact_tier": "rune"},
    {"id": "HEAD_CLOTH_HELL", "name": "邪魔風帽", "cat": "法師之塔", "subcat": "布甲風帽", "recipe": {"CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_HEAD_CLOTH_HELL", "artifact_name": "煉獄布質面甲", "artifact_tier": "soul"},
    {"id": "HEAD_CLOTH_MORGANA", "name": "邪教徒風帽", "cat": "法師之塔", "subcat": "布甲風帽", "recipe": {"CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_HEAD_CLOTH_MORGANA", "artifact_name": "迷惑襯墊", "artifact_tier": "relic"},
    {"id": "ARMOR_CLOTH_KEEPER", "name": "德魯伊長袍", "cat": "法師之塔", "subcat": "布長袍", "recipe": {"CLOTH": 16}, "is_artifact": True, "artifact_id": "ARTEFACT_ARMOR_CLOTH_KEEPER", "artifact_name": "德魯伊羽毛", "artifact_tier": "rune"},
    {"id": "ARMOR_CLOTH_HELL", "name": "邪魔長袍", "cat": "法師之塔", "subcat": "布長袍", "recipe": {"CLOTH": 16}, "is_artifact": True, "artifact_id": "ARTEFACT_ARMOR_CLOTH_HELL", "artifact_name": "煉獄布質襯裡", "artifact_tier": "soul"},
    {"id": "ARMOR_CLOTH_MORGANA", "name": "邪教徒長袍", "cat": "法師之塔", "subcat": "布長袍", "recipe": {"CLOTH": 16}, "is_artifact": True, "artifact_id": "ARTEFACT_ARMOR_CLOTH_MORGANA", "artifact_name": "迷惑護身符", "artifact_tier": "relic"},
    {"id": "MAIN_FIRESTAFF_KEEPER", "name": "野火法杖", "cat": "法師之塔", "subcat": "火焰法杖", "recipe": {"PLANKS": 16, "METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_FIRESTAFF_KEEPER", "artifact_name": "野火寶珠", "artifact_tier": "rune"},
    {"id": "2H_FIRESTAFF_HELL", "name": "炎火石法杖", "cat": "法師之塔", "subcat": "火焰法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_FIRESTAFF_HELL", "artifact_name": "燃燒寶珠", "artifact_tier": "soul"},
    {"id": "2H_INFERNOSTAFF_MORGANA", "name": "灼燒法杖", "cat": "法師之塔", "subcat": "火焰法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_INFERNOSTAFF_MORGANA", "artifact_name": "不潔之環", "artifact_tier": "relic"},
    {"id": "MAIN_ARCANESTAFF_UNDEAD", "name": "巫術法杖", "cat": "法師之塔", "subcat": "祕術法杖", "recipe": {"PLANKS": 16, "METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_ARCANESTAFF_UNDEAD", "artifact_name": "失落祕術水晶", "artifact_tier": "rune"},
    {"id": "2H_ARCANESTAFF_HELL", "name": "奧祕法杖", "cat": "法師之塔", "subcat": "祕術法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_ARCANESTAFF_HELL", "artifact_name": "奧祕寶珠", "artifact_tier": "soul"},
    {"id": "2H_ENIGMATICORB_MORGANA", "name": "惡毒軌跡", "cat": "法師之塔", "subcat": "祕術法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_ENIGMATICORB_MORGANA", "artifact_name": "癲狂觸媒", "artifact_tier": "relic"},
    {"id": "MAIN_HOLYSTAFF_MORGANA", "name": "生命之觸法杖", "cat": "法師之塔", "subcat": "神聖法杖", "recipe": {"PLANKS": 16, "CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_HOLYSTAFF_MORGANA", "artifact_name": "癲狂之環", "artifact_tier": "rune"},
    {"id": "2H_HOLYSTAFF_HELL", "name": "墮落法杖", "cat": "法師之塔", "subcat": "神聖法杖", "recipe": {"PLANKS": 20, "CLOTH": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_HOLYSTAFF_HELL", "artifact_name": "煉獄卷軸", "artifact_tier": "soul"},
    {"id": "2H_HOLYSTAFF_UNDEAD", "name": "贖罪法杖", "cat": "法師之塔", "subcat": "神聖法杖", "recipe": {"PLANKS": 20, "CLOTH": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_HOLYSTAFF_UNDEAD", "artifact_name": "驚魂之環", "artifact_tier": "relic"},
    {"id": "MAIN_CURSEDSTAFF_UNDEAD", "name": "命咒法杖", "cat": "法師之塔", "subcat": "詛咒法杖", "recipe": {"PLANKS": 16, "METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_CURSEDSTAFF_UNDEAD", "artifact_name": "失落詛咒水晶", "artifact_tier": "rune"},
    {"id": "2H_SKULLORB_HELL", "name": "詛咒頭骨", "cat": "法師之塔", "subcat": "詛咒法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_SKULLORB_HELL", "artifact_name": "詛咒顎骨", "artifact_tier": "soul"},
    {"id": "2H_CURSEDSTAFF_MORGANA", "name": "天譴法杖", "cat": "法師之塔", "subcat": "詛咒法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_CURSEDSTAFF_MORGANA", "artifact_name": "血鑄觸媒", "artifact_tier": "relic"},
    # ================== ✨ 戰士鐵匠鋪 三階神器裝備 ==================
    {"id": "OFF_TOWERSHIELD_UNDEAD", "name": "石棺之盾", "cat": "戰士鐵匠鋪", "subcat": "副手", "recipe": {"PLANKS": 4, "METALBAR": 4}, "is_artifact": True, "artifact_id": "ARTEFACT_OFF_TOWERSHIELD_UNDEAD", "artifact_name": "古代盾牌骨架", "artifact_tier": "rune"},
    {"id": "OFF_SHIELD_HELL", "name": "懦弱盾牌", "cat": "戰士鐵匠鋪", "subcat": "副手", "recipe": {"PLANKS": 4, "METALBAR": 4}, "is_artifact": True, "artifact_id": "ARTEFACT_OFF_SHIELD_HELL", "artifact_name": "煉獄盾牌骨架", "artifact_tier": "soul"},
    {"id": "OFF_SPIKEDSHIELD_MORGANA", "name": "破面者", "cat": "戰士鐵匠鋪", "subcat": "副手", "recipe": {"PLANKS": 4, "METALBAR": 4}, "is_artifact": True, "artifact_id": "ARTEFACT_OFF_SPIKEDSHIELD_MORGANA", "artifact_name": "血鑄尖刺", "artifact_tier": "relic"},
    {"id": "MAIN_SCIMITAR_MORGANA", "name": "王者之劍", "cat": "戰士鐵匠鋪", "subcat": "劍", "recipe": {"METALBAR": 16, "LEATHER": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_SCIMITAR_MORGANA", "artifact_name": "血鑄之刃", "artifact_tier": "rune"},
    {"id": "2H_CLEAVER_HELL", "name": "斷水劍", "cat": "戰士鐵匠鋪", "subcat": "劍", "recipe": {"METALBAR": 20, "LEATHER": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_CLEAVER_HELL", "artifact_name": "惡魔之刃", "artifact_tier": "soul"},
    {"id": "2H_DUALSCIMITAR_UNDEAD", "name": "雙刀", "cat": "戰士鐵匠鋪", "subcat": "劍", "recipe": {"METALBAR": 20, "LEATHER": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_DUALSCIMITAR_UNDEAD", "artifact_name": "詛咒碎刃", "artifact_tier": "relic"},
    {"id": "2H_REPEATINGCROSSBOW_UNDEAD", "name": "哀泣複誦者", "cat": "戰士鐵匠鋪", "subcat": "十字弓", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_REPEATINGCROSSBOW_UNDEAD", "artifact_name": "十字弓遺失零件", "artifact_tier": "rune"},
    {"id": "2H_DUALCROSSBOW_HELL", "name": "電光施放者", "cat": "戰士鐵匠鋪", "subcat": "十字弓", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_DUALCROSSBOW_HELL", "artifact_name": "地獄弩箭", "artifact_tier": "soul"},
    {"id": "2H_CROSSBOWLARGE_MORGANA", "name": "圍城之弓", "cat": "戰士鐵匠鋪", "subcat": "十字弓", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_CROSSBOWLARGE_MORGANA", "artifact_name": "迷惑弩箭", "artifact_tier": "relic"},
    {"id": "2H_KNUCKLES_KEEPER", "name": "巨熊拳套", "cat": "戰士鐵匠鋪", "subcat": "戰拳", "recipe": {"METALBAR": 12, "LEATHER": 20}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_KNUCKLES_KEEPER", "artifact_name": "巨熊守衛遺骸", "artifact_tier": "rune"},
    {"id": "2H_KNUCKLES_HELL", "name": "地獄火之手", "cat": "戰士鐵匠鋪", "subcat": "戰拳", "recipe": {"METALBAR": 12, "LEATHER": 20}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_KNUCKLES_HELL", "artifact_name": "惡魔斷角", "artifact_tier": "soul"},
    {"id": "2H_KNUCKLES_MORGANA", "name": "鴉擊皮帶手套", "cat": "戰士鐵匠鋪", "subcat": "戰拳", "recipe": {"METALBAR": 12, "LEATHER": 20}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_KNUCKLES_MORGANA", "artifact_name": "變形暗鴉金屬護甲", "artifact_tier": "relic"},
    {"id": "2H_HALBERD_MORGANA", "name": "喚腐者", "cat": "戰士鐵匠鋪", "subcat": "斧", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_HALBERD_MORGANA", "artifact_name": "摩根娜斧槍首", "artifact_tier": "rune"},
    {"id": "2H_SCYTHE_HELL", "name": "煉獄鐮刀", "cat": "戰士鐵匠鋪", "subcat": "斧", "recipe": {"PLANKS": 12, "METALBAR": 20}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_SCYTHE_HELL", "artifact_name": "地獄鐮刃", "artifact_tier": "soul"},
    {"id": "2H_DUALAXE_KEEPER", "name": "熊爪", "cat": "戰士鐵匠鋪", "subcat": "斧", "recipe": {"PLANKS": 12, "METALBAR": 20}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_DUALAXE_KEEPER", "artifact_name": "看守者斧首", "artifact_tier": "relic"},
    {"id": "ARMOR_PLATE_UNDEAD", "name": "守墓者護甲", "cat": "戰士鐵匠鋪", "subcat": "板甲護甲", "recipe": {"METALBAR": 16}, "is_artifact": True, "artifact_id": "ARTEFACT_ARMOR_PLATE_UNDEAD", "artifact_name": "古代環鏈", "artifact_tier": "rune"},
    {"id": "ARMOR_PLATE_HELL", "name": "惡魔護甲", "cat": "戰士鐵匠鋪", "subcat": "板甲護甲", "recipe": {"METALBAR": 16}, "is_artifact": True, "artifact_id": "ARTEFACT_ARMOR_PLATE_HELL", "artifact_name": "惡魔金屬護甲", "artifact_tier": "soul"},
    {"id": "ARMOR_PLATE_KEEPER", "name": "審判者護甲", "cat": "戰士鐵匠鋪", "subcat": "板甲護甲", "recipe": {"METALBAR": 16}, "is_artifact": True, "artifact_id": "ARTEFACT_ARMOR_PLATE_KEEPER", "artifact_name": "防腐皮草", "artifact_tier": "relic"},
    {"id": "SHOES_PLATE_UNDEAD", "name": "守墓者長靴", "cat": "戰士鐵匠鋪", "subcat": "板甲長靴", "recipe": {"METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_SHOES_PLATE_UNDEAD", "artifact_name": "古代綁帶", "artifact_tier": "rune"},
    {"id": "SHOES_PLATE_HELL", "name": "惡魔長靴", "cat": "戰士鐵匠鋪", "subcat": "板甲長靴", "recipe": {"METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_SHOES_PLATE_HELL", "artifact_name": "惡魔內襯", "artifact_tier": "soul"},
    {"id": "SHOES_PLATE_KEEPER", "name": "審判者長靴", "cat": "戰士鐵匠鋪", "subcat": "板甲長靴", "recipe": {"METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_SHOES_PLATE_KEEPER", "artifact_name": "烙印綁帶", "artifact_tier": "relic"},
    {"id": "HEAD_PLATE_UNDEAD", "name": "守墓者頭盔", "cat": "戰士鐵匠鋪", "subcat": "板甲頭盔", "recipe": {"METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_HEAD_PLATE_UNDEAD", "artifact_name": "古代襯墊", "artifact_tier": "rune"},
    {"id": "HEAD_PLATE_HELL", "name": "惡魔頭盔", "cat": "戰士鐵匠鋪", "subcat": "板甲頭盔", "recipe": {"METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_HEAD_PLATE_HELL", "artifact_name": "惡魔殘片", "artifact_tier": "soul"},
    {"id": "HEAD_PLATE_KEEPER", "name": "審判者頭盔", "cat": "戰士鐵匠鋪", "subcat": "板甲頭盔", "recipe": {"METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_HEAD_PLATE_KEEPER", "artifact_name": "刻顱襯墊", "artifact_tier": "relic"},
    {"id": "MAIN_ROCKMACE_KEEPER", "name": "基岩錘矛", "cat": "戰士鐵匠鋪", "subcat": "錘矛", "recipe": {"METALBAR": 16, "CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_ROCKMACE_KEEPER", "artifact_name": "符文原石", "artifact_tier": "rune"},
    {"id": "MAIN_MACE_HELL", "name": "夢魘錘矛", "cat": "戰士鐵匠鋪", "subcat": "錘矛", "recipe": {"METALBAR": 16, "CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_MACE_HELL", "artifact_name": "煉獄錘矛首", "artifact_tier": "soul"},
    {"id": "2H_MACE_MORGANA", "name": "卡姆蘭錘矛", "cat": "戰士鐵匠鋪", "subcat": "錘矛", "recipe": {"METALBAR": 20, "CLOTH": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_MACE_MORGANA", "artifact_name": "注魔錘矛首", "artifact_tier": "relic"},
    {"id": "2H_HAMMER_UNDEAD", "name": "墓鎚", "cat": "戰士鐵匠鋪", "subcat": "鎚", "recipe": {"METALBAR": 20, "CLOTH": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_HAMMER_UNDEAD", "artifact_name": "古代鎚首", "artifact_tier": "rune"},
    {"id": "2H_DUALHAMMER_HELL", "name": "鍛造鎚", "cat": "戰士鐵匠鋪", "subcat": "鎚", "recipe": {"METALBAR": 20, "CLOTH": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_DUALHAMMER_HELL", "artifact_name": "地獄鎚首", "artifact_tier": "soul"},
    {"id": "2H_RAM_KEEPER", "name": "守林者", "cat": "戰士鐵匠鋪", "subcat": "鎚", "recipe": {"METALBAR": 20, "CLOTH": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_RAM_KEEPER", "artifact_name": "刻紋原木", "artifact_tier": "relic"},
]

EQUIPMENT_DEFINITIONS.extend(ARTIFACT_EQUIPMENT_DEFINITIONS)

# 阿瓦隆神器裝備定義 (28 項：獵人 9 + 法師 9 + 戰士 10，神器元件由 T4~T8 阿瓦隆碎片合成)
AVALON_EQUIPMENT_DEFINITIONS = [
    # ================== 🟡 獵人小屋 阿瓦隆神器 ==================
    {"id": "OFF_TALISMAN_AVALON", "name": "神聖權杖", "cat": "獵人小屋", "subcat": "副手", "recipe": {"PLANKS": 4, "CLOTH": 4}, "is_artifact": True, "artifact_id": "ARTEFACT_OFF_TALISMAN_AVALON", "artifact_name": "阿瓦隆破碎紀念物", "artifact_tier": "avalon"},
    {"id": "2H_DAGGER_KATAR_AVALON", "name": "憤怒拳刃", "cat": "獵人小屋", "subcat": "匕首", "recipe": {"METALBAR": 12, "LEATHER": 20}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_DAGGER_KATAR_AVALON", "artifact_name": "染血古物", "artifact_tier": "avalon"},
    {"id": "2H_BOW_AVALON", "name": "穿霧者", "cat": "獵人小屋", "subcat": "弓箭", "recipe": {"PLANKS": 32}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_BOW_AVALON", "artifact_name": "無瑕手工弓身", "artifact_tier": "avalon"},
    {"id": "ARMOR_LEATHER_AVALON", "name": "堅韌外套", "cat": "獵人小屋", "subcat": "皮外套", "recipe": {"LEATHER": 16}, "is_artifact": True, "artifact_id": "ARTEFACT_ARMOR_LEATHER_AVALON", "artifact_name": "先知飾帶", "artifact_tier": "avalon"},
    {"id": "HEAD_LEATHER_AVALON", "name": "堅韌兜帽", "cat": "獵人小屋", "subcat": "皮甲兜帽", "recipe": {"LEATHER": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_HEAD_LEATHER_AVALON", "artifact_name": "先知襯墊", "artifact_tier": "avalon"},
    {"id": "SHOES_LEATHER_AVALON", "name": "堅韌鞋子", "cat": "獵人小屋", "subcat": "皮鞋", "recipe": {"LEATHER": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_SHOES_LEATHER_AVALON", "artifact_name": "先知扣環", "artifact_tier": "avalon"},
    {"id": "MAIN_NATURESTAFF_AVALON", "name": "鐵根法杖", "cat": "獵人小屋", "subcat": "自然法杖", "recipe": {"PLANKS": 16, "CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_NATURESTAFF_AVALON", "artifact_name": "無根永生幼苗", "artifact_tier": "avalon"},
    {"id": "2H_QUARTERSTAFF_AVALON", "name": "聖杯追尋者", "cat": "獵人小屋", "subcat": "鐵頭棍", "recipe": {"METALBAR": 12, "LEATHER": 20}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_QUARTERSTAFF_AVALON", "artifact_name": "陳舊手杖", "artifact_tier": "avalon"},
    {"id": "MAIN_SPEAR_LANCE_AVALON", "name": "破曉者", "cat": "獵人小屋", "subcat": "長矛", "recipe": {"PLANKS": 16, "METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_SPEAR_LANCE_AVALON", "artifact_name": "破損先祖護手", "artifact_tier": "avalon"},
    # ================== 🟡 法師之塔 阿瓦隆神器 ==================
    {"id": "OFF_CENSER_AVALON", "name": "天界香爐", "cat": "法師之塔", "subcat": "副手", "recipe": {"CLOTH": 4, "LEATHER": 4}, "is_artifact": True, "artifact_id": "ARTEFACT_OFF_CENSER_AVALON", "artifact_name": "破損天界信物", "artifact_tier": "avalon"},
    {"id": "MAIN_FROSTSTAFF_AVALON", "name": "冰嘯法杖", "cat": "法師之塔", "subcat": "寒冰法杖", "recipe": {"PLANKS": 16, "METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_FROSTSTAFF_AVALON", "artifact_name": "冰晶碎片", "artifact_tier": "avalon"},
    {"id": "SHOES_CLOTH_AVALON", "name": "純潔便鞋", "cat": "法師之塔", "subcat": "布便鞋", "recipe": {"CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_SHOES_CLOTH_AVALON", "artifact_name": "聖潔綁帶", "artifact_tier": "avalon"},
    {"id": "HEAD_CLOTH_AVALON", "name": "純潔風帽", "cat": "法師之塔", "subcat": "布甲風帽", "recipe": {"CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_HEAD_CLOTH_AVALON", "artifact_name": "聖潔面具", "artifact_tier": "avalon"},
    {"id": "ARMOR_CLOTH_AVALON", "name": "純潔長袍", "cat": "法師之塔", "subcat": "布長袍", "recipe": {"CLOTH": 16}, "is_artifact": True, "artifact_id": "ARTEFACT_ARMOR_CLOTH_AVALON", "artifact_name": "聖潔腰帶", "artifact_tier": "avalon"},
    {"id": "2H_FIRE_RINGPAIR_AVALON", "name": "暮歌之戒", "cat": "法師之塔", "subcat": "火焰法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_FIRE_RINGPAIR_AVALON", "artifact_name": "柔光之戒", "artifact_tier": "avalon"},
    {"id": "2H_ARCANE_RINGPAIR_AVALON", "name": "夜禱之戒", "cat": "法師之塔", "subcat": "祕術法杖", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_ARCANE_RINGPAIR_AVALON", "artifact_name": "沉眠之戒", "artifact_tier": "avalon"},
    {"id": "MAIN_HOLYSTAFF_AVALON", "name": "墮神法杖", "cat": "法師之塔", "subcat": "神聖法杖", "recipe": {"PLANKS": 16, "CLOTH": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_HOLYSTAFF_AVALON", "artifact_name": "救世珍寶", "artifact_tier": "avalon"},
    {"id": "MAIN_CURSEDSTAFF_AVALON", "name": "喚影者", "cat": "法師之塔", "subcat": "詛咒法杖", "recipe": {"PLANKS": 16, "METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_MAIN_CURSEDSTAFF_AVALON", "artifact_name": "碎裂混沌寶珠", "artifact_tier": "avalon"},
    # ================== 🟡 戰士鐵匠鋪 阿瓦隆神器 ==================
    {"id": "OFF_SHIELD_AVALON", "name": "星域神盾", "cat": "戰士鐵匠鋪", "subcat": "副手", "recipe": {"PLANKS": 4, "METALBAR": 4}, "is_artifact": True, "artifact_id": "ARTEFACT_OFF_SHIELD_AVALON", "artifact_name": "阿瓦隆碎裂傳世寶", "artifact_tier": "avalon"},
    {"id": "2H_CLAYMORE_AVALON", "name": "擁王者", "cat": "戰士鐵匠鋪", "subcat": "劍", "recipe": {"METALBAR": 20, "LEATHER": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_CLAYMORE_AVALON", "artifact_name": "先王遺物", "artifact_tier": "avalon"},
    {"id": "2H_CROSSBOW_CANNON_AVALON", "name": "塑能者", "cat": "戰士鐵匠鋪", "subcat": "十字弓", "recipe": {"PLANKS": 20, "METALBAR": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_CROSSBOW_CANNON_AVALON", "artifact_name": "阿瓦隆詠唱旋輪", "artifact_tier": "avalon"},
    {"id": "2H_KNUCKLES_AVALON", "name": "阿瓦隆之拳", "cat": "戰士鐵匠鋪", "subcat": "戰拳", "recipe": {"METALBAR": 12, "LEATHER": 20}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_KNUCKLES_AVALON", "artifact_name": "阿瓦隆破損護手", "artifact_tier": "avalon"},
    {"id": "2H_AXE_AVALON", "name": "破界者", "cat": "戰士鐵匠鋪", "subcat": "斧", "recipe": {"PLANKS": 12, "METALBAR": 20}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_AXE_AVALON", "artifact_name": "阿瓦隆戰鬥回憶錄", "artifact_tier": "avalon"},
    {"id": "ARMOR_PLATE_AVALON", "name": "英勇護甲", "cat": "戰士鐵匠鋪", "subcat": "板甲護甲", "recipe": {"METALBAR": 16}, "is_artifact": True, "artifact_id": "ARTEFACT_ARMOR_PLATE_AVALON", "artifact_name": "尊榮金屬護甲", "artifact_tier": "avalon"},
    {"id": "SHOES_PLATE_AVALON", "name": "英勇長靴", "cat": "戰士鐵匠鋪", "subcat": "板甲長靴", "recipe": {"METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_SHOES_PLATE_AVALON", "artifact_name": "尊榮腿甲", "artifact_tier": "avalon"},
    {"id": "HEAD_PLATE_AVALON", "name": "英勇頭盔", "cat": "戰士鐵匠鋪", "subcat": "板甲頭盔", "recipe": {"METALBAR": 8}, "is_artifact": True, "artifact_id": "ARTEFACT_HEAD_PLATE_AVALON", "artifact_name": "尊榮面甲", "artifact_tier": "avalon"},
    {"id": "2H_DUALMACE_AVALON", "name": "守誓者", "cat": "戰士鐵匠鋪", "subcat": "錘矛", "recipe": {"METALBAR": 20, "CLOTH": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_DUALMACE_AVALON", "artifact_name": "破碎誓言", "artifact_tier": "avalon"},
    {"id": "2H_HAMMER_AVALON", "name": "正義之手", "cat": "戰士鐵匠鋪", "subcat": "鎚", "recipe": {"METALBAR": 20, "CLOTH": 12}, "is_artifact": True, "artifact_id": "ARTEFACT_2H_HAMMER_AVALON", "artifact_name": "萬金之手", "artifact_tier": "avalon"},
]

EQUIPMENT_DEFINITIONS.extend(AVALON_EQUIPMENT_DEFINITIONS)

ARTIFACT_TIER_LABELS = {
    "rune": "符文神器",
    "soul": "魂石神器",
    "relic": "遺跡神器",
    "avalon": "阿瓦隆神器",
}

ENCHANT_MAT_TYPES = {
    "RUNE": "符文",
    "SOUL": "魂石",
    "RELIC": "遺跡",
    "SHARD_AVALONIAN": "阿瓦隆碎片",
}

# 材料類別與顯示名稱
MATERIAL_TYPES = {
    "PLANKS": "木材",
    "LEATHER": "皮革",
    "METALBAR": "金屬條",
    "CLOTH": "布料"
}

REVERSE_MAT_TYPES = {
    "木材": "PLANKS", "木": "PLANKS", "木板": "PLANKS", "PLANKS": "PLANKS",
    "皮革": "LEATHER", "皮": "LEATHER", "LEATHER": "LEATHER",
    "金屬條": "METALBAR", "金屬": "METALBAR", "鐵": "METALBAR", "鐵條": "METALBAR", "METALBAR": "METALBAR",
    "布料": "CLOTH", "布": "CLOTH", "CLOTH": "CLOTH"
}

import os
import math
from typing import Optional
import openpyxl

def load_definitions_from_excel():
    """若本機存在 '武器材料名稱對照表.xlsx'，優先讀取並覆蓋裝備名稱與材料配方（支援 data/ 目錄與根目錄）"""
    excel_path = os.path.join("data", "武器材料名稱對照表.xlsx")
    if not os.path.exists(excel_path):
        excel_path = "武器材料名稱對照表.xlsx"
    if not os.path.exists(excel_path):
        return
    try:
        wb = openpyxl.load_workbook(excel_path, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if len(rows) <= 1:
            return

        headers = [str(c or "").strip() for c in rows[0]]
        if "內部代碼(Base ID)" not in headers and "Base ID" not in headers:
            return

        base_id_idx = headers.index("內部代碼(Base ID)") if "內部代碼(Base ID)" in headers else headers.index("Base ID")
        name_idx = headers.index("裝備名稱") if "裝備名稱" in headers else 2
        cat_idx = headers.index("工坊類別") if "工坊類別" in headers else 0
        subcat_idx = headers.index("子類別") if "子類別" in headers else 1
        m1_idx = headers.index("主要材料") if "主要材料" in headers else 4
        c1_idx = headers.index("主要數量") if "主要數量" in headers else 5
        m2_idx = headers.index("次要材料") if "次要材料" in headers else 6
        c2_idx = headers.index("次要數量") if "次要數量" in headers else 7

        id_map = {eq["id"]: eq for eq in EQUIPMENT_DEFINITIONS}

        for r in rows[1:]:
            if not r or len(r) <= base_id_idx or not r[base_id_idx]:
                continue
            base_id = str(r[base_id_idx]).strip()
            if base_id in id_map:
                eq = id_map[base_id]
                if len(r) > name_idx and r[name_idx]:
                    eq["name"] = str(r[name_idx]).strip()
                if len(r) > cat_idx and r[cat_idx]:
                    eq["cat"] = str(r[cat_idx]).strip()
                if len(r) > subcat_idx and r[subcat_idx]:
                    eq["subcat"] = str(r[subcat_idx]).strip()

                new_recipe = {}
                if len(r) > c1_idx and r[m1_idx] and r[c1_idx]:
                    m1 = str(r[m1_idx]).strip()
                    c1 = str(r[c1_idx]).strip()
                    if c1.isdigit() and int(c1) > 0:
                        mat_key1 = REVERSE_MAT_TYPES.get(m1, m1)
                        if mat_key1 in MATERIAL_TYPES:
                            new_recipe[mat_key1] = int(c1)

                if len(r) > c2_idx and r[m2_idx] and r[c2_idx]:
                    m2 = str(r[m2_idx]).strip()
                    c2 = str(r[c2_idx]).strip()
                    if c2.isdigit() and int(c2) > 0:
                        mat_key2 = REVERSE_MAT_TYPES.get(m2, m2)
                        if mat_key2 in MATERIAL_TYPES:
                            new_recipe[mat_key2] = int(c2)

                if new_recipe:
                    eq["recipe"] = new_recipe
    except Exception as e:
        print(f"[提示] 讀取武器材料名稱對照表.xlsx: {e}")

# 初始嘗試載入 Excel 自訂設定
load_definitions_from_excel()

def get_equipment_api_id(base_id: str, tier: str) -> str:
    """
    根據階級 (例如 '4.0', '5.2') 與基礎 ID 生成 API 查詢 ID
    例如: '2H_BOW', '4.2' -> 'T4_2H_BOW@2'
    """
    base_tier = tier.split(".")[0]
    enchant = tier.split(".")[1] if "." in tier else "0"
    suffix = f"@{enchant}" if enchant not in ["0", ""] else ""
    return f"T{base_tier}_{base_id}{suffix}"

def get_material_api_id(mat_type: str, tier: str) -> str:
    """
    根據階級與材料類型生成材料的 API 查詢 ID
    例如: 'PLANKS', '4.2' -> 'T4_PLANKS_LEVEL2@2'
          'LEATHER', '5.0' -> 'T5_LEATHER'
    """
    base_tier = tier.split(".")[0]
    enchant = tier.split(".")[1] if "." in tier else "0"
    suffix = f"_LEVEL{enchant}@{enchant}" if enchant not in ["0", ""] else ""
    return f"T{base_tier}_{mat_type}{suffix}"

def get_all_material_ids():
    """獲取 4.0~8.3 全部材料 ID 字典 (mat_type, tier) -> api_id"""
    mat_ids = {}
    for tier in TIERS:
        for mat_type in MATERIAL_TYPES.keys():
            mat_ids[(mat_type, tier)] = get_material_api_id(mat_type, tier)
    return mat_ids

def get_artifact_api_id(artifact_id: str, tier: str) -> str:
    """根據階級 (例如 '6.2') 與神器基礎 ID 生成神器元件 API ID (神器本身無附魔後綴)"""
    base_tier = str(tier).split(".")[0]
    return f"T{base_tier}_{artifact_id}"

def get_all_artifact_items():
    """獲取全部 84 款神器在 T4~T8 五個基礎階級下的 420 項神器元件清單"""
    items = []
    seen = set()
    for eq in EQUIPMENT_DEFINITIONS:
        art_id = eq.get("artifact_id")
        if not art_id:
            continue
        art_tier = eq.get("artifact_tier", "rune")
        for base_t in [4, 5, 6, 7, 8]:
            api_id = f"T{base_t}_{art_id}"
            if api_id in seen:
                continue
            seen.add(api_id)
            items.append({
                "api_id": api_id,
                "artifact_id": art_id,
                "artifact_name": eq.get("artifact_name", art_id),
                "artifact_tier": art_tier,
                "artifact_tier_label": ARTIFACT_TIER_LABELS.get(art_tier, "神器"),
                "base_tier": base_t,
                "tier_label": f"T{base_t}",
                "cat": eq["cat"],
                "subcat": eq["subcat"],
                "equip_base_id": eq["id"],
                "equip_name": eq["name"],
            })
    return items

def get_all_enchant_material_ids():
    """獲取 T4~T8 符文、魂石、遺跡、阿瓦隆碎片共 20 項附魔／合成材料清單"""
    items = []
    for mat_type, mat_name in ENCHANT_MAT_TYPES.items():
        for base_t in [4, 5, 6, 7, 8]:
            items.append({
                "api_id": f"T{base_t}_{mat_type}",
                "mat_type": mat_type,
                "mat_name": mat_name,
                "base_tier": base_t,
                "tier_label": f"T{base_t}",
            })
    return items

def get_equipment_rune_requirement(recipe: dict) -> int:
    """
    計算裝備在神器工坊 (Artifact Foundry) 由 .0 升級為 .1 所需之符石數量。
    阿爾比恩官方精確公式：總原料數量 * 12
    - 8 原料 (頭盔, 鞋子, 披風, 副手): 96 顆
    - 16 原料 (胸甲, 背包): 192 顆
    - 24 原料 (單手武器): 288 顆
    - 32 原料 (雙手武器): 384 顆
    """
    total_mats = sum(recipe.values()) if recipe else 0
    return total_mats * 12

def get_all_equipment_items():
    """獲取全部 192 項裝備（80 無神器 + 84 三階神器 + 28 阿瓦隆神器）在 20 個階級下的完整清單 (共 3840 項)"""
    load_definitions_from_excel()
    all_items = []
    for eq in EQUIPMENT_DEFINITIONS:
        rune_count = get_equipment_rune_requirement(eq["recipe"])
        is_artifact = bool(eq.get("is_artifact") and eq.get("artifact_id"))
        art_id = eq.get("artifact_id") or ""
        art_name = eq.get("artifact_name") or ""
        art_tier = eq.get("artifact_tier") or ""
        for tier in TIERS:
            api_id = get_equipment_api_id(eq["id"], tier)
            art_api_id = get_artifact_api_id(art_id, tier) if is_artifact else ""
            recipe_readable = " + ".join([f"{count} {MATERIAL_TYPES[m]}" for m, count in eq["recipe"].items()])
            if is_artifact and art_name:
                recipe_readable = f"{recipe_readable} + 1 {art_name}"
            all_items.append({
                "api_id": api_id,
                "base_id": eq["id"],
                "name": f"T{tier} {eq['name']}",
                "tier": tier,
                "cat": eq["cat"],
                "subcat": eq["subcat"],
                "recipe": eq["recipe"],
                "recipe_str": recipe_readable,
                "rune_count": rune_count,
                "is_artifact": is_artifact,
                "artifact_id": art_id,
                "artifact_name": art_name,
                "artifact_tier": art_tier,
                "artifact_tier_label": ARTIFACT_TIER_LABELS.get(art_tier, ""),
                "artifact_api_id": art_api_id,
            })
    return all_items


# ================== 📜 製作日誌與島嶼工人產出對照 ==================
WORKSHOP_JOURNAL_MAP = {
    "獵人小屋": {
        "type": "HUNTER",
        "name": "獵人日誌",
        "laborer": "獵人工人",
        "yield_ratios": {"LEATHER": 0.50, "PLANKS": 0.25, "METALBAR": 0.25}
    },
    "戰士鐵匠鋪": {
        "type": "BLACKSMITH",
        "name": "鐵匠日誌",
        "laborer": "鐵匠工人",
        "yield_ratios": {"METALBAR": 0.50, "PLANKS": 0.25, "CLOTH": 0.25}
    },
    "法師之塔": {
        "type": "IMBUER",
        "name": "法師日誌",
        "laborer": "法師工人",
        "yield_ratios": {"CLOTH": 0.50, "PLANKS": 0.25, "METALBAR": 0.25}
    },
    "工匠": {
        "type": "TINKER",
        "name": "工匠日誌",
        "laborer": "工匠工人",
        "yield_ratios": {"PLANKS": 0.50, "LEATHER": 0.25, "METALBAR": 0.25}
    }
}

def calculate_quality_chances(inner_spec: int = 0, outer_spec: int = 0, food: str = "none", is_focus: bool = False) -> dict:
    """
    依據阿爾比恩官方多重擲骰機制 (Multi-Roll System) 精確計算各品質產出機率：
    - 基礎機率 (0 加成, 1 次擲骰):
      Q1 普通: 68.9%, Q2 優良: 25.0%, Q3 出眾: 5.0%, Q4 傑出: 1.0%, Q5 神作: 0.1%
    - Crafting Quality Bonus (QB) 來源:
      - 內圈 (Mastery 0~100): +0.3 點/級 (滿級 +30)
      - 外圈 (Spec 0~100): +2.5 點/級 (滿級 +250)
      - 食物 (Food): "potato" (T6 馬鈴薯沙拉/豬肉沙拉) +100, "kraken" (阿瓦隆海怪沙拉) +200, "none" +0
      - 專注 (Focus): +50 點
    - 擲骰次數 N = 1.0 + (QB / 100.0)
    - 累計機率公式: P(>= X) = 1.0 - (1.0 - p_base)^N
    """
    qb = 0.0
    qb += max(0, min(100, int(inner_spec or 0))) * 0.3
    qb += max(0, min(100, int(outer_spec or 0))) * 2.5
    if food == "potato":
        qb += 100.0
    elif food == "kraken":
        qb += 200.0
    if is_focus:
        qb += 50.0

    n_rolls = 1.0 + (qb / 100.0)

    # 基礎累計閾值
    p_q5_base = 0.001
    p_q4_plus = 0.011  # 0.010 + 0.001
    p_q3_plus = 0.061  # 0.050 + 0.010 + 0.001
    p_q2_plus = 0.311  # 0.250 + 0.050 + 0.010 + 0.001

    p_q5 = 1.0 - (1.0 - p_q5_base) ** n_rolls
    p_q4 = (1.0 - (1.0 - p_q4_plus) ** n_rolls) - p_q5
    p_q3 = (1.0 - (1.0 - p_q3_plus) ** n_rolls) - (p_q4 + p_q5)
    p_q2 = (1.0 - (1.0 - p_q2_plus) ** n_rolls) - (p_q3 + p_q4 + p_q5)
    p_q1 = max(0.0, 1.0 - (p_q2 + p_q3 + p_q4 + p_q5))

    return {
        "quality_bonus": round(qb, 1),
        "n_rolls": round(n_rolls, 2),
        "chances": {
            1: p_q1,
            2: p_q2,
            3: p_q3,
            4: p_q4,
            5: p_q5
        },
        "chances_pct": {
            "q1": round(p_q1 * 100, 2),
            "q2": round(p_q2 * 100, 2),
            "q3": round(p_q3 * 100, 2),
            "q4": round(p_q4 * 100, 2),
            "q5": round(p_q5 * 100, 2)
        }
    }

def get_journal_stats(cat: str, tier: str, recipe: dict, journal_prices: dict = None, is_rune_enchant: bool = False) -> dict:
    """
    計算單件裝備製作時的日誌聲望填充、可填本數、真實市場直售淨收益與紅城島工人產能換算。
    日誌無品質與附魔等級，單本市價依紅城實際買賣價格計算。
    
    【阿爾比恩官方製造聲望與日誌填充機制】：
    1. 基礎聲望基準 (每單位原料): T4: 22.5, T5: 90.0, T6: 270.0, T7: 810.0, T8: 2430.0
    2. 官方直接製造附魔倍率: .0: 1.0x, .1: 1.5x, .2: 3.0x, .3: 6.0x (非 2.0x/4.0x)
    3. 神器工坊符石附魔路線 (is_rune_enchant=True):
       玩家在工坊製造的是「.0 裝備」，僅獲得 .0 基礎製造聲望 (enchant_mult=1.0)；
       後續在神器工坊升級附魔不提供任何製造日誌聲望。
       例如: T6.0 鞋子 (8皮革) 製造聲望 = 8 * 270 = 2,160 Fame；
       T6 日誌容量為 14,400 Fame，單雙填寫 2,160 / 14,400 = 0.15 本；
       搓 50 雙 T6 鞋子總計填寫 50 * 0.15 = 7.5 本 (約 7~8 本)！
    """
    try:
        tier_str = str(tier)
        base_tier = int(tier_str.split(".")[0])
        enchant = int(tier_str.split(".")[1]) if "." in tier_str else 0
    except Exception:
        base_tier = 4
        enchant = 0

    total_mats = sum(recipe.values()) if recipe else 0

    # 官方聲望基準 (每單位原料) 與 日誌容量
    fame_per_mat = {4: 22.5, 5: 90.0, 6: 270.0, 7: 810.0, 8: 2430.0}.get(base_tier, 22.5)
    
    # 官方正確附魔倍率 (.0: 1.0x, .1: 1.5x, .2: 3.0x, .3: 6.0x)
    direct_enchant_mult = {0: 1.0, 1: 1.5, 2: 3.0, 3: 6.0}.get(enchant, 1.0)
    enchant_mult = 1.0 if is_rune_enchant else direct_enchant_mult
    
    craft_fame = total_mats * fame_per_mat * enchant_mult
    base_craft_fame = total_mats * fame_per_mat * 1.0

    # 官方製造日誌聲望容量 (T4: 3600, T5: 7200, T6: 14400, T7: 28800, T8: 57600)
    journal_capacity = {4: 3600, 5: 7200, 6: 14400, 7: 28800, 8: 57600}.get(base_tier, 3600)
    journals_filled = craft_fame / journal_capacity if journal_capacity > 0 else 0.0
    base_journals_filled = base_craft_fame / journal_capacity if journal_capacity > 0 else 0.0

    cfg = WORKSHOP_JOURNAL_MAP.get(cat, WORKSHOP_JOURNAL_MAP["獵人小屋"])
    j_type = cfg["type"]
    is_hunter = (cat == "獵人小屋")
    is_hunter_t6 = (is_hunter and base_tier == 6)

    # 取得真實紅城日誌市價 (滿日誌售價與空日誌購入價)
    fallback_prices = {
        4: {"full": 5800, "empty": 2000, "net": 3400},
        5: {"full": 11500, "empty": 3500, "net": 7200},
        6: {"full": 28500, "empty": 8500, "net": 18100},
        7: {"full": 68000, "empty": 18000, "net": 45000},
        8: {"full": 165000, "empty": 45000, "net": 110000},
    }.get(base_tier, {"full": 5800, "empty": 2000, "net": 3400})

    full_id = f"T{base_tier}_JOURNAL_{j_type}_FULL"
    empty_id = f"T{base_tier}_JOURNAL_{j_type}_EMPTY"

    full_p = 0
    empty_p = 0
    if journal_prices:
        full_p = journal_prices.get(full_id, 0)
        empty_p = journal_prices.get(empty_id, 0)

    if full_p <= 0:
        full_p = fallback_prices["full"]
    if empty_p <= 0:
        empty_p = fallback_prices["empty"]

    # 滿日誌以 6.5% 掛單稅費折抵後減去空書成本，即為每本市場實質純利
    unit_net_journal = max(0, int(round(full_p * 0.935 - empty_p)))
    market_subsidy = int(round(journals_filled * unit_net_journal))

    # 紅城島 15 位 T6 獵人工人循環換算 (單日上限 15 本，產出 200k~300k 純利)
    crafts_for_15_journals = int(math.ceil(15.0 / journals_filled)) if journals_filled > 0 else 0
    suggested_action = "優先分流 15 本給島嶼獵人 (+250k)，其餘市場直售" if is_hunter_t6 else "黑市/集市掛單直售 (不佔島嶼工人額度)"

    return {
        "journal_type": cfg["type"],
        "journal_name": f"T{base_tier} {cfg['name']}",
        "laborer_name": cfg["laborer"],
        "is_hunter": is_hunter,
        "is_hunter_t6": is_hunter_t6,
        "suggested_action": suggested_action,
        "craft_fame": int(round(craft_fame)),
        "journals_filled": round(journals_filled, 3),
        "base_journals_filled": round(base_journals_filled, 3),
        "enchant_mult": enchant_mult,
        "is_rune_enchant": is_rune_enchant,
        "crafts_for_15_journals": crafts_for_15_journals,
        "unit_net_journal": unit_net_journal,
        "full_journal_price": full_p,
        "empty_journal_price": empty_p,
        "market_subsidy": market_subsidy,
        "laborer_daily_net": 250000 if is_hunter_t6 else 0
    }

# ================== 官方裝備製造專注點數計算模型 ==================
# 阿爾比恩官方裝備製造每單位材料之基礎專注點數 (Base Focus Per Material)
# 依據等效階級 (Equivalent Tier = Tier + Enchantment Level)
# 官方數據 (ao-bin-dumps):
# - T4.0 (Teq 4): 53.625 (8件裝備=429, 16件=858, 24件=1286, 32件=1715)
# - T5.0 / T4.1 (Teq 5): 93.75 (8件=750, 16件=1501, 24件=2251, 32件=3001)
# - T6.0 / T5.1 / T4.2 (Teq 6): 164.125 (8件=1313, 16件=2626, 24件=3939, 32件=5252)
# - T7.0 / T6.1 / T5.2 / T4.3 (Teq 7): 287.25 (8件=2298, 16件=4596, 24件=6893, 32件=9191)
# - T8.0 / T7.1 / T6.2 / T5.3 / T4.4 (Teq 8): 502.625 (8件=4021, 16件=8042, 24件=12064, 32件=16085)
# - T8.1 / T7.2 / T6.3 / T5.4 (Teq 9): 879.625 (8件=7037)
# - T8.2 / T7.3 / T6.4 (Teq 10): 1539.375 (8件=12315)
# - T8.3 / T7.4 (Teq 11): 2693.875 (8件=21551)
# - T8.4 (Teq 12): 4714.375 (8件=37715)
CRAFTING_BASE_FOCUS_PER_MAT = {
    4: 53.625,
    5: 93.75,
    6: 164.125,
    7: 287.25,
    8: 502.625,
    9: 879.625,
    10: 1539.375,
    11: 2693.875,
    12: 4714.375
}

def get_item_focus_cost(
    tier: str,
    recipe: dict,
    mastery_spec: int = 100,
    item_spec: int = 100,
    subcat: Optional[str] = None,
    cat: Optional[str] = None,
    item_specs_map: Optional[dict] = None,
) -> int:
    """
    依據阿爾比恩官方專注點數公式計算單件裝備製造所需之專注點 (Focus Cost)：
    Focus Cost = Base Focus * (0.5 ^ (Efficiency / 10000))
    - 基礎專注 (Base Focus)：依裝備總材料數 × 官方製造每材料基礎專注 (依等效階級 Tier+Enchantment)
    - 專精效率點數 (Efficiency / FCE)：
      * 內圈星盤製造大師 (0~100) * 30
      * 外圈單品專精 (0~100) * 250
      * 同系所有非神器單品互助專精 (0~100) * 30
    """
    try:
        parts = str(tier).split(".")
        t = int(parts[0])
        e = int(parts[1]) if len(parts) > 1 else 0
    except Exception:
        t = 4
        e = 0

    total_mats = sum(recipe.values()) if recipe else 8
    equiv_tier = t + e
    if equiv_tier in CRAFTING_BASE_FOCUS_PER_MAT:
        base_per_mat = CRAFTING_BASE_FOCUS_PER_MAT[equiv_tier]
    elif equiv_tier < 4:
        base_per_mat = 53.625 * (0.57 ** (4 - equiv_tier))
    else:
        base_per_mat = 4714.375 * (1.75 ** (equiv_tier - 12))

    base_focus = total_mats * base_per_mat

    m_spec = max(0, min(100, int(mastery_spec if mastery_spec is not None else 100)))
    i_spec = max(0, min(100, int(item_spec if item_spec is not None else 100)))

    if subcat:
        siblings = [
            sib for sib in EQUIPMENT_DEFINITIONS
            if sib.get("subcat") == subcat and (not cat or sib.get("cat") == cat)
        ]
        if siblings:
            non_art_sibs = [s for s in siblings if not s.get("is_artifact")]
            art_sibs = [s for s in siblings if s.get("is_artifact")]
            if item_specs_map is not None:
                mutual_eff = sum(
                    max(0, min(100, int(item_specs_map.get(sib["id"], i_spec)))) * 30
                    for sib in non_art_sibs
                ) + sum(
                    max(0, min(100, int(item_specs_map.get(sib["id"], 0)))) * 15
                    for sib in art_sibs
                )
            else:
                mutual_eff = len(non_art_sibs) * i_spec * 30
        else:
            mutual_eff = i_spec * 30
    else:
        mutual_eff = i_spec * 30

    eff = (m_spec * 30) + (i_spec * 250) + mutual_eff

    # 官方減免指數曲線：每 10,000 點效率減半
    ratio = 0.5 ** (eff / 10000.0)
    focus_cost = int(round(base_focus * ratio))
    return max(1, focus_cost)

# ================== 皇家五大城市「精煉與製造加成」定義 ==================

# 原物料精煉加成城市 (+40% 產量加成，基礎返還率 36.7%)
MATERIAL_REFINING_CITIES = {
    "PLANKS": {
        "city": "Fort Sterling",
        "name_zh": "白城 (Fort Sterling)",
        "short_name": "白城",
        "color": "sky",
        "badge_class": "bg-sky-950 text-sky-300 border-sky-700/60"
    },
    "LEATHER": {
        "city": "Martlock",
        "name_zh": "藍城 (Martlock)",
        "short_name": "藍城",
        "color": "blue",
        "badge_class": "bg-blue-950 text-blue-300 border-blue-700/60"
    },
    "CLOTH": {
        "city": "Lymhurst",
        "name_zh": "綠城 (Lymhurst)",
        "short_name": "綠城",
        "color": "emerald",
        "badge_class": "bg-emerald-950 text-emerald-300 border-emerald-700/60"
    },
    "METALBAR": {
        "city": "Thetford",
        "name_zh": "紫城 (Thetford)",
        "short_name": "紫城",
        "color": "purple",
        "badge_class": "bg-purple-950 text-purple-300 border-purple-700/60"
    },
    "STONEBLOCK": {
        "city": "Bridgewatch",
        "name_zh": "黃城 (Bridgewatch)",
        "short_name": "黃城",
        "color": "amber",
        "badge_class": "bg-amber-950 text-amber-300 border-amber-700/60"
    }
}

# 皇家大陸各城市裝備製造加成 (+15% 基礎製造加成，無專注 24.8% RRR，專注 47.9% RRR)
CITY_CRAFTING_BONUSES = {
    "Fort Sterling": {
        "city_id": "Fort Sterling",
        "name_zh": "白城 (Fort Sterling)",
        "short_name": "白城",
        "color": "sky",
        "badge_class": "bg-sky-950 text-sky-300 border-sky-700/60",
        "icon": "🏰",
        "subcats": ["鎚", "長矛", "神聖法杖", "板甲頭盔", "布長袍"],
        "rrr_no_focus": 0.248,
        "rrr_focus": 0.479
    },
    "Thetford": {
        "city_id": "Thetford",
        "name_zh": "紫城 (Thetford)",
        "short_name": "紫城",
        "color": "purple",
        "badge_class": "bg-purple-950 text-purple-300 border-purple-700/60",
        "icon": "🔮",
        "subcats": ["錘矛", "自然法杖", "火焰法杖", "皮外套", "布甲風帽"],
        "rrr_no_focus": 0.248,
        "rrr_focus": 0.479
    },
    "Lymhurst": {
        "city_id": "Lymhurst",
        "name_zh": "綠城 (Lymhurst)",
        "short_name": "綠城",
        "color": "emerald",
        "badge_class": "bg-emerald-950 text-emerald-300 border-emerald-700/60",
        "icon": "🌲",
        "subcats": ["劍", "弓箭", "祕術法杖", "皮甲兜帽", "皮鞋"],
        "rrr_no_focus": 0.248,
        "rrr_focus": 0.479
    },
    "Bridgewatch": {
        "city_id": "Bridgewatch",
        "name_zh": "黃城 (Bridgewatch)",
        "short_name": "黃城",
        "color": "amber",
        "badge_class": "bg-amber-950 text-amber-300 border-amber-700/60",
        "icon": "🏜️",
        "subcats": ["十字弓", "匕首", "詛咒法杖", "板甲護甲", "布便鞋"],
        "rrr_no_focus": 0.248,
        "rrr_focus": 0.479
    },
    "Martlock": {
        "city_id": "Martlock",
        "name_zh": "藍城 (Martlock)",
        "short_name": "藍城",
        "color": "blue",
        "badge_class": "bg-blue-950 text-blue-300 border-blue-700/60",
        "icon": "🛡️",
        "subcats": ["斧", "鐵頭棍", "寒冰法杖", "板甲長靴", "副手"],
        "rrr_no_focus": 0.248,
        "rrr_focus": 0.479
    },
    "Caerleon": {
        "city_id": "Caerleon",
        "name_zh": "紅城 (Caerleon)",
        "short_name": "紅城",
        "color": "red",
        "badge_class": "bg-red-950 text-red-300 border-red-700/60",
        "icon": "👑",
        "subcats": ["戰拳"],
        "rrr_no_focus": 0.152,
        "rrr_focus": 0.479
    },
    "Brecilien": {
        "city_id": "Brecilien",
        "name_zh": "迷霧城 (Brecilien)",
        "short_name": "迷霧城",
        "color": "teal",
        "badge_class": "bg-teal-950 text-teal-300 border-teal-700/60",
        "icon": "🌫️",
        "subcats": ["背包", "披風"],
        "rrr_no_focus": 0.248,
        "rrr_focus": 0.479
    }
}

def get_item_royal_city_info(subcat: str, item_id: str = "") -> dict:
    """
    根據子類別 (subcat) 或裝備代碼取得阿爾比恩皇家大陸對應製造加成城市資訊
    """
    for city_id, info in CITY_CRAFTING_BONUSES.items():
        if subcat in info["subcats"]:
            return info
    
    # 預設落點
    return CITY_CRAFTING_BONUSES["Caerleon"]


# ================== ⚒️ 六大城資源精煉資料庫與官方公式 ==================

REFINING_RESOURCE_FAMILIES = {
    "PLANKS": {
        "refined_type": "PLANKS",
        "refined_name": "木板",
        "raw_type": "WOOD",
        "raw_name": "原木",
        "icon": "🪵",
        "bonus_city": "Fort Sterling",
        "bonus_city_zh": "白城 (Fort Sterling)",
        "bonus_city_short": "白城",
        "raw_origin_city": "Lymhurst",
        "raw_origin_short": "綠城",
        "enchantable": True,
    },
    "LEATHER": {
        "refined_type": "LEATHER",
        "refined_name": "皮革",
        "raw_type": "HIDE",
        "raw_name": "生皮",
        "icon": "🥋",
        "bonus_city": "Martlock",
        "bonus_city_zh": "藍城 (Martlock)",
        "bonus_city_short": "藍城",
        "raw_origin_city": "Bridgewatch",
        "raw_origin_short": "黃城",
        "enchantable": True,
    },
    "CLOTH": {
        "refined_type": "CLOTH",
        "refined_name": "布料",
        "raw_type": "FIBER",
        "raw_name": "纖維",
        "icon": "🧵",
        "bonus_city": "Lymhurst",
        "bonus_city_zh": "綠城 (Lymhurst)",
        "bonus_city_short": "綠城",
        "raw_origin_city": "Thetford",
        "raw_origin_short": "紫城",
        "enchantable": True,
    },
    "METALBAR": {
        "refined_type": "METALBAR",
        "refined_name": "金屬條",
        "raw_type": "ORE",
        "raw_name": "礦石",
        "icon": "⛓️",
        "bonus_city": "Thetford",
        "bonus_city_zh": "紫城 (Thetford)",
        "bonus_city_short": "紫城",
        "raw_origin_city": "Fort Sterling",
        "raw_origin_short": "白城",
        "enchantable": True,
    },
    "STONEBLOCK": {
        "refined_type": "STONEBLOCK",
        "refined_name": "石磚",
        "raw_type": "ROCK",
        "raw_name": "原石",
        "icon": "🪨",
        "bonus_city": "Bridgewatch",
        "bonus_city_zh": "黃城 (Bridgewatch)",
        "bonus_city_short": "黃城",
        "raw_origin_city": "Martlock",
        "raw_origin_short": "藍城",
        "enchantable": False,
    },
}

# 官方精煉配方耗材比例 (每 1 件成品需 raw_qty 顆同階原材 + 1 件下階精煉材)
REFINING_RAW_QTY_BY_TIER = {4: 2, 5: 3, 6: 4, 7: 5, 8: 5}

# 官方精煉基礎專注點 (ao-bin-dumps @craftingfocus，依等效階級 Tier + Enchant)
REFINING_BASE_FOCUS = {
    4: 54,
    5: 94,
    6: 164,
    7: 287,
    8: 503,
    9: 880,
    10: 1539,
    11: 2694,
    12: 4714,
}


def get_raw_resource_api_id(raw_type: str, tier: str) -> str:
    """依階級 (如 '6.2') 生成原材 API ID (如 'T6_ORE_LEVEL2@2', 'T5_ROCK')"""
    parts = str(tier).split(".")
    base_tier = parts[0]
    enchant = parts[1] if len(parts) > 1 else "0"
    suffix = f"_LEVEL{enchant}@{enchant}" if enchant not in ("0", "") else ""
    return f"T{base_tier}_{raw_type}{suffix}"


def calculate_refining_rrr(
    is_focus: bool = False,
    is_bonus_city: bool = True,
    daily_bonus_pct: float = 0.0,
) -> float:
    """
    阿爾比恩官方精煉資源返還率公式：RRR = ProductionBonus / (1 + ProductionBonus)
    - 皇家加成精煉城：城鎮基礎 18% + 本地加成 40% = 58% -> 0.58 / 1.58 = 36.71%
    - 加成城 + 專注：58% + 59% = 117% -> 1.17 / 2.17 = 53.92%
    - 非加成皇家城：18% (15.25%) / +專注 77% (43.50%)
    - 每日精煉活動 (+10% / +20%) 直接疊加至 ProductionBonus
    """
    base_bonus = 0.58 if is_bonus_city else 0.18
    focus_bonus = 0.59 if is_focus else 0.0
    daily_bonus = max(0.0, float(daily_bonus_pct or 0.0)) / 100.0
    total_bonus = base_bonus + focus_bonus + daily_bonus
    return round(total_bonus / (1.0 + total_bonus), 4)


def get_refining_focus_cost(
    tier: str,
    own_spec: int = 100,
    family_specs: Optional[dict] = None,
) -> int:
    """
    阿爾比恩官方精煉專注點公式：
    FCE = own_spec * 250 + sum(T4..T8 specs in family) * 30
    (500/500 全滿為 25,000 + 15,000 = 40,000 FCE，專注消耗降為基礎值的 1/16)
    """
    parts = str(tier).split(".")
    t = int(parts[0])
    e = int(parts[1]) if len(parts) > 1 else 0
    equiv_tier = t + e
    base_focus = REFINING_BASE_FOCUS.get(equiv_tier, 54)

    o_spec = max(0, min(100, int(own_spec if own_spec is not None else 100)))
    if isinstance(family_specs, dict) and family_specs:
        total_family_spec = 0
        for st in (4, 5, 6, 7, 8):
            val = family_specs.get(st, family_specs.get(str(st), o_spec))
            total_family_spec += max(0, min(100, int(val if val is not None else o_spec)))
    else:
        total_family_spec = o_spec * 5

    fce = (o_spec * 250) + (total_family_spec * 30)
    cost = int(round(base_focus * (0.5 ** (fce / 10000.0))))
    return max(1, cost)


def get_refining_station_fee(tier: str, fee_per_100: float = 400.0) -> int:
    """官方精煉工坊店稅公式：round(ItemValue * 0.1125 * (fee_per_100 / 100))，成品 ItemValue = 2^(T+E)"""
    if not fee_per_100 or fee_per_100 <= 0:
        return 0
    parts = str(tier).split(".")
    t = int(parts[0])
    e = int(parts[1]) if len(parts) > 1 else 0
    item_value = 2 ** (t + e)
    return int(round(item_value * 0.1125 * (float(fee_per_100) / 100.0)))


def get_all_refining_recipes() -> list:
    """回傳全部 85 條 T4~T8 精煉配方（4 種可附魔資源 × 20 階 + 石磚 × 5 階）"""
    recipes = []
    for fam_key, fam in REFINING_RESOURCE_FAMILIES.items():
        tiers_for_fam = TIERS if fam["enchantable"] else ["4.0", "5.0", "6.0", "7.0", "8.0"]
        for tier in tiers_for_fam:
            base_t = int(tier.split(".")[0])
            enchant = int(tier.split(".")[1])
            raw_qty = REFINING_RAW_QTY_BY_TIER[base_t]
            raw_api_id = get_raw_resource_api_id(fam["raw_type"], tier)
            # T4.x 一律吃 T3.0（無附魔）；T5.x~T8.x 吃同附魔等級之下一階精煉材
            prev_tier = "3.0" if base_t == 4 else f"{base_t - 1}.{enchant}"
            prev_api_id = get_material_api_id(fam_key, prev_tier)
            out_api_id = get_material_api_id(fam_key, tier)
            recipes.append({
                "id": out_api_id,
                "family": fam_key,
                "refined_name": fam["refined_name"],
                "raw_type": fam["raw_type"],
                "raw_name": fam["raw_name"],
                "icon": fam["icon"],
                "tier": tier,
                "base_tier": base_t,
                "enchant": enchant,
                "name": f"T{tier} {fam['refined_name']}",
                "raw_api_id": raw_api_id,
                "raw_qty": raw_qty,
                "prev_api_id": prev_api_id,
                "prev_tier": prev_tier,
                "prev_qty": 1,
                "out_api_id": out_api_id,
                "bonus_city": fam["bonus_city"],
                "bonus_city_zh": fam["bonus_city_zh"],
                "bonus_city_short": fam["bonus_city_short"],
                "raw_origin_city": fam["raw_origin_city"],
                "raw_origin_short": fam["raw_origin_short"],
                "base_focus": REFINING_BASE_FOCUS.get(base_t + enchant, 54),
                "recipe_str": f"{raw_qty} T{tier} {fam['raw_name']} + 1 T{prev_tier} {fam['refined_name']}",
            })
    return recipes


def get_all_refining_resource_items() -> list:
    """回傳精煉模組需額外抓取的 95 項資源（85 種原始採集材 + 5 種 T3 基礎精煉材 + 5 種 T4~T8 石磚）"""
    items = []
    seen = set()
    for fam_key, fam in REFINING_RESOURCE_FAMILIES.items():
        # 1. T3 基礎精煉材
        t3_id = f"T3_{fam_key}"
        if t3_id not in seen:
            seen.add(t3_id)
            items.append({
                "api_id": t3_id,
                "resource_type": fam_key,
                "name": f"T3.0 {fam['refined_name']}",
                "short_name": fam["refined_name"],
                "family": fam_key,
                "kind": "t3_refined",
                "tier": "3.0",
                "base_tier": 3,
                "icon": fam["icon"],
                "origin_city": fam["bonus_city"],
                "origin_short": fam["bonus_city_short"],
            })
        # 2. T4~T8 原材
        tiers_for_fam = TIERS if fam["enchantable"] else ["4.0", "5.0", "6.0", "7.0", "8.0"]
        for tier in tiers_for_fam:
            raw_id = get_raw_resource_api_id(fam["raw_type"], tier)
            if raw_id not in seen:
                seen.add(raw_id)
                items.append({
                    "api_id": raw_id,
                    "resource_type": fam["raw_type"],
                    "name": f"T{tier} {fam['raw_name']}",
                    "short_name": fam["raw_name"],
                    "family": fam_key,
                    "kind": "raw",
                    "tier": tier,
                    "base_tier": int(tier.split(".")[0]),
                    "icon": fam["icon"],
                    "origin_city": fam["raw_origin_city"],
                    "origin_short": fam["raw_origin_short"],
                })
        # 3. T4~T8 石磚成品（其餘 4 類成品已在 materials_cache 中）
        if fam_key == "STONEBLOCK":
            for t in (4, 5, 6, 7, 8):
                sb_id = f"T{t}_STONEBLOCK"
                if sb_id not in seen:
                    seen.add(sb_id)
                    items.append({
                        "api_id": sb_id,
                        "resource_type": "STONEBLOCK",
                        "name": f"T{t}.0 石磚",
                        "short_name": "石磚",
                        "family": "STONEBLOCK",
                        "kind": "refined",
                        "tier": f"{t}.0",
                        "base_tier": t,
                        "icon": fam["icon"],
                        "origin_city": fam["bonus_city"],
                        "origin_short": fam["bonus_city_short"],
                    })
    return items




