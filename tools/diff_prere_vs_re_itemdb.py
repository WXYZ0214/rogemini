# -*- coding: utf-8 -*-
"""Compare Pre-Re (+import) item_db vs Renewal item_db for shared IDs.
Items that differ are likely to have R-version client descriptions that don't match this server.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

import yaml

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
OUT_DIR = ROOT / "tools" / "_itemdb_diff_out"
OUT_DIR.mkdir(parents=True, exist_ok=True)

COMPARE_KEYS = [
    "Type",
    "SubType",
    "Weight",
    "Attack",
    "MagicAttack",
    "Defense",
    "Range",
    "Slots",
    "WeaponLevel",
    "ArmorLevel",
    "EquipLevelMin",
    "EquipLevelMax",
    "Refineable",
    "Buy",
    "Sell",
]


def read_yaml_text(p: Path) -> str:
    raw = p.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    # import 註解偶有損壞控制字元，清掉再 parse
    text = raw.decode("utf-8", errors="replace")
    # 去掉 C0/C1 控制字元（含 U+0080），保留換行／TAB
    text = "".join(
        ch if (ch in "\n\t\r" or (ord(ch) >= 32 and not (0x7F <= ord(ch) <= 0x9F))) else "?"
        for ch in text
    )
    return text


def load_body(paths: list[Path]) -> dict[int, dict]:
    items: dict[int, dict] = {}
    for p in paths:
        if not p.exists():
            print(f"SKIP missing: {p}")
            continue
        print(f"Loading {p.name} ...")
        data = yaml.safe_load(read_yaml_text(p))
        body = data.get("Body") if isinstance(data, dict) else None
        if not body:
            continue
        for it in body:
            if not isinstance(it, dict) or "Id" not in it:
                continue
            items[int(it["Id"])] = it
    return items


def norm_script(v) -> str:
    if v is None:
        return ""
    s = str(v)
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n+", "\n", s).strip()
    return s


def norm_map(v) -> str:
    if v is None:
        return ""
    if isinstance(v, dict):
        keys = sorted(k for k, on in v.items() if on)
        return ",".join(keys)
    return str(v)


def val(it: dict, key: str):
    if key in ("Script", "EquipScript", "UnEquipScript"):
        return norm_script(it.get(key))
    if key in ("Jobs", "Classes", "Locations", "Trade"):
        return norm_map(it.get(key))
    return it.get(key)


def main() -> None:
    pre = load_body(
        [
            ROOT / "db/pre-re/item_db_usable.yml",
            ROOT / "db/pre-re/item_db_equip.yml",
            ROOT / "db/pre-re/item_db_etc.yml",
        ]
    )
    print(f"Pre-Re base: {len(pre)}")

    # overlay import (server applied)
    imp = load_body([ROOT / "db/import/item_db.yml"])
    print(f"Import: {len(imp)}")
    applied = dict(pre)
    applied.update(imp)
    print(f"Applied (pre+import): {len(applied)}")

    re_db = load_body(
        [
            ROOT / "db/re/item_db_usable.yml",
            ROOT / "db/re/item_db_equip.yml",
            ROOT / "db/re/item_db_etc.yml",
        ]
    )
    print(f"Renewal: {len(re_db)}")

    shared = sorted(set(applied) & set(re_db))
    only_pre = sorted(set(applied) - set(re_db))
    only_re = sorted(set(re_db) - set(applied))
    print(f"Shared IDs: {len(shared)}")

    rows = []
    keys_ext = COMPARE_KEYS + ["Jobs", "Classes", "Locations", "Script", "EquipScript", "UnEquipScript"]

    for iid in shared:
        a = applied[iid]
        r = re_db[iid]
        diffs = []
        for k in keys_ext:
            va, vr = val(a, k), val(r, k)
            # treat missing MagicalAttack as 0 for fairer compare? keep as-is: None vs number = diff
            if va != vr:
                # skip empty-empty
                if (va in (None, "", 0, False) or va == {}) and (vr in (None, "", 0, False) or vr == {}):
                    continue
                # normalize False/None Refineable
                if k == "Refineable" and bool(va) == bool(vr):
                    continue
                diffs.append((k, va, vr))
        if not diffs:
            continue
        rows.append(
            {
                "Id": iid,
                "AegisName": a.get("AegisName") or r.get("AegisName"),
                "Name_PreRe": a.get("Name"),
                "Name_RE": r.get("Name"),
                "InImport": "Y" if iid in imp else "",
                "DiffCount": len(diffs),
                "DiffFields": ";".join(d[0] for d in diffs),
                "DiffDetail": " | ".join(
                    f"{k}: Pre[{_short(va)}] vs RE[{_short(vr)}]" for k, va, vr in diffs
                ),
            }
        )

    rows.sort(key=lambda x: (-x["DiffCount"], x["Id"]))

    csv_path = OUT_DIR / "prere_vs_re_item_diff.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "Id",
                "AegisName",
                "Name_PreRe",
                "Name_RE",
                "InImport",
                "DiffCount",
                "DiffFields",
                "DiffDetail",
            ],
        )
        w.writeheader()
        w.writerows(rows)

    # summary markdown
    md = OUT_DIR / "prere_vs_re_item_diff.md"
    # field frequency
    freq: dict[str, int] = {}
    for row in rows:
        for f in row["DiffFields"].split(";"):
            if f:
                freq[f] = freq.get(f, 0) + 1

    lines = [
        "# Pre-Re（含 import）vs Renewal item_db 差異",
        "",
        "用途：客戶端說明若為 R 版，下列道具的數值／腳本與本服實際 DB 不一致，說明容易誤導。",
        "",
        f"- Pre-Re 基底：{len(pre)}",
        f"- import 覆寫：{len(imp)}",
        f"- 實際套用：{len(applied)}",
        f"- Renewal：{len(re_db)}",
        f"- 兩邊都有的 ID：{len(shared)}",
        f"- **有差異筆數：{len(rows)}**",
        f"- 僅 Pre-Re／import 有：{len(only_pre)}",
        f"- 僅 R 有：{len(only_re)}",
        "",
        "## 差異欄位統計",
        "",
        "| 欄位 | 筆數 |",
        "|------|------|",
    ]
    for k, c in sorted(freq.items(), key=lambda x: -x[1]):
        lines.append(f"| {k} | {c} |")

    lines += [
        "",
        "## 差異最多的前 80 筆",
        "",
        "| Id | 名稱(Pre) | 差異數 | 欄位 |",
        "|----|-----------|--------|------|",
    ]
    for row in rows[:80]:
        name = str(row["Name_PreRe"] or row["AegisName"]).replace("|", "/")
        lines.append(
            f"| {row['Id']} | {name} | {row['DiffCount']} | {row['DiffFields']} |"
        )

    lines += [
        "",
        f"完整清單見：`{csv_path.name}`",
        "",
    ]
    md.write_text("\n".join(lines), encoding="utf-8")

    # also dump ID-only list for quick use
    (OUT_DIR / "diff_ids.txt").write_text(
        "\n".join(str(r["Id"]) for r in rows) + "\n", encoding="utf-8"
    )

    print(f"Wrote {csv_path} ({len(rows)} diffs)")
    print(f"Wrote {md}")


def _short(v, n: int = 80) -> str:
    s = str(v).replace("\n", "\\n")
    return s if len(s) <= n else s[: n - 3] + "..."


if __name__ == "__main__":
    main()
