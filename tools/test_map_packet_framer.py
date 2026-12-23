#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""map_packet_proxy PacketFramer 單元測（MAP 0x0b18／公會／戰鬥切包）。"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from map_packet_proxy import (  # noqa: E402
    CharServerToClientFramer,
    PacketFramer,
    build_default_packet_db,
    decode_packet_extra,
    load_packet_db,
    PACKET_DB_PATH,
    PACKETVER_20250716_LEN,
)


def _ops(pkts: list[bytes]) -> list[int]:
    return [struct.unpack_from("<H", p, 0)[0] for p in pkts]


def test_0b18_must_be_fixed_4_not_expansion_as_len() -> None:
    """缺 0x0b18 時會把 expansionSize 當 plen，吞掉公會公告並產生假 0x0441。"""
    raw_db = load_packet_db(PACKET_DB_PATH)
    # 模擬舊行為：未覆寫 0x0b18
    buggy = dict(raw_db)
    buggy.update({k: v for k, v in PACKETVER_20250716_LEN.items() if k != 0x0b18})
    buggy.pop(0x0b18, None)

    ext = struct.pack("<Hh", 0x0b18, 45)  # 真包僅 4 bytes
    notice = struct.pack("<H", 0x016f) + (b"\x41\x04" * 90)  # 內含大量假 0x0441 樣式
    stream = ext + notice

    bad_f = PacketFramer(buggy)
    bad_pkts, bad_raws = bad_f.push(stream)
    assert any(len(p) == 45 and _ops([p])[0] == 0x0b18 for p in bad_pkts), (
        "預期舊行為把 0x0b18 切成 len=expansionSize"
    )

    good = build_default_packet_db()
    assert good.get(0x0b18) == 4
    good_f = PacketFramer(good)
    pkts, raws = good_f.push(stream)
    ops = _ops(pkts)
    assert ops[0] == 0x0b18 and len(pkts[0]) == 4, pkts[0]
    assert ops[1] == 0x016f and len(pkts[1]) == 182, (ops, len(pkts[1]))
    assert sum(1 for o in ops if o == 0x0441) == 0
    assert raws == []
    assert good_f.buf == b""


def test_guild_info_then_notice_no_0441_flood() -> None:
    db = build_default_packet_db()
    # 0x0b18 + 0x0b7b(118) + 0x016f(182)；公告內嵌 41 04 不應被切成獨立封包
    ext = struct.pack("<Hh", 0x0b18, 100)
    gi = struct.pack("<Hi", 0x0b7b, 3) + bytes(118 - 6)
    notice_body = ("自由仙境公會公告測試" * 8).encode("cp950", errors="replace")
    notice_body = (notice_body + b"\x00" * 180)[:180]
    # 故意在公告中間塞 41 04（假 0x0441 樣式）
    notice_body = notice_body[:40] + b"\x41\x04" * 20 + notice_body[80:]
    notice = struct.pack("<H", 0x016f) + notice_body
    assert len(notice) == 182

    f = PacketFramer(db)
    pkts, raws = f.push(ext + gi + notice)
    ops = _ops(pkts)
    assert ops == [0x0b18, 0x0b7b, 0x016f], ops
    assert [len(p) for p in pkts] == [4, 118, 182]
    assert sum(1 for o in ops if o == 0x0441) == 0
    assert raws == []
    assert "expansionSize=100" in decode_packet_extra(pkts[0])


def test_map_enter_known_packets() -> None:
    db = build_default_packet_db()
    # S→C: 0x0283 AID + 0x0b18 + 0x02eb authok + 0x0b1b
    aid = struct.pack("<HI", 0x0283, 0x001E8498)
    ext = struct.pack("<Hh", 0x0b18, 45)
    authok = struct.pack("<H", 0x02eb) + bytes(11)
    init = struct.pack("<H", 0x0b1b)
    f = PacketFramer(db)
    pkts, raws = f.push(aid + ext + authok + init)
    ops = _ops(pkts)
    assert ops == [0x0283, 0x0b18, 0x02eb, 0x0b1b], ops
    assert len(pkts[0]) == 6 and "AID=2000024" in decode_packet_extra(pkts[0])
    assert raws == []


def test_map_must_not_strip_bare_aid_on_0283() -> None:
    """MAP 用 0x0283，若誤啟裸 AID 剝除會切掉前 4 bytes。"""
    db = build_default_packet_db()
    pkt = struct.pack("<HI", 0x0283, 0x001E8498)
    wrong = CharServerToClientFramer(db)
    pkts, raws, aid = wrong.push(pkt)
    # 誤剝：aid=83 02 98 84，剩餘 1E 00 無法成包
    assert aid == pkt[:4]
    assert pkts == [] or _ops(pkts)[0] != 0x0283

    # 正確：一般 PacketFramer
    f = PacketFramer(db)
    pkts2, _ = f.push(pkt)
    assert _ops(pkts2) == [0x0283]


