# -*- coding: utf-8 -*-
"""
RX bug card purge (2026-12-15) — owner ordered during maintenance (servers down).

Rules:
- Keep: estimated pre-09:08 holdings still on account (per AID+nameid).
- Delete: current - keep on participant accounts (covers N/album/etc excess).
- Also delete cards that flowed out via T/E/V from participants after 09:08
  and are still held on ANY account (recipient side), by paired inflows / nameid qty.
- Locations: inventory(+slots), cart, storage, stor1-3, mail_attachments,
  guild_storage (participant guilds), auction (seller char in scope).
- unique_id is 0 for cards in this DB → nameid quantity accounting only.
- Prefer under-delete; document assumptions.

Usage:
  python tools/_rx_purge_n_cards_20261215.py --plan-only
  python tools/_rx_purge_n_cards_20261215.py --apply
"""
from __future__ import annotations

# DISABLED 2026-12-16 by owner order: no more MVP/BOSS/comp card deletion.
# Do not remove this guard without explicit owner approval.
raise SystemExit(
    "REFUSED: owner 2026-12-16 — no more card purge/clear_slot/excess. "
    "Script permanently disabled. Restore cards via RODEX/comp only."
)

import argparse
import csv
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pymysql

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
PARTICIPANTS_CSV = ROOT / "backup" / "rx_query_20261215_203608" / "pre129_kingcards" / "participants.csv"
TRUE_MVP = ROOT / "backup" / "rx_npc_king_equipped_20261215" / "true_mvp_92_ids.txt"
KING244 = ROOT / "backup" / "rx_npc_king_equipped_20261215" / "king_pool_244_ids.txt"

CUT_ID = 214135643  # 2026-12-09 09:08
CUT_TIME = "2026-12-09 09:08:00"
END_TIME = "2026-12-15 20:20:00"
END_ID = 226652411

# ignore storage-move noise when estimating pre-hold
IGNORE_NET_TYPES = ("R",)  # storage put/get often nets; still include in current hold


def read_conf(path: Path) -> dict:
    cfg = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("//"):
            continue
        m = re.match(r"\s*(map_server_(?:ip|port|id|pw|db))\s*:\s*(\S*)", line)
        if m:
            cfg[m.group(1)] = m.group(2)
    # import override
    imp = path.parent / "import" / "inter_conf.txt"
    if imp.exists():
        for line in imp.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("//"):
                continue
            m = re.match(r"\s*(map_server_(?:ip|port|id|pw|db))\s*:\s*(\S*)", line)
            if m:
                cfg[m.group(1)] = m.group(2)
    return cfg


def connect(cfg: dict, db: str | None = None):
    return pymysql.connect(
        host=cfg["map_server_ip"],
        port=int(cfg["map_server_port"]),
        user=cfg["map_server_id"],
        password=cfg["map_server_pw"],
        database=db or cfg["map_server_db"],
        charset="utf8mb4",
        autocommit=False,
        cursorclass=pymysql.cursors.DictCursor,
    )


def load_aids() -> list[int]:
    aids = []
    with PARTICIPANTS_CSV.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            aids.append(int(row["account_id"]))
    return sorted(set(aids))


def load_id_set(path: Path) -> set[int]:
    text = path.read_text(encoding="utf-8").strip()
    return {int(x) for x in text.replace("\n", ",").split(",") if x.strip().isdigit()}


def fetch_all(cur, sql, args=None):
    cur.execute(sql, args or ())
    return cur.fetchall()


def card_ids(cur) -> set[int]:
    rows = fetch_all(cur, "SELECT id FROM item_db WHERE type='Card'")
    return {int(r["id"]) for r in rows}


def item_names(cur, ids: set[int]) -> dict[int, str]:
    if not ids:
        return {}
    out = {}
    ids = list(ids)
    for i in range(0, len(ids), 500):
        chunk = ids[i : i + 500]
        ph = ",".join(["%s"] * len(chunk))
        for r in fetch_all(cur, f"SELECT id, name_english FROM item_db WHERE id IN ({ph})", chunk):
            out[int(r["id"])] = r["name_english"] or str(r["id"])
    return out


def chars_by_aid(cur, aids: list[int]) -> dict[int, list[int]]:
    ph = ",".join(["%s"] * len(aids))
    rows = fetch_all(cur, f"SELECT account_id, char_id FROM `char` WHERE account_id IN ({ph})", aids)
    m = defaultdict(list)
    for r in rows:
        m[int(r["account_id"])].append(int(r["char_id"]))
    return m


