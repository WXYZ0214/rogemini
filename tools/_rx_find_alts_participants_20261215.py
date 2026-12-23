# -*- coding: utf-8 -*-
"""Find alt accounts for 23 monitored AIDs (evidence-based)."""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import pymysql

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
PARTICIPANTS = ROOT / "backup" / "rx_keep2_purge_plan_20261215" / "participants.csv"
GROUPS = ROOT / "backup" / "rx_keep2_purge_plan_20261215" / "same_person_groups.csv"
OUT = ROOT / "backup" / "rx_keep2_purge_plan_20261215" / "alts_of_participants.csv"

USERID_PREFIX_GROUPS = [
    ("yc1005", re.compile(r"^yc1005", re.I)),
    ("33456788", re.compile(r"^33456788", re.I)),
    ("st9150317", re.compile(r"^st9150317", re.I)),
    ("cake", re.compile(r"^cake", re.I)),
]


def read_conf():
    cfg = {}
    for p in [
        Path(r"C:\Users\adi\Desktop\開服\conf\inter_athena.conf"),
        Path(r"C:\Users\adi\Desktop\開服\conf\import\inter_conf.txt"),
    ]:
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("//"):
                continue
            m = re.match(r"\s*(map_server_(?:ip|port|id|pw|db))\s*:\s*(\S*)", line)
            if m:
                cfg[m.group(1)] = m.group(2)
    return cfg


def load_participants():
    aids = []
    with PARTICIPANTS.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            aids.append(int(row["account_id"]))
    return sorted(set(aids))


def load_group_file():
    """group_id,account_id per row (rx_keep2 same_person_groups.csv)."""
    by_group: dict[str, set[int]] = {}
    if not GROUPS.exists():
        return by_group
    with GROUPS.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            gid = str(row.get("group_id") or row.get("group") or "")
            aid = int(row["account_id"])
            by_group.setdefault(gid, set()).add(aid)
    return by_group


def main():
    participants = set(load_participants())
    cfg = read_conf()
    conn = pymysql.connect(
        host=cfg["map_server_ip"],
        port=int(cfg["map_server_port"]),
        user=cfg["map_server_id"],
        password=cfg["map_server_pw"],
        database=cfg["map_server_db"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )
    cur = conn.cursor()
    ph = ",".join(["%s"] * len(participants))
    cur.execute(
        f"SELECT account_id, userid, last_ip FROM login WHERE account_id IN ({ph})",
        list(participants),
    )
    prim = {int(r["account_id"]): r for r in cur.fetchall()}

    ips = set()
    for r in prim.values():
        lip = (r.get("last_ip") or "").strip()
        if lip and lip not in ("", "0.0.0.0"):
            ips.add(lip)

    ip_to_aids: dict[str, set[int]] = {}
    if ips:
        ip_list = list(ips)
        ph2 = ",".join(["%s"] * len(ip_list))
        cur.execute(
            f"SELECT account_id, userid, last_ip FROM login WHERE last_ip IN ({ph2})",
            ip_list,
        )
        for r in cur.fetchall():
            aid = int(r["account_id"])
            lip = (r.get("last_ip") or "").strip()
            ip_to_aids.setdefault(lip, set()).add(aid)

    # userid series: all logins matching prefix if any participant matches
    series_aids: dict[str, set[int]] = {}
    cur.execute("SELECT account_id, userid FROM login")
    all_logins = cur.fetchall()
    part_userids = {prim[a]["userid"] for a in prim}
    active_series = []
    for label, rx in USERID_PREFIX_GROUPS:
        if any(rx.search(str(u or "")) for u in part_userids):
            active_series.append((label, rx))
    for label, rx in active_series:
        s = set()
        for r in all_logins:
            if rx.search(str(r.get("userid") or "")):
                s.add(int(r["account_id"]))
        if s:
            series_aids[label] = s

    group_pairs: list[tuple[int, int, str]] = []
    for g, aids_in_g in load_group_file().items():
        if not any(a in participants for a in aids_in_g):
            continue
        for a in aids_in_g:
            for b in aids_in_g:
                if a != b:
                    group_pairs.append((a, b, str(g)))

    out_rows = []
    seen_alt: set[tuple[int, int]] = set()

    def emit(master: int, alt: int, status: str, evidence: str):
        if alt in participants:
            return
        key = (master, alt)
        if key in seen_alt:
            return
        seen_alt.add(key)
        out_rows.append(
            {
                "master_account_id": master,
                "alt_account_id": alt,
                "status": status,
                "evidence": evidence,
            }
        )

    for lip, aids_on_ip in ip_to_aids.items():
        masters = aids_on_ip & participants
        alts = aids_on_ip - participants
        if len(aids_on_ip) < 2:
            continue
        for m in masters:
            for a in alts:
                emit(m, a, "confirmed", f"same_last_ip={lip}")

    for label, s in series_aids.items():
        masters = s & participants
        alts = s - participants
        if not masters or not alts:
            continue
        for m in masters:
            for a in alts:
                emit(m, a, "confirmed", f"userid_series={label}")

    for a, b, g in group_pairs:
        if a in participants and b not in participants:
            emit(a, b, "confirmed", f"same_person_groups group={g}")
        elif b in participants and a not in participants:
            emit(b, a, "confirmed", f"same_person_groups group={g}")

    # suspected: same IP but only 1 participant on IP and 1 alt - already covered
    # flag weak: IP shared with GM staff only - skip GM aids <REDACTED_ID> etc? not requested

    out_rows.sort(key=lambda r: (r["master_account_id"], r["alt_account_id"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=["master_account_id", "alt_account_id", "status", "evidence"]
        )
        w.writeheader()
        w.writerows(out_rows)

    confirmed = sorted({r["alt_account_id"] for r in out_rows if r["status"] == "confirmed"})
    purge_aids = sorted(participants | set(confirmed))
    summary = {
        "participants": len(participants),
        "alts_confirmed": len(confirmed),
        "purge_aids_total": len(purge_aids),
        "purge_aids": purge_aids,
        "rows": len(out_rows),
    }
    print(summary, flush=True)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())