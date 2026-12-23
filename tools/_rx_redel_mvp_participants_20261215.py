# -*- coding: utf-8 -*-
"""
Post-rollback re-delete: monitored accounts only, MVP cards only.
Rule: keep 12/9 09:08 baseline; delete ALL post-cut BUG MVP (no keep-2).
No non-participant accounts. clear_slot only when cardN == target MVP nameid.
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
MVP_FILE = ROOT / "backup" / "rx_keep2_purge_plan_20261215" / "mvp_by_mob_reward_exp.txt"
PARTICIPANTS_CSV = ROOT / "backup" / "rx_keep2_purge_plan_20261215" / "participants.csv"
CUT_ID = 214135643
CUT_TIME = "2026-12-09 09:08:00"

_spec = importlib.util.spec_from_file_location(
    "rxp", ROOT / "tools" / "_rx_purge_n_cards_20261215.py"
)
rxp = importlib.util.module_from_spec(_spec)
assert _spec.loader
_spec.loader.exec_module(rxp)


def load_mvp_ids() -> set[int]:
    text = MVP_FILE.read_text(encoding="utf-8").strip()
    return {int(x) for x in text.replace("\n", ",").split(",") if x.strip().isdigit()}


def load_aids() -> list[int]:
    aids = []
    with PARTICIPANTS_CSV.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            aids.append(int(row["account_id"]))
    return sorted(set(aids))


def filter_delete_q(delete_q, aids_set: set[int], mvp: set[int]):
    out = defaultdict(lambda: defaultdict(int))
    for aid, m in delete_q.items():
        if aid not in aids_set:
            continue
        for nid, qty in m.items():
            if nid in mvp and qty > 0:
                out[aid][nid] = qty
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    if not args.plan_only and not args.apply:
        args.plan_only = True

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = ROOT / "backup" / f"rx_redel_mvp_full_{ts}"
    out_dir.mkdir(parents=True, exist_ok=True)

    aids = load_aids()
    aids_set = set(aids)
    mvp = load_mvp_ids()

    prod_cfg = rxp.read_conf(Path(r"C:\Users\adi\Desktop\開服\conf\inter_athena.conf"))
    conn = rxp.connect(prod_cfg)
    cur = conn.cursor()

    cur.execute("SELECT MAX(id) AS mx FROM picklog")
    end_id = int(cur.fetchone()["mx"] or CUT_ID)
    rxp.END_ID = end_id

    cards = rxp.card_ids(cur)
    aid_chars = rxp.chars_by_aid(cur, aids)
    guilds = rxp.guilds_of_aids(cur, aids)

    print(f"DB=ragnarok@3306 aids={len(aids)} mvp_ids={len(mvp)} end_picklog_id={end_id}", flush=True)

    holdings, details = rxp.current_holdings(cur, aids, cards, aid_chars, guilds)
    mvp_held = set(mvp)
    for a in holdings:
        mvp_held |= {nid for nid in holdings[a] if nid in mvp}

    nets = rxp.picklog_net_after_cut(cur, aids, mvp_held, CUT_ID, end_id)
    _pre, keep, delete_q = rxp.estimate_pre(holdings, nets)
    delete_q = filter_delete_q(delete_q, aids_set, mvp)

    actions = rxp.plan_deletes_from_details(details, delete_q)
    del_cards = sum(a.get("take", 1) for a in actions if a["op"] == "del_loose") + sum(
        1 for a in actions if a["op"] == "clear_slot"
    )

    summary = {
        "cut_id": CUT_ID,
        "end_id": end_id,
        "participants": aids,
        "mvp_count": len(mvp),
        "delete_card_qty": del_cards,
        "aids_touched": sorted({a["aid"] for a in actions}),
        "rule": "participants_only;mvp_only;pre_0908_keep;bug_mvp_full_delete",
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    rows = []
    for aid in aids:
        for nid in sorted(set(keep.get(aid, {})) | set(delete_q.get(aid, {}))):
            if nid not in mvp:
                continue
            rows.append(
                {
                    "account_id": aid,
                    "nameid": nid,
                    "current": holdings.get(aid, {}).get(nid, 0),
                    "keep": keep.get(aid, {}).get(nid, 0),
                    "delete": delete_q.get(aid, {}).get(nid, 0),
                }
            )
    rxp.write_csv(out_dir / "mvp_keep_delete.csv", rows)
    rxp.write_csv(out_dir / "delete_actions.csv", actions)

    print(json.dumps(summary, ensure_ascii=False), flush=True)

    if args.apply:
        backup_dir = out_dir / "before_apply_rows"
        backup_dir.mkdir(exist_ok=True)
        counters = rxp.backup_and_apply(conn, actions, backup_dir, dry_run=False)
        (out_dir / "apply_counters.json").write_text(
            json.dumps(counters, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print("APPLY_DONE", json.dumps(counters, ensure_ascii=False), flush=True)

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())