def test_combat_action_and_damage() -> None:
    db = build_default_packet_db()
    # C→S 0x0437 ActionRequest
    act = struct.pack("<HIB", 0x0437, 12345, 7)
    # S→C 0x08c8 NOTIFY_ACT3
    dmg = struct.pack(
        "<HIIIIIiBHBi",
        0x08c8,
        1001,  # src
        12345,  # dst
        1,  # tick
        150,  # sspeed
        150,  # dspeed
        42,  # damage
        0,  # IsSPDamage
        1,  # div
        0,  # type
        0,  # damage2
    )
    assert len(act) == 7
    assert len(dmg) == 34
    f = PacketFramer(db)
    pkts, raws = f.push(act + dmg)
    assert _ops(pkts) == [0x0437, 0x08c8], _ops(pkts)
    assert "action=7" in decode_packet_extra(pkts[0])
    assert "dmg=42" in decode_packet_extra(pkts[1])
    assert raws == []


def test_changemap_and_move() -> None:
    db = build_default_packet_db()
    move = struct.pack("<H", 0x0087) + bytes(10)
    cmap = struct.pack("<H", 0x0091) + b"orcsdun02\x00\x00\x00\x00\x00\x00\x00" + bytes(4)
    assert len(move) == 12
    assert len(cmap) == 22
    f = PacketFramer(db)
    pkts, _ = f.push(move + cmap)
    assert _ops(pkts) == [0x0087, 0x0091]
    assert "orcsdun02" in decode_packet_extra(pkts[1])


def test_01c8_use_item_ack_fixed_15_not_index_as_len() -> None:
    """缺 0x01c8 時把 index 當 plen→切錯→下一包 AID 變假 0x8498。"""
    raw_db = load_packet_db(PACKET_DB_PATH)
    buggy = dict(raw_db)
    buggy.update({k: v for k, v in PACKETVER_20250716_LEN.items() if k != 0x01c8})
    buggy.pop(0x01c8, None)

    # 實測樣式：index=0x0011、itemId=0x985A、AID=0x001E8498、amount=1、ok=1
    use_ack = struct.pack("<HHIIHB", 0x01c8, 0x0011, 0x0000985A, 0x001E8498, 1, 1)
    assert len(use_ack) == 15
    next_pkt = struct.pack("<HI", 0x01f3, 0x001E8498) + bytes(4)
    assert len(next_pkt) == 10
    # 舊行為切 17 後剩 AID 開頭；補滿讓假 0x8498（len 欄=0x001E=30）能成包
    pad = bytes(40)
    stream = use_ack + next_pkt + pad

    bad_f = PacketFramer(buggy)
    bad_pkts, _ = bad_f.push(stream)
    bad_ops = _ops(bad_pkts)
    assert bad_ops[0] == 0x01c8 and len(bad_pkts[0]) == 0x0011, (
        "預期舊行為把 index=0x11 當 plen"
    )
    assert any(o == 0x8498 for o in bad_ops[1:]), bad_ops

    good = build_default_packet_db()
    assert good.get(0x01c8) == 15
    good_f = PacketFramer(good)
    pkts, raws = good_f.push(use_ack + next_pkt)
    assert _ops(pkts) == [0x01c8, 0x01f3], _ops(pkts)
    assert [len(p) for p in pkts] == [15, 10]
    assert "AID=2000024" in decode_packet_extra(pkts[0])
    assert "itemId=39002" in decode_packet_extra(pkts[0])
    assert raws == []
    assert good_f.buf == b""


def test_0298_cash_timer_then_inventory_no_giant_raw() -> None:
    """缺 0x0298 時 itemId 高位當 plen→UNPARSEABLE→巨型 RAW（含 inventory）。"""
    raw_db = load_packet_db(PACKET_DB_PATH)
    buggy = dict(raw_db)
    buggy.update({k: v for k, v in PACKETVER_20250716_LEN.items() if k != 0x0298})
    buggy.pop(0x0298, None)

    cash = struct.pack("<HII", 0x0298, 0x00009870, 0x0002CFEE)
    assert len(cash) == 10
    weight = struct.pack("<HI", 0x0ade, 50)
    look = struct.pack("<HIBII", 0x01d7, 0x001E8498, 2, 0x54E, 0)
    assert len(look) == 15
    inv_start = struct.pack("<HHB", 0x0b08, 5, 0)  # PacketLength=5（含 header）
    stream = cash * 2 + weight + look + inv_start

    bad_f = PacketFramer(buggy)
    _bad_pkts, bad_raws = bad_f.push(stream)
    assert bad_raws and len(bad_raws[0]) == len(stream), (
        "預期舊行為一次 RAW 吞掉整段"
    )

    good = build_default_packet_db()
    assert good.get(0x0298) == 10
    assert good.get(0x0ade) == 6
    assert good.get(0x01d7) == 15
    good_f = PacketFramer(good)
    pkts, raws = good_f.push(stream)
    assert _ops(pkts) == [0x0298, 0x0298, 0x0ade, 0x01d7, 0x0b08], _ops(pkts)
    assert raws == []
    assert "itemId=39024" in decode_packet_extra(pkts[0])