def aid_of_char(cur, char_ids: set[int]) -> dict[int, int]:
    if not char_ids:
        return {}
    out = {}
    cids = list(char_ids)
    for i in range(0, len(cids), 500):
        chunk = cids[i : i + 500]
        ph = ",".join(["%s"] * len(chunk))
        for r in fetch_all(cur, f"SELECT char_id, account_id FROM `char` WHERE char_id IN ({ph})", chunk):
            out[int(r["char_id"])] = int(r["account_id"])
    return out


def guilds_of_aids(cur, aids: list[int]) -> set[int]:
    ph = ",".join(["%s"] * len(aids))
    rows = fetch_all(
        cur,
        f"SELECT DISTINCT guild_id FROM `char` WHERE account_id IN ({ph}) AND guild_id>0",
        aids,
    )
    return {int(r["guild_id"]) for r in rows if int(r["guild_id"]) > 0}


LOC_LOOSE = [
    # (key, sql_select_rows returning id,nameid,amount,card0-3,unique_id, and owner keys)
    "inventory",
    "cart_inventory",
    "storage",
    "stor1",
    "stor2",
    "stor3",
    "mail_attachments",
    "guild_storage",
    "auction",
]


def current_holdings(cur, aids: list[int], cards: set[int], aid_chars: dict[int, list[int]], guilds: set[int]):
    """Return holdings[aid][nameid] = count, and detail rows for backup/delete planning."""
    holdings = defaultdict(lambda: defaultdict(int))
    details = []  # dict rows

    def add_loose(aid, nameid, amount, loc, row):
        if nameid not in cards or amount <= 0:
            return
        holdings[aid][nameid] += amount
        details.append({"kind": "loose", "loc": loc, "aid": aid, "nameid": nameid, "amount": amount, **row})

    def add_slot(aid, card_id, loc, slot, row):
        if card_id not in cards:
            return
        holdings[aid][card_id] += 1
        details.append({"kind": "slot", "loc": loc, "aid": aid, "nameid": card_id, "amount": 1, "slot": slot, **row})

    all_cids = [c for cs in aid_chars.values() for c in cs]
    cid_to_aid = {c: a for a, cs in aid_chars.items() for c in cs}
    if not all_cids:
        return holdings, details

    ph_c = ",".join(["%s"] * len(all_cids))
    ph_a = ",".join(["%s"] * len(aids))

    # inventory
    for r in fetch_all(
        cur,
        f"SELECT i.id,i.char_id,i.nameid,i.amount,i.card0,i.card1,i.card2,i.card3,CAST(i.unique_id AS CHAR) uid "
        f"FROM inventory i WHERE i.char_id IN ({ph_c})",
        all_cids,
    ):
        aid = cid_to_aid[int(r["char_id"])]
        base = {"row_id": int(r["id"]), "char_id": int(r["char_id"]), "uid": r["uid"]}
        add_loose(aid, int(r["nameid"]), int(r["amount"]), "inventory", base)
        for s, col in enumerate(("card0", "card1", "card2", "card3")):
            add_slot(aid, int(r[col]), "inventory", s, base)

    # cart
    for r in fetch_all(
        cur,
        f"SELECT i.id,i.char_id,i.nameid,i.amount,i.card0,i.card1,i.card2,i.card3,CAST(i.unique_id AS CHAR) uid "
        f"FROM cart_inventory i WHERE i.char_id IN ({ph_c})",
        all_cids,
    ):
        aid = cid_to_aid[int(r["char_id"])]
        base = {"row_id": int(r["id"]), "char_id": int(r["char_id"]), "uid": r["uid"]}
        add_loose(aid, int(r["nameid"]), int(r["amount"]), "cart_inventory", base)
        for s, col in enumerate(("card0", "card1", "card2", "card3")):
            add_slot(aid, int(r[col]), "cart_inventory", s, base)

    # account storages
    for tbl in ("storage", "stor1", "stor2", "stor3"):
        for r in fetch_all(
            cur,
            f"SELECT id,account_id,nameid,amount,card0,card1,card2,card3,CAST(unique_id AS CHAR) uid "
            f"FROM `{tbl}` WHERE account_id IN ({ph_a})",
            aids,
        ):
            aid = int(r["account_id"])
            base = {"row_id": int(r["id"]), "account_id": aid, "uid": r["uid"]}
            add_loose(aid, int(r["nameid"]), int(r["amount"]), tbl, base)
            for s, col in enumerate(("card0", "card1", "card2", "card3")):
                add_slot(aid, int(r[col]), tbl, s, base)

    # mail attachments (dest char on account)
    for r in fetch_all(
        cur,
        f"SELECT a.id,a.nameid,a.amount,a.card0,a.card1,a.card2,a.card3,CAST(a.unique_id AS CHAR) uid,"
        f"c.account_id,c.char_id FROM mail_attachments a "
        f"INNER JOIN mail m ON m.id=a.id "
        f"INNER JOIN `char` c ON c.char_id=m.dest_id "
        f"WHERE c.account_id IN ({ph_a})",
        aids,
    ):
        aid = int(r["account_id"])
        base = {"row_id": int(r["id"]), "char_id": int(r["char_id"]), "uid": r["uid"]}
        add_loose(aid, int(r["nameid"]), int(r["amount"]), "mail_attachments", base)
        for s, col in enumerate(("card0", "card1", "card2", "card3")):
            add_slot(aid, int(r[col]), "mail_attachments", s, base)

    # guild storage (count under min participant AID in that guild to avoid double-count)
    if guilds:
        ph_g = ",".join(["%s"] * len(guilds))
        g_to_aids = defaultdict(list)
        for r in fetch_all(
            cur,
            f"SELECT account_id, guild_id FROM `char` WHERE guild_id IN ({ph_g}) AND account_id IN ({ph_a})",
            list(guilds) + list(aids),
        ):
            g_to_aids[int(r["guild_id"])].append(int(r["account_id"]))

        for r in fetch_all(
            cur,
            f"SELECT id,guild_id,nameid,amount,card0,card1,card2,card3,CAST(unique_id AS CHAR) uid "
            f"FROM guild_storage WHERE guild_id IN ({ph_g})",
            list(guilds),
        ):
            gid = int(r["guild_id"])
            aids_g = sorted(set(g_to_aids.get(gid, [])))
            if not aids_g:
                continue
            aid = aids_g[0]
            base = {"row_id": int(r["id"]), "guild_id": gid, "uid": r["uid"], "guild_aids": ",".join(map(str, aids_g))}
            add_loose(aid, int(r["nameid"]), int(r["amount"]), "guild_storage", base)
            for s, col in enumerate(("card0", "card1", "card2", "card3")):
                add_slot(aid, int(r[col]), "guild_storage", s, base)

    # auction by seller char (no amount column; each row = 1 item)
    for r in fetch_all(
        cur,
        f"SELECT auction_id,seller_id,nameid,card0,card1,card2,card3,CAST(unique_id AS CHAR) uid "
        f"FROM auction WHERE seller_id IN ({ph_c})",
        all_cids,
    ):
        aid = cid_to_aid[int(r["seller_id"])]
        base = {"row_id": int(r["auction_id"]), "char_id": int(r["seller_id"]), "uid": r["uid"]}
        add_loose(aid, int(r["nameid"]), 1, "auction", base)
        for s, col in enumerate(("card0", "card1", "card2", "card3")):
            add_slot(aid, int(r[col]), "auction", s, base)

    return holdings, details


