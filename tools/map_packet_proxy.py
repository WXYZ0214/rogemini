#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本機 RO 封包監控（自由封包監控 / Pandas 測試服）

不需 Wireshark / Npcap。流程：
  freero.exe → 6902(login) → 6901
            → 6123(char)  → 6122  （略過開頭裸 AID；改寫地圖埠為 5123）
            → 5123(map)   → 5122  （記錄公會相關封包）

CHAR 注意：進線後伺服器先送 4-byte account_id（非封包），切包時必須略過，
否則會把 AID 誤當 opcode 卡住 S→C（客戶端停在公告／請稍後）。

MAP 注意：PACKETVER>=20070521 送的是 0x0283 ZC_AID（6 bytes），不是裸 AID；
勿對 MAP 啟用裸 AID 剝除（會切掉 0x0283 前 4 bytes 造成錯位）。
MAP 進圖後若缺固定長定義（如 0x0b18），未知 opcode 會把 payload 當成長度，
大包被切碎後出現假 0x0441（ZC_SKILLINFO_DELETE len=4）洪水。

另：clif_packetdb 若用 HEADER_* + sizeof()，regex 抓不到長度。
常見漏網：0x01c8（道具使用 ACK，固定 15）→ 把 index 當 plen → 下一包 AID 變假 0x8498；
0x0298（租借倒數，固定 10）→ itemId 高位當 plen → RAW 一次吞萬字節（含 inventory）；
0x0a30（名牌／HP%，固定 106）／0x0adf（NPC 名，固定 58）／0x080e（隊內 HP，固定 14）
→ 缺則把 AID 低 16-bit 當 plen（常 >32768）→ UNPARSEABLE 整段 RAW（開頭 30 0A／DF 0A／0E 08）。
"""

from __future__ import annotations

import argparse
import re
import socket
import struct
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parents[1]
PACKET_DB_PATH = ROOT / "src" / "map" / "clif_packetdb.hpp"
DEFAULT_LOG = ROOT / "log" / "map_packet_proxy.log"
DEFAULT_CLIENTINFO = Path(r"C:\Users\adi\Desktop\自由仙境\data\clientinfo.xml")
DEFAULT_SCLIENTINFO = Path(r"C:\Users\adi\Desktop\自由仙境\data\sclientinfo.xml")

GUILD_OPCODES = {
    0x014d: "CZ_GUILD_CHECK_MASTER",
    0x014f: "CZ_REQ_GUILD_MENU",
    0x0447: "CZ_BLOCKING_PLAY_CANCEL",
    0x0bb0: "CZ_APPROXIMATE_ACTOR",
    0x02f7: "ZC_UPDATE_GDID (belonginfo)",
    0x016c: "ZC_UPDATE_GDID (old)",
    0x014e: "ZC_ACK_GUILD_MENUINTERFACE",
    0x0b1b: "ZC_NOTIFY_ACTORINIT (0x0b1b)",
    0x0ac5: "CH_SELECT_CHAR_GO_TO_MAP",
    0x0071: "CH_SELECT_CHAR_GO_TO_MAP (old)",
    0x0ac4: "AC_ACCEPT_LOGIN",
    0x0069: "AC_ACCEPT_LOGIN (old)",
    0x0b18: "ZC_EXTEND_BODYITEM_SIZE",  # 非公會；固定 4 bytes
    0x0b7b: "ZC_GUILD_INFO (20200902+)",
    0x0a84: "ZC_GUILD_INFO (2016)",
    0x01b6: "ZC_GUILD_INFO (old)",
    0x016f: "ZC_GUILD_NOTICE",
    0x014c: "ZC_MYGUILD_BASIC_INFO",
    0x016d: "ZC_UPDATE_CHARSTAT (guild member)",
    0x01f2: "ZC_UPDATE_CHARSTAT2",
}

# 戰鬥／移動（session／all 模式標註用；含進圖相關）
COMBAT_OPCODES = {
    0x0437: "CZ_REQUEST_ACT (ActionRequest)",
    0x0089: "CZ_REQUEST_ACT (old)",
    0x08c8: "ZC_NOTIFY_ACT3 (damage/action)",
    0x02e1: "ZC_NOTIFY_ACT2 (damage)",
    0x008a: "ZC_NOTIFY_ACT (damage)",
    0x0087: "ZC_NOTIFY_PLAYERMOVE",
    0x0086: "ZC_NOTIFY_MOVE",
    0x0091: "ZC_NPCACK_MAPMOVE / changemap",
    0x035f: "CZ_REQUEST_MOVE (WalkToXY)",
    0x0436: "CZ_ENTER / WantToConnection",
    0x0283: "ZC_AID",
    0x01c8: "ZC_USE_ITEM_ACK",
    0x00b0: "ZC_PAR_CHANGE (HP/SP…)",
    0x00b1: "ZC_LONGPAR_CHANGE",
    0x0a30: "ZC_ACK_REQNAMEALL (nameplate/HP%)",
    0x0adf: "ZC_ACK_REQNAMEALL_NPC",
    0x080e: "ZC_NOTIFY_HP_TO_GROUPM",
    0x0441: "ZC_SKILLINFO_DELETE",
    0x0b08: "ZC_INVENTORY_START",
    0x0b09: "ZC_INVENTORY_ITEMLIST_NORMAL",
    0x0b39: "ZC_INVENTORY_ITEMLIST_EQUIP",
    0x0b0b: "ZC_INVENTORY_END",
}

# combat 記錄模式：只看打怪／走路／道具 ACK，略過 0x0441 技能清列表洗版
COMBAT_LOG_OPCODES = frozenset(
    {
        0x0437,
        0x0089,
        0x08c8,
        0x02e1,
        0x008a,
        0x0087,
        0x0086,
        0x0091,
        0x035f,
        0x01c8,
        0x00b0,
        0x00b1,
    }
)

LOGIN_CHAR_OPCODES = {
    0x0064: "CA_LOGIN",
    0x0825: "CA_LOGIN2",
    0x0acf: "CA_LOGIN3",
    0x0ac4: "AC_ACCEPT_LOGIN",
    0x0069: "AC_ACCEPT_LOGIN (old)",
    0x0065: "CH_ENTER",
    0x0066: "CH_SELECT_CHAR",
    0x006b: "HC_ACCEPT_ENTER",
    0x082d: "HC_ACCEPT_ENTER (slots)",
    0x09a0: "HC_CHARLIST_NOTIFY",
    0x09a1: "CH_CHARLIST_REQ",
    0x099d: "HC_ACK_CHARINFO_PER_PAGE",
    0x0b72: "HC_ACK_CHARINFO_PER_PAGE (2025+)",
    0x020d: "HC_BLOCK_CHARACTER",
    0x08b9: "HC_SECOND_PASSWD_LOGIN",
    0x0ac5: "HC_NOTIFY_ZONESVR / GO_TO_MAP",
    0x0071: "HC_NOTIFY_ZONESVR (old)",
}

# session = 全 MAP + Login/Char 關鍵封包 + 公會高亮
# combat = 僅打怪／走路／HP 與道具 ACK（略過 0x0441 洗版）
LOG_MODE_ALL = "all"
LOG_MODE_SESSION = "session"
LOG_MODE_GUILD = "guild"
LOG_MODE_COMBAT = "combat"

# PACKET_AC_ACCEPT_LOGIN（PACKETVER>=20170315 / 0x0ac4）：
#   header = 2+2+4+4+4+4+26+1+WEB_AUTH_TOKEN_LENGTH(17) = 64
#   sub    = ip4+port2+name20+users2+type2+new2+unknown128 = 160
# 舊常數 69/158 會讓 while 永不進入 → char 埠不改寫 → 客戶端直連 6122/5122 繞過監控
AC_ACCEPT_LOGIN_HEADER_2017 = 64
AC_ACCEPT_LOGIN_SUB_2017 = 160
# 舊版 0x0069（無 token）：2+2+4+4+4+4+26+1 = 47；sub = 32
AC_ACCEPT_LOGIN_HEADER_OLD = 47
AC_ACCEPT_LOGIN_SUB_OLD = 32

LogCallback = Callable[[str, str], None]  # line, tag: guild/login/status/raw/none
StatusCallback = Callable[[str], None]


@dataclass
class ProxyConfig:
    login_listen: int = 6902
    login_target: int = 6901
    char_listen: int = 6123
    char_target: int = 6122
    map_listen: int = 5123
    map_target: int = 5122
    log_path: Path = DEFAULT_LOG
    log_mode: str = LOG_MODE_SESSION
    guild_only: bool = False  # 相容舊參數；True 時等同 LOG_MODE_GUILD
    map_only: bool = False
    target_host: str = "127.0.0.1"

    def effective_log_mode(self) -> str:
        if self.guild_only:
            return LOG_MODE_GUILD
        return self.log_mode


def load_packet_db(path: Path) -> dict[int, int]:
    db: dict[int, int] = {}
    if not path.is_file():
        return db
    text = path.read_text(encoding="utf-8", errors="ignore")
    for m in re.finditer(
        r"(?:parseable_packet|packet)\s*\(\s*(0x[0-9a-fA-F]+)\s*,\s*(-?\d+)",
        text,
    ):
        op = int(m.group(1), 16)
        ln = int(m.group(2))
        db[op] = ln
    return db


# clif_packetdb.hpp 含多個 PACKETVER 區塊，純 regex 會「最後寫入覆蓋」→ 長度錯。
# 以下以本服 PACKETVER 20250716（對照 EXE 掛鉤實測）強制覆寫。
#
# CHAR 注意：0x09a0 的 offset+2 是 TotalCnt（uint32），不是封包長度！
# 若缺固定長度，未知 opcode 會把 TotalCnt 低 16-bit 當 plen（例 TotalCnt=5→切成 5 bytes），
# 在 server_patch 路徑下末尾 1 byte 卡在 buffer 永不轉發 → 客戶端卡選角、不發 0x09a1。
PACKETVER_20250716_LEN: dict[int, int] = {
    0x035f: 5,   # CZ_REQUEST_MOVE / WalkToXY
    0x0360: 6,   # CZ_REQUEST_TIME / TickSend
    0x0437: 7,   # CZ_REQUEST_ACT / ActionRequest
    0x0438: 10,  # CZ_USE_SKILL / UseSkillToId
    0x0439: 8,   # CZ_USE_ITEM
    0x007d: 2,   # CZ_NOTIFY_ACTORINIT / LoadEndAck
    0x0085: 5,   # 舊 Walk（少數情況）
    0x0089: 7,   # 舊 Action
    0x014d: 2,
    0x014f: 6,
    0x0447: 2,   # CZ_BLOCKING_PLAY_CANCEL
    0x0bb0: 9,
    0x0ac5: 156,  # HC_NOTIFY_ZONESVR（PACKETVER>=20170315）；mapPort@offset 26
    0x0071: 28,   # HC_NOTIFY_ZONESVR (old)
    0x0b1b: 2,   # ZC_NOTIFY_ACTORINIT
    0x0b1c: 8,   # CZ_PING_LIVE
    0x014e: 6,   # ZC_ACK_GUILD_MENUINTERFACE（type+menuFlag.L）；誤設 2 會把 flag 當下一包 opcode
    0x02f7: -1,
    0x016c: -1,
    0x007f: 6,   # ZC_NOTIFY_TIME
    0x018a: 4,   # CZ_REQ_DISCONNECT
    0x021d: 6,
    0x0368: 6,   # CZ_REQNAME
    # --- CHAR 選角流程（固定長／變長）---
    0x0065: 17,  # CH_ENTER
    0x0066: 3,   # CH_SELECT_CHAR
    0x006b: -1,  # HC_ACCEPT_ENTER（變長；長度在 offset+2）
    0x082d: 29,  # HC_ACCEPT_ENTER (slots)
    0x09a0: 6,   # HC_CHARLIST_NOTIFY（本服非 RE 20151001–20180103 區間）
    0x09a1: 2,   # CH_CHARLIST_REQ（客戶端請求分頁角色 → 伺服器回 0x0b72）
    0x020d: -1,  # HC_BLOCK_CHARACTER
    0x099d: -1,  # HC_ACK_CHARINFO_PER_PAGE (舊)
    0x0b72: -1,  # HC_ACK_CHARINFO_PER_PAGE (2025+)
    0x08b9: 12,  # HC_SECOND_PASSWD_LOGIN（常見固定長；不足再改）
    # --- MAP 進圖／公會／背包（clif_packetdb 宏或 PACKETVER 區塊未進 regex）---
    # 0x0b18 若缺：會把 expansionSize 當 plen → 吞掉後續公會公告 → 假 0x0441 洪水
    0x0b18: 4,    # ZC_EXTEND_BODYITEM_SIZE（packetType+expansionSize）
    0x0b7b: 118,  # ZC_GUILD_INFO（PACKETVER>=20200902；固定，長度不在 +2）
    0x0a84: 94,   # ZC_GUILD_INFO（2016）
    0x016f: 182,  # ZC_GUILD_NOTICE（subject60+notice120）
    0x0283: 6,    # ZC_AID（MAP 進線；非裸 AID）
    0x0436: 26,   # CZ_ENTER / WantToConnection（本服 packet_db／實測；勿用舊 shuffle 19）
    0x02eb: 13,   # ZC_ACCEPT_ENTER2 / authok
    0x0b08: -1,   # ZC_INVENTORY_START（變長）
    0x0b09: -1,   # ZC_INVENTORY_ITEMLIST_NORMAL（宏 inventorylistnormalType）
    0x0b39: -1,   # ZC_INVENTORY_ITEMLIST_EQUIP（20200916+）
    0x0b0a: -1,   # 舊 equip list
    0x0b0b: 4,    # ZC_INVENTORY_END（type+invType+flag）
    0x0b14: 2,    # CZ_REQ_OPEN_MSGBOX_EXTEND_BODYITEM_SIZE
    0x0b15: 7,    # ZC_ACK_OPEN_MSGBOX_EXTEND_BODYITEM_SIZE
    0x0b16: 2,    # CZ_REQ_EXTEND_BODYITEM_SIZE
    0x0b17: 3,    # ZC_ACK_EXTEND_BODYITEM_SIZE
    0x0441: 4,    # ZC_SKILLINFO_DELETE（真封包；洪水＝切包已錯位）
    # --- 道具／外觀／名稱（HEADER+sizeof 抓不到；缺則切包失真）---
    # 0x01c8：無長度欄；+2 是 index。誤當變長會切成 index 長度→下一段 AID 變假 0x8498
    0x01c8: 15,   # ZC_USE_ITEM_ACK（type+index+itemId.L+AID.L+amount+result）
    0x0298: 10,   # ZC_CASH_TIME_COUNTER（type+itemId.L+seconds.L）；缺→itemId 當 plen→巨型 RAW
    0x0299: 8,    # ZC_CASH_ITEM_DELETE（type+index+itemId.L）
    0x0ade: 6,    # weight limit %（type+percent.L）
    0x01d7: 15,   # ZC_SPRITE_CHANGE／sendLook（type+AID+look+val.L+val2.L）；db 舊值 11 會錯
    # 0x0a30：HEADER+sizeof；name 常含 "Lv. N | HP: N%"（clif 自訂名牌）
    0x0a30: 106,  # ZC_ACK_REQNAMEALL（gid+4×NAME24+title_id）；缺→AID 當 plen→RAW
    0x0adf: 58,   # ZC_ACK_REQNAMEALL_NPC（gid+groupId+name24+title24）；缺→RAW DF 0A…
    0x080e: 14,   # ZC_NOTIFY_HP_TO_GROUPM（AID+hp.L+maxhp.L；非 ZERO）；缺→AID 當 plen→RAW 0E 08…
    0x01f3: 10,   # ZC_NOTIFY_EFFECT2 等（db 有；保險覆寫）
    0x013a: 4,    # ZC_ATTACK_RANGE
    0x00b0: 8,    # ZC_PAR_CHANGE
    0x00b1: 8,    # ZC_LONGPAR_CHANGE
    0x0080: 7,    # ZC_NOTIFY_VANISH
    0x0088: 10,   # ZC_STOPMOVE
    # --- 戰鬥傷害／動作 ---
    0x08c8: 34,   # ZC_NOTIFY_ACT3
    0x02e1: 33,   # ZC_NOTIFY_ACT2
    0x008a: 29,   # ZC_NOTIFY_ACT
    0x0087: 12,   # ZC_NOTIFY_PLAYERMOVE
    0x0086: 16,   # ZC_NOTIFY_MOVE
    0x0091: 22,   # changemap
}


def build_default_packet_db() -> dict[int, int]:
    packet_db = load_packet_db(PACKET_DB_PATH)
    packet_db.update(PACKETVER_20250716_LEN)
    return packet_db


def hex_preview(data: bytes, limit: int = 64) -> str:
    chunk = data[:limit]
    s = " ".join(f"{b:02X}" for b in chunk)
    if len(data) > limit:
        s += f" ... (+{len(data) - limit})"
    return s


GUILD_MENU_TYPES = {
    0: "basic+alliance+castle",
    1: "members",
    2: "positions",
    3: "skills",
    4: "expulsion",
    5: "GM_ALLGUILDLIST",
    6: "notice",
}


ACTION_REQUEST_TYPES = {
    0: "attack",
    2: "sit",
    3: "stand",
    7: "attack_no_motion",  # continuous attack
}

# ZC_NOTIFY_ACT* type（見 clif.hpp e_damage_type／clif_damage 註解）
DAMAGE_ACT_TYPES = {
    0: "normal",
    1: "pickup",
    2: "sit",
    3: "stand",
    4: "endure",
    5: "splash",
    6: "skill",
    7: "repeat",
    8: "multi",
    9: "multi_endure",
    10: "crit",
    11: "lucky",
    12: "touch",
    13: "multi_crit",
}


def _damage_type_name(typ: int) -> str:
    return DAMAGE_ACT_TYPES.get(typ, "?")


def _damage_display_note(dmg: int, dmg2: int, div_: int, typ: int, dmotion: int) -> str:
    """對照客戶端顯示語意（非 proxy 解碼錯）。

    - dmg==0 + type normal → 畫面 Miss
    - type==11 → Lucky dodge
    - dmg<0（常見 DEF 扣完殘值，如 -15；或 HideDamage= -div）→ 有揮砍、不顯示數字、也不顯示 Miss
    - dmg>0 → 正常傷害數字（客戶端常顯示 dmg/div）
    """
    if typ == 11:
        return " [Lucky]"
    if dmg == 0 and dmg2 == 0 and typ in (0, 4, 8, 9, 10, 13):
        return " [Miss]"
    if dmg < 0 or dmg2 < 0:
        # HideDamage：damage=div*-1 且 dmg2 同號；DEF 殘值：常為負數且 dmotion=0、dmg2=0
        if div_ > 0 and dmg == -div_ and (dmg2 == 0 or dmg2 == -div_):
            return " [HideDamage/no_number]"
        if dmotion == 0:
            return " [DEF_absorb_neg/no_Miss_no_number]"
        return " [neg_dmg/no_number]"
    return ""


def decode_packet_extra(pkt: bytes) -> str:
    if len(pkt) < 2:
        return ""
    op = struct.unpack_from("<H", pkt, 0)[0]
    if op == 0x014f and len(pkt) >= 6:
        menu_type = struct.unpack_from("<I", pkt, 2)[0]
        label = GUILD_MENU_TYPES.get(menu_type, "?")
        return f"menuType={menu_type} ({label})"
    if op == 0x0ac4 and len(pkt) >= 4:
        ports = _ac_accept_ports(pkt)
        if ports:
            return "charPorts=" + ",".join(str(p) for p in ports)
    if op == 0x09a0 and len(pkt) >= 6:
        pages = struct.unpack_from("<I", pkt, 2)[0]
        return f"pages={pages}"
    if op in (0x0ac5, 0x0071) and len(pkt) >= 28:
        port = struct.unpack_from("<H", pkt, 26)[0]
        return f"mapPort={port}"
    if op in (0x02f7, 0x016c):
        return decode_gdid(pkt)
    if op == 0x0b18 and len(pkt) >= 4:
        expand = struct.unpack_from("<H", pkt, 2)[0]
        return f"expansionSize={expand}"
    if op == 0x0283 and len(pkt) >= 6:
        aid = struct.unpack_from("<I", pkt, 2)[0]
        return f"AID={aid}"
    if op == 0x0437 and len(pkt) >= 7:
        target = struct.unpack_from("<I", pkt, 2)[0]
        action = pkt[6]
        return f"target={target} action={action} ({ACTION_REQUEST_TYPES.get(action, '?')})"
    if op == 0x08c8 and len(pkt) >= 34:
        src, dst, _tick, amotion, dmotion, dmg = struct.unpack_from("<IIIIIi", pkt, 2)
        is_sp = pkt[26]
        div_, typ = struct.unpack_from("<HB", pkt, 27)
        dmg2 = struct.unpack_from("<i", pkt, 30)[0]
        note = _damage_display_note(dmg, dmg2, div_, typ, dmotion)
        return (
            f"src={src} dst={dst} dmg={dmg} div={div_} type={typ}({_damage_type_name(typ)}) "
            f"sp={is_sp} dmg2={dmg2} amotion={amotion} dmotion={dmotion}{note}"
        )
    if op == 0x02e1 and len(pkt) >= 33:
        src, dst, _tick, amotion, dmotion, dmg = struct.unpack_from("<IIIIIi", pkt, 2)
        div_, typ = struct.unpack_from("<HB", pkt, 26)
        dmg2 = struct.unpack_from("<i", pkt, 29)[0]
        note = _damage_display_note(dmg, dmg2, div_, typ, dmotion)
        return (
            f"src={src} dst={dst} dmg={dmg} div={div_} type={typ}({_damage_type_name(typ)}) "
            f"dmg2={dmg2} amotion={amotion} dmotion={dmotion}{note}"
        )
    if op == 0x008a and len(pkt) >= 29:
        src, dst = struct.unpack_from("<II", pkt, 2)
        dmg = struct.unpack_from("<h", pkt, 20)[0]
        div_, typ = struct.unpack_from("<HB", pkt, 22)
        dmotion = struct.unpack_from("<I", pkt, 16)[0] if len(pkt) >= 20 else 0
        note = _damage_display_note(dmg, 0, div_, typ, dmotion)
        return f"src={src} dst={dst} dmg={dmg} div={div_} type={typ}({_damage_type_name(typ)}){note}"
    if op == 0x0091 and len(pkt) >= 18:
        mapname = pkt[2:18].split(b"\x00", 1)[0]
        try:
            map_s = mapname.decode("ascii", errors="replace")
        except Exception:
            map_s = repr(mapname)
        return f"map={map_s}"
    if op == 0x0441 and len(pkt) >= 4:
        skill_id = struct.unpack_from("<H", pkt, 2)[0]
        return f"skillId={skill_id}"
    if op == 0x01c8 and len(pkt) >= 15:
        index, item_id, aid = struct.unpack_from("<HII", pkt, 2)
        amount, result = struct.unpack_from("<HB", pkt, 12)
        return f"index={index} itemId={item_id} AID={aid} amount={amount} ok={result}"
    if op == 0x0298 and len(pkt) >= 10:
        item_id, seconds = struct.unpack_from("<II", pkt, 2)
        return f"itemId={item_id} seconds={seconds}"
    if op == 0x0a30 and len(pkt) >= 30:
        gid = struct.unpack_from("<I", pkt, 2)[0]
        name = pkt[6:30].split(b"\x00", 1)[0]
        try:
            name_s = name.decode("cp950", errors="replace")
        except Exception:
            name_s = repr(name)
        return f"gid={gid} name={name_s!r}"
    if op == 0x0adf and len(pkt) >= 34:
        gid, group_id = struct.unpack_from("<II", pkt, 2)
        name = pkt[10:34].split(b"\x00", 1)[0]
        try:
            name_s = name.decode("cp950", errors="replace")
        except Exception:
            name_s = repr(name)
        title = b""
        if len(pkt) >= 58:
            title = pkt[34:58].split(b"\x00", 1)[0]
        try:
            title_s = title.decode("cp950", errors="replace") if title else ""
        except Exception:
            title_s = repr(title)
        extra = f"gid={gid} group={group_id} name={name_s!r}"
        if title_s:
            extra += f" title={title_s!r}"
        return extra
    if op == 0x080e and len(pkt) >= 14:
        aid, hp, maxhp = struct.unpack_from("<Iii", pkt, 2)
        return f"AID={aid} hp={hp}/{maxhp}"
    return ""


def _ac_accept_layout(total: int) -> tuple[int, int] | None:
    """依封包總長挑出正確 header/sub（避免常數與 PACKETVER 再漂）。"""
    candidates = (
        (AC_ACCEPT_LOGIN_HEADER_2017, AC_ACCEPT_LOGIN_SUB_2017),
        (AC_ACCEPT_LOGIN_HEADER_OLD, AC_ACCEPT_LOGIN_SUB_OLD),
        # 相容誤設過的舊常數（若某版剛好對得上）
        (69, 158),
        (66, 158),
        (43, 32),
    )
    for header, sub in candidates:
        rem = total - header
        if rem > 0 and rem % sub == 0:
            return header, sub
    return None


def _ac_accept_ports(pkt: bytes) -> list[int]:
    if len(pkt) < 4:
        return []
    total = struct.unpack_from("<H", pkt, 2)[0]
    if total > len(pkt):
        total = len(pkt)
    layout = _ac_accept_layout(total)
    if not layout:
        return []
    header, sub = layout
    ports: list[int] = []
    offset = header
    while offset + sub <= total:
        ports.append(struct.unpack_from("<H", pkt, offset + 4)[0])
        offset += sub
    return ports


def decode_gdid(pkt: bytes) -> str:
    if len(pkt) < 2:
        return ""
    op = struct.unpack_from("<H", pkt, 0)[0]
    if op == 0x02f7 and len(pkt) >= 43:
        guild_id, emblem, mode, is_master, _inter = struct.unpack_from("<IiIBi", pkt, 2)
        master_gid = struct.unpack_from("<I", pkt, 39)[0]
        name = pkt[19:43].split(b"\x00", 1)[0]
        try:
            name_s = name.decode("cp950", errors="replace")
        except Exception:
            name_s = repr(name)
        return (
            f"guildId={guild_id} emblem={emblem} mode={mode} "
            f"isMaster={is_master} masterGID={master_gid} name={name_s!r}"
        )
    if op == 0x016c and len(pkt) >= 39:
        guild_id, emblem, mode, is_master = struct.unpack_from("<IiIB", pkt, 2)
        name = pkt[19:39].split(b"\x00", 1)[0]
        try:
            name_s = name.decode("cp950", errors="replace")
        except Exception:
            name_s = repr(name)
        return f"guildId={guild_id} emblem={emblem} mode={mode} isMaster={is_master} name={name_s!r}"
    return ""


class PacketFramer:
    MAX_BUF = 65536
    # _packet_size 回傳此值表示「無法切包，請整段當 RAW」
    UNPARSEABLE = -1

    def __init__(self, packet_db: dict[int, int]):
        self.packet_db = packet_db
        self.buf = bytearray()

    def push(self, data: bytes) -> tuple[list[bytes], list[bytes]]:
        self.buf.extend(data)
        packets: list[bytes] = []
        raw_dumps: list[bytes] = []
        while True:
            size = self._packet_size()
            if size is None:
                if len(self.buf) > self.MAX_BUF:
                    raw_dumps.append(bytes(self.buf))
                    self.buf.clear()
                break
            if size == self.UNPARSEABLE:
                # 未知 opcode 且長度欄位不合理：仍顯示 RAW，勿靜默卡住
                raw_dumps.append(bytes(self.buf))
                self.buf.clear()
                break
            if size > len(self.buf):
                break
            pkt = bytes(self.buf[:size])
            del self.buf[:size]
            packets.append(pkt)
        return packets, raw_dumps

    def _packet_size(self) -> int | None:
        """回傳：完整封包長度 / None=再等資料 / UNPARSEABLE=無法解析。"""
        if len(self.buf) < 2:
            return None
        cmd = struct.unpack_from("<H", self.buf, 0)[0]
        plen = self.packet_db.get(cmd)
        if plen is None:
            if len(self.buf) < 4:
                return None
            plen = struct.unpack_from("<H", self.buf, 2)[0]
            if plen < 4 or plen > 32768:
                return self.UNPARSEABLE
            return plen
        if plen == -1:
            if len(self.buf) < 4:
                return None
            plen = struct.unpack_from("<H", self.buf, 2)[0]
            if plen < 4 or plen > 32768:
                return self.UNPARSEABLE
            return plen
        return plen


class ProxyLogger:
    def __init__(
        self,
        log_path: Path,
        log_mode: str,
        on_line: Optional[LogCallback] = None,
    ):
        self.log_path = log_path
        self.log_mode = log_mode
        self.on_line = on_line
        self.lock = threading.Lock()
        self.counts = {"LOGIN": 0, "CHAR": 0, "MAP": 0, "RAW": 0}
        log_path.parent.mkdir(parents=True, exist_ok=True)

    def _should_log(self, channel: str, op: int) -> bool:
        if self.log_mode == LOG_MODE_ALL:
            return True
        if self.log_mode == LOG_MODE_GUILD:
            return op in GUILD_OPCODES
        if self.log_mode == LOG_MODE_COMBAT:
            # 戰鬥模式：只記出手／傷害／走路／換圖／道具 ACK／HP；略過 0x0441
            return op in COMBAT_LOG_OPCODES
        # session：MAP/EXE 記錄全部；LOGIN/CHAR 只記關鍵封包
        if channel in ("MAP", "EXE"):
            return True
        if channel in ("LOGIN", "CHAR"):
            return op in LOGIN_CHAR_OPCODES or op in GUILD_OPCODES
        return op in GUILD_OPCODES or op in LOGIN_CHAR_OPCODES

    def _tag_for(self, channel: str, op: int) -> str:
        if op in GUILD_OPCODES:
            return "guild"
        if op in COMBAT_OPCODES:
            return "combat"
        if channel in ("LOGIN", "CHAR") and op in LOGIN_CHAR_OPCODES:
            return "login"
        return "none"

    def status(self, msg: str) -> None:
        self._emit(msg, "status", count=False)

    def log_raw(self, channel: str, direction: str, data: bytes) -> None:
        if self.log_mode in (LOG_MODE_GUILD, LOG_MODE_COMBAT):
            return
        line = (
            f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} "
            f"[{channel}] {direction} RAW len={len(data)} | {hex_preview(data, 96)}"
        )
        self._emit(line, "raw", channel="RAW")

    def log(self, channel: str, direction: str, pkt: bytes) -> None:
        try:
            if len(pkt) < 2:
                self.log_raw(channel, direction, pkt)
                return
            op = struct.unpack_from("<H", pkt, 0)[0]
            if not self._should_log(channel, op):
                return
            name = (
                GUILD_OPCODES.get(op)
                or LOGIN_CHAR_OPCODES.get(op)
                or COMBAT_OPCODES.get(op, "")
            )
            extra = decode_packet_extra(pkt)
            line = (
                f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} "
                f"[{channel}] {direction} 0x{op:04x} len={len(pkt)}"
            )
            if name:
                line += f" {name}"
            if extra:
                line += f" | {extra}"
            line += f" | {hex_preview(pkt)}"
            self._emit(line, self._tag_for(channel, op), channel=channel)
        except Exception as exc:
            # 解析／格式化失敗仍顯示 RAW，勿吞掉
            try:
                self.log_raw(channel, direction, pkt)
                self.status(f"[{channel}] log 例外改 RAW: {exc}")
            except Exception:
                pass

    def _emit(self, line: str, tag: str, channel: str | None = None, count: bool = True) -> None:
        try:
            with self.lock:
                with self.log_path.open("a", encoding="utf-8") as f:
                    f.write(line + "\n")
                if count and channel:
                    if channel in self.counts:
                        self.counts[channel] += 1
                    else:
                        self.counts["RAW"] += 1
            if self.on_line:
                self.on_line(line, tag)
            elif tag == "guild":
                print(f"***{line}***")
            else:
                print(line)
        except Exception as exc:
            try:
                print(f"[proxy log emit error] {exc}: {line[:120]}")
            except Exception:
                pass


def patch_ac_accept_login(data: bytes, proxy_char_port: int) -> bytes:
    if len(data) < 4:
        return data
    cmd = struct.unpack_from("<H", data, 0)[0]
    if cmd not in (0x0ac4, 0x0069):
        return data
    total = struct.unpack_from("<H", data, 2)[0]
    if len(data) < total:
        return data
    layout = _ac_accept_layout(total)
    if not layout:
        return data
    header, sub = layout
    out = bytearray(data)
    offset = header
    patched = 0
    while offset + sub <= total:
        struct.pack_into("<H", out, offset + 4, proxy_char_port)
        patched += 1
        offset += sub
    return bytes(out) if patched else data


def patch_char_map_packet(data: bytes, proxy_map_port: int) -> bytes:
    """改寫 HC_NOTIFY_ZONESVR 內地圖埠（offset 26；0x0ac5=156 / 0x0071=28）。"""
    if len(data) < 28:
        return data
    cmd = struct.unpack_from("<H", data, 0)[0]
    if cmd in (0x0ac5, 0x0071):
        out = bytearray(data)
        struct.pack_into("<H", out, 26, proxy_map_port)
        return bytes(out)
    return data


class CharServerToClientFramer:
    """
    CHAR（與 MAP）進線後，伺服器先送裸 4-byte account_id（非 RO 封包），
    再送 0x082d / 0x006b / 0x0b72 等。

    若把 AID 當 opcode 切包：例如 AID=0x001E8498 → opcode=0x8498、len=0x001E，
    S→C 會卡在等齊「假封包」，客戶端停在公告／請稍後。
    """

    def __init__(self, packet_db: dict[int, int]):
        self.aid_remaining = 4
        self.framer = PacketFramer(packet_db)

    def push(self, data: bytes) -> tuple[list[bytes], list[bytes], Optional[bytes]]:
        """回傳 (packets, raw_dumps, aid_bytes|None)。aid 須原樣轉發、勿當封包。"""
        aid_out: Optional[bytes] = None
        offset = 0
        if self.aid_remaining > 0:
            take = min(self.aid_remaining, len(data))
            aid_out = data[:take]
            self.aid_remaining -= take
            offset = take
            if offset >= len(data):
                return [], [], aid_out
        packets, raw_dumps = self.framer.push(data[offset:])
        return packets, raw_dumps, aid_out


class ProxyListener:
    def __init__(
        self,
        listen_port: int,
        target_host: str,
        target_port: int,
        channel: str,
        logger: ProxyLogger,
        packet_db: dict[int, int],
        on_status: Optional[StatusCallback] = None,
        client_patch=None,
        server_patch=None,
        server_expects_raw_aid: bool = False,
    ):
        self.listen_port = listen_port
        self.target_host = target_host
        self.target_port = target_port
        self.channel = channel
        self.logger = logger
        self.packet_db = packet_db
        self.on_status = on_status
        self.client_patch = client_patch
        self.server_patch = server_patch
        self.server_expects_raw_aid = server_expects_raw_aid
        self._stop = threading.Event()
        self._sock: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass

    def _status(self, msg: str) -> None:
        full = f"[{self.channel}] {msg}"
        if self.on_status:
            self.on_status(full)
        self.logger.status(full)

    def _run(self) -> None:
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self._sock.bind(("127.0.0.1", self.listen_port))
            self._sock.listen(32)
            self._sock.settimeout(0.5)
            self._status(
                f"監聽 127.0.0.1:{self.listen_port} -> {self.target_host}:{self.target_port}"
            )
        except OSError as exc:
            self._status(f"啟動失敗: {exc}")
            return

        while not self._stop.is_set():
            try:
                client, addr = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            self._status(f"客戶端連線 {addr}")
            threading.Thread(
                target=self._relay,
                args=(client,),  # 必須是單元素 tuple；args=(client) 會變成 socket 本身
                daemon=True,
            ).start()

    def _relay(self, client: socket.socket) -> None:
        try:
            target = socket.create_connection((self.target_host, self.target_port))
        except OSError as exc:
            self._status(f"無法連線目標: {exc}")
            try:
                client.close()
            except OSError:
                pass
            return

        target.settimeout(None)
        client.settimeout(None)
        c_to_s = PacketFramer(self.packet_db)
        # CHAR（與需要時的 MAP）S→C：先剝裸 AID，再切包。
        # 只看 server_expects_raw_aid，勿綁定 server_patch（否則改寫關閉時仍會誤切 AID）。
        if self.server_expects_raw_aid:
            s_to_c: PacketFramer | CharServerToClientFramer = CharServerToClientFramer(
                self.packet_db
            )
            self._status(
                f"S→C 啟用裸 AID 剝除（CharServerToClientFramer）→ {self.target_host}:{self.target_port}"
            )
        else:
            s_to_c = PacketFramer(self.packet_db)
        stop = threading.Event()

        def pipe(
            src: socket.socket,
            dst: socket.socket,
            framer: PacketFramer | CharServerToClientFramer,
            direction: str,
            packet_patch=None,
        ):
            try:
                while not stop.is_set() and not self._stop.is_set():
                    chunk = src.recv(65536)
                    if not chunk:
                        break
                    # 無改寫：先透明轉發，再切包只做顯示（切包失敗也不影響遊戲）
                    if packet_patch is None:
                        dst.sendall(chunk)
                        try:
                            if isinstance(framer, CharServerToClientFramer):
                                packets, raw_dumps, aid = framer.push(chunk)
                                if aid:
                                    self.logger.status(
                                        f"[{self.channel}] {direction} raw AID "
                                        f"len={len(aid)} | {hex_preview(aid, 8)}"
                                    )
                            else:
                                packets, raw_dumps = framer.push(chunk)
                            for pkt in packets:
                                self.logger.log(self.channel, direction, pkt)
                            for raw in raw_dumps:
                                self.logger.log_raw(self.channel, direction, raw)
                        except Exception as exc:
                            self.logger.status(
                                f"[{self.channel}] {direction} 切包例外: {exc}"
                            )
                            self.logger.log_raw(self.channel, direction, chunk)
                        continue
                    # 有改寫（login/char）：必須切包後再送
                    try:
                        if isinstance(framer, CharServerToClientFramer):
                            packets, raw_dumps, aid = framer.push(chunk)
                            if aid:
                                # 裸 account_id：立刻轉發，絕不可當 opcode
                                dst.sendall(aid)
                                self.logger.status(
                                    f"[{self.channel}] {direction} raw AID "
                                    f"len={len(aid)} | {hex_preview(aid, 8)}"
                                )
                        else:
                            packets, raw_dumps = framer.push(chunk)
                    except Exception as exc:
                        self.logger.status(
                            f"[{self.channel}] {direction} 切包例外改透傳: {exc}"
                        )
                        dst.sendall(chunk)
                        continue
                    for pkt in packets:
                        try:
                            pkt = packet_patch(pkt)
                        except Exception:
                            pass
                        try:
                            self.logger.log(self.channel, direction, pkt)
                        except Exception:
                            pass
                        dst.sendall(pkt)
                    for raw in raw_dumps:
                        try:
                            self.logger.log_raw(self.channel, direction, raw)
                        except Exception:
                            pass
                        dst.sendall(raw)
            except OSError:
                pass
            except Exception as exc:
                self.logger.status(f"[{self.channel}] {direction} pipe 例外: {exc}")
            finally:
                stop.set()
                try:
                    dst.shutdown(socket.SHUT_WR)
                except OSError:
                    pass

        t1 = threading.Thread(
            target=pipe,
            args=(client, target, c_to_s, "C->S", self.client_patch),
            daemon=True,
        )
        t2 = threading.Thread(
            target=pipe,
            args=(target, client, s_to_c, "S->C", self.server_patch),
            daemon=True,
        )
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        try:
            client.close()
        except OSError:
            pass
        try:
            target.close()
        except OSError:
            pass


class ProxyRunner:
    def __init__(
        self,
        config: ProxyConfig,
        on_line: Optional[LogCallback] = None,
        on_status: Optional[StatusCallback] = None,
    ):
        self.config = config
        self.on_line = on_line
        self.on_status = on_status
        self.packet_db = build_default_packet_db()
        self.logger = ProxyLogger(
            config.log_path, config.effective_log_mode(), on_line
        )
        self.listeners: list[ProxyListener] = []
        self._running = False

    @property
    def running(self) -> bool:
        return self._running

    def start(self) -> None:
        if self._running:
            return
        cfg = self.config
        login_patch = lambda pkt: patch_ac_accept_login(pkt, cfg.char_listen)
        char_patch = lambda pkt: patch_char_map_packet(pkt, cfg.map_listen)

        # (listen, target, channel, client_patch, server_patch, server_expects_raw_aid)
        if cfg.map_only:
            specs = [
                (cfg.map_listen, cfg.map_target, "MAP", None, None, False),
            ]
        else:
            specs = [
                (cfg.login_listen, cfg.login_target, "LOGIN", None, login_patch, False),
                # CHAR 必須略過開頭裸 AID，否則 S→C 切包卡死（卡在公告／請稍後）
                (cfg.char_listen, cfg.char_target, "CHAR", None, char_patch, True),
                (cfg.map_listen, cfg.map_target, "MAP", None, None, False),
            ]

        self.listeners = []
        for listen, target, channel, client_patch, server_patch, raw_aid in specs:
            listener = ProxyListener(
                listen,
                cfg.target_host,
                target,
                channel,
                self.logger,
                self.packet_db,
                on_status=self.on_status,
                client_patch=client_patch,
                server_patch=server_patch,
                server_expects_raw_aid=raw_aid,
            )
            listener.start()
            self.listeners.append(listener)
        self._running = True
        mode = cfg.effective_log_mode()
        if self.on_status:
            proxy_path = Path(__file__).resolve()
            mtime = datetime.fromtimestamp(proxy_path.stat().st_mtime).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            char_aid = any(
                ch == "CHAR" and raw for _, _, ch, _, _, raw in specs
            )
            map_aid = any(
                ch == "MAP" and raw for _, _, ch, _, _, raw in specs
            )
            self.on_status(
                f"轉發器已啟動（記錄模式: {mode}；"
                f"CHAR AID剝除={'ON' if char_aid else 'OFF'}；"
                f"MAP AID剝除={'ON' if map_aid else 'OFF'}(應為OFF，用0x0283)）"
            )
            self.on_status(f"載入模組: {proxy_path} mtime={mtime}")

    def stop(self) -> None:
        if not self._running:
            return
        for listener in self.listeners:
            listener.stop()
        self.listeners.clear()
        self._running = False
        if self.on_status:
            self.on_status("轉發器已停止")


def patch_clientinfo_for_proxy(
    clientinfo_path: Path,
    proxy_login_port: int,
    restore_port: int = 6901,
) -> tuple[bool, str]:
    """將本機測試連線埠改為 proxy 埠（或還原）。"""
    if not clientinfo_path.is_file():
        return False, f"找不到 {clientinfo_path}"
    raw = clientinfo_path.read_bytes()
    try:
        text = raw.decode("cp950")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")

    marker = "<address>127.0.0.1</address>"
    idx = text.find(marker)
    if idx < 0:
        return False, "clientinfo 內找不到 127.0.0.1 本機測試區塊"

    port_tag = "<port>"
    port_start = text.find(port_tag, idx)
    if port_start < 0:
        return False, "找不到 <port> 標籤"
    port_end = text.find("</port>", port_start)
    if port_end < 0:
        return False, "找不到 </port> 標籤"

    old_port = text[port_start + len(port_tag):port_end]
    new_text = (
        text[:port_start + len(port_tag)]
        + str(proxy_login_port)
        + text[port_end:]
    )
    backup = clientinfo_path.with_suffix(clientinfo_path.suffix + ".proxy_bak")
    # 僅在備份不存在時寫入；避免已是 6902 時把錯誤狀態當備份
    if not backup.exists() and old_port.strip() != str(proxy_login_port):
        backup.write_bytes(raw)
    try:
        clientinfo_path.write_bytes(new_text.encode("cp950"))
    except UnicodeEncodeError:
        clientinfo_path.write_bytes(new_text.encode("latin-1"))
    return True, f"已將 {clientinfo_path.name} 本機測試埠 {old_port} -> {proxy_login_port}"


def patch_all_clientinfo_for_proxy(proxy_login_port: int = 6902) -> tuple[bool, str]:
    """同時改 clientinfo.xml 與 sclientinfo.xml（客戶端可能讀任一）。"""
    msgs = []
    ok_any = False
    for path in (DEFAULT_CLIENTINFO, DEFAULT_SCLIENTINFO):
        if not path.is_file():
            msgs.append(f"略過（無檔）: {path.name}")
            continue
        ok, msg = patch_clientinfo_for_proxy(path, proxy_login_port)
        msgs.append(msg)
        ok_any = ok_any or ok
    return ok_any, "\n".join(msgs)


def restore_clientinfo(clientinfo_path: Path) -> tuple[bool, str]:
    backup = clientinfo_path.with_suffix(clientinfo_path.suffix + ".proxy_bak")
    if not backup.is_file():
        # 無備份：強制寫回 6901
        return patch_clientinfo_for_proxy(clientinfo_path, 6901, 6901)
    clientinfo_path.write_bytes(backup.read_bytes())
    backup.unlink()
    return True, f"已從備份還原 {clientinfo_path.name}"


def restore_all_clientinfo() -> tuple[bool, str]:
    msgs = []
    ok_any = False
    for path in (DEFAULT_CLIENTINFO, DEFAULT_SCLIENTINFO):
        if not path.is_file():
            continue
        ok, msg = restore_clientinfo(path)
        msgs.append(msg)
        ok_any = ok_any or ok
    if not msgs:
        return False, "找不到 clientinfo／sclientinfo"
    return ok_any, "\n".join(msgs)


def main() -> int:
    parser = argparse.ArgumentParser(description="自由封包監控（Pandas 測試）")
    parser.add_argument("--login-listen", type=int, default=6902)
    parser.add_argument("--login-target", type=int, default=6901)
    parser.add_argument("--char-listen", type=int, default=6123)
    parser.add_argument("--char-target", type=int, default=6122)
    parser.add_argument("--map-listen", type=int, default=5123)
    parser.add_argument("--map-target", type=int, default=5122)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--guild-only", action="store_true", help="只記錄公會相關 opcode")
    parser.add_argument(
        "--log-mode",
        choices=[LOG_MODE_ALL, LOG_MODE_SESSION, LOG_MODE_GUILD, LOG_MODE_COMBAT],
        default=LOG_MODE_SESSION,
        help="記錄範圍",
    )
    parser.add_argument("--map-only", action="store_true", help="僅轉發 map")
    parser.add_argument("--gui", action="store_true", help="開啟圖形介面")
    args = parser.parse_args()

    if args.gui:
        tools_dir = Path(__file__).resolve().parent
        if str(tools_dir) not in sys.path:
            sys.path.insert(0, str(tools_dir))
        from map_packet_proxy_gui import run_gui

        run_gui()
        return 0

    config = ProxyConfig(
        login_listen=args.login_listen,
        login_target=args.login_target,
        char_listen=args.char_listen,
        char_target=args.char_target,
        map_listen=args.map_listen,
        map_target=args.map_target,
        log_path=args.log,
        log_mode=args.log_mode,
        guild_only=args.guild_only,
        map_only=args.map_only,
    )
    runner = ProxyRunner(config)
    print("=" * 60)
    print("自由封包監控")
    print(f"日誌: {config.log_path}")
    if config.map_only:
        print("模式: 僅 map")
    else:
        print("請將 clientinfo 本機測試 login 埠改為:", config.login_listen)
    print("=" * 60)
    runner.start()
    try:
        while runner.running:
            time.sleep(1)
    except KeyboardInterrupt:
        runner.stop()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n[proxy] 已停止")
        sys.exit(0)