def test_0a30_nameall_fixed_106() -> None:
    db = build_default_packet_db()
    assert db.get(0x0a30) == 106
    # name 欄模擬 clif「Lv. N | HP: N%」名牌（Big5／ASCII 混）
    name = b"Lv. 31 | HP: 80%" + b"\x00" * 8
    assert len(name) == 24
    body = struct.pack("<HI", 0x0a30, 0x068EBA59) + name + (b"\x00" * (106 - 30))
    assert len(body) == 106
    hp = struct.pack("<HHI", 0x00b0, 5, 3000)
    f = PacketFramer(db)
    pkts, raws = f.push(body + hp)
    assert _ops(pkts) == [0x0a30, 0x00b0], _ops(pkts)
    assert len(pkts[0]) == 106
    assert "Lv. 31" in decode_packet_extra(pkts[0])
    assert raws == []


def test_080e_and_0adf_no_raw_dump() -> None:
    """缺 0x080e／0x0adf 時 AID 低位當 plen（常 >32768）→ UNPARSEABLE 整段 RAW。"""
    raw_db = load_packet_db(PACKET_DB_PATH)
    buggy = dict(raw_db)
    buggy.update(
        {
            k: v
            for k, v in PACKETVER_20250716_LEN.items()
            if k not in (0x080e, 0x0adf)
        }
    )
    buggy.pop(0x080e, None)
    buggy.pop(0x0adf, None)

    # 0x080e + AID=2000000 → 長度欄讀成 0x8480=33920 → RAW
    party_hp = struct.pack("<HIii", 0x080e, 0x001E8480, 500, 1000)
    assert len(party_hp) == 14
    # 0x0adf：gid 低字若當 plen 也可能炸；接在後面一起被吞
    npc_name = (
        struct.pack("<HII", 0x0adf, 0x068EA731, 0)
        + b"VIP NPC\x00".ljust(24, b"\x00")
        + b"title\x00".ljust(24, b"\x00")
    )
    assert len(npc_name) == 58
    nameplate = struct.pack("<HI", 0x0a30, 0x001E8480) + (b"\x00" * 100)
    assert len(nameplate) == 106
    stream = party_hp + npc_name + nameplate

    bad_f = PacketFramer(buggy)
    _bad_pkts, bad_raws = bad_f.push(stream)
    assert bad_raws and bad_raws[0][:2] == b"\x0e\x08", (
        "預期缺 0x080e 時整段 RAW 開頭為 0E 08"
    )

    good = build_default_packet_db()
    assert good.get(0x080e) == 14
    assert good.get(0x0adf) == 58
    good_f = PacketFramer(good)
    pkts, raws = good_f.push(stream)
    assert _ops(pkts) == [0x080e, 0x0adf, 0x0a30], _ops(pkts)
    assert [len(p) for p in pkts] == [14, 58, 106]
    assert "AID=2000000" in decode_packet_extra(pkts[0])
    assert "VIP" in decode_packet_extra(pkts[1])
    assert raws == []
    assert good_f.buf == b""


def test_combat_log_mode_skips_0441() -> None:
    import tempfile

    from map_packet_proxy import COMBAT_LOG_OPCODES, LOG_MODE_COMBAT, ProxyLogger

    assert 0x0437 in COMBAT_LOG_OPCODES and 0x08c8 in COMBAT_LOG_OPCODES
    assert 0x0441 not in COMBAT_LOG_OPCODES
    logged: list[str] = []
    with tempfile.TemporaryDirectory() as td:
        lg = ProxyLogger(
            Path(td) / "t.log",
            LOG_MODE_COMBAT,
            on_line=lambda line, tag: logged.append(f"{tag}:{line}"),
        )
        lg.log("MAP", "C->S", struct.pack("<HIB", 0x0437, 1, 7))
        lg.log("MAP", "S->C", struct.pack("<H", 0x0441) + b"\x01\x00")
        dmg = struct.pack(
            "<HIIIIIiBHBi", 0x08c8, 1, 2, 3, 4, 5, 6, 0, 1, 0, 0
        )
        lg.log("MAP", "S->C", dmg)
    assert any("0x0437" in x for x in logged)
    assert any("0x08c8" in x for x in logged)
    assert not any("0x0441" in x for x in logged)


def main() -> int:
    tests = [
        test_0b18_must_be_fixed_4_not_expansion_as_len,
        test_guild_info_then_notice_no_0441_flood,
        test_map_enter_known_packets,
        test_map_must_not_strip_bare_aid_on_0283,
        test_combat_action_and_damage,
        test_changemap_and_move,
        test_01c8_use_item_ack_fixed_15_not_index_as_len,
        test_0298_cash_timer_then_inventory_no_giant_raw,
        test_0a30_nameall_fixed_106,
        test_080e_and_0adf_no_raw_dump,
        test_combat_log_mode_skips_0441,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"OK  {fn.__name__}")
        except Exception as exc:
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}")
    if failed:
        print(f"\n{failed}/{len(tests)} failed")
        return 1
    print(f"\nAll {len(tests)} passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
