# -*- coding: utf-8 -*-
"""Generate Discord FR skill infographic PNGs (navy + gold; Traditional Chinese).
Source: battle.cpp + skill_db.yml as of 2026-12-12. Output: 整體設計 + dc機器人 backup."""
from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_DIRS = [
    Path(r"C:\Users\adi\Desktop\整體設計"),
    ROOT / "dc機器人" / "backup" / "fr_skill_dc_20261212",
]
FONT_PATH = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "msjhbd.ttc"
FONT_PATH_REG = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "msjh.ttc"
VERSION_TAG = "數值基準：2026-12-12 維護（map＋reloadskilldb）"
LV_NOTE = "Lv1 為基準；可升級書技 Lv5≈×1.4（fr_skill_lv_scale）"

BG = (8, 18, 42)
GOLD = (201, 162, 39)
GOLD_DIM = (140, 115, 50)
TEXT = (235, 228, 210)
MUTED = (160, 175, 200)
ACCENT = (120, 200, 255)


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    p = FONT_PATH if bold else FONT_PATH_REG
    return ImageFont.truetype(str(p), size)


def wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        if not para:
            lines.append("")
            continue
        buf = ""
        for ch in para:
            trial = buf + ch
            if draw.textlength(trial, font=font) <= max_w:
                buf = trial
            else:
                if buf:
                    lines.append(buf)
                buf = ch
        if buf:
            lines.append(buf)
    return lines


def draw_slide(
    title: str,
    subtitle: str,
    skills: list[dict],
    out_name: str,
    cols: int = 2,
) -> Path:
    pad = 48
    card_w = 880
    card_h = 200
    gap_x, gap_y = 32, 24
    header_h = 120
    footer_h = 72
    rows = (len(skills) + cols - 1) // cols
    w = pad * 2 + cols * card_w + (cols - 1) * gap_x
    h = pad * 2 + header_h + rows * card_h + max(0, rows - 1) * gap_y + footer_h

    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    title_f = load_font(44, True)
    sub_f = load_font(22)
    id_f = load_font(26, True)
    name_f = load_font(28, True)
    body_f = load_font(21)

    # border
    d.rounded_rectangle([12, 12, w - 12, h - 12], radius=16, outline=GOLD, width=3)

    y = pad
    d.text((pad, y), title, font=title_f, fill=GOLD)
    y += 52
    for line in wrap(d, subtitle, sub_f, w - pad * 2):
        d.text((pad, y), line, font=sub_f, fill=MUTED)
        y += 28
    y += 12

    for i, sk in enumerate(skills):
        col = i % cols
        row = i // cols
        x0 = pad + col * (card_w + gap_x)
        y0 = y + row * (card_h + gap_y)
        d.rounded_rectangle([x0, y0, x0 + card_w, y0 + card_h], radius=12, outline=GOLD_DIM, width=2)
        d.text((x0 + 16, y0 + 10), f"{sk['id']} {sk['name']}", font=name_f, fill=GOLD)
        ty = y0 + 48
        for line in wrap(d, sk["lines"], body_f, card_w - 32):
            d.text((x0 + 16, ty), line, font=body_f, fill=TEXT)
            ty += 26
            if ty > y0 + card_h - 8:
                break

    fy = h - pad - 24
    d.text((pad, fy), VERSION_TAG, font=sub_f, fill=MUTED)
    d.text((pad, fy + 26), LV_NOTE, font=sub_f, fill=GOLD_DIM)

    OUT_DIRS[1].mkdir(parents=True, exist_ok=True)
    paths = []
    for od in OUT_DIRS:
        od.mkdir(parents=True, exist_ok=True)
        p = od / out_name
        img.save(p, "PNG", optimize=True)
        paths.append(p)
    return paths[0]


