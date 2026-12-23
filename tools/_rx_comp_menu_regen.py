# -*- coding: utf-8 -*-
"""Regenerate RX compensation menu CSV + same-person groups from purge delete_actions."""
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
PLAN = ROOT / "backup" / "rx_keep2_purge_plan_20261215"
PURGE2 = ROOT / "backup" / "rx_scriptcard_purge2_20261215_212256"

mvp_list = PLAN / "mvp_by_mob_reward_exp.txt"
if not mvp_list.is_file():
    mvp_list = PLAN / "true_mvp_92_ids.txt"
raw_mvp = mvp_list.read_text(encoding="utf-8").strip()
TRUE_MVP = {int(x) for x in raw_mvp.replace("\n", ",").split(",") if x.strip()}

participants = []
with (PLAN / "participants.csv").open(encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        participants.append(int(r["account_id"]))
PART_SET = set(participants)

names = {}
with (PLAN / "participant_card_hold_plan.csv").open(encoding="utf-8", newline="") as f:
    for r in csv.DictReader(f):
        names[int(r["nameid"])] = r["name"]

def ingest_actions(path: Path, ops: tuple[str, ...]) -> None:
    if not path.is_file():
        return
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("op") not in ops:
                continue
            aid = int(r["aid"])
            if aid not in PART_SET:
                continue
            nid = int(r["nameid"])
            if nid not in TRUE_MVP:
                continue
            del_qty[aid][nid] += int(r["take"])


del_qty = defaultdict(lambda: defaultdict(int))
ingest_actions(PLAN / "delete_actions.csv", ("del_loose", "clear_slot"))
# purge2 實際清掉的 MVP（含插槽 clear_slot；purge1 曾 keep 仍以 purge2 為準）
ingest_actions(PURGE2 / "delete_actions.csv", ("del_loose", "clear_slot"))

menu_rows = []
summary_aid = []
for aid in participants:
    mvp_nids = sorted(n for n in del_qty[aid] if n in TRUE_MVP)
    for nid in mvp_nids:
        menu_rows.append(
            {
                "account_id": aid,
                "nameid": nid,
                "name": names.get(nid, str(nid)),
                "deleted_qty": del_qty[aid][nid],
                "source": "purge_deleted_mvp",
            }
        )
    summary_aid.append(
        {
            "account_id": aid,
            "mvp_kinds": len(mvp_nids),
            "mvp_deleted_qty": sum(del_qty[aid][n] for n in mvp_nids),
            "nameids": ";".join(map(str, mvp_nids)),
        }
    )

# Same-person groups: explicit evidence only (do not merge uncertain)
GROUPS = [
    {
        "group_id": 1,
        "account_ids": [2000008, 2000088, 2000124, 2000131, 2000142, 2000323],
        "evidence": "same last_ip 36.224.113.6; userid yc1005/yc10055~yc10059 series (rx_query pre129 participants.csv)",
        "lock_var": "$FR_RX_NCOMP_G1",
    },
    {
        "group_id": 2,
        "account_ids": [2000001, 2000066],
        "evidence": "same last_ip 49.159.181.169; userid caake7893 / cake7893",
        "lock_var": "$FR_RX_NCOMP_G2",
    },
    {
        "group_id": 3,
        "account_ids": [2000326, 2000328],
        "evidence": "same last_ip 210.61.116.151; userid st9150317 / ST9150317AA",
        "lock_var": "$FR_RX_NCOMP_G3",
    },
    {
        "group_id": 4,
        "account_ids": [2000655, 2000674],
        "evidence": "same last_ip 49.158.128.32; userid 33456788 / 3345678910 series (lineA; 2000664/2000768 not in purge participants)",
        "lock_var": "$FR_RX_NCOMP_G4",
    },
]

aid_to_gid = {}
for g in GROUPS:
    for a in g["account_ids"]:
        aid_to_gid[a] = g["group_id"]

group_rows = []
for g in GROUPS:
    for a in g["account_ids"]:
        group_rows.append(
            {
                "group_id": g["group_id"],
                "account_id": a,
                "lock_var": g["lock_var"],
                "evidence": g["evidence"],
                "primary_rule": "first_login_at_runtime",
            }
        )

uncertain = [
    {
        "note": "2000664/2000768 share IP 49.158.128.32 with 2000655 but NOT in participants.csv; excluded from group 4",
    },
    {
        "note": "<REDACTED_ID> <REDACTED_ACCOUNT> same IP as 2000655 but GM staff; not in participants",
    },
]

menu_path = PLAN / "menu_options_per_account.csv"
bak = menu_path.with_suffix(".csv.bak_pre_deleted_mvp")
if menu_path.exists() and not bak.exists():
    bak.write_bytes(menu_path.read_bytes())

with menu_path.open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(
        f,
        fieldnames=["account_id", "nameid", "name", "deleted_qty", "source"],
    )
    w.writeheader()
    w.writerows(menu_rows)

with (PLAN / "menu_summary_per_account.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(summary_aid[0].keys()) if summary_aid else ["account_id"])
    w.writeheader()
    w.writerows(summary_aid)

with (PLAN / "same_person_groups.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(
        f,
        fieldnames=["group_id", "account_id", "lock_var", "evidence", "primary_rule"],
    )
    w.writeheader()
    w.writerows(group_rows)

(PLAN / "same_person_groups_uncertain.md").write_text(
    "# Same-person groups NOT merged (need owner decision)\n\n"
    + "\n".join(f"- {u['note']}" for u in uncertain)
    + "\n\n# Menu rule\n"
    + "Options = purge-deleted nameids per account (purge1 + purge2 delete_actions, incl. clear_slot) ∩ mvp_by_mob_reward_exp.txt.\n"
    + "Compensation pick max 2 distinct nameids from that list.\n"
    + "Same-person: first account to open compensation claims $ lock; any account with #FR_RX_N_COMP2 in group blocks others.\n",
    encoding="utf-8",
)

(SUMMARY := PLAN / "menu_regen_summary.json").write_text(
    json.dumps(
        {
            "menu_rows": len(menu_rows),
            "aids_with_menu": len({r["account_id"] for r in menu_rows}),
            "aids_zero_menu": [a for a in participants if not any(r["account_id"] == a for r in menu_rows)],
            "groups": len(GROUPS),
        },
        indent=2,
    ),
    encoding="utf-8",
)

print("menu_rows", len(menu_rows))
print("summary", SUMMARY.read_text(encoding="utf-8"))