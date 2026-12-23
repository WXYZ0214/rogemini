# -*- coding: utf-8 -*-
"""Non-managed mistaken MVP/BOSS RODEX restore plan (excl. 22 participants + RX producers)."""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
PLAN = ROOT / "backup" / "rx_keep2_purge_plan_20261215"
PURGE2 = ROOT / "backup" / "rx_scriptcard_purge2_20261215_212256"
OUT = ROOT / "backup" / "rx_innocent_mvp_restore_20261215"

INNOCENT_PARTICIPANT_EXCEPTION = {2000521}  # 洛天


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


def truthy(v) -> bool:
    return str(v).strip() in ("1", "True", "true", "yes", "Y")


def main():
    mvp_boss = load_ids(PLAN / "mvp_by_mob_reward_exp.txt") | load_ids(
        PLAN / "boss_card_by_spawn_rule.txt"
    )
    participants = load_csv_aids(PLAN / "participants.csv")
    producers = load_csv_aids(PURGE2 / "producer_aids.csv")
    abuse_extra = producers - participants

    managed_no_restore = (participants - INNOCENT_PARTICIPANT_EXCEPTION) | abuse_extra

    def eligible_aid(aid: int) -> bool:
        return aid not in managed_no_restore

    agg: dict[tuple[int, int], int] = defaultdict(int)
    detail: list[dict] = []

    for source, path in [
        ("purge1", PLAN / "delete_actions.csv"),
        ("purge2", PURGE2 / "delete_actions.csv"),
    ]:
        if not path.exists():
            continue
        with path.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                nid = int(r["nameid"])
                if nid not in mvp_boss:
                    continue
                aid = int(r["aid"])
                if not eligible_aid(aid):
                    continue
                take = int(r["take"])
                agg[(aid, nid)] += take
                detail.append(
                    {
                        "source": source,
                        "aid": aid,
                        "nameid": nid,
                        "qty": take,
                        "op": r["op"],
                        "loc": r["loc"],
                        "char_id": r.get("char_id") or "",
                        "name": r.get("name", ""),
                    }
                )

    # Slot misrestore: purge2 clear_slot + purge1 hold keep>=1 delete=0 (mvp/boss flags)
    hold_pair = set()
    with (PLAN / "participant_card_hold_plan.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            keep = int(float(r.get("keep") or 0))
            delete = int(float(r.get("delete") or 0))
            if keep < 1 or delete > 0:
                continue
            aid = int(r["account_id"])
            nid = int(r["nameid"])
            if not (
                nid in mvp_boss
                or truthy(r.get("is_true_mvp"))
                or truthy(r.get("is_king244"))
            ):
                continue
            hold_pair.add((aid, nid))

    slot_added = 0
    with (PURGE2 / "delete_actions.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["op"] != "clear_slot":
                continue
            aid = int(r["aid"])
            if not eligible_aid(aid):
                continue
            nid = int(r["nameid"])
            if nid not in mvp_boss:
                continue
            if (aid, nid) not in hold_pair:
                continue
            take = int(r["take"])
            agg[(aid, nid)] += take
            slot_added += take
            detail.append(
                {
                    "source": "purge2_slot_mis",
                    "aid": aid,
                    "nameid": nid,
                    "qty": take,
                    "op": "clear_slot",
                    "loc": r["loc"],
                    "char_id": r.get("char_id") or "",
                    "name": r.get("name", ""),
                }
            )

    restore_rows = [
        {"account_id": a, "nameid": n, "qty": q}
        for (a, n), q in sorted(agg.items())
        if q > 0
    ]

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "mail_restore_plan.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["account_id", "nameid", "qty"])
        w.writeheader()
        w.writerows(restore_rows)

    summary = {
        "managed_no_restore_count": len(managed_no_restore),
        "innocent_exception_aids": sorted(INNOCENT_PARTICIPANT_EXCEPTION),
        "restore_accounts": len({r["account_id"] for r in restore_rows}),
        "restore_lines": len(restore_rows),
        "restore_card_qty": sum(r["qty"] for r in restore_rows),
        "slot_mis_qty_added": slot_added,
        "restore_rows": restore_rows,
        "detail_count": len(detail),
    }
    (OUT / "PLAN_SUMMARY.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()