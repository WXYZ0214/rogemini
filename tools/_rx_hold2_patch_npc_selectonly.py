# -*- coding: utf-8 -*-
"""Patch FrRxHold2 NPC: remove online purge; select-2 only. Big5/CP950 bytes."""
from __future__ import annotations

import hashlib
import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
NPC = ROOT / "npc" / "custom" / "補償_RX刷幣清卡選2_20261216.txt"
PROD = Path(r"C:\Users\adi\Desktop\開服\npc\custom\補償_RX刷幣清卡選2_20261216.txt")


def main():
    raw = NPC.read_bytes()
    bak = NPC.with_suffix(NPC.suffix + f".bak_offlinepurge_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    bak.write_bytes(raw)
    text = raw.decode("cp950")

    text = text.replace(
        "//= RX Flow B 2026-12-16: clear group MVP+BOSS, main picks 2\r\n"
        "//= Pool = pre-clear held kinds per group; Main only\r\n"
        "//= Flags: #FR_RX_HOLD2 done; #FR_RX_HOLD2_CLR purged; $FR_RX_HOLD2_G* group done\r\n"
        "//= Clear skips mail_attachments (RODEX restore safe)",
        "//= RX Flow B 2026-12-16: offline purge done; main picks 2 only\r\n"
        "//= Pool = pre-clear held kinds per group; Main only\r\n"
        "//= Flags: #FR_RX_HOLD2 done; #FR_RX_HOLD2_CLR ready; $FR_RX_HOLD2_G* group done\r\n"
        "//= MVP+BOSS purged offline SQL (inv/cart/stor); NOT mail",
    )

    text = text.replace(
        'dispbottom "【RX補償】請改用本組主帳領取（清卡後選 2 張）。分身無法領取。";',
        'dispbottom "【RX補償】請改用本組主帳領取（選 2 張）。分身無法領取。";',
    )
    text = text.replace(
        'dispbottom "【RX補償】約 15 秒後開啟清卡選卡（亦可至普隆德拉 156,177 NPC）。";',
        'dispbottom "【RX補償】約 15 秒後開啟選卡（亦可至普隆德拉 156,177 NPC）。";',
    )

    old_start = (
        '\tmes "【RX補償】";\r\n'
        '\tmes "將清除同組所有帳目前持有的 MVP＋BOSS（含插卡／推車／四倉）。";\r\n'
        '\tmes "信箱附件（舊卡換幣寄回）不會被清掉。";\r\n'
        '\tmes "清除後可選 ^0000FF2^000000 張（第2張不可與第1張同 ID）。";\r\n'
        "\tnext;\r\n"
        "\tif (#FR_RX_HOLD2_CLR) {\r\n"
        '\t\tmes "先前已清除，直接選卡。";\r\n'
        "\t\tnext;\r\n"
        "\t\tgoto L_BuildMenu;\r\n"
        "\t}\r\n"
        '\t.@menu_c$ = "確認清除並選卡:取消";\r\n'
        "L_Confirm:\r\n"
        "\t.@sc = prompt(.@menu_c$);\r\n"
        "\tif (.@sc == 255 || .@sc != 1) {\r\n"
        '\t\tmes "請確認後再繼續（不可取消結束）。";\r\n'
        "\t\tnext;\r\n"
        "\t\tgoto L_Confirm;\r\n"
        "\t}\r\n"
        '\tmes "清除中，請稍候…";\r\n'
        "\tclose2;\r\n"
        "\tcallsub L_PurgeGroup;\r\n"
        "\t#FR_RX_HOLD2_CLR = 1;\r\n"
        '\tdispbottom "【RX補償】同組 MVP/BOSS 已清除，請繼續選卡。";\r\n'
        "L_BuildMenu:\r\n"
        '\tmes "【RX補償】請選第 1 張：";'
    )
    new_start = (
        '\tmes "【RX補償】";\r\n'
        '\tmes "同組 MVP＋BOSS 已於開服前離線清除（含插卡／推車／四倉）。";\r\n'
        '\tmes "信箱附件（舊卡換幣寄回）不會被清掉，且不占選額。";\r\n'
        '\tmes "請從清前卡種選 ^0000FF2^000000 張（第2張不可與第1張同 ID）。";\r\n'
        "\tnext;\r\n"
        "\t#FR_RX_HOLD2_CLR = 1;\r\n"
        "L_BuildMenu:\r\n"
        '\tmes "【RX補償】請選第 1 張：";'
    )
    if old_start not in text:
        idx = text.find("將清除同組")
        raise SystemExit(f"OLD_START missing idx={idx} sniff={text[idx-20:idx+120]!r}")
    text = text.replace(old_start, new_start)

    text = text.replace(
        'mes "負重或空格不足。卡已清除，請清出空間後找 NPC 重選（尚未結案）。";',
        'mes "負重或空格不足。請清出空間後找 NPC 重選（尚未結案）。";',
    )

    m = re.search(r"\r\nL_InPool:\r\n.*?\r\n\treturn;\r\n\}", text, flags=re.S)
    if not m:
        raise SystemExit("L_InPool..L_PurgeAidSQL block not found")
    text = text[: m.start()] + "\r\n}" + text[m.end() :]
    text = re.sub(r"\}\r\n\}", "}", text)

    text = text.replace("\r\n", "\n").replace("\n", "\r\n")
    out = text.encode("cp950")
    NPC.write_bytes(out)
    md5 = hashlib.md5(out).hexdigest().upper()

    # sync to 開服 with backup
    if PROD.exists():
        pbak_dir = Path(r"C:\Users\adi\Desktop\開服\backup") / f"rx_hold2_selectonly_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        pbak_dir.mkdir(parents=True, exist_ok=True)
        dest_rel = pbak_dir / "npc" / "custom"
        dest_rel.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROD, dest_rel / PROD.name)
        PROD.write_bytes(out)
        prod_md5 = hashlib.md5(PROD.read_bytes()).hexdigest().upper()
    else:
        pbak_dir = None
        prod_md5 = None

    t2 = out.decode("cp950")
    checks = {
        "L_PurgeGroup": "L_PurgeGroup" in t2,
        "L_StripLocal": "L_StripLocal" in t2,
        "L_PurgeAidSQL": "L_PurgeAidSQL" in t2,
        "L_InPool": "L_InPool" in t2,
        "將清除同組": "將清除同組" in t2,
        "離線清除": "離線清除" in t2,
        "L_BuildMenu": "L_BuildMenu:" in t2,
        "checkweight": "checkweight(" in t2,
        "prompt": "prompt(" in t2,
    }
    print("bak", bak.name)
    print("md5", md5)
    print("prod_md5", prod_md5)
    print("prod_bak", pbak_dir)
    print("checks", checks)
    if any(checks[k] for k in ("L_PurgeGroup", "L_StripLocal", "L_PurgeAidSQL", "L_InPool", "將清除同組")):
        raise SystemExit("purge remnants remain")
    if not checks["離線清除"] or not checks["L_BuildMenu"]:
        raise SystemExit("expected new text missing")


if __name__ == "__main__":
    main()