def fix_guild_query(cur, aids, guilds):
    """Rebuild g_to_aids properly — called from current_holdings rewrite below if needed."""
    pass


def picklog_net_after_cut(cur, aids, nameids, cut_id, end_id):
    """SUM(amount) per AID+nameid after cut (exclude type R). nameids = relevant card ids."""
    if not nameids:
        return {}
    ph_a = ",".join(["%s"] * len(aids))
    nets = defaultdict(lambda: defaultdict(int))
    card_list = list(nameids)
    for i in range(0, len(card_list), 400):
        chunk = card_list[i : i + 400]
        ph_c = ",".join(["%s"] * len(chunk))
        sql = (
            f"SELECT c.account_id AS aid, p.nameid, SUM(p.amount) AS net "
            f"FROM picklog p "
            f"INNER JOIN `char` c ON c.char_id=p.char_id "
            f"WHERE c.account_id IN ({ph_a}) AND p.id>%s AND p.id<=%s "
            f"AND p.nameid IN ({ph_c}) AND p.type NOT IN ('R') "
            f"GROUP BY c.account_id, p.nameid"
        )
        for r in fetch_all(cur, sql, list(aids) + [cut_id, end_id] + chunk):
            nets[int(r["aid"])][int(r["nameid"])] += int(r["net"] or 0)
    return nets


def estimate_pre(holdings, nets):
    """pre = max(0, current - net_after_cut). keep=min(current,pre), del=current-keep."""
    pre = defaultdict(lambda: defaultdict(int))
    keep = defaultdict(lambda: defaultdict(int))
    delete_q = defaultdict(lambda: defaultdict(int))
    aids = set(holdings.keys()) | set(nets.keys())
    for aid in aids:
        nids = set(holdings.get(aid, {})) | set(nets.get(aid, {}))
        for nid in nids:
            cur_h = holdings.get(aid, {}).get(nid, 0)
            net = nets.get(aid, {}).get(nid, 0)
            p = max(0, cur_h - net)
            if net < 0:
                p = max(p, cur_h)
            k = min(cur_h, p)
            d = cur_h - k
            if p:
                pre[aid][nid] = p
            if k:
                keep[aid][nid] = k
            if d:
                delete_q[aid][nid] = d
    return pre, keep, delete_q


