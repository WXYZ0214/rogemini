# -*- coding: utf-8 -*-
"""Build innocent MVP+BOSS RODEX restore plan from purge delete_actions."""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
PLAN = ROOT / "backup" / "rx_keep2_purge_plan_20261215"
PURGE2 = ROOT / "backup" / "rx_scriptcard_purge2_20261215_212256"
OUT = ROOT / "backup" / "rx_innocent_mvp_restore_20261215"


def load_ids(p: Path) -> set[int]:
    text = p.read_text(encoding="utf-8").strip()
    return {int(x.strip()) for x in text.replace("\n", ",").split(",") if x.strip().isdigit()}


def load_csv_aids(p: Path) -> set[int]:
    aids = set()
    with p.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            key = "account_id" if "account_id" in r else next(iter(r.keys()))
            aids.add(int(r[key]))
    return aids


def main():
    mvp = load_ids(PLAN / "mvp_by_mob_reward_exp.txt")
    boss = load_ids(PLAN / "boss_card_by_spawn_rule.txt")
    mvp_boss = mvp | boss

    participants = load_csv_aids(PLAN / "participants.csv")
    producers = load_csv_aids(PURGE2 / "producer_aids.csv")
    recv_extra = load_csv_aids(PURGE2 / "recipient_extra_aids.csv")

    # Abuse = RX script producers (38);列管 23 ⊂ producers typically
    excluded_abuse = producers
    excluded_managed = participants

    agg: dict[tuple[int, int], int] = defaultdict(int)
    detail_rows: list[dict] = []

    for label, path in [("purge1", PLAN / "delete_actions.csv"), ("purge2", PURGE2 / "delete_actions.csv")]:
        if not path.exists():
            continue
        with path.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                nid = int(r["nameid"])
                if nid not in mvp_boss:
                    continue
                aid = int(r["aid"])
                take = int(r["take"])
                agg[(aid, nid)] += take
                detail_rows.append(
                    {
                        "source": label,
                        "aid": aid,
                        "nameid": nid,
                        "qty": take,
                        "op": r["op"],
                        "loc": r["loc"],
                        "char_id": r.get("char_id") or "",
                        "name": r.get("name", ""),
                        "in_participants": aid in participants,
                        "in_producers": aid in producers,
                        "in_recv_extra": aid in recv_extra,
                    }
                )

    restore: list[dict] = []
    for (aid, nid), qty in sorted(agg.items()):
        if aid in excluded_abuse:
            continue
        restore.append({"account_id": aid, "nameid": nid, "qty": qty})

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "restore_by_aid_nameid.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["account_id", "nameid", "qty"])
        w.writeheader()
        w.writerows(restore)

    with (OUT / "delete_mvp_boss_detail.csv").open("w", encoding="utf-8-sig", newline="") as f:
        if detail_rows:
            w = csv.DictWriter(f, fieldnames=list(detail_rows[0].keys()))
            w.writeheader()
            w.writerows(detail_rows)

    summary = {
        "mvp_count": len(mvp),
        "boss_count": len(boss),
        "participants": len(participants),
        "producers": len(producers),
        "recv_extra": sorted(recv_extra),
        "producers_not_participants": sorted(producers - participants),
        "restore_accounts": len({r["account_id"] for r in restore}),
        "restore_lines": len(restore),
        "restore_card_qty": sum(r["qty"] for r in restore),
        "restore": restore,
        "uncertain": [
            "AID 2000340 in purge1 but not in producer_aids; treated as non-producer if not in 38"
        ],
    }
    (OUT / "SUMMARY.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()