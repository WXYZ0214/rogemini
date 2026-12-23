# -*- coding: utf-8 -*-
"""Offline MVP+BOSS card purge for RX Flow B (82 AIDs). 3306 + 3308.
Does NOT touch mail / mail_attachments. Credentials from conf; never print pw.
"""
from __future__ import annotations

# DISABLED 2026-12-16 by owner order: no more MVP/BOSS/comp card deletion.
# Do not remove this guard without explicit owner approval.
raise SystemExit(
    "REFUSED: owner 2026-12-16 — no more card purge/clear_slot/excess. "
    "Script permanently disabled. Restore cards via RODEX/comp only."
)

import csv
import hashlib
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import pymysql

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
OUT = ROOT / "backup" / "rx_hold2_flowb_20261216"
STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
PURGE_DIR = OUT / f"purge_offline_{STAMP}"
MAP_CSV = OUT / "main_account_map.csv"
NPC = ROOT / "npc" / "custom" / "補償_RX刷幣清卡選2_20261216.txt"

PROD_CONF = Path(r"C:\Users\adi\Desktop\開服\conf\inter_athena.conf")
TEST_CONF = ROOT / "conf" / "inter_athena.conf"


def read_conf(path: Path) -> dict:
    cfg = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"\s*(map_server_(?:ip|port|id|pw|db))\s*:\s*(\S*)", line)
        if m:
            cfg[m.group(1)] = m.group(2)
    need = ("map_server_ip", "map_server_port", "map_server_id", "map_server_pw", "map_server_db")
    missing = [k for k in need if k not in cfg]
    if missing:
        raise SystemExit(f"conf incomplete {path}: {missing}")
    return cfg


def connect(cfg: dict):
    return pymysql.connect(
        host=cfg["map_server_ip"],
        port=int(cfg["map_server_port"]),
        user=cfg["map_server_id"],
        password=cfg["map_server_pw"],
        database=cfg["map_server_db"],
        charset="utf8mb4",
        autocommit=False,
        cursorclass=pymysql.cursors.DictCursor,
    )


def load_aids() -> list[int]:
    rows = list(csv.DictReader(MAP_CSV.open(encoding="utf-8-sig")))
    aids = sorted({int(r["account_id"]) for r in rows})
    if len(aids) != 82:
        raise SystemExit(f"expected 82 aids, got {len(aids)}")
    return aids


def load_cards_from_npc() -> list[int]:
    raw = NPC.read_bytes()
    text = raw.decode("cp950")
    m = re.search(r'\.card_in\$\s*=\s*"([0-9,]+)"\s*;', text)
    if not m:
        raise SystemExit("card_in$ not found in NPC")
    cards = [int(x) for x in m.group(1).split(",") if x.strip()]
    if len(cards) < 100:
        raise SystemExit(f"card list too short: {len(cards)}")
    return cards


def fmt_in(ids: list[int]) -> str:
    return ",".join(str(i) for i in ids)


