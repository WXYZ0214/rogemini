# -*- coding: utf-8 -*-
"""
RX Flow B (2026-12-16): main-account table, holdings pool, old MVP/BOSS coin-decompose
RODEX plan, and Big5 NPC generators.

DB: 3308 only (Pandas inter conf). Prefer ragnarok_bak_20261215 for picklog slices.
No 3306 writes. No formal apply from this script.
"""
from __future__ import annotations

import csv
import hashlib
import re
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pymysql

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
OUT = ROOT / "backup" / "rx_hold2_flowb_20261216"
PLAN = ROOT / "backup" / "rx_keep2_purge_plan_20261215"
AUDIT = ROOT / "backup" / "rx_holdings_audit_20261215_234704"
OLD_DECOMP = ROOT / "backup" / "rx_decompose_oldking_20261215"
CONF = ROOT / "conf" / "inter_athena.conf"

CUT_ID = 214135643  # 2026-12-09 09:08:00
SLICE = 20000
COIN = 6379
NEAR_WIN = 30  # picklog id window for nearby coin gain

# Already mailed by 補償_RX舊王卡還原_20261215 (char_id, nameid) -> qty
ALREADY_MAILED = {
    (2000593, 4391): 4,
    (2000593, 4393): 2,
    (2000593, 4306): 1,
    (2000593, 4183): 1,
    (2000593, 4300): 1,
    (2000046, 4123): 1,
    (2000046, 4168): 1,
    (2000046, 4318): 1,
    (2000046, 4374): 1,
    (2000046, 4560): 1,
    (2000046, 4564): 1,
    (2000046, 4636): 1,
    (2000411, 4197): 4,
    (2000411, 4163): 1,
    (2000853, 4391): 1,
    (2000840, 4367): 1,
    (2000468, 4074): 1,
    (2001074, 4266): 1,
    (2000531, 4393): 1,
    (2000815, 4054): 1,
}


def read_conf(path: Path) -> dict:
    cfg = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("//"):
            continue
        m = re.match(r"\s*(map_server_(?:ip|port|id|pw|db))\s*:\s*(\S*)", line)
        if m:
            cfg[m.group(1)] = m.group(2)
    return cfg


