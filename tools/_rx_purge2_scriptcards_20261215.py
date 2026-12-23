# -*- coding: utf-8 -*-
"""
RX / 卡片硬幣交換 抽卡 NPC（prontera type=N）產出卡 — 第二輪清除（正式 3306）。

主人口徑 2026-12-15：
- 期間 12/9 09:08～維護前，prontera + type=N + Card 的抽卡產出全部刪
- 舊卡（非本期腳本產）盡量留：keep≈max(0, 現有−N+)；unique_id 全 0 只能數量會計
- 補刪第一輪「超額會計／net<0 全留」漏網；已刪量從 purge1 delete_actions 扣抵
- 範圍：期間有 prontera N 產卡的帳 + T/E/V/郵寄接收帳
- 管道：inventory(+插卡)、cart、storage/stor1-3、mail_attachments、guild_storage、auction

Usage:
  python tools/_rx_purge2_scriptcards_20261215.py --plan-only
  python tools/_rx_purge2_scriptcards_20261215.py --apply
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
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pymysql

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
PURGE1_ACTIONS = ROOT / "backup" / "rx_keep2_purge_plan_20261215" / "delete_actions.csv"

CUT_ID = 214135643  # 2026-12-09 09:08
CUT_TIME = "2026-12-09 09:08:00"
# picklog 在關服後幾乎不再增長；以目前 MAX 為準
END_ID = 226652544
END_TIME = "2026-12-15 20:20:27"


def read_conf(path: Path) -> dict:
    cfg = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("//"):
            continue
        m = re.match(r"\s*(map_server_(?:ip|port|id|pw|db))\s*:\s*(\S*)", line)
        if m:
            cfg[m.group(1)] = m.group(2)
    imp = path.parent / "import" / "inter_conf.txt"
    if imp.exists():
        for line in imp.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("//"):
                continue
            m = re.match(r"\s*(map_server_(?:ip|port|id|pw|db))\s*:\s*(\S*)", line)
            if m:
                cfg[m.group(1)] = m.group(2)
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


def fetch_all(cur, sql, args=None):
    cur.execute(sql, args or ())
    return cur.fetchall()


def card_ids(cur) -> set[int]:
    return {int(r["id"]) for r in fetch_all(cur, "SELECT id FROM item_db WHERE type='Card'")}


def item_names(cur, ids: set[int]) -> dict[int, str]:
    out = {}
    ids = list(ids)
    for i in range(0, len(ids), 500):
        chunk = ids[i : i + 500]
        ph = ",".join(["%s"] * len(chunk))
        for r in fetch_all(cur, f"SELECT id, name_english FROM item_db WHERE id IN ({ph})", chunk):
            out[int(r["id"])] = r["name_english"] or str(r["id"])
    return out


def chars_by_aid(cur, aids: list[int]) -> dict[int, list[int]]:
    if not aids:
        return {}
    ph = ",".join(["%s"] * len(aids))
    rows = fetch_all(cur, f"SELECT account_id, char_id FROM `char` WHERE account_id IN ({ph})", aids)
    m = defaultdict(list)
    for r in rows:
        m[int(r["account_id"])].append(int(r["char_id"]))
    return m


def guilds_of_aids(cur, aids: list[int]) -> set[int]:
    if not aids:
        return set()
    ph = ",".join(["%s"] * len(aids))
    rows = fetch_all(
        cur,
        f"SELECT DISTINCT guild_id FROM `char` WHERE account_id IN ({ph}) AND guild_id>0",
        aids,
    )
    return {int(r["guild_id"]) for r in rows if int(r["guild_id"]) > 0}


def current_holdings(cur, aids: list[int], cards: set[int], aid_chars: dict[int, list[int]], guilds: set[int]):
    holdings = defaultdict(lambda: defaultdict(int))
    details = []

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
    if not aids:
        return holdings, details

    ph_a = ",".join(["%s"] * len(aids))

    if all_cids:
        ph_c = ",".join(["%s"] * len(all_cids))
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

    return holdings, details


def load_purge1_deleted() -> dict[tuple[int, int], int]:
    out = defaultdict(int)
    if not PURGE1_ACTIONS.exists():
        return out
    with PURGE1_ACTIONS.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("op") not in ("del_loose", "clear_slot"):
                continue
            out[(int(r["aid"]), int(r["nameid"]))] += int(r.get("take") or 0)
    return out


def nplus_prontera(cur, cut_id, end_id):
    """AID+nameid -> SUM(amount) for prontera script card gains."""
    rows = fetch_all(
        cur,
        """
        SELECT c.account_id AS aid, p.nameid, SUM(p.amount) AS nplus
        FROM picklog p
        INNER JOIN `char` c ON c.char_id=p.char_id
        INNER JOIN item_db i ON i.id=p.nameid AND i.type='Card'
        WHERE p.id>%s AND p.id<=%s AND p.type='N' AND p.amount>0 AND p.map='prontera'
        GROUP BY c.account_id, p.nameid
        """,
        (cut_id, end_id),
    )
    nplus = defaultdict(lambda: defaultdict(int))
    for r in rows:
        nplus[int(r["aid"])][int(r["nameid"])] += int(r["nplus"] or 0)
    return nplus


def outflow_to_recipients(cur, producer_aids, card_nids, cut_id, end_id):
    """Pair T/E/V outflows from producers to other-account inflows (2s / same map/nameid/type)."""
    if not producer_aids or not card_nids:
        return {}, {"outflow_rows": 0, "paired": 0, "unpaired": 0}
    ph_a = ",".join(["%s"] * len(producer_aids))
    card_list = list(card_nids)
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
        out_rows.extend(fetch_all(cur, sql, list(producer_aids) + [cut_id, end_id] + chunk))

    out_nids = sorted({int(r["nameid"]) for r in out_rows})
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
    paired = unpaired = 0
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
            if abs((ts(cand) - ot).total_seconds()) > 2:
                continue
            if int(cand["amount"]) == need:
                chosen = cand
                break
            if chosen is None:
                chosen = cand
        if chosen:
            used_in.add(int(chosen["id"]))
            amt = min(need, int(chosen["amount"]))
            recv[int(chosen["aid"])][int(o["nameid"])] += amt
            paired += 1
        else:
            unpaired += 1
    return recv, {"outflow_rows": len(out_rows), "paired": paired, "unpaired": unpaired, "tv_rows_loaded": len(all_tv)}


def plan_deletes_from_details(details, delete_q):
    by = defaultdict(list)
    for d in details:
        by[(d["aid"], d["nameid"])].append(d)
    actions = []
    for aid in list(delete_q.keys()):
        for nid, need in list(delete_q[aid].items()):
            if need <= 0:
                continue
            rows = by.get((aid, nid), [])
            loose = sorted([r for r in rows if r["kind"] == "loose"], key=lambda r: -r["amount"])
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
    counters = defaultdict(int)
    cur = prod.cursor()
    inv_ids, cart_ids = set(), set()
    stor = {t: set() for t in ("storage", "stor1", "stor2", "stor3")}
    mail_ids, guild_ids_rows, auction_ids = set(), set(), set()

    for a in actions:
        if a.get("op") not in ("del_loose", "clear_slot"):
            continue
        loc, rid = a["loc"], a["row_id"]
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

    for a in actions:
        op = a.get("op")
        if op == "shortfall":
            counters["shortfall"] += a["left"]
            continue
        loc, rid, take = a["loc"], a["row_id"], a["take"]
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
    args = ap.parse_args()
    if not args.plan_only and not args.apply:
        args.plan_only = True

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    plan_dir = ROOT / "backup" / f"rx_scriptcard_purge2_{ts}"
    plan_dir.mkdir(parents=True, exist_ok=True)

    prod_cfg = read_conf(Path(r"C:\Users\adi\Desktop\開服\conf\inter_athena.conf"))
    conn = connect(prod_cfg)
    cur = conn.cursor()

    # refresh end id
    cur.execute("SELECT MAX(id) mx, MAX(time) mt FROM picklog")
    mx = cur.fetchone()
    end_id = int(mx["mx"] or END_ID)
    end_time = str(mx["mt"] or END_TIME)

    cards = card_ids(cur)
    nplus = nplus_prontera(cur, CUT_ID, end_id)
    producer_aids = sorted(nplus.keys())
    purge1 = load_purge1_deleted()

    print(
        f"PLAN_DB=ragnarok@3306 producers={len(producer_aids)} "
        f"nplus_pairs={sum(len(v) for v in nplus.values())} "
        f"nplus_qty={sum(sum(v.values()) for v in nplus.values())} "
        f"purge1_deleted={sum(purge1.values())} end_id={end_id}",
        flush=True,
    )

    # Relevant nameids = those that appeared as N+ for any producer
    n_nids = set()
    for m in nplus.values():
        n_nids |= set(m.keys())

    # Outflow recipients (from all producers, only N-period nameids)
    recv_q, pair_stats = outflow_to_recipients(cur, producer_aids, n_nids, CUT_ID, end_id)
    extra_aids = sorted(set(recv_q.keys()) - set(producer_aids))
    all_aids = sorted(set(producer_aids) | set(recv_q.keys()))

    aid_chars = chars_by_aid(cur, all_aids)
    guilds = guilds_of_aids(cur, all_aids)
    holdings, details = current_holdings(cur, all_aids, cards, aid_chars, guilds)
    names = item_names(cur, set().union(*[set(m.keys()) for m in holdings.values()] if holdings else [set()]) | n_nids)

    delete_q = defaultdict(lambda: defaultdict(int))
    plan_rows = []

    # Producers: still = min(current, max(0, N+ - purge1_deleted))
    for aid in producer_aids:
        for nid, np in nplus[aid].items():
            cur_h = holdings.get(aid, {}).get(nid, 0)
            already = purge1.get((aid, nid), 0)
            still = min(cur_h, max(0, np - already))
            keep = max(0, cur_h - still)
            plan_rows.append(
                {
                    "role": "producer",
                    "account_id": aid,
                    "nameid": nid,
                    "name": names.get(nid, str(nid)),
                    "nplus": np,
                    "purge1_deleted": already,
                    "current": cur_h,
                    "delete": still,
                    "keep": keep,
                }
            )
            if still > 0:
                delete_q[aid][nid] += still

    # Recipients: delete min(paired_inflow, current); subtract purge1 already taken on that aid+nid
    for aid in extra_aids:
        for nid, amt in list(recv_q[aid].items()):
            cur_h = holdings.get(aid, {}).get(nid, 0)
            already = purge1.get((aid, nid), 0)
            # paired amount may include cards already removed in purge1 from recipient
            target = max(0, min(amt, cur_h + already) - already)
            target = min(target, cur_h)
            plan_rows.append(
                {
                    "role": "recipient",
                    "account_id": aid,
                    "nameid": nid,
                    "name": names.get(nid, str(nid)),
                    "nplus": 0,
                    "purge1_deleted": already,
                    "current": cur_h,
                    "delete": target,
                    "keep": max(0, cur_h - target),
                    "paired_inflow": amt,
                }
            )
            if target > 0:
                delete_q[aid][nid] += target

    # Producer who also received from another producer: recipient paired qty may exceed N-rule.
    # Do NOT double-add for producers (N-rule already clears script stock aggressively).

    actions = plan_deletes_from_details(details, delete_q)
    del_cards = sum(a.get("take", 0) for a in actions if a.get("op") in ("del_loose", "clear_slot"))
    aids_touched = sorted({a["aid"] for a in actions if a.get("op") in ("del_loose", "clear_slot")})
    per_loc = defaultdict(int)
    for a in actions:
        if a.get("op") in ("del_loose", "clear_slot"):
            per_loc[f"{a['loc']}:{a['op']}"] += a["take"]
    shortfall = sum(a.get("left", 0) for a in actions if a.get("op") == "shortfall")

    write_csv(plan_dir / "producer_aids.csv", [{"account_id": a} for a in producer_aids])
    write_csv(plan_dir / "recipient_extra_aids.csv", [{"account_id": a} for a in extra_aids])
    write_csv(plan_dir / "hold_delete_plan.csv", plan_rows)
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
        "plan_db": "ragnarok@3306",
        "cut_id": CUT_ID,
        "cut_time": CUT_TIME,
        "end_id": end_id,
        "end_time": end_time,
        "filter": "picklog type=N amount>0 map=prontera item type=Card",
        "producer_aids": len(producer_aids),
        "recipient_extra_aids": len(extra_aids),
        "nplus_qty": sum(sum(v.values()) for v in nplus.values()),
        "purge1_deleted_total": sum(purge1.values()),
        "pair_stats": pair_stats,
        "delete_card_qty": del_cards,
        "shortfall": shortfall,
        "aids_touched": len(aids_touched),
        "per_loc": dict(per_loc),
        "formula": "producer still=min(current, max(0, Nplus - purge1_deleted)); recipient min(paired,current) after purge1 credit",
        "full_backup": r"D:\RO_DB_backup\sql_maint_20261215_2022\ragnarok_20261215_2022.sql",
        "note": "未動舊王卡還原信／補償選卡 NPC；本輪只刪庫內持有",
    }
    (plan_dir / "SUMMARY.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    report = [
        "# RX 抽卡 NPC（prontera N）產卡清除 — purge2",
        f"- DB: `ragnarok@3306`",
        f"- 切點: `{CUT_TIME}` id>{CUT_ID} ～ `{end_time}` id<={end_id}",
        f"- 特徵: picklog `type=N` `map=prontera` Card `amount>0`",
        f"- 產卡帳: **{len(producer_aids)}**；外流接收額外帳: **{len(extra_aids)}**",
        f"- 期間 N+ 合計: **{summary['nplus_qty']}**；第一輪已刪: **{summary['purge1_deleted_total']}**",
        f"- 本輪計畫刪: **{del_cards}**；shortfall: **{shortfall}**；觸及帳: **{len(aids_touched)}**",
        f"- outflow pair: {pair_stats}",
        "",
        "## 逐表計畫",
    ]
    for k, v in sorted(per_loc.items()):
        report.append(f"- `{k}`: {v}")
    report += [
        "",
        "## 規則",
        "- 產卡帳：`still = min(現有, max(0, 本期N+ − 第一輪已刪該 AID+nameid))`",
        "- 接收帳：`min(配對流入, 現有)`（扣第一輪已刪）",
        "- unique_id 全 0 → 僅 nameid 數量會計；可能誤傷同圖舊卡（主人接受保守舊存量）",
        "- 未開服、未發 Discord、未 load 補償 NPC",
        f"- 備份目錄: `{plan_dir}`",
    ]
    (plan_dir / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")

    print(json.dumps({"plan_dir": str(plan_dir), "delete_card_qty": del_cards, "aids_touched": len(aids_touched), "per_loc": dict(per_loc), "pair_stats": pair_stats, "shortfall": shortfall}, ensure_ascii=False), flush=True)

    if args.apply:
        print(f"APPLY backup+delete -> {plan_dir}", flush=True)
        counters = backup_and_apply(conn, actions, plan_dir, dry_run=False)
        (plan_dir / "apply_counters.json").write_text(json.dumps(counters, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"applied": dict(counters)}, ensure_ascii=False), flush=True)

        # post verify: remaining still for producers
        cur2 = conn.cursor()
        h2, _ = current_holdings(cur2, producer_aids, cards, chars_by_aid(cur2, producer_aids), guilds_of_aids(cur2, producer_aids))
        remain_n = 0
        for aid in producer_aids:
            for nid, np in nplus[aid].items():
                cur_h = h2.get(aid, {}).get(nid, 0)
                already = purge1.get((aid, nid), 0) + sum(
                    a.get("take", 0)
                    for a in actions
                    if a.get("op") in ("del_loose", "clear_slot") and a.get("aid") == aid and a.get("nameid") == nid
                )
                remain_n += min(cur_h, max(0, np - already))
        sample = []
        for aid in aids_touched[:8]:
            sample.append({"aid": aid, "cards_left": sum(h2.get(aid, {}).values()) if aid in producer_aids else sum(holdings.get(aid, {}).values())})
        # refresh samples from h2 for all touched producers
        sample = []
        for aid in aids_touched[:10]:
            hh = h2.get(aid)
            if hh is None:
                hh2, _ = current_holdings(cur2, [aid], cards, chars_by_aid(cur2, [aid]), guilds_of_aids(cur2, [aid]))
                hh = hh2.get(aid, {})
            sample.append({"aid": aid, "card_qty_left": sum(hh.values()), "nameid_kinds": len(hh)})
        (plan_dir / "post_sample.json").write_text(
            json.dumps({"remain_n_attributable_est": remain_n, "sample": sample}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(json.dumps({"remain_n_attributable_est": remain_n, "sample": sample}, ensure_ascii=False), flush=True)

        apply_report = report + [
            "",
            "## 套用結果",
            f"- apply_counters: `{dict(counters)}`",
            f"- remain_n_attributable_est: **{remain_n}**",
        ]
        (plan_dir / "APPLY_REPORT.md").write_text("\n".join(apply_report) + "\n", encoding="utf-8")

    conn.close()
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
