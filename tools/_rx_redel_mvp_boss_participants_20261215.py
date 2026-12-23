# -*- coding: utf-8 -*-
"""
Post-rollback re-delete: 23 monitored AIDs only.
Targets: MVP + BOSS + king pool cards; keep 12/9 09:08 baseline; delete all post-cut excess.
Locations: inventory(loose+slots), cart, storage, stor1-3, mail_attachments, guild_storage, auction.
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
import importlib.util
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
PLAN = ROOT / "backup" / "rx_keep2_purge_plan_20261215"
MVP_FILE = PLAN / "mvp_by_mob_reward_exp.txt"
BOSS_FILE = PLAN / "boss_card_by_spawn_rule.txt"
KING_FILE = ROOT / "backup" / "rx_npc_king_equipped_20261215" / "king_pool_244_ids.txt"
PARTICIPANTS_CSV = PLAN / "participants.csv"
ALTS_CSV = PLAN / "alts_of_participants.csv"
CUT_ID = 214135643

_spec = importlib.util.spec_from_file_location(
    "rxp", ROOT / "tools" / "_rx_purge_n_cards_20261215.py"
)
rxp = importlib.util.module_from_spec(_spec)
assert _spec.loader
_spec.loader.exec_module(rxp)


def load_id_file(path: Path) -> set[int]:
    if not path.exists():
        return set()
    text = path.read_text(encoding="utf-8").strip()
    return {int(x) for x in text.replace("\n", ",").split(",") if x.strip().isdigit()}


def load_target_ids() -> tuple[set[int], dict[str, int]]:
    mvp = load_id_file(MVP_FILE)
    boss = load_id_file(BOSS_FILE)
    king = load_id_file(KING_FILE)
  # king may overlap MVP; union for delete policy
    union = mvp | boss | king
    return union, {"mvp": len(mvp), "boss": len(boss), "king": len(king), "union": len(union)}


def load_aids() -> tuple[list[int], list[int], list[int]]:
    base = []
    with PARTICIPANTS_CSV.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            base.append(int(row["account_id"]))
    base = sorted(set(base))
    alts = []
    if ALTS_CSV.exists():
        with ALTS_CSV.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                if (row.get("status") or "").lower() != "confirmed":
                    continue
                alts.append(int(row["alt_account_id"]))
    alts = sorted(set(alts) - set(base))
    return sorted(set(base) | set(alts)), base, alts


def filter_delete_q(delete_q, aids_set: set[int], targets: set[int]):
    out = defaultdict(lambda: defaultdict(int))
    for aid, m in delete_q.items():
        if aid not in aids_set:
            continue
        for nid, qty in m.items():
            if nid in targets and qty > 0:
                out[aid][nid] = qty
    return out


def bucket_stats(actions: list[dict]) -> dict:
    """Report: 身上插槽 / 背包散卡 / 購物車 / 倉庫 等"""
    b = defaultdict(int)

    def add(key: str, n: int = 1):
        b[key] += n

    for a in actions:
        if a.get("op") not in ("del_loose", "clear_slot"):
            continue
        loc = a["loc"]
        op = a["op"]
        take = int(a.get("take", 1))
        if loc == "inventory":
            add("身上插槽" if op == "clear_slot" else "背包散卡", take if op == "del_loose" else 1)
        elif loc == "cart_inventory":
            add("購物車散卡" if op == "del_loose" else "購物車插槽", take if op == "del_loose" else 1)
        elif loc in ("storage", "stor1", "stor2", "stor3"):
            sub = f"倉庫_{loc}"
            add(f"{sub}_插槽" if op == "clear_slot" else f"{sub}_散卡", take if op == "del_loose" else 1)
        elif loc == "mail_attachments":
            add("郵件附件插槽" if op == "clear_slot" else "郵件附件散卡", take if op == "del_loose" else 1)
        elif loc == "guild_storage":
            add("公會倉插槽" if op == "clear_slot" else "公會倉散卡", take if op == "del_loose" else 1)
        elif loc == "auction":
            add("拍賣插槽" if op == "clear_slot" else "拍賣散卡", take if op == "del_loose" else 1)
    # rollups
    loose_inv = b["背包散卡"]
    slot_inv = b["身上插槽"]
    warehouse = sum(v for k, v in b.items() if k.startswith("倉庫_"))
    cart = b["購物車散卡"] + b["購物車插槽"]
    mail = b["郵件附件散卡"] + b["郵件附件插槽"]
    return {
        "身上插槽": slot_inv,
        "背包散卡": loose_inv,
        "身上合計": slot_inv + loose_inv,
        "購物車": cart,
        "倉庫合計": warehouse,
        "郵件附件": mail,
        "公會倉": b["公會倉散卡"] + b["公會倉插槽"],
        "detail": dict(b),
    }


def classify_nameid(nid: int, mvp, boss, king) -> str:
    tags = []
    if nid in mvp:
        tags.append("mvp")
    if nid in boss:
        tags.append("boss")
    if nid in king:
        tags.append("king")
    return "|".join(tags) or "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    if not args.plan_only and not args.apply:
        args.plan_only = True

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = ROOT / "backup" / f"rx_redel_mvp_boss_full_{ts}"
    out_dir.mkdir(parents=True, exist_ok=True)

    aids, base_participants, alt_aids = load_aids()
    aids_set = set(aids)
    mvp = load_id_file(MVP_FILE)
    boss = load_id_file(BOSS_FILE)
    king = load_id_file(KING_FILE)
    targets, sizes = load_target_ids()

    prod_cfg = rxp.read_conf(Path(r"C:\Users\adi\Desktop\開服\conf\inter_athena.conf"))
    conn = rxp.connect(prod_cfg)
    cur = conn.cursor()

    cur.execute("SELECT MAX(id) AS mx FROM picklog")
    end_id = int(cur.fetchone()["mx"] or CUT_ID)

    cards = rxp.card_ids(cur)
    aid_chars = rxp.chars_by_aid(cur, aids)
    guilds = rxp.guilds_of_aids(cur, aids)

    print(
        f"DB=3306 aids={len(aids)} targets union={sizes['union']} end_picklog={end_id}",
        flush=True,
    )

    holdings, details = rxp.current_holdings(cur, aids, cards, aid_chars, guilds)
    held_targets = set(targets)
    for a in holdings:
        held_targets |= {nid for nid in holdings[a] if nid in targets}

    nets = rxp.picklog_net_after_cut(cur, aids, held_targets, CUT_ID, end_id)
    _pre, keep, delete_q = rxp.estimate_pre(holdings, nets)
    delete_q = filter_delete_q(delete_q, aids_set, targets)

    actions = rxp.plan_deletes_from_details(details, delete_q)
    planned = [a for a in actions if a.get("op") in ("del_loose", "clear_slot")]
    stats_plan = bucket_stats(planned)
    del_cards = stats_plan["身上合計"] + stats_plan["購物車"] + stats_plan["倉庫合計"] + stats_plan["郵件附件"] + stats_plan["公會倉"]

    summary = {
        "cut_id": CUT_ID,
        "end_picklog_id": end_id,
        "participants_base": base_participants,
        "alts_confirmed": alt_aids,
        "purge_aids": aids,
        "target_sets": sizes,
        "delete_card_qty": del_cards,
        "aids_touched": sorted({a["aid"] for a in planned}),
        "planned_bucket": stats_plan,
        "rule": "participants_only;mvp+boss+king;pre_0908_keep;post_bug_full_delete",
    }

    rows = []
    for aid in aids:
        for nid in sorted(set(keep.get(aid, {})) | set(delete_q.get(aid, {}))):
            if nid not in targets:
                continue
            rows.append(
                {
                    "account_id": aid,
                    "nameid": nid,
                    "class": classify_nameid(nid, mvp, boss, king),
                    "current": holdings.get(aid, {}).get(nid, 0),
                    "keep": keep.get(aid, {}).get(nid, 0),
                    "delete": delete_q.get(aid, {}).get(nid, 0),
                }
            )

    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    rxp.write_csv(out_dir / "keep_delete.csv", rows)
    rxp.write_csv(out_dir / "delete_actions.csv", actions)

    print(json.dumps(summary, ensure_ascii=False), flush=True)

    if args.apply:
        backup_dir = out_dir / "before_apply_rows"
        backup_dir.mkdir(exist_ok=True)
        counters = rxp.backup_and_apply(conn, actions, backup_dir, dry_run=False)
        stats_apply = bucket_stats(planned)
        apply_report = {"counters": counters, "bucket": stats_apply}
        (out_dir / "apply_report.json").write_text(
            json.dumps(apply_report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print("APPLY_DONE", json.dumps(apply_report, ensure_ascii=False), flush=True)

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())