def outflow_to_recipients(cur, aids, cards, cut_id, end_id):
    """
    Pair T/E/V outflows from participant chars to inflows on other accounts.
    Bulk-load card T/E/V in window, pair in Python (same map/nameid/type, |dt|<=2s, amount match).
    """
    ph_a = ",".join(["%s"] * len(aids))
    card_list = list(cards)
    aid_set = set(aids)
    # 1) participant card outflows
    out_rows = []
    for i in range(0, len(card_list), 400):
        chunk = card_list[i : i + 400]
        ph_c = ",".join(["%s"] * len(chunk))
        sql = (
            f"SELECT p.id,p.time,p.type,p.nameid,p.amount,p.map,p.char_id,c.account_id AS aid "
            f"FROM picklog p INNER JOIN `char` c ON c.char_id=p.char_id "
            f"WHERE c.account_id IN ({ph_a}) AND p.id>%s AND p.id<=%s "
            f"AND p.type IN ('T','E','V') AND p.amount<0 AND p.nameid IN ({ph_c})"
        )
        out_rows.extend(fetch_all(cur, sql, list(aids) + [cut_id, end_id] + chunk))

    out_nids = sorted({int(r["nameid"]) for r in out_rows})
    # 2) load all T/E/V for those nameids (pairing pool)
    all_tv = list(out_rows)
    for i in range(0, len(out_nids), 400):
        chunk = out_nids[i : i + 400]
        ph_c = ",".join(["%s"] * len(chunk))
        sql = (
            f"SELECT p.id,p.time,p.type,p.nameid,p.amount,p.map,p.char_id,c.account_id AS aid "
            f"FROM picklog p INNER JOIN `char` c ON c.char_id=p.char_id "
            f"WHERE p.id>%s AND p.id<=%s AND p.type IN ('T','E','V') AND p.amount>0 AND p.nameid IN ({ph_c})"
        )
        all_tv.extend(fetch_all(cur, sql, [cut_id, end_id] + chunk))

    # index inflows by (type,nameid,map)
    from datetime import datetime as _dt

    def ts(x):
        t = x["time"]
        if isinstance(t, str):
            return _dt.strptime(t[:19], "%Y-%m-%d %H:%M:%S")
        return t

    inflows = defaultdict(list)
    for r in all_tv:
        if int(r["amount"]) > 0:
            inflows[(r["type"], int(r["nameid"]), r["map"])].append(r)

    for k in inflows:
        inflows[k].sort(key=ts)

    used_in = set()
    recv = defaultdict(lambda: defaultdict(int))
    paired = 0
    unpaired = 0
    for o in sorted(out_rows, key=lambda r: int(r["id"])):
        need = -int(o["amount"])
        key = (o["type"], int(o["nameid"]), o["map"])
        ot = ts(o)
        chosen = None
        for cand in inflows.get(key, []):
            cid = int(cand["id"])
            if cid in used_in:
                continue
            if int(cand["aid"]) == int(o["aid"]):
                continue
            dt = abs((ts(cand) - ot).total_seconds())
            if dt > 2:
                continue
            if int(cand["amount"]) == need:
                chosen = cand
                break
            if chosen is None:
                chosen = cand  # fallback first within 2s
        if chosen:
            used_in.add(int(chosen["id"]))
            amt = min(need, int(chosen["amount"]))
            recv[int(chosen["aid"])][int(o["nameid"])] += amt
            paired += 1
        else:
            unpaired += 1
    return recv, {"outflow_rows": len(out_rows), "paired": paired, "unpaired": unpaired, "tv_rows_loaded": len(all_tv)}


def holdings_any_aids(cur, target_aids: list[int], cards: set[int]):
    """Compute current card holdings for arbitrary AIDs (for recipient cap)."""
    if not target_aids:
        return {}
    aid_chars = chars_by_aid(cur, target_aids)
    guilds = guilds_of_aids(cur, target_aids)
    holdings, _ = current_holdings(cur, target_aids, cards, aid_chars, guilds)
    return holdings