def dump_tsv(path: Path, rows: list[dict], cols: list[str]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", delimiter="\t")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c) for c in cols})


def count_holdings(cur, aids: list[int], cards: list[int]) -> dict:
    """Aggregate residual MVP/BOSS loose + slotted counts for aids."""
    ain = fmt_in(aids)
    cin = fmt_in(cards)
    stats = {
        "inv_loose_rows": 0,
        "inv_loose_qty": 0,
        "inv_slots": 0,
        "cart_loose_rows": 0,
        "cart_loose_qty": 0,
        "cart_slots": 0,
        "stor_loose_rows": 0,
        "stor_loose_qty": 0,
        "stor_slots": 0,
        "total_units": 0,
    }
    cur.execute(
        f"SELECT COUNT(*) AS n, COALESCE(SUM(i.amount),0) AS q FROM inventory i "
        f"INNER JOIN `char` c ON c.char_id=i.char_id "
        f"WHERE c.account_id IN ({ain}) AND i.nameid IN ({cin})"
    )
    r = cur.fetchone()
    stats["inv_loose_rows"] = int(r["n"])
    stats["inv_loose_qty"] = int(r["q"])

    cur.execute(
        f"SELECT COUNT(*) AS n FROM inventory i INNER JOIN `char` c ON c.char_id=i.char_id "
        f"WHERE c.account_id IN ({ain}) AND ("
        f"i.card0 IN ({cin}) OR i.card1 IN ({cin}) OR i.card2 IN ({cin}) OR i.card3 IN ({cin}))"
    )
    stats["inv_slots"] = int(cur.fetchone()["n"])

    cur.execute(
        f"SELECT COUNT(*) AS n, COALESCE(SUM(i.amount),0) AS q FROM cart_inventory i "
        f"INNER JOIN `char` c ON c.char_id=i.char_id "
        f"WHERE c.account_id IN ({ain}) AND i.nameid IN ({cin})"
    )
    r = cur.fetchone()
    stats["cart_loose_rows"] = int(r["n"])
    stats["cart_loose_qty"] = int(r["q"])

    cur.execute(
        f"SELECT COUNT(*) AS n FROM cart_inventory i INNER JOIN `char` c ON c.char_id=i.char_id "
        f"WHERE c.account_id IN ({ain}) AND ("
        f"i.card0 IN ({cin}) OR i.card1 IN ({cin}) OR i.card2 IN ({cin}) OR i.card3 IN ({cin}))"
    )
    stats["cart_slots"] = int(cur.fetchone()["n"])

    for tbl in ("storage", "stor1", "stor2", "stor3"):
        cur.execute(
            f"SELECT COUNT(*) AS n, COALESCE(SUM(amount),0) AS q FROM `{tbl}` "
            f"WHERE account_id IN ({ain}) AND nameid IN ({cin})"
        )
        r = cur.fetchone()
        stats["stor_loose_rows"] += int(r["n"])
        stats["stor_loose_qty"] += int(r["q"])
        cur.execute(
            f"SELECT COUNT(*) AS n FROM `{tbl}` WHERE account_id IN ({ain}) AND ("
            f"card0 IN ({cin}) OR card1 IN ({cin}) OR card2 IN ({cin}) OR card3 IN ({cin}))"
        )
        stats["stor_slots"] += int(cur.fetchone()["n"])

    # approximate units: loose qty + one per slotted row-column would need expand;
    # use loose qty + slot-row count as residual indicator
    stats["total_units"] = (
        stats["inv_loose_qty"]
        + stats["cart_loose_qty"]
        + stats["stor_loose_qty"]
        + stats["inv_slots"]
        + stats["cart_slots"]
        + stats["stor_slots"]
    )
    return stats


def backup_affected(cur, aids: list[int], cards: list[int], bak: Path) -> dict:
    ain = fmt_in(aids)
    cin = fmt_in(cards)
    counts = {}
    inv_cols = None

    for label, sql in (
        (
            "inventory_loose",
            f"SELECT i.* FROM inventory i INNER JOIN `char` c ON c.char_id=i.char_id "
            f"WHERE c.account_id IN ({ain}) AND i.nameid IN ({cin})",
        ),
        (
            "inventory_slots",
            f"SELECT i.* FROM inventory i INNER JOIN `char` c ON c.char_id=i.char_id "
            f"WHERE c.account_id IN ({ain}) AND ("
            f"i.card0 IN ({cin}) OR i.card1 IN ({cin}) OR i.card2 IN ({cin}) OR i.card3 IN ({cin}))",
        ),
        (
            "cart_loose",
            f"SELECT i.* FROM cart_inventory i INNER JOIN `char` c ON c.char_id=i.char_id "
            f"WHERE c.account_id IN ({ain}) AND i.nameid IN ({cin})",
        ),
        (
            "cart_slots",
            f"SELECT i.* FROM cart_inventory i INNER JOIN `char` c ON c.char_id=i.char_id "
            f"WHERE c.account_id IN ({ain}) AND ("
            f"i.card0 IN ({cin}) OR i.card1 IN ({cin}) OR i.card2 IN ({cin}) OR i.card3 IN ({cin}))",
        ),
    ):
        cur.execute(sql)
        rows = cur.fetchall()
        counts[label] = len(rows)
        if rows:
            cols = list(rows[0].keys())
            dump_tsv(bak / f"{label}.tsv", rows, cols)

    for tbl in ("storage", "stor1", "stor2", "stor3"):
        for kind, where in (
            ("loose", f"nameid IN ({cin})"),
            (
                "slots",
                f"(card0 IN ({cin}) OR card1 IN ({cin}) OR card2 IN ({cin}) OR card3 IN ({cin}))",
            ),
        ):
            cur.execute(f"SELECT * FROM `{tbl}` WHERE account_id IN ({ain}) AND {where}")
            rows = cur.fetchall()
            label = f"{tbl}_{kind}"
            counts[label] = len(rows)
            if rows:
                dump_tsv(bak / f"{label}.tsv", rows, list(rows[0].keys()))
    return counts


def purge(cur, aids: list[int], cards: list[int]) -> dict:
    ain = fmt_in(aids)
    cin = fmt_in(cards)
    out = {}

    def exec_cnt(sql: str) -> int:
        n = cur.execute(sql)
        return int(n)

    out["del_inv"] = exec_cnt(
        f"DELETE i FROM inventory i INNER JOIN `char` c ON c.char_id=i.char_id "
        f"WHERE c.account_id IN ({ain}) AND i.nameid IN ({cin})"
    )
    out["del_cart"] = exec_cnt(
        f"DELETE i FROM cart_inventory i INNER JOIN `char` c ON c.char_id=i.char_id "
        f"WHERE c.account_id IN ({ain}) AND i.nameid IN ({cin})"
    )
    for tbl in ("storage", "stor1", "stor2", "stor3"):
        out[f"del_{tbl}"] = exec_cnt(
            f"DELETE FROM `{tbl}` WHERE account_id IN ({ain}) AND nameid IN ({cin})"
        )

    for col in ("card0", "card1", "card2", "card3"):
        out[f"upd_inv_{col}"] = exec_cnt(
            f"UPDATE inventory i INNER JOIN `char` c ON c.char_id=i.char_id "
            f"SET i.`{col}`=0 WHERE c.account_id IN ({ain}) AND i.`{col}` IN ({cin})"
        )
        out[f"upd_cart_{col}"] = exec_cnt(
            f"UPDATE cart_inventory i INNER JOIN `char` c ON c.char_id=i.char_id "
            f"SET i.`{col}`=0 WHERE c.account_id IN ({ain}) AND i.`{col}` IN ({cin})"
        )
        for tbl in ("storage", "stor1", "stor2", "stor3"):
            out[f"upd_{tbl}_{col}"] = exec_cnt(
                f"UPDATE `{tbl}` SET `{col}`=0 WHERE account_id IN ({ain}) AND `{col}` IN ({cin})"
            )
    return out


def assert_no_game_writers():
    # Soft check: no map/login/char/web process paths under 開服 or Pandas
    try:
        import subprocess

        r = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_Process -Filter \"Name='map-server.exe' OR Name='login-server.exe' OR Name='char-server.exe' OR Name='web-server.exe'\" | Select-Object -ExpandProperty ExecutablePath",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        paths = [ln.strip() for ln in (r.stdout or "").splitlines() if ln.strip()]
        if paths:
            raise SystemExit("ABORT: game servers still running:\n" + "\n".join(paths))
    except SystemExit:
        raise
    except Exception as e:
        print(f"WARN: process check failed: {e}", file=sys.stderr)


def run_one(label: str, cfg: dict, aids: list[int], cards: list[int]) -> dict:
    bak = PURGE_DIR / label
    bak.mkdir(parents=True, exist_ok=True)
    conn = connect(cfg)
    try:
        with conn.cursor() as cur:
            before = count_holdings(cur, aids, cards)
            bak_counts = backup_affected(cur, aids, cards, bak)
            actions = purge(cur, aids, cards)
            after = count_holdings(cur, aids, cards)
            if after["total_units"] != 0:
                conn.rollback()
                raise SystemExit(
                    f"ABORT {label}: residual after purge total_units={after['total_units']} (rolled back)"
                )
            conn.commit()
        report = {
            "label": label,
            "port": cfg["map_server_port"],
            "db": cfg["map_server_db"],
            "aids": len(aids),
            "cards": len(cards),
            "before": before,
            "backup_row_counts": bak_counts,
            "actions": actions,
            "after": after,
            "backup_dir": str(bak),
        }
        (bak / "purge_report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return report
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main():
    assert_no_game_writers()
    aids = load_aids()
    cards = load_cards_from_npc()
    PURGE_DIR.mkdir(parents=True, exist_ok=True)
    (PURGE_DIR / "aids.txt").write_text("\n".join(map(str, aids)) + "\n", encoding="utf-8")
    (PURGE_DIR / "cards.txt").write_text(",".join(map(str, cards)) + "\n", encoding="utf-8")

    prod = read_conf(PROD_CONF)
    test = read_conf(TEST_CONF)
    if str(prod["map_server_port"]) != "3306":
        raise SystemExit(f"prod port expected 3306 got {prod['map_server_port']}")
    if str(test["map_server_port"]) != "3308":
        raise SystemExit(f"test port expected 3308 got {test['map_server_port']}")

    reports = []
    reports.append(run_one("3306_prod", prod, aids, cards))
    reports.append(run_one("3308_test", test, aids, cards))

    summary = {
        "stamp": STAMP,
        "purge_dir": str(PURGE_DIR),
        "reports": reports,
    }
    (PURGE_DIR / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # redacted print
    for r in reports:
        b, a = r["before"], r["after"]
        print(
            f"[{r['label']}] before_units={b['total_units']} "
            f"(inv_loose={b['inv_loose_qty']} inv_slot_rows={b['inv_slots']} "
            f"cart_loose={b['cart_loose_qty']} cart_slot_rows={b['cart_slots']} "
            f"stor_loose={b['stor_loose_qty']} stor_slot_rows={b['stor_slots']}) "
            f"after_units={a['total_units']} "
            f"del_inv={r['actions']['del_inv']} del_cart={r['actions']['del_cart']}"
        )
    print(f"OK purge_dir={PURGE_DIR}")


if __name__ == "__main__":
    main()