SLIDES = [
    (
        "技能_01_套裝給技.png",
        "自創技能｜套裝給技 9500～9504",
        "穿齊對應六件套獲得｜顯示於技能窗「其他」｜脫裝即失去",
        [
            {"id": 9500, "name": "衝擊之暈", "lines": "近戰 ATK 1600%（30% 暈；時長分段）\nSP80｜冷卻 1.5 秒｜嗜血套"},
            {"id": 9501, "name": "群體回復術", "lines": "7×7 治癒 Lv10＋額外回復施放者 MaxHP 25%\n解除全部異常｜SP50｜冷卻 3 秒｜巫毒套"},
            {"id": 9502, "name": "三重矢", "lines": "三段各 ATK 650%（合計 1950%）\n需弓箭｜SP15｜冷卻 0.5 秒｜游隼套"},
            {"id": 9503, "name": "燃燒鬥志", "lines": "Buff 300 秒；普攻 25% 機率造成 2 倍傷害\nSP40｜冷卻 60 秒｜鬥志套"},
            {"id": 9504, "name": "兄弟來了", "lines": "召喚兄弟怪（捨命×3；AutoSpell 5%）\nSP0｜冷卻 10 秒｜兄弟會套"},
        ],
    ),
    (
        "技能_02_書技核心三招.png",
        "自創技能｜核心書技 9505～9507",
        "魔法師／十字軍系永久書技｜技能窗「其他」",
        [
            {"id": 9505, "name": "雷雲風暴", "lines": "60 秒；每 3 秒落雷 MATK 1500% 風\nINT 每 20 +1% 雙倍（上限 10%）｜每次 −10 SP"},
            {"id": 9506, "name": "玻璃大砲", "lines": "Toggle；魔法傷害 ×1.5\n每秒扣 MaxSP%；SP＜30% 自動結束"},
            {"id": 9507, "name": "劍氣波", "lines": "Toggle；普攻遠程 6 格\n50%ATK＋50%MATK；每秒 −10 HP／1 SP"},
        ],
        1,
    ),
    (
        "技能_03_通用被動.png",
        "自創技能｜通用被動 9508～9518",
        "全職業可學｜MaxLv1｜僅能力值（圖為摘要）",
        [
            {"id": 9508, "name": "負重增加", "lines": "負重 +4000"},
            {"id": 9509, "name": "敏捷提升", "lines": "AGI +5"},
            {"id": 9510, "name": "力量提升", "lines": "STR +5"},
            {"id": 9511, "name": "智慧提升", "lines": "INT +5"},
            {"id": 9512, "name": "幸運之星", "lines": "LUK +5"},
            {"id": 9513, "name": "命中提升", "lines": "DEX +5、HIT +10"},
            {"id": 9514, "name": "鋼鐵防護", "lines": "VIT +5、DEX +5"},
            {"id": 9515, "name": "生命提升", "lines": "MaxHP +200"},
            {"id": 9516, "name": "高級生命提升", "lines": "MaxHP +600（與 9515 疊 +800）"},
            {"id": 9517, "name": "魔力提升", "lines": "MaxSP +100"},
            {"id": 9518, "name": "高級魔力提升", "lines": "MaxSP +300（與 9517 疊 +400）"},
        ],
    ),
    (
        "技能_04_劍士線.png",
        "自創技能｜劍士／騎士／十字軍線",
        "一轉共用＋騎士＋十字軍｜書技顯示「其他」",
        [
            {"id": 9519, "name": "旋風斬", "lines": "5×5 八段各 ATK 220%（合計 1760%）可爆擊\nSP20｜冷卻縮短（純輸出系）｜劍士"},
            {"id": 9520, "name": "不屈意志", "lines": "被動：MaxHP／回血／暈眩減免等\nHP＜30% 減傷 10%"},
            {"id": 9529, "name": "龍之吐息", "lines": "ATK 1500% 火範圍\n附加：當前 HP×12%（對玩家上限 3000）｜騎士"},
            {"id": 9530, "name": "阿基里斯", "lines": "被動減傷（騎士）"},
            {"id": 9507, "name": "劍氣波", "lines": "十字軍 Toggle 遠程混合傷害（見書技圖）"},
            {"id": 9531, "name": "神聖之錘", "lines": "聖屬混合範圍（物理＋魔法段）｜十字軍"},
        ],
    ),
    (
        "技能_05_魔法師線.png",
        "自創技能｜魔法師／巫師／賢者線",
        "含雷雲／玻璃大砲書技＋職業自創",
        [
            {"id": 9505, "name": "雷雲風暴", "lines": "見核心書技（MATK 1500%／跳）"},
            {"id": 9506, "name": "玻璃大砲", "lines": "見核心書技（魔法 ×1.5）"},
            {"id": 9532, "name": "炎爆術", "lines": "單體火 MATK 1600%\nINT 每 10 點 +1% 再 +300% 傷害\n詠唱 1.2 秒｜冷卻 1.5 秒"},
            {"id": 9533, "name": "秘法屏障", "lines": "護盾吸收；破盾爆炸 MATK 1200%\n沉默機率等（詳見遊戲內）"},
            {"id": 9534, "name": "元素共鳴彈", "lines": "無屬 MATK 1200%｜有屬 1400%\n詠唱 0.8 秒｜冷卻 1.2 秒"},
            {"id": 9535, "name": "元素增幅", "lines": "被動：元素傷／穿透（賢者）"},
        ],
    ),
    (
        "技能_06_弓箭手獵人.png",
        "自創技能｜弓箭手／獵人",
        "穿雲箭對齊銳利射擊；樂器／鞭遠程適用",
        [
            {"id": 9521, "name": "穿雲箭", "lines": "遠程貫穿（倍率對齊銳利 Lv5×1.2）\n等級縮放 RE_LVL_DMOD(100)"},
            {"id": 9522, "name": "鷹眼", "lines": "被動 HIT／遠程物傷%（不加射程）"},
            {"id": 9536, "name": "瞄準射擊", "lines": "單體 ATK 1600%＋獵人印記\n詠唱 0.8 秒｜冷卻 1.5 秒"},
            {"id": 9537, "name": "獸王之心", "lines": "被動：閃光連擊觸發等"},
        ],
    ),
    (
        "技能_07_服事神官武僧.png",
        "自創技能｜服事／神官／武僧",
        "恢復祈禱為同畫面隊友 HoT",
        [
            {"id": 9523, "name": "恢復祈禱", "lines": "自身＋同畫面隊友持續治癒（以施放者計算）"},
            {"id": 9524, "name": "虔誠之心", "lines": "被動：受療／SP 自然回復等"},
            {"id": 9542, "name": "神聖新星", "lines": "範圍 MATK 1400% 聖（對不死 ×1.2）"},
            {"id": 9543, "name": "守護之靈", "lines": "致死保護向（冷卻維持較長）"},
            {"id": 9544, "name": "光明波", "lines": "聖波 ATK 1400%"},
            {"id": 9545, "name": "凝氣", "lines": "週期凝聚氣球（約每 3 秒）"},
        ],
    ),
    (
        "技能_08_商人鐵匠鍊金.png",
        "自創技能｜商人／鐵匠／鍊金",
        "金幣技消耗 Zeny",
        [
            {"id": 9525, "name": "金幣爆彈", "lines": "目標周圍 3×3 ATK 1500%（耗 Zeny）"},
            {"id": 9526, "name": "行商之道", "lines": "被動：推車減速豁免等"},
            {"id": 9546, "name": "重錘震地", "lines": "範圍 ATK 1500%"},
            {"id": 9547, "name": "淬鍊之魂", "lines": "精鍊相關 Buff"},
            {"id": 9548, "name": "生命體共鳴", "lines": "生命體強化"},
            {"id": 9549, "name": "藥劑精通", "lines": "被動：藥水效果"},
            {"id": 9571, "name": "重斧擊", "lines": "商人被動書：普攻 10% ×2＋暈（MaxLv1）"},
        ],
    ),
    (
        "技能_09_盜賊刺客流氓.png",
        "自創技能｜盜賊／刺客／流氓",
        "影襲／暗殺 PVP 減傷見 skill_damage_db（未改）",
        [
            {"id": 9527, "name": "影襲", "lines": "位移 ATK 2200%（攻城 CD 較長）"},
            {"id": 9528, "name": "閃電反射", "lines": "被動：迴避／反擊向"},
            {"id": 9550, "name": "暗殺", "lines": "刺客 ATK 2200%（隱匿限定）"},
            {"id": 9551, "name": "致命毒素", "lines": "被動／上毒向"},
            {"id": 9552, "name": "刀扇", "lines": "流氓範圍 ATK 1500%"},
            {"id": 9553, "name": "煙霧彈", "lines": "地面煙霧減命中"},
            {"id": 9570, "name": "雙重破壞", "lines": "普攻 33%：對怪 ×2｜對玩家 ×1.6（書 MaxLv1）"},
        ],
    ),
    (
        "技能_10_詩人舞孃.png",
        "自創技能｜詩人／舞孃",
        "迴響／旋鞭為高倍輸出",
        [
            {"id": 9538, "name": "迴響震波", "lines": "範圍遠程 ATK 1500%"},
            {"id": 9539, "name": "戰鬥之聲", "lines": "隊伍 Buff（ATK／MATK 等）"},
            {"id": 9540, "name": "旋鞭亂舞", "lines": "雙段各 ATK 750%（合計 1500%）"},
            {"id": 9541, "name": "療癒華爾滋", "lines": "輔助恢復"},
        ],
    ),
    (
        "技能_11_跆拳拳聖靈媒.png",
        "自創技能｜跆拳／拳聖／靈媒",
        "日月星爆站位加成 ×1.3",
        [
            {"id": 9554, "name": "旋風飛踢", "lines": "突進 ATK 1500%"},
            {"id": 9555, "name": "武者之心", "lines": "被動"},
            {"id": 9556, "name": "日月星爆", "lines": "ATK 1400%（登記地／怪 ×1.3）"},
            {"id": 9557, "name": "月之姿態", "lines": "姿態 Toggle"},
            {"id": 9558, "name": "靈魂爆破", "lines": "MATK 1500%（低 HP 加成）\n詠唱 0.8 秒"},
            {"id": 9559, "name": "靈魂汲取", "lines": "擊殺回復"},
        ],
    ),
    (
        "技能_12_超初槍手忍者.png",
        "自創技能｜超初／槍手／忍者",
        "手裏劍技消耗手裏劍道具",
        [
            {"id": 9560, "name": "嫩寶殼投擲", "lines": "ATK 1300%"},
            {"id": 9561, "name": "初心守護", "lines": "被動防護"},
            {"id": 9562, "name": "穿甲彈", "lines": "ATK 1600%（無視部分 DEF）"},
            {"id": 9563, "name": "幸運硬幣", "lines": "自動獲得硬幣"},
            {"id": 9564, "name": "手裏劍亂舞", "lines": "三段各 ATK 550%（合計 1650%）"},
            {"id": 9565, "name": "暗器精通", "lines": "被動：投擲 +10%"},
        ],
    ),
    (
        "技能_13_附魔自動施放.png",
        "自創技能｜附魔自動施放 9566～9568",
        "不可學習｜對玩家 −50%（skill_damage_db）",
        [
            {"id": 9566, "name": "弒神之箭", "lines": "弓普攻 10%：ATK 1200%（跟箭屬）"},
            {"id": 9567, "name": "雷霆萬鈞", "lines": "杖附魔 10%：MATK 300%×5 段風"},
            {"id": 9568, "name": "慧心", "lines": "普攻／技 10%：MATK300%＋ATK300% 混合"},
        ],
        1,
    ),
    (
        "技能_14_召喚術詳解.png",
        "自創技能｜召喚術 9569",
        "祭司系書 39310｜城鎮不可召喚｜詳細數值見遊戲內說明",
        [
            {"id": 9569, "name": "召喚術", "lines": "Lv1～10 選魔物協戰（跟主人打怪）\n魔物強度隨技能等級｜非 PVP 召喚物"},
        ],
        1,
    ),
]


def main() -> None:
    written = []
    for item in SLIDES:
        if len(item) == 5:
            fname, title, sub, skills, cols = item
        elif len(item) == 4:
            fname, title, sub, skills = item
            cols = 2
        else:
            raise ValueError(item)
        p = draw_slide(title, sub, skills, fname, cols=cols)
        written.append(str(p))
        print("OK", fname, p.stat().st_size)
    print("Wrote", len(written), "files to", OUT_DIRS[0], "and", OUT_DIRS[1])


if __name__ == "__main__":
    main()