def plan_deletes_from_details(details, delete_q):
    """
    Allocate deletions: prefer loose stacks first, then slots.
    Returns list of actions: {op, loc, ...}
    """
    # group details by aid,nameid
    by = defaultdict(list)
    for d in details:
        by[(d["aid"], d["nameid"])].append(d)

    actions = []
    for aid in list(delete_q.keys()):
        for nid, need in list(delete_q[aid].items()):
            if need <= 0:
                continue
            rows = by.get((aid, nid), [])
            loose = [r for r in rows if r["kind"] == "loose"]
            loose.sort(key=lambda r: -r["amount"])
            slots = [r for r in rows if r["kind"] == "slot"]
            left = need
            for r in loose:
                if left <= 0:
                    break
                take = min(left, r["amount"])
                actions.append({**r, "op": "del_loose", "take": take})
                left -= take
            for r in slots:
                if left <= 0:
                    break
                actions.append({**r, "op": "clear_slot", "take": 1})
                left -= 1
            if left > 0:
                actions.append({"op": "shortfall", "aid": aid, "nameid": nid, "left": left})
    return actions


def backup_and_apply(prod, actions, out_dir: Path, dry_run: bool):
    """Backup affected rows then apply. Returns counters."""
    counters = defaultdict(int)
    cur = prod.cursor()

    # Collect keys to backup per table
    inv_ids, cart_ids = set(), set()
    stor = {t: set() for t in ("storage", "stor1", "stor2", "stor3")}
    mail_ids, guild_ids_rows, auction_ids = set(), set(), set()

    for a in actions:
        if a.get("op") not in ("del_loose", "clear_slot"):
            continue
        loc = a["loc"]
        rid = a["row_id"]
        if loc == "inventory":
            inv_ids.add(rid)
        elif loc == "cart_inventory":
            cart_ids.add(rid)
        elif loc in stor:
            stor[loc].add(rid)
        elif loc == "mail_attachments":
            mail_ids.add(rid)
        elif loc == "guild_storage":
            guild_ids_rows.add(rid)
        elif loc == "auction":
            auction_ids.add(rid)

    def dump_table(name, ids, idcol="id"):
        if not ids:
            return 0
        path = out_dir / f"before_{name}.csv"
        ids = list(ids)
        rows_all = []
        for i in range(0, len(ids), 500):
            chunk = ids[i : i + 500]
            ph = ",".join(["%s"] * len(chunk))
            cur.execute(f"SELECT * FROM `{name}` WHERE `{idcol}` IN ({ph})", chunk)
            rows_all.extend(cur.fetchall())
        if not rows_all:
            return 0
        keys = list(rows_all[0].keys())
        with path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            for r in rows_all:
                w.writerow(r)
        return len(rows_all)

    n_bak = 0
    n_bak += dump_table("inventory", inv_ids)
    n_bak += dump_table("cart_inventory", cart_ids)
    for t in stor:
        n_bak += dump_table(t, stor[t])
    n_bak += dump_table("mail_attachments", mail_ids)
    n_bak += dump_table("guild_storage", guild_ids_rows)
    n_bak += dump_table("auction", auction_ids, idcol="auction_id")
    counters["backup_rows"] = n_bak

    if dry_run:
        for a in actions:
            if a.get("op") in ("del_loose", "clear_slot"):
                counters[f"plan_{a['loc']}_{a['op']}"] += a.get("take", 1)
                counters["plan_cards"] += a.get("take", 1)
        return counters

    # Apply
    for a in actions:
        op = a.get("op")
        if op == "shortfall":
            counters["shortfall"] += a["left"]
            continue
        loc = a["loc"]
        rid = a["row_id"]
        take = a["take"]
        if op == "del_loose":
            if loc == "inventory":
                cur.execute("SELECT amount FROM inventory WHERE id=%s FOR UPDATE", (rid,))
                row = cur.fetchone()
                if not row:
                    counters["miss_inventory"] += 1
                    continue
                amt = int(row["amount"])
                if take >= amt:
                    cur.execute("DELETE FROM inventory WHERE id=%s", (rid,))
                else:
                    cur.execute("UPDATE inventory SET amount=amount-%s WHERE id=%s", (take, rid))
                counters["inventory_loose"] += take
            elif loc == "cart_inventory":
                cur.execute("SELECT amount FROM cart_inventory WHERE id=%s FOR UPDATE", (rid,))
                row = cur.fetchone()
                if not row:
                    counters["miss_cart"] += 1
                    continue
                amt = int(row["amount"])
                if take >= amt:
                    cur.execute("DELETE FROM cart_inventory WHERE id=%s", (rid,))
                else:
                    cur.execute("UPDATE cart_inventory SET amount=amount-%s WHERE id=%s", (take, rid))
                counters["cart_inventory_loose"] += take
            elif loc in ("storage", "stor1", "stor2", "stor3"):
                cur.execute(f"SELECT amount FROM `{loc}` WHERE id=%s FOR UPDATE", (rid,))
                row = cur.fetchone()
                if not row:
                    counters[f"miss_{loc}"] += 1
                    continue
                amt = int(row["amount"])
                if take >= amt:
                    cur.execute(f"DELETE FROM `{loc}` WHERE id=%s", (rid,))
                else:
                    cur.execute(f"UPDATE `{loc}` SET amount=amount-%s WHERE id=%s", (take, rid))
                counters[f"{loc}_loose"] += take
            elif loc == "mail_attachments":
                cur.execute("SELECT amount FROM mail_attachments WHERE id=%s FOR UPDATE", (rid,))
                row = cur.fetchone()
                if not row:
                    counters["miss_mail"] += 1
                    continue
                amt = int(row["amount"])
                if take >= amt:
                    cur.execute("DELETE FROM mail_attachments WHERE id=%s", (rid,))
                else:
                    cur.execute("UPDATE mail_attachments SET amount=amount-%s WHERE id=%s", (take, rid))
                counters["mail_attachments_loose"] += take
            elif loc == "guild_storage":
                cur.execute("SELECT amount FROM guild_storage WHERE id=%s FOR UPDATE", (rid,))
                row = cur.fetchone()
                if not row:
                    counters["miss_guild"] += 1
                    continue
                amt = int(row["amount"])
                if take >= amt:
                    cur.execute("DELETE FROM guild_storage WHERE id=%s", (rid,))
                else:
                    cur.execute("UPDATE guild_storage SET amount=amount-%s WHERE id=%s", (take, rid))
                counters["guild_storage_loose"] += take
            elif loc == "auction":
                cur.execute("SELECT nameid FROM auction WHERE auction_id=%s FOR UPDATE", (rid,))
                row = cur.fetchone()
                if not row:
                    counters["miss_auction"] += 1
                    continue
                cur.execute("DELETE FROM auction WHERE auction_id=%s", (rid,))
                counters["auction_loose"] += take
            counters["deleted_cards"] += take
        elif op == "clear_slot":
            col = f"card{a['slot']}"
            if loc == "inventory":
                cur.execute(f"UPDATE inventory SET `{col}`=0 WHERE id=%s AND `{col}`=%s", (rid, a["nameid"]))
                counters["inventory_slot"] += cur.rowcount
            elif loc == "cart_inventory":
                cur.execute(f"UPDATE cart_inventory SET `{col}`=0 WHERE id=%s AND `{col}`=%s", (rid, a["nameid"]))
                counters["cart_inventory_slot"] += cur.rowcount
            elif loc in ("storage", "stor1", "stor2", "stor3"):
                cur.execute(f"UPDATE `{loc}` SET `{col}`=0 WHERE id=%s AND `{col}`=%s", (rid, a["nameid"]))
                counters[f"{loc}_slot"] += cur.rowcount
            elif loc == "mail_attachments":
                cur.execute(f"UPDATE mail_attachments SET `{col}`=0 WHERE id=%s AND `{col}`=%s", (rid, a["nameid"]))
                counters["mail_attachments_slot"] += cur.rowcount
            elif loc == "guild_storage":
                cur.execute(f"UPDATE guild_storage SET `{col}`=0 WHERE id=%s AND `{col}`=%s", (rid, a["nameid"]))
                counters["guild_storage_slot"] += cur.rowcount
            elif loc == "auction":
                cur.execute(f"UPDATE auction SET `{col}`=0 WHERE auction_id=%s AND `{col}`=%s", (rid, a["nameid"]))
                counters["auction_slot"] += cur.rowcount
            counters["deleted_cards"] += 1

    prod.commit()
    return counters