def connect(cfg: dict, db: str):
    return pymysql.connect(
        host=cfg["map_server_ip"],
        port=int(cfg["map_server_port"]),
        user=cfg["map_server_id"],
        password=cfg["map_server_pw"],
        database=db,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


def load_ids(path: Path) -> set[int]:
    text = path.read_text(encoding="utf-8").strip()
    return {int(x) for x in text.replace("\n", ",").split(",") if x.strip().isdigit()}


def load_primary14() -> list[dict]:
    rows = []
    with (AUDIT / "coin_abuse_primary.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            rows.append(
                {
                    "userid": r["userid"],
                    "account_id": int(r["account_id"]),
                    "main_name": r["main_name"],
                    "main_char_id": int(r["main_char_id"]),
                    "coin_gain": int(r["coin6379_gained"] or 0),
                    "coin_consume": int(r["coin6379_consume"] or 0),
                }
            )
    return rows


def load_scope_rows() -> list[dict]:
    rows = []
    with (AUDIT / "primary14_plus_alts_mvp_boss.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            rows.append(
                {
                    "role": r["role"],
                    "userid": r["userid"],
                    "account_id": int(r["account_id"]),
                    "name": r["name"],
                    "cid": int(r["cid"] or 0),
                    "mvp": int(r["mvp"] or 0),
                    "boss": int(r["boss"] or 0),
                    "note": r.get("note") or "",
                }
            )
    return rows


def build_groups(scope: list[dict], primary_aids: set[int]) -> dict[int, list[int]]:
    """Expand known same-person clusters; solo primary for the rest."""
    # Seed from same_person_groups + primary14 series notes
    seeds = {
        1: {2000008, 2000088, 2000124, 2000131, 2000142, 2000323},  # yc
        2: {2000001, 2000066},  # cake
        3: {2000326, 2000328},  # st
        4: {2000655, 2000674, 2000664, 2000768},  # 33456788
    }
    # Attach alts by note hang targets
    by_aid = {r["account_id"]: r for r in scope}
    for r in scope:
        if r["role"] != "分身":
            continue
        note = r["note"]
        for gid, memb in seeds.items():
            for aid in list(memb):
                if str(aid) in note or any(
                    f"({aid})" in note for _ in [0]
                ):
                    memb.add(r["account_id"])
                    break
            # userid series keywords
            if gid == 1 and ("yc1005" in note.lower() or "yc1005系列" in note):
                memb.add(r["account_id"])
            if gid == 2 and ("cake" in note.lower() or "caake" in note.lower()):
                memb.add(r["account_id"])
            if gid == 3 and "st9150317" in note.lower():
                memb.add(r["account_id"])
            if gid == 4 and ("33456788" in note or "33456789" in note):
                memb.add(r["account_id"])

    # Also hang primary14 that belong in seeds
    for aid in (2000008, 2000088, 2000124):
        seeds[1].add(aid)
    for aid in (2000001, 2000066):
        seeds[2].add(aid)
    seeds[3].add(2000326)
    seeds[3].add(2000328)
    seeds[4].update({2000655, 2000674, 2000664, 2000768})

    # Include all scope alts whose note mentions a seed member
    for r in scope:
        aid = r["account_id"]
        note = r["note"]
        for gid, memb in seeds.items():
            if any(f"({a})" in note or f"→{a}" in note or str(a) in note for a in list(memb) if a in primary_aids or a in memb):
                # only if hangs on a primary in this seed
                if any(p in note and p in (primary_aids | memb) for p in [str(x) for x in memb]):
                    memb.add(aid)

    # Cleaner pass: parse "掛 userid(AID)" from note
    hang_re = re.compile(r"\((\d{7,})\)")
    for r in scope:
        aids_in_note = [int(x) for x in hang_re.findall(r["note"])]
        for gid, memb in seeds.items():
            if any(a in memb for a in aids_in_note):
                memb.add(r["account_id"])

    assigned = set()
    groups: dict[int, list[int]] = {}
    gid = 1
    for _, memb in sorted(seeds.items()):
        # keep only aids that appear in scope or primary
        keep = sorted({a for a in memb if a in by_aid or a in primary_aids})
        if not keep:
            continue
        groups[gid] = keep
        assigned.update(keep)
        gid += 1

    # Solo groups for remaining primary14
    for a in sorted(primary_aids):
        if a in assigned:
            continue
        groups[gid] = [a]
        assigned.add(a)
        gid += 1

    # Remaining scope alts unassigned → attach to first primary mentioned, else skip
    for r in scope:
        if r["account_id"] in assigned:
            continue
        aids_in_note = [int(x) for x in hang_re.findall(r["note"])]
        placed = False
        for g, memb in groups.items():
            if any(a in memb for a in aids_in_note):
                memb.append(r["account_id"])
                assigned.add(r["account_id"])
                placed = True
                break
        if not placed and aids_in_note:
            # find group containing that primary
            for g, memb in groups.items():
                if aids_in_note[0] in memb:
                    memb.append(r["account_id"])
                    assigned.add(r["account_id"])
                    break

    for g in groups:
        groups[g] = sorted(set(groups[g]))
    return groups


def fetch_online_metrics(cur, aids: list[int]) -> dict[int, dict]:
    out = {a: {"online_point": 0, "logincount": 0, "lastlogin": "", "userid": ""} for a in aids}
    if not aids:
        return out
    fmt = ",".join(["%s"] * len(aids))
    cur.execute(
        f"SELECT account_id, userid, logincount, lastlogin FROM login WHERE account_id IN ({fmt})",
        aids,
    )
    for r in cur.fetchall():
        a = int(r["account_id"])
        out[a]["userid"] = r["userid"]
        out[a]["logincount"] = int(r["logincount"] or 0)
        out[a]["lastlogin"] = str(r["lastlogin"] or "")
    cur.execute(
        f"SELECT account_id, CAST(value AS SIGNED) v FROM acc_reg_num "
        f"WHERE `key`='#ONLINE_POINT' AND account_id IN ({fmt})",
        aids,
    )
    for r in cur.fetchall():
        out[int(r["account_id"])]["online_point"] = int(r["v"] or 0)
    return out


def pick_main(aids: list[int], metrics: dict[int, dict], primary_aids: set[int]) -> int:
    """Longest play: #ONLINE_POINT desc, then logincount, prefer primary14 on ties, then min aid."""
    def key(a: int):
        m = metrics.get(a, {})
        return (
            m.get("online_point", 0),
            m.get("logincount", 0),
            1 if a in primary_aids else 0,
            -a,
        )

    return max(aids, key=key)


def scan_holdings(cur, aids: list[int], cards: set[int]) -> list[dict]:
    """Current MVP+BOSS holdings: inv/cart loose+slots, storage/stor1-3 loose+slots."""
    if not aids:
        return []
    fmt = ",".join(["%s"] * len(aids))
    cur.execute(f"SELECT char_id, account_id, name FROM `char` WHERE account_id IN ({fmt})", aids)
    chars = cur.fetchall()
    cids = [int(r["char_id"]) for r in chars]
    cid_to_aid = {int(r["char_id"]): int(r["account_id"]) for r in chars}
    cid_to_name = {int(r["char_id"]): r["name"] for r in chars}
    rows_out = []

    def add(aid, cid, loc, nameid, qty, slot=-1, row_id=0):
        if nameid not in cards or qty <= 0:
            return
        rows_out.append(
            {
                "account_id": aid,
                "char_id": cid,
                "char_name": cid_to_name.get(cid, ""),
                "loc": loc,
                "row_id": row_id,
                "slot": slot,
                "nameid": nameid,
                "qty": qty,
            }
        )

    if cids:
        cfmt = ",".join(["%s"] * len(cids))
        for tbl, loc in (("inventory", "inventory"), ("cart_inventory", "cart")):
            cur.execute(
                f"SELECT id, char_id, nameid, amount, card0, card1, card2, card3 FROM `{tbl}` "
                f"WHERE char_id IN ({cfmt})",
                cids,
            )
            for r in cur.fetchall():
                cid = int(r["char_id"])
                aid = cid_to_aid[cid]
                add(aid, cid, loc, int(r["nameid"]), int(r["amount"]), -1, int(r["id"]))
                for s, col in enumerate(("card0", "card1", "card2", "card3")):
                    add(aid, cid, loc + "_slot", int(r[col]), 1, s, int(r["id"]))

    for tbl in ("storage", "stor1", "stor2", "stor3"):
        cur.execute(
            f"SELECT id, account_id, nameid, amount, card0, card1, card2, card3 FROM `{tbl}` "
            f"WHERE account_id IN ({fmt})",
            aids,
        )
        for r in cur.fetchall():
            aid = int(r["account_id"])
            add(aid, 0, tbl, int(r["nameid"]), int(r["amount"]), -1, int(r["id"]))
            for s, col in enumerate(("card0", "card1", "card2", "card3")):
                add(aid, 0, tbl + "_slot", int(r[col]), 1, s, int(r["id"]))
    return rows_out


def item_names(cur, ids: set[int]) -> dict[int, str]:
    if not ids:
        return {}
    # item_db may be split; try item_db then item_db2
    out = {}
    id_list = sorted(ids)
    for i in range(0, len(id_list), 400):
        chunk = id_list[i : i + 400]
        fmt = ",".join(["%s"] * len(chunk))
        for tbl in ("item_db", "item_db2", "item_db_re"):
            try:
                cur.execute(f"SELECT id, name_english, name_aegis FROM `{tbl}` WHERE id IN ({fmt})", chunk)
            except Exception:
                continue
            for r in cur.fetchall():
                out[int(r["id"])] = r.get("name_english") or r.get("name_aegis") or str(r["id"])
    return out


def slice_picklog(cur, sql_tpl: str, start_id: int, end_id: int, args_extra=()):
    """Yield rows with id in [start_id, end_id) using fixed slices."""
    lo = start_id
    while lo < end_id:
        hi = min(lo + SLICE, end_id)
        cur.execute(sql_tpl, (lo, hi) + tuple(args_extra))
        for r in cur.fetchall():
            yield r
        lo = hi
        time.sleep(0.01)


def compute_mail_restore(cur, primary_aids: set[int], cards: set[int], char_map: dict[int, dict]):
    """
    NEW-first: post-cut prontera type=N card consumes with nearby 6379+;
    attribute to old pool after depleting post-cut N+ gains of same (char,nameid).
    Pre-old pool = max(0, estimated pre holdings) via existing CSV if present,
    else: net reconstruction from picklog for primary chars only.
    """
    # Load pre129 holdings at account+nameid from audit CSV (clamped)
    pre_acc: dict[tuple[int, int], int] = defaultdict(int)
    pre_csv = ROOT / "backup" / "rx_full_audit_20261215" / "pre129_holdings_0908.csv"
    if pre_csv.exists():
        with pre_csv.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                aid = int(r["account_id"])
                nid = int(r["nameid"])
                if aid not in primary_aids or nid not in cards:
                    continue
                pre_acc[(aid, nid)] += int(r["qty_pre_clamped"] or 0)

    # Char list for primary aids
    primary_cids = [cid for cid, info in char_map.items() if info["account_id"] in primary_aids]
    if not primary_cids:
        return [], []

    # Post-cut N+ gains (new pool) per (char_id, nameid)
    new_pool: dict[tuple[int, int], int] = defaultdict(int)
    # Consumes list
    consumes = []

    max_id_row = None
    cur.execute("SELECT id FROM picklog ORDER BY id DESC LIMIT 1")
    max_id_row = cur.fetchone()
    max_id = int(max_id_row["id"]) + 1

    cfmt = ",".join(str(c) for c in primary_cids)
    card_list = sorted(cards)
    # Process in card chunks to keep IN lists manageable
    for ci in range(0, len(card_list), 60):
        chunk = card_list[ci : ci + 60]
        nfmt = ",".join(str(x) for x in chunk)
        sql_gain = (
            f"SELECT id, time, char_id, nameid, amount, type, map FROM picklog "
            f"WHERE id>=%s AND id<%s AND char_id IN ({cfmt}) AND nameid IN ({nfmt}) "
            f"AND type='N' AND amount>0 AND map='prontera'"
        )
        sql_lose = (
            f"SELECT id, time, char_id, nameid, amount, type, map FROM picklog "
            f"WHERE id>=%s AND id<%s AND char_id IN ({cfmt}) AND nameid IN ({nfmt}) "
            f"AND type='N' AND amount<0 AND map='prontera'"
        )
        for r in slice_picklog(cur, sql_gain, CUT_ID, max_id):
            key = (int(r["char_id"]), int(r["nameid"]))
            new_pool[key] += int(r["amount"])
        for r in slice_picklog(cur, sql_lose, CUT_ID, max_id):
            consumes.append(r)

    consumes.sort(key=lambda r: int(r["id"]))

    # Nearby coin helper cache: for each consume id, sum 6379+ within window same char
    detail_rows = []
    old_by_char_item: dict[tuple[int, int], int] = defaultdict(int)
    # Working copies
    new_left = defaultdict(int, new_pool)
    # Distribute account-level pre pool to chars lazily: use account pre as shared bucket per aid+nameid
    old_left_acc = defaultdict(int, pre_acc)

    for r in consumes:
        cid = int(r["char_id"])
        nid = int(r["nameid"])
        qty = abs(int(r["amount"]))
        aid = char_map[cid]["account_id"]
        pid = int(r["id"])
        # coin nearby
        cur.execute(
            "SELECT IFNULL(SUM(amount),0) s FROM picklog WHERE id>%s AND id<=%s AND char_id=%s AND nameid=%s AND amount>0",
            (pid, pid + NEAR_WIN, cid, COIN),
        )
        coin_near = int(cur.fetchone()["s"] or 0)
        if coin_near <= 0:
            # also check immediate next rows pattern (same second)
            cur.execute(
                "SELECT IFNULL(SUM(amount),0) s FROM picklog WHERE id>%s AND id<=%s AND char_id=%s AND nameid=%s AND type='N' AND amount>0",
                (pid, pid + 5, cid, COIN),
            )
            coin_near = int(cur.fetchone()["s"] or 0)

        # NEW-first
        nk = (cid, nid)
        take_new = min(qty, new_left[nk])
        new_left[nk] -= take_new
        rem = qty - take_new
        take_old = 0
        if rem > 0:
            ak = (aid, nid)
            take_old = min(rem, old_left_acc[ak])
            old_left_acc[ak] -= take_old
        untag = rem - take_old
        if take_old > 0 and coin_near > 0:
            old_by_char_item[(cid, nid)] += take_old
            detail_rows.append(
                {
                    "time": str(r["time"]),
                    "picklog_id": pid,
                    "char_id": cid,
                    "char_name": char_map[cid]["name"],
                    "account_id": aid,
                    "userid": char_map[cid]["userid"],
                    "nameid": nid,
                    "qty": qty,
                    "old": take_old,
                    "new": take_new,
                    "untag": untag,
                    "coin_nearby": coin_near,
                    "map": r["map"],
                }
            )
        elif take_old > 0 and coin_near <= 0:
            # still count as coin-exchange candidate if type=N prontera (NPC exchange);
            # owner rule: 換幣 — require coin nearby for safety
            detail_rows.append(
                {
                    "time": str(r["time"]),
                    "picklog_id": pid,
                    "char_id": cid,
                    "char_name": char_map[cid]["name"],
                    "account_id": aid,
                    "userid": char_map[cid]["userid"],
                    "nameid": nid,
                    "qty": qty,
                    "old": take_old,
                    "new": take_new,
                    "untag": untag,
                    "coin_nearby": coin_near,
                    "map": r["map"],
                    "note": "old_but_no_coin_nearby_excluded_from_mail",
                }
            )
            # do not add to mail; restore old_left since we won't mail
            old_left_acc[(aid, nid)] += take_old
            old_by_char_item[(cid, nid)] -= 0

    # Build mail plan minus already mailed
    mail_plan = []
    for (cid, nid), qty in sorted(old_by_char_item.items()):
        if qty <= 0:
            continue
        already = ALREADY_MAILED.get((cid, nid), 0)
        # also allow already keyed only by overlapping nameids
        need = qty - already
        if need <= 0:
            mail_plan.append(
                {
                    "char_id": cid,
                    "char_name": char_map[cid]["name"],
                    "account_id": char_map[cid]["account_id"],
                    "userid": char_map[cid]["userid"],
                    "nameid": nid,
                    "qty_raw_old": qty,
                    "already_mailed": already,
                    "qty_to_mail": 0,
                    "status": "already_covered",
                }
            )
            continue
        mail_plan.append(
            {
                "char_id": cid,
                "char_name": char_map[cid]["name"],
                "account_id": char_map[cid]["account_id"],
                "userid": char_map[cid]["userid"],
                "nameid": nid,
                "qty_raw_old": qty,
                "already_mailed": already,
                "qty_to_mail": need,
                "status": "pending_mail",
            }
        )
    return detail_rows, mail_plan


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = fieldnames or list(rows[0].keys())
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def gen_flowb_npc(
    groups: dict[int, list[int]],
    main_of: dict[int, int],
    pool_by_gid: dict[int, list[tuple[int, str]]],
    all_aids: list[int],
    card_ids: list[int],
):
    """Generate Big5 NPC: clear group MVP/BOSS then main picks 2 from pre-clear type pool."""
    out_path = ROOT / "npc" / "custom" / "補償_RX刷幣清卡選2_20261216.txt"
    preview = Path(r"C:\Users\adi\AppData\Local\Temp") / "補償_RX刷幣清卡選2_20261216_UTF8.txt"
    lines = []
    A = lines.append
    A("//============================================================")
    A("//= RX Flow B 2026-12-16: clear group MVP+BOSS, main picks 2")
    A("//= Pool = pre-clear held kinds (MVP+BOSS) per same-person group")
    A("//= Main only; alts redirected. Flag #FR_RX_HOLD2 (shared via SQL)")
    A("//= Clear: inv/cart/storage/stor1-3 loose+slots; NOT mail_attachments")
    A("//= Separate RODEX old-decompose restore does not use pick quota")
    A("//= backup/rx_hold2_flowb_20261216/")
    A("//============================================================")
    A("")
    A("-	script	FrRxHold2	-1,{")
    A("OnInit:")
    A("	setarray .aids[0], " + ", ".join(map(str, all_aids)) + ";")
    # group membership
    ga, gg = [], []
    for gid, memb in sorted(groups.items()):
        for a in memb:
            ga.append(a)
            gg.append(gid)
    A("	setarray .grp_aid[0], " + ", ".join(map(str, ga)) + ";")
    A("	setarray .grp_gid[0], " + ", ".join(map(str, gg)) + ";")
    # main per aid
    main_aid, is_main = [], []
    for a in all_aids:
        # find group
        gid = next(g for g, m in groups.items() if a in m)
        m = main_of[gid]
        main_aid.append(m)
        is_main.append(1 if a == m else 0)
    A("	setarray .main_of[0], " + ", ".join(map(str, [main_of[next(g for g, m in groups.items() if a in m)] for a in all_aids])) + ";")
    # pool options: opt_gid, opt_nid, opt_name
    opt_gid, opt_nid, opt_name = [], [], []
    for gid, opts in sorted(pool_by_gid.items()):
        for nid, name in opts:
            opt_gid.append(gid)
            opt_nid.append(nid)
            opt_name.append(name.replace('"', "").replace("\\", "/")[:40])
    if opt_gid:
        A("	setarray .opt_gid[0], " + ", ".join(map(str, opt_gid)) + ";")
        A("	setarray .opt_nid[0], " + ", ".join(map(str, opt_nid)) + ";")
        for i in range(0, len(opt_name), 6):
            chunk = opt_name[i : i + 6]
            args = ", ".join('"' + n + '"' for n in chunk)
            if i == 0:
                A("	setarray .opt_name$[0], " + args + ";")
            else:
                A("	setarray .opt_name$[" + str(i) + "], " + args + ";")
    else:
        A("	setarray .opt_gid[0], 0;")
        A("	setarray .opt_nid[0], 0;")
        A('	setarray .opt_name$[0], "";')
    A("	.opt_n = " + str(len(opt_gid)) + ";")
    # card id list for purge
    A("	setarray .cards[0], " + ", ".join(map(str, card_ids)) + ";")
    A("	.card_n = " + str(len(card_ids)) + ";")
    A('	.card_in$ = "' + ",".join(map(str, card_ids)) + '";')
    # sibling done SQL per group
    for gid, memb in sorted(groups.items()):
        ins = ",".join(map(str, memb))
        sql = (
            "SELECT `account_id` FROM `acc_reg_num` WHERE `key`='#FR_RX_HOLD2' "
            f"AND CAST(`value` AS SIGNED)>0 AND `account_id` IN ({ins}) LIMIT 1"
        )
        A(f'	.grp_sql{gid}$ = "{sql}";')
    A('	debugmes "FrRxHold2: aids=" + getarraysize(.aids) + " opts=" + .opt_n + " cards=" + .card_n;')
    A("	end;")
    A("")
    A("OnPCLoginEvent:")
    A("	if (#FR_RX_HOLD2)")
    A("		end;")
    A("	if (!callsub(L_IsWL))")
    A("		end;")
    A("	if (callsub(L_SiblingDoneQuiet))")
    A("		end;")
    A("	if (!callsub(L_IsMain)) {")
    A('		dispbottom "【RX補償】請改用本組主帳領取（清卡後選 2 張）。分身無法領取。";')
    A("		end;")
    A("	}")
    A("	if (callsub(L_CountPool) < 1) {")
    A("		callsub L_MarkGroupDone;")
    A('		dispbottom "【RX補償】本組清前沒有可選的 MVP/BOSS 卡種，已結案。";')
    A("		end;")
    A("	}")
    A('	dispbottom "【RX補償】約 15 秒後開啟清卡選卡（亦可至普隆德拉 156,177 NPC）。";')
    A('	deltimer "FrRxHold2::OnMenu";')
    A('	addtimer 15000, "FrRxHold2::OnMenu";')
    A("	end;")
    A("")
    A("OnMenu:")
    A("	if (#FR_RX_HOLD2)")
    A("		end;")
    A("	if (!callsub(L_IsWL))")
    A("		end;")
    A("	if (@fr_rx_hold2_busy) {")
    A("		if (gettimetick(2) - @fr_rx_hold2_busy_ts < 60)")
    A("			end;")
    A("		@fr_rx_hold2_busy = 0;")
    A("	}")
    A("	@fr_rx_hold2_busy = 1;")
    A("	@fr_rx_hold2_busy_ts = gettimetick(2);")
    A("	if (callsub(L_SiblingDoneQuiet)) {")
    A("		@fr_rx_hold2_busy = 0;")
    A("		end;")
    A("	}")
    A("	callsub L_Start;")
    A("	@fr_rx_hold2_busy = 0;")
    A("	end;")
    A("")
    A("L_IsWL:")
    A("	.@aid = getcharid(3);")
    A("	for (.@i = 0; .@i < getarraysize(.aids); .@i++) {")
    A("		if (.aids[.@i] == .@aid)")
    A("			return 1;")
    A("	}")
    A("	return 0;")
    A("")
    A("L_IsMain:")
    A("	.@aid = getcharid(3);")
    A("	for (.@i = 0; .@i < getarraysize(.aids); .@i++) {")
    A("		if (.aids[.@i] == .@aid)")
    A("			return (.main_of[.@i] == .@aid);")
    A("	}")
    A("	return 0;")
    A("")
    A("L_MyGroupId:")
    A("	.@aid = getcharid(3);")
    A("	for (.@i = 0; .@i < getarraysize(.grp_aid); .@i++) {")
    A("		if (.grp_aid[.@i] == .@aid)")
    A("			return .grp_gid[.@i];")
    A("	}")
    A("	return 0;")
    A("")
    A("L_SiblingDoneQuiet:")
    A("	.@aid = getcharid(3);")
    A("	.@g = callsub(L_MyGroupId);")
    A("	if (.@g < 1)")
    A("		return 0;")
    A('	.@sql$ = "";')
    for gid in sorted(groups.keys()):
        A(f"	if (.@g == {gid}) .@sql$ = .grp_sql{gid}$;")
    A('	if (.@sql$ == "")')
    A("		return 0;")
    A("	.@done = 0;")
    A("	query_sql(.@sql$, .@done);")
    A("	if (.@done < 1)")
    A("		return 0;")
    A("	#FR_RX_HOLD2 = 1;")
    A('	dispbottom "【RX補償】同組已完成清卡選卡，本帳結案。";')
    A("	return 1;")
    A("")
    A("L_CountPool:")
    A("	.@g = callsub(L_MyGroupId);")
    A("	.@n = 0;")
    A("	for (.@i = 0; .@i < .opt_n; .@i++) {")
    A("		if (.opt_gid[.@i] == .@g)")
    A("			.@n++;")
    A("	}")
    A("	return .@n;")
    A("")
    A("L_MarkGroupDone:")
    A("	.@g = callsub(L_MyGroupId);")
    A("	.@aid = getcharid(3);")
    A("	#FR_RX_HOLD2 = 1;")
    A("	for (.@i = 0; .@i < getarraysize(.grp_aid); .@i++) {")
    A("		if (.grp_gid[.@i] != .@g)")
    A("			continue;")
    A("		.@oa = .grp_aid[.@i];")
    A("		if (.@oa == .@aid)")
    A("			continue;")
    A('		query_sql("INSERT INTO `acc_reg_num` (`account_id`,`key`,`index`,`value`) VALUES (" + .@oa + ", \'#FR_RX_HOLD2\', 0, 1) ON DUPLICATE KEY UPDATE `value`=1");')
    A("	}")
    A("	return;")
    A("")
    A("L_Start:")
    A("	if (#FR_RX_HOLD2)")
    A("		return;")
    A("	if (!callsub(L_IsMain)) {")
    A('		mes "【RX補償】";')
    A('		mes "請改用本組主帳領取。分身無法領取。";')
    A("		@fr_rx_hold2_busy = 0;")
    A("		close;")
    A("		return;")
    A("	}")
    A("	.@g = callsub(L_MyGroupId);")
    A("	deletearray .@nid[0], 256;")
    A("	deletearray .@nm$[0], 256;")
    A("	.@n = 0;")
    A("	for (.@i = 0; .@i < .opt_n; .@i++) {")
    A("		if (.opt_gid[.@i] != .@g)")
    A("			continue;")
    A("		.@nid[.@n] = .opt_nid[.@i];")
    A('		.@nm$[.@n] = .opt_name$[.@i] + "(" + .opt_nid[.@i] + ")";')
    A("		.@n++;")
    A("	}")
    A("	if (.@n < 1) {")
    A('		mes "【RX補償】本組清前無可選卡種。";')
    A("		callsub L_MarkGroupDone;")
    A("		@fr_rx_hold2_busy = 0;")
    A("		close;")
    A("		return;")
    A("	}")
    A("	if (!#FR_RX_HOLD2_CLR) {")
    A('		mes "【RX補償】";')
    A('		mes "將清除同組所有帳目前持有的 MVP＋BOSS 卡（含插卡、推車、四倉）。";')
    A('		mes "信箱附件（舊卡換幣寄回）不會被清掉。";')
    A('		mes "清除後可從清前卡種中選 ^0000FF2^000000 張領回（不可與第1張同 ID）。";')
    A("		next;")
    A('		.@menu_c$ = "確認清除並選卡:取消";')
    A("L_Confirm:")
    A("		.@sc = prompt(.@menu_c$);")
    A("		if (.@sc == 255 || .@sc != 1) {")
    A('			mes "請確認後再繼續（不可取消結束）。";')
    A("			next;")
    A("			goto L_Confirm;")
    A("		}")
    A('		mes "清除中，請稍候…";')
    A("		close2;")
    A("		callsub L_PurgeGroup;")
    A("		#FR_RX_HOLD2_CLR = 1;")
    A('		dispbottom "【RX補償】同組 MVP/BOSS 已清除，請繼續選卡。";')
    A("	}")
    A('	mes "【RX補償】請選第 1 張：";')
    A("	next;")
    A('	.@menu$ = "";')
    A("	for (.@i = 0; .@i < .@n; .@i++)")
    A('		.@menu$ += .@nm$[.@i] + ":";')
    A('	.@menu$ += "取消";')
    A("L_Pick1:")
    A("	.@s1 = prompt(.@menu$);")
    A("	if (.@s1 < 1 || .@s1 > .@n || .@s1 == 255) {")
    A('		mes "請完成選擇。";')
    A("		next;")
    A("		goto L_Pick1;")
    A("	}")
    A("	.@id1 = .@nid[.@s1 - 1];")
    A("	.@nm1$ = .@nm$[.@s1 - 1];")
    A("	if (.@n == 1) {")
    A("		.@id2 = 0;")
    A("		goto L_Give;")
    A("	}")
    A('	mes "已選：" + .@nm1$;')
    A('	mes "請選第 2 張（不可相同 ID）。";')
    A("	next;")
    A('	.@menu2$ = "";')
    A("	deletearray .@nid2[0], 256;")
    A("	deletearray .@nm2$[0], 256;")
    A("	.@n2 = 0;")
    A("	for (.@i = 0; .@i < .@n; .@i++) {")
    A("		if (.@nid[.@i] == .@id1)")
    A("			continue;")
    A("		.@nid2[.@n2] = .@nid[.@i];")
    A("		.@nm2$[.@n2] = .@nm$[.@i];")
    A('		.@menu2$ += .@nm$[.@i] + ":";')
    A("		.@n2++;")
    A("	}")
    A('	.@menu2$ += "取消";')
    A("	if (.@n2 < 1) {")
    A("		.@id2 = 0;")
    A("		goto L_Give;")
    A("	}")
    A("L_Pick2:")
    A("	.@s2 = prompt(.@menu2$);")
    A("	if (.@s2 < 1 || .@s2 > .@n2 || .@s2 == 255) {")
    A('		mes "請完成第 2 張選擇。";')
    A("		next;")
    A("		goto L_Pick2;")
    A("	}")
    A("	.@id2 = .@nid2[.@s2 - 1];")
    A("L_Give:")
    A("	if ((.@id2 > 0 && !checkweight(.@id1, 1, .@id2, 1)) || (.@id2 < 1 && !checkweight(.@id1, 1))) {")
    A('		mes "負重或空格不足。卡已清除，請清出空間後找 NPC 重選（尚未結案）。";')
    A("		@fr_rx_hold2_busy = 0;")
    A("		close;")
    A("		return;")
    A("	}")
    A("	getitem .@id1, 1;")
    A("	if (.@id2 > 0)")
    A("		getitem .@id2, 1;")
    A("	callsub L_MarkGroupDone;")
    A('	logmes "FrRxHold2 aid=" + getcharid(3) + " g=" + .@g + " c1=" + .@id1 + " c2=" + .@id2;')
    A('	mes "已發放。同組結案。舊卡換幣寄回請另看信箱（獨立）。";')
    A("	@fr_rx_hold2_busy = 0;")
    A("	close;")
    A("	return;")
    A("")
    A("L_InPool:")
    A("	.@id = getarg(0);")
    A("	if (.@id < 1)")
    A("		return 0;")
    A("	for (.@i = 0; .@i < .card_n; .@i++) {")
    A("		if (.cards[.@i] == .@id)")
    A("			return 1;")
    A("	}")
    A("	return 0;")
    A("")
    A("L_PurgeGroup:")
    A("	.@g = callsub(L_MyGroupId);")
    A("	.@myaid = getcharid(3);")
    A("	.@mycid = getcharid(0);")
    A("	// local strip for claimer")
    A("	callsub L_StripLocal;")
    A("	for (.@i = 0; .@i < getarraysize(.grp_aid); .@i++) {")
    A("		if (.grp_gid[.@i] != .@g)")
    A("			continue;")
    A("		.@oa = .grp_aid[.@i];")
    A("		callsub L_PurgeAidSQL, .@oa, .@myaid, .@mycid;")
    A("	}")
    A("	return;")
    A("")
    A("L_StripLocal:")
    A("	getinventorylist getcharid(0), INV_ALL;")
    A("	freeloop(1);")
    A("	for (.@i = 0; .@i < @inventorylist_count; .@i++) {")
    A("		.@idx = @inventorylist_idx[.@i];")
    A("		.@cd[0] = @inventorylist_card1[.@i];")
    A("		.@cd[1] = @inventorylist_card2[.@i];")
    A("		.@cd[2] = @inventorylist_card3[.@i];")
    A("		.@cd[3] = @inventorylist_card4[.@i];")
    A("		.@chg = 0;")
    A("		for (.@s = 0; .@s < 4; .@s++) {")
    A("			if (!callsub(L_InPool, .@cd[.@s]))")
    A("				continue;")
    A("			setinventoryinfo .@idx, 6 + .@s, 0, 3;")
    A("			.@chg = 1;")
    A("		}")
    A("		if (.@chg)")
    A("			setinventoryinfo .@idx, 4, @inventorylist_identify[.@i], 0;")
    A("	}")
    A("	freeloop(0);")
    A("	freeloop(1);")
    A("	for (.@i = 0; .@i < .card_n; .@i++) {")
    A("		.@id = .cards[.@i];")
    A("		.@n = countitem(.@id);")
    A("		if (.@n > 0)")
    A("			delitem .@id, .@n;")
    A("		.@n = storagecountitem(.@id);")
    A("		if (.@n > 0)")
    A("			storagedelitem .@id, .@n;")
    A("		if (checkcart()) {")
    A("			.@n = cartcountitem(.@id);")
    A("			if (.@n > 0)")
    A("				cartdelitem .@id, .@n;")
    A("		}")
    A("	}")
    A("	freeloop(0);")
    A("	return;")
    A("")
    A("L_PurgeAidSQL:")
    A("	.@oa = getarg(0);")
    A("	.@myaid = getarg(1);")
    A("	.@mycid = getarg(2);")
    A("	// loose cards")
    A("	if (.@oa == .@myaid) {")
    A('		query_sql("DELETE i FROM `inventory` i INNER JOIN `char` c ON c.`char_id`=i.`char_id` WHERE c.`account_id`=" + .@oa + " AND c.`char_id`<>" + .@mycid + " AND i.`nameid` IN (" + .card_in$ + ")");')
    A('		query_sql("DELETE i FROM `cart_inventory` i INNER JOIN `char` c ON c.`char_id`=i.`char_id` WHERE c.`account_id`=" + .@oa + " AND c.`char_id`<>" + .@mycid + " AND i.`nameid` IN (" + .card_in$ + ")");')
    A("	} else {")
    A('		query_sql("DELETE i FROM `inventory` i INNER JOIN `char` c ON c.`char_id`=i.`char_id` WHERE c.`account_id`=" + .@oa + " AND i.`nameid` IN (" + .card_in$ + ")");')
    A('		query_sql("DELETE i FROM `cart_inventory` i INNER JOIN `char` c ON c.`char_id`=i.`char_id` WHERE c.`account_id`=" + .@oa + " AND i.`nameid` IN (" + .card_in$ + ")");')
    A("	}")
    A('	query_sql("DELETE FROM `storage` WHERE `account_id`=" + .@oa + " AND `nameid` IN (" + .card_in$ + ")");')
    A('	query_sql("DELETE FROM `stor1` WHERE `account_id`=" + .@oa + " AND `nameid` IN (" + .card_in$ + ")");')
    A('	query_sql("DELETE FROM `stor2` WHERE `account_id`=" + .@oa + " AND `nameid` IN (" + .card_in$ + ")");')
    A('	query_sql("DELETE FROM `stor3` WHERE `account_id`=" + .@oa + " AND `nameid` IN (" + .card_in$ + ")");')
    A("	.@s = 0;")
    A("	while (.@s < 4) {")
    A('		.@col$ = "card" + .@s;')
    A("		if (.@oa == .@myaid) {")
    A('			query_sql("UPDATE `inventory` i INNER JOIN `char` c ON c.`char_id`=i.`char_id` SET i.`" + .@col$ + "`=0 WHERE c.`account_id`=" + .@oa + " AND c.`char_id`<>" + .@mycid + " AND i.`" + .@col$ + "` IN (" + .card_in$ + ")");')
    A('			query_sql("UPDATE `cart_inventory` i INNER JOIN `char` c ON c.`char_id`=i.`char_id` SET i.`" + .@col$ + "`=0 WHERE c.`account_id`=" + .@oa + " AND c.`char_id`<>" + .@mycid + " AND i.`" + .@col$ + "` IN (" + .card_in$ + ")");')
    A("		} else {")
    A('			query_sql("UPDATE `inventory` i INNER JOIN `char` c ON c.`char_id`=i.`char_id` SET i.`" + .@col$ + "`=0 WHERE c.`account_id`=" + .@oa + " AND i.`" + .@col$ + "` IN (" + .card_in$ + ")");')
    A('			query_sql("UPDATE `cart_inventory` i INNER JOIN `char` c ON c.`char_id`=i.`char_id` SET i.`" + .@col$ + "`=0 WHERE c.`account_id`=" + .@oa + " AND i.`" + .@col$ + "` IN (" + .card_in$ + ")");')
    A("		}")
    A('		query_sql("UPDATE `storage` SET `" + .@col$ + "`=0 WHERE `account_id`=" + .@oa + " AND `" + .@col$ + "` IN (" + .card_in$ + ")");')
    A('		query_sql("UPDATE `stor1` SET `" + .@col$ + "`=0 WHERE `account_id`=" + .@oa + " AND `" + .@col$ + "` IN (" + .card_in$ + ")");')
    A('		query_sql("UPDATE `stor2` SET `" + .@col$ + "`=0 WHERE `account_id`=" + .@oa + " AND `" + .@col$ + "` IN (" + .card_in$ + ")");')
    A('		query_sql("UPDATE `stor3` SET `" + .@col$ + "`=0 WHERE `account_id`=" + .@oa + " AND `" + .@col$ + "` IN (" + .card_in$ + ")");')
    A("		.@s++;")
    A("	}")
    A("	return;")
    A("}")
    A("")
    A("prontera,156,177,4	script	RX清卡選2#hold2	4_M_SANTA,{")
    A("	if (#FR_RX_HOLD2) {")
    A('		mes "【RX補償】本帳／同組已結案。";')
    A("		close;")
    A("	}")
    A("	if (!callsub(L_IsWL)) {")
    A('		mes "【RX補償】本活動與你無關。";')
    A("		close;")
    A("	}")
    A('	doevent "FrRxHold2::OnMenu";')
    A("	end;")
    A("L_IsWL:")
    A('	doevent "FrRxHold2::OnMenu";')
    A("	end;")
    A("}")
    A("")

    # Fix map NPC - can't callsub L_IsWL from another script easily; use inline check via doevent only
    # Rewrite map npc without broken L_IsWL
    lines = [ln for ln in lines if not ln.startswith("prontera,156,177")]
    # remove broken trailing L_IsWL in map npc if any leftover - rebuild ending
    while lines and lines[-1] == "":
        lines.pop()
    # remove incomplete map npc if present
    while lines and not lines[-1].startswith("}"):
        # ensure script closed
        break
    # Find last closing of FrRxHold2
    text_body = "\n".join(lines)
    if "RX清卡選2#hold2" in text_body:
        # strip from prontera
        idx = text_body.find("prontera,156,177")
        if idx >= 0:
            text_body = text_body[:idx].rstrip() + "\n"
            lines = text_body.split("\n")
    A = lines.append
    A("")
    A("prontera,156,177,4	script	RX清卡選2#hold2	4_M_SANTA,{")
    A("	if (#FR_RX_HOLD2) {")
    A('		mes "【RX補償】本帳／同組已結案。";')
    A("		close;")
    A("	}")
    A('	doevent "FrRxHold2::OnMenu";')
    A("	end;")
    A("}")
    A("")

    text = "\n".join(lines) + "\n"
    preview.write_text(text, encoding="utf-8")
    raw = text.replace("\n", "\r\n").encode("cp950", errors="strict")
    if out_path.exists():
        bak = out_path.with_suffix(out_path.suffix + f".bak_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        bak.write_bytes(out_path.read_bytes())
    out_path.write_bytes(raw)
    md5 = hashlib.md5(raw).hexdigest().upper()
    return out_path, md5, len(raw)


def gen_mail_npc(mail_plan: list[dict], names: dict[int, str]):
    """Generate one-shot RODEX mail NPC for pending qty_to_mail > 0. Flag $RX_HOLD2_MAIL_1216."""
    out_path = ROOT / "npc" / "custom" / "補償_RX舊卡換幣寄回_20261216.txt"
    preview = Path(r"C:\Users\adi\AppData\Local\Temp") / "補償_RX舊卡換幣寄回_20261216_UTF8.txt"
    # aggregate by char_id
    by_char: dict[int, list[tuple[int, int]]] = defaultdict(list)
    meta = {}
    for r in mail_plan:
        q = int(r["qty_to_mail"])
        if q <= 0:
            continue
        cid = int(r["char_id"])
        by_char[cid].append((int(r["nameid"]), q))
        meta[cid] = r

    lines = []
    A = lines.append
    A("//============================================================")
    A("//= RX 12/9前 MVP+BOSS 換幣分解寄回（達標14帳；1:1；腳本 mail）")
    A("//= 已扣 2026-12-15 舊王卡 RODEX 重疊量；不占選2名額；清卡不碰 mail")
    A("//= Flag $RX_HOLD2_MAIL_1216；backup/rx_hold2_flowb_20261216/mail_plan.csv")
    A("//============================================================")
    A("")
    A("-	script	RxHold2Mail1216	-1,{")
    A("OnInit:")
    A("	if ($RX_HOLD2_MAIL_1216) {")
    A('		debugmes "RxHold2Mail1216: already done, skip";')
    A("		end;")
    A("	}")
    A('	.sender$ = "系統補償";')
    A('	.title$ = "獎勵發放通知";')
    A('	.body$ = "因 RX 切卡兌換將 12/9 前持有之 MVP／BOSS 卡分解換幣，特此依紀錄 1:1 補回。本信獨立於清卡選2，請從信箱領取。自由仙境營運團隊 敬上";')
    A("	.@mails = 0;")
    A("	.@cards = 0;")

    if not by_char:
        A('	debugmes "RxHold2Mail1216: nothing to mail";')
        A("	$RX_HOLD2_MAIL_1216 = 1;")
        A("	end;")
    else:
        for cid, items in sorted(by_char.items()):
            r0 = meta[cid]
            # chunk by 5 (MAIL_MAX_ITEM)
            chunks = [items[i : i + 5] for i in range(0, len(items), 5)]
            for ci, ch in enumerate(chunks):
                ids = [x[0] for x in ch]
                amts = [x[1] for x in ch]
                A(f"	// {r0['char_name']} aid={r0['account_id']} cid={cid} part{ci+1}")
                A("	setarray .@i[0], " + ", ".join(map(str, ids)) + ";")
                A("	setarray .@a[0], " + ", ".join(map(str, amts)) + ";")
                A(f"	mail {cid}, .sender$, .title$, .body$, 0, .@i, .@a;")
                A("	.@mails++;")
                A("	.@cards += " + str(sum(amts)) + ";")
            A(f"	if (attachrid({r0['account_id']})) {{")
            A(f"		if (getcharid(0) == {cid})")
            A('			dispbottom "【系統補償】舊卡換幣補發已寄到信箱，請打開信箱領取。";')
            A("		detachrid;")
            A("	}")
            A(f'	debugmes "RxHold2Mail1216: mailed cid={cid} kinds={len(items)}";')
        A("	$RX_HOLD2_MAIL_1216 = 1;")
        A('	debugmes "RxHold2Mail1216: DONE mails=" + .@mails + " cards=" + .@cards + " flag=1";')
        A("	end;")
    A("}")
    A("")

    text = "\n".join(lines) + "\n"
    preview.write_text(text, encoding="utf-8")
    raw = text.replace("\n", "\r\n").encode("cp950", errors="strict")
    if out_path.exists():
        bak = out_path.with_suffix(out_path.suffix + f".bak_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        bak.write_bytes(out_path.read_bytes())
    out_path.write_bytes(raw)
    md5 = hashlib.md5(raw).hexdigest().upper()
    return out_path, md5, sum(int(r["qty_to_mail"]) for r in mail_plan), len(by_char)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cfg = read_conf(CONF)
    mvp = load_ids(PLAN / "mvp_by_mob_reward_exp.txt")
    boss = load_ids(PLAN / "boss_card_by_spawn_rule.txt")
    cards = mvp | boss
    primary = load_primary14()
    primary_aids = {r["account_id"] for r in primary}
    scope = load_scope_rows()
    groups = build_groups(scope, primary_aids)
    all_aids = sorted({a for memb in groups.values() for a in memb})

    # Use live ragnarok@3308 for holdings/online; bak for picklog mail attribution
    conn = connect(cfg, cfg["map_server_db"])
    cur = conn.cursor()
    metrics = fetch_online_metrics(cur, all_aids)
    main_of = {}
    main_rows = []
    for gid, memb in sorted(groups.items()):
        mid = pick_main(memb, metrics, primary_aids)
        main_of[gid] = mid
        for a in memb:
            m = metrics.get(a, {})
            main_rows.append(
                {
                    "group_id": gid,
                    "account_id": a,
                    "userid": m.get("userid") or "",
                    "role": "主帳" if a == mid else "分身",
                    "is_primary14": "Y" if a in primary_aids else "N",
                    "online_point": m.get("online_point", 0),
                    "logincount": m.get("logincount", 0),
                    "lastlogin": m.get("lastlogin", ""),
                    "main_account_id": mid,
                }
            )
    write_csv(OUT / "main_account_map.csv", main_rows)

    holdings = scan_holdings(cur, all_aids, cards)
    # enrich category
    for h in holdings:
        h["category"] = "MVP" if h["nameid"] in mvp else "BOSS"
    write_csv(OUT / "holdings_detail.csv", holdings)

    names = item_names(cur, {h["nameid"] for h in holdings} | cards)

    # pool per group: unique kinds
    aid_to_gid = {}
    for gid, memb in groups.items():
        for a in memb:
            aid_to_gid[a] = gid
    pool_by_gid: dict[int, list[tuple[int, str]]] = defaultdict(list)
    seen = set()
    pool_rows = []
    for h in holdings:
        gid = aid_to_gid.get(h["account_id"])
        if gid is None:
            continue
        key = (gid, h["nameid"])
        if key in seen:
            continue
        seen.add(key)
        nm = names.get(h["nameid"], str(h["nameid"]))
        pool_by_gid[gid].append((h["nameid"], nm))
        pool_rows.append(
            {
                "group_id": gid,
                "main_account_id": main_of[gid],
                "nameid": h["nameid"],
                "category": "MVP" if h["nameid"] in mvp else "BOSS",
                "name": nm,
            }
        )
    for gid in pool_by_gid:
        pool_by_gid[gid].sort(key=lambda x: x[0])
    write_csv(OUT / "group_card_pool.csv", pool_rows)

    # hold summary per group
    qty_by_g = defaultdict(lambda: {"mvp_qty": 0, "boss_qty": 0, "kinds": 0})
    for h in holdings:
        gid = aid_to_gid.get(h["account_id"])
        if gid is None:
            continue
        if h["nameid"] in mvp:
            qty_by_g[gid]["mvp_qty"] += h["qty"]
        else:
            qty_by_g[gid]["boss_qty"] += h["qty"]
    for gid, opts in pool_by_gid.items():
        qty_by_g[gid]["kinds"] = len(opts)
    sum_rows = []
    for gid, memb in sorted(groups.items()):
        q = qty_by_g[gid]
        sum_rows.append(
            {
                "group_id": gid,
                "main_account_id": main_of[gid],
                "members": ";".join(map(str, memb)),
                "member_count": len(memb),
                "pool_kinds": q["kinds"],
                "hold_mvp_qty": q["mvp_qty"],
                "hold_boss_qty": q["boss_qty"],
            }
        )
    write_csv(OUT / "group_summary.csv", sum_rows)

    # Char map for mail (primary14 chars)
    fmt = ",".join(["%s"] * len(primary_aids))
    cur.execute(
        f"SELECT c.char_id, c.account_id, c.name, l.userid FROM `char` c "
        f"INNER JOIN login l ON l.account_id=c.account_id WHERE c.account_id IN ({fmt})",
        sorted(primary_aids),
    )
    char_map = {
        int(r["char_id"]): {
            "account_id": int(r["account_id"]),
            "name": r["name"],
            "userid": r["userid"],
        }
        for r in cur.fetchall()
    }
    conn.close()

    # Mail restore from bak picklog
    conn_bak = connect(cfg, "ragnarok_bak_20261215")
    cur_b = conn_bak.cursor()
    detail_rows, mail_plan = compute_mail_restore(cur_b, primary_aids, cards, char_map)
    for r in mail_plan:
        r["name"] = names.get(int(r["nameid"]), str(r["nameid"]))
        r["category"] = "MVP" if int(r["nameid"]) in mvp else "BOSS"
    for r in detail_rows:
        r["name"] = names.get(int(r["nameid"]), str(r["nameid"]))
        r["category"] = "MVP" if int(r["nameid"]) in mvp else "BOSS"
    write_csv(OUT / "mail_decompose_detail.csv", detail_rows)
    write_csv(OUT / "mail_plan.csv", mail_plan)
    conn_bak.close()

    card_ids = sorted(cards)
    npc_path, npc_md5, npc_bytes = gen_flowb_npc(groups, main_of, pool_by_gid, all_aids, card_ids)
    mail_path, mail_md5, mail_qty, mail_chars = gen_mail_npc(mail_plan, names)

    # DESIGN report
    report = []
    report.append("# RX Flow B＋舊卡換幣寄回（2026-12-16）")
    report.append("")
    report.append("## 口徑（主人定案）")
    report.append("- 清組內現有 MVP+BOSS → 主帳選 2；分身不可領")
    report.append("- 主帳＝同組 `#ONLINE_POINT` 最高（并列看 `logincount`，再偏達標14）")
    report.append("- 舊卡寄回：MVP+BOSS、1:1、僅達標14、獨立 RODEX、不占選2；清卡**不碰** `mail_attachments`")
    report.append("- 寄回已扣除 12/15 舊王卡 RODEX 重疊量")
    report.append("")
    report.append("## 主帳評定口徑")
    report.append("| 優先 | 來源 |")
    report.append("|---|---|")
    report.append("| 1 | `acc_reg_num.#ONLINE_POINT`（線上積分＝本服累計上線分鐘級指標） |")
    report.append("| 2 | `login.logincount` |")
    report.append("| 3 | 同屬達標14優先 |")
    report.append("")
    report.append(f"## 產出")
    report.append(f"- 目錄：`{OUT}`")
    report.append(f"- 組數：{len(groups)}；白名單 AID：{len(all_aids)}")
    report.append(f"- 清前持有列：{len(holdings)}；卡種池列：{len(pool_rows)}")
    report.append(f"- 寄回 pending 張數：{mail_qty}／角色數：{mail_chars}")
    report.append(f"- FlowB NPC：`{npc_path.name}` MD5 `{npc_md5}`")
    report.append(f"- Mail NPC：`{mail_path.name}` MD5 `{mail_md5}`")
    report.append("")
    report.append("## 旗標")
    report.append("- `#FR_RX_HOLD2`：選2結案（同組 SQL 同步）")
    report.append("- `$RX_HOLD2_MAIL_1216`：寄回 OnInit 完成")
    report.append("")
    report.append("## 自檢（書面）")
    report.append("- 分身登入僅提示；主帳延遲15s／prompt 防ESC；合併 checkweight；失敗不寫旗標")
    report.append("- 清卡不含 mail；寄回獨立")
    report.append("- 選2不可同 ID（跟舊腳本）")
    report.append("")
    (OUT / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")

    print("OUT", OUT)
    print("groups", len(groups), "aids", len(all_aids))
    print("holdings", len(holdings), "pool", len(pool_rows))
    print("mail_qty", mail_qty, "mail_chars", mail_chars)
    print("NPC", npc_md5, "MAIL", mail_md5)
    for row in main_rows:
        if row["role"] == "主帳":
            print(
                f"G{row['group_id']} main={row['account_id']} {row['userid']} "
                f"OP={row['online_point']} login={row['logincount']}"
            )


if __name__ == "__main__":
    main()
