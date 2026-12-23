# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
p = ROOT / "record.md"
t = p.read_text(encoding="utf-8")
row = (
    "| 2026-12-16 00:46 | **方案A：離線清 MVP/BOSS＋NPC 改選2 only** | "
    "3306+3308；`npc/custom/補償_RX刷幣清卡選2_20261216.txt` MD5 "
    "**`09B35D33…`→`A41731D66E54CD1A659C724AB8B98EEC`**（測服=正式）；"
    "寄回檔 MD5 **`2AF8033385D4505484EB0C0B71017871`** 未動；"
    "備份 `backup/rx_hold2_flowb_20261216/purge_offline_20261216_004545/`、"
    "`開服\\backup\\rx_hold2_selectonly_20261216_004612\\` | "
    "**4384=三頭龍卡片（BOSS）**。82 AID 清前 units **502**→清後 **0**"
    "（散卡 DELETE、插卡欄歸0、不刪裝備、不碰 mail）。"
    "腳本拿掉 L_StripLocal／L_PurgeAidSQL 等，只主帳選2＋合併 checkweight＋prompt。"
    "encoding strict 0/0。寄回 pending 仍：小瑄 2000411／AID 2000326 **4384×1**"
    "（`$RX_HOLD2_MAIL_1216`）。**map 未開→未 loadnpc**。 |\n"
)
if "方案A：離線清 MVP/BOSS" in t:
    print("already logged")
else:
    p.write_text(row + t, encoding="utf-8")
    print("record ok")

(ROOT / "backup" / "rx_hold2_flowb_20261216" / "npc_flowb_md5.txt").write_text(
    "補償_RX刷幣清卡選2_20261216.txt A41731D66E54CD1A659C724AB8B98EEC\n"
    "補償_RX舊卡換幣寄回_20261216.txt 2AF8033385D4505484EB0C0B71017871\n",
    encoding="utf-8",
)
print("md5txt updated")