def write_csv(path: Path, rows: list[dict], fieldnames=None):
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = fieldnames or list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--use-prod-for-plan", action="store_true", help="plan using 3306 snapshot (server down)")
    args = ap.parse_args()
    if not args.plan_only and not args.apply:
        args.plan_only = True

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    plan_dir = ROOT / "backup" / "rx_keep2_purge_plan_20261215"
    plan_dir.mkdir(parents=True, exist_ok=True)
    before_dir = ROOT / "backup" / f"rx_purge_before_del_{ts}"
    before_dir.mkdir(parents=True, exist_ok=True)

    aids = load_aids()
    true_mvp = load_id_set(TRUE_MVP)
    king244 = load_id_set(KING244)

    bak_cfg = read_conf(ROOT / "conf" / "inter_athena.conf")
    prod_cfg = read_conf(Path(r"C:\Users\adi\Desktop\開服\conf\inter_athena.conf"))

    # Planning DB: prefer bak; for apply-time holdings must match prod → plan on prod when applying
    if args.apply or args.use_prod_for_plan:
        plan_conn = connect(prod_cfg)
        plan_label = "ragnarok@3306"
    else:
        plan_conn = connect(bak_cfg, "ragnarok_bak_20261215")
        plan_label = "ragnarok_bak_20261215@3308"

    cur = plan_conn.cursor()
    cards = card_ids(cur)
    names = item_names(cur, cards)
    aid_chars = chars_by_aid(cur, aids)
    guilds = guilds_of_aids(cur, aids)

    print(f"PLAN_DB={plan_label} aids={len(aids)} cards={len(cards)} guilds={len(guilds)}", flush=True)

    holdings, details = current_holdings(cur, aids, cards, aid_chars, guilds)
    held_nids = set()
    for a in holdings:
        held_nids |= set(holdings[a])
    # also include any card N+ nameids in window for nets completeness
    ph_a = ",".join(["%s"] * len(aids))
    for r in fetch_all(
        cur,
        f"SELECT DISTINCT p.nameid FROM picklog p "
        f"INNER JOIN `char` c ON c.char_id=p.char_id "
        f"INNER JOIN item_db i ON i.id=p.nameid "
        f"WHERE c.account_id IN ({ph_a}) AND p.id>%s AND p.id<=%s AND p.type='N' AND p.amount>0 AND i.type='Card'",
        list(aids) + [CUT_ID, END_ID],
    ):
        held_nids.add(int(r["nameid"]))
    nets = picklog_net_after_cut(cur, aids, held_nids, CUT_ID, END_ID)
    pre, keep, delete_q = estimate_pre(holdings, nets)

    # outflow recipients
    recv_q, pair_stats = outflow_to_recipients(cur, aids, cards, CUT_ID, END_ID)
    # expand holdings for recipient aids not in participants
    extra_aids = sorted(set(recv_q.keys()) - set(aids))
    extra_holdings = {}
    extra_details = []
    if extra_aids:
        print(f"recipient_extra_aids={len(extra_aids)}", flush=True)
        eh, ed = current_holdings(
            cur, extra_aids, cards, chars_by_aid(cur, extra_aids), guilds_of_aids(cur, extra_aids)
        )
        extra_holdings = eh
        extra_details = ed
        # cap recipient deletes by current hold; do NOT use pre-keep for them —
        # assumption: delete min(inflow_from_participants, current)
        for aid in extra_aids:
            for nid, amt in list(recv_q[aid].items()):
                cur_h = eh.get(aid, {}).get(nid, 0)
                recv_q[aid][nid] = min(amt, cur_h)
                if recv_q[aid][nid] <= 0:
                    del recv_q[aid][nid]

    # merge recipient deletes into delete_q (participants may also have received from other participants)
    for aid, m in recv_q.items():
        for nid, amt in m.items():
            if aid in aids:
                # already deleting excess over pre; also ensure at least outflow-linked?
                # Participant keep rule already removes post-cut excess. Skip double-count.
                continue
            delete_q[aid][nid] = delete_q[aid].get(nid, 0) + amt

    all_details = details + extra_details
    # For extra aids, holdings map for planning actions
    for aid, m in extra_holdings.items():
        for nid, amt in m.items():
            holdings[aid][nid] = holdings[aid].get(nid, 0)  # already in eh via details

    actions = plan_deletes_from_details(all_details, delete_q)

    # stats
    del_cards = sum(a.get("take", 0) for a in actions if a.get("op") in ("del_loose", "clear_slot"))
    aids_touched = sorted({a["aid"] for a in actions if a.get("op") in ("del_loose", "clear_slot")})
    per_loc = defaultdict(int)
    for a in actions:
        if a.get("op") in ("del_loose", "clear_slot"):
            per_loc[f"{a['loc']}:{a['op']}"] += a["take"]

    # menu: MVP nameids actually deleted for this account (compensation pick list)
    menu_rows = []
    for aid in aids:
        for nid in sorted(delete_q.get(aid, {})):
            if nid not in true_mvp:
                continue
            qty = delete_q[aid][nid]
            if qty <= 0:
                continue
            menu_rows.append(
                {
                    "account_id": aid,
                    "nameid": nid,
                    "name": names.get(nid, str(nid)),
                    "deleted_qty": qty,
                    "source": "purge_deleted_mvp",
                }
            )

    # export plan files
    write_csv(
        plan_dir / "participants.csv",
        [{"account_id": a} for a in aids],
    )
    hold_rows = []
    for aid in aids:
        for nid, amt in sorted(holdings.get(aid, {}).items()):
            if amt <= 0:
                continue
            hold_rows.append(
                {
                    "account_id": aid,
                    "nameid": nid,
                    "name": names.get(nid, str(nid)),
                    "current": amt,
                    "pre_est": pre.get(aid, {}).get(nid, 0),
                    "keep": keep.get(aid, {}).get(nid, 0),
                    "delete": delete_q.get(aid, {}).get(nid, 0),
                    "is_true_mvp": 1 if nid in true_mvp else 0,
                    "is_king244": 1 if nid in king244 else 0,
                }
            )
    write_csv(plan_dir / "participant_card_hold_plan.csv", hold_rows)
    write_csv(plan_dir / "menu_options_per_account.csv", menu_rows)

    act_rows = []
    for a in actions:
        if a.get("op") == "shortfall":
            act_rows.append(a)
            continue
        act_rows.append(
            {
                "op": a.get("op"),
                "loc": a.get("loc"),
                "aid": a.get("aid"),
                "nameid": a.get("nameid"),
                "name": names.get(a.get("nameid", 0), ""),
                "take": a.get("take"),
                "row_id": a.get("row_id"),
                "slot": a.get("slot", ""),
                "char_id": a.get("char_id", ""),
                "guild_id": a.get("guild_id", ""),
            }
        )
    write_csv(plan_dir / "delete_actions.csv", act_rows)

    summary = {
        "plan_db": plan_label,
        "cut_id": CUT_ID,
        "cut_time": CUT_TIME,
        "end_id": END_ID,
        "end_time": END_TIME,
        "participant_aids": len(aids),
        "recipient_extra_aids": len(extra_aids),
        "pair_stats": pair_stats,
        "delete_card_qty": del_cards,
        "aids_touched": len(aids_touched),
        "per_loc": dict(per_loc),
        "assumptions": [
            "cards unique_id are 0 in this DB; matching by nameid quantity only",
            "pre_hold = max(0, current - SUM(picklog.amount) after 09:08 excluding type R)",
            "if net<0 (net outflow), keep all current for that nameid",
            "participant delete = current - keep (excess over pre)",
            "T/E/V outflow paired to other-account inflow within 2s same map/nameid/type; delete min(paired, recipient current)",
            "participant-to-participant trade covered by each side excess rule; no double delete on recv merge",
            "guild_storage counted under min(account_id) among participant members of that guild",
            "prefer under-delete on unpaired outflows",
        ],
        "menu_rule": "true_mvp deleted qty per account (delete_q); dedupe by nameid in CSV rows",
        "full_backup": r"D:\RO_DB_backup\sql_maint_20261215_2022\ragnarok_20261215_2022.sql",
    }
    (plan_dir / "SUMMARY.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    report = []
    report.append("# RX N-card purge plan / apply report")
    report.append(f"- plan_db: `{plan_label}`")
    report.append(f"- cut: `{CUT_TIME}` id>{CUT_ID} ～ `{END_TIME}` id<={END_ID}")
    report.append(f"- participants: **{len(aids)}** ; recipient extras: **{len(extra_aids)}**")
    report.append(f"- planned delete card qty: **{del_cards}** ; aids touched: **{len(aids_touched)}**")
    report.append(f"- outflow pair: {pair_stats}")
    report.append("")
    report.append("## Per-location planned")
    for k, v in sorted(per_loc.items()):
        report.append(f"- `{k}`: {v}")
    report.append("")
    report.append("## Keep / menu")
    report.append("- Keep = estimated pre-09:08 still held (current - net after cut, type R ignored).")
    report.append("- Menu options: true MVP in keep → else king244 keep → else true MVP pre-record.")
    report.append(f"- menu rows: {len(menu_rows)}")
    report.append("")
    report.append("## Assumptions")
    for s in summary["assumptions"]:
        report.append(f"- {s}")
    (plan_dir / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")

    print(json.dumps({"delete_card_qty": del_cards, "aids_touched": len(aids_touched), "per_loc": dict(per_loc), "pair_stats": pair_stats}, ensure_ascii=False), flush=True)

    if args.apply:
        # Re-plan already on prod if --apply; backup+apply
        print(f"APPLY -> backup {before_dir}", flush=True)
        # write actions snapshot into before_dir
        write_csv(before_dir / "delete_actions.csv", act_rows)
        (before_dir / "SUMMARY.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        counters = backup_and_apply(plan_conn, actions, before_dir, dry_run=False)
        (before_dir / "apply_counters.json").write_text(json.dumps(counters, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"applied": counters}, ensure_ascii=False), flush=True)
        # post sample verify
        cur2 = plan_conn.cursor()
        samples = []
        for aid in aids_touched[:5]:
            h2, _ = current_holdings(cur2, [aid], cards, chars_by_aid(cur2, [aid]), guilds_of_aids(cur2, [aid]))
            samples.append({"aid": aid, "cards_left": sum(h2.get(aid, {}).values()), "by_nameid_n": len(h2.get(aid, {}))})
        (before_dir / "post_sample.json").write_text(json.dumps(samples, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"post_sample": samples}, ensure_ascii=False), flush=True)

    plan_conn.close()
    # scrub: never print pw
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
