# -*- coding: utf-8 -*-
"""Scan Renewal (R版) costume items and cross-check client iteminfo."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
CLIENT = Path(r"C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak.lub")
OUT = ROOT / "服飾道具清單_R版.md"

SERVER_FILES = [
    ROOT / "db" / "re" / "item_db_equip.yml",
    ROOT / "db" / "re" / "item_db_usable.yml",
    ROOT / "db" / "re" / "item_db_etc.yml",
]

LOC_MAP = {
    "Costume_Head_Top": "頭上",
    "Costume_Head_Mid": "頭中",
    "Costume_Head_Low": "頭下",
    "Costume_Garment": "時裝外套",
}

IR = re.compile(r'(?<![A-Za-z])identifiedResourceName\s*=\s*"([^"]*)"')
DN = re.compile(r'(?<![A-Za-z])identifiedDisplayName\s*=\s*"([^"]*)"')


def parse_costumes(text: str, src: str) -> dict[int, dict]:
    items = {}
    parts = re.split(r"(?m)^  - Id:\s*", text)
    for part in parts[1:]:
        m_id = re.match(r"(\d+)", part)
        if not m_id:
            continue
        iid = int(m_id.group(1))
        block = part
        locs = [loc for loc in LOC_MAP if re.search(rf"(?m)^      {loc}:\s*true", block)]
        if not locs:
            continue
        aegis_m = re.search(r"(?m)^    AegisName:\s*(\S+)", block)
        name_m = re.search(r"(?m)^    Name:\s*(.+)$", block)
        view_m = re.search(r"(?m)^    View:\s*(\d+)", block)
        items[iid] = {
            "id": iid,
            "aegis": aegis_m.group(1) if aegis_m else "",
            "name": (name_m.group(1).strip().strip("'\"") if name_m else ""),
            "locs": locs,
            "view": int(view_m.group(1)) if view_m else None,
            "src": src,
        }
    return items


def load_client(path: Path) -> dict[int, dict]:
    t = path.read_bytes().decode("latin-1")
    matches = list(re.finditer(r"\[(\d+)\]\s*=\s*\{", t))
    out = {}
    for i, m in enumerate(matches):
        iid = int(m.group(1))
        end = matches[i + 1].start() if i + 1 < len(matches) else min(len(t), m.start() + 3500)
        b = t[m.start() : end]
        ir = IR.search(b)
        dn = DN.search(b)
        name = ""
        if dn:
            try:
                name = dn.group(1).encode("latin-1").decode("big5", errors="replace")
            except Exception:
                name = dn.group(1)
        res = ir.group(1) if ir else None
        out[iid] = {
            "name": name,
            "resource_empty": res == "",
            "present": True,
        }
    return out


def main():
    server: dict[int, dict] = {}
    for f in SERVER_FILES:
        if not f.exists():
            continue
        server.update(
            parse_costumes(f.read_text(encoding="utf-8", errors="replace"), f.name)
        )

    client = load_client(CLIENT) if CLIENT.exists() else {}

    rows = []
    for iid in sorted(server):
        s = server[iid]
        c = client.get(iid)
        if not c:
            cstatus, cname, cres = "缺", "", ""
        elif c["resource_empty"]:
            cstatus, cname, cres = "有但資源空白", c["name"], "空白"
        else:
            cstatus, cname, cres = "有", c["name"], "OK"
        loc_zh = "、".join(LOC_MAP[x] for x in s["locs"])
        rows.append(
            {
                "id": iid,
                "aegis": s["aegis"],
                "sname": s["name"],
                "loc": loc_zh,
                "view": s["view"] if s["view"] is not None else "",
                "src": s["src"],
                "cstatus": cstatus,
                "cname": cname,
                "cres": cres,
            }
        )

    ok = [r for r in rows if r["cstatus"] == "有"]
    miss = [r for r in rows if r["cstatus"] == "缺"]
    empty = [r for r in rows if r["cstatus"] == "有但資源空白"]

    by_loc = {k: 0 for k in LOC_MAP}
    for r in rows:
        for loc, zh in LOC_MAP.items():
            if zh in r["loc"].split("、") or zh == r["loc"]:
                # count if this loc is in the item
                pass
        s = server[r["id"]]
        for loc in s["locs"]:
            by_loc[loc] += 1

    today = datetime.now().strftime("%Y-%m-%d")
    lines = [
        "# 服飾道具清單（R 版／Renewal）",
        "",
        f"> 產生日期：{today}",
        ">",
        "> 來源：`db/re/item_db_equip.yml`（及 usable／etc 若有 Costume 欄）",
        "> 判定：裝備欄位 `Costume_Head_Top`／`Mid`／`Low`／`Costume_Garment`",
        f"> 客戶端對照：`自由仙境\\System\\iteminfo_sak.lub`",
        ">",
        "> **注意**：目前伺服器是 Pre-Re，不會自動載入本表道具；若要用需自行 import 到 Pre-Re。",
        "",
        "## 統計",
        "",
        "| 項目 | 數量 |",
        "|------|------|",
        f"| R 版服飾總數 | {len(rows)} |",
        f"| 客戶端完整（有定義且資源非空白） | {len(ok)} |",
        f"| 客戶端缺定義 | {len(miss)} |",
        f"| 客戶端有但資源空白 | {len(empty)} |",
        "",
        "### 部位分布（一件可佔多部位）",
        "",
        "| 部位 | 數量 |",
        "|------|------|",
    ]
    for loc, zh in LOC_MAP.items():
        lines.append(f"| {zh}（`{loc}`） | {by_loc[loc]} |")

    lines += [
        "",
        "## 客戶端缺定義（優先）",
        "",
    ]
    if not miss:
        lines.append("（無）")
        lines.append("")
    else:
        lines += [
            f"共 **{len(miss)}** 筆。",
            "",
            "| ID | AegisName | R版名稱 | 部位 | View |",
            "|----|-----------|---------|------|------|",
        ]
        for r in miss:
            lines.append(
                f"| {r['id']} | `{r['aegis']}` | {r['sname']} | {r['loc']} | {r['view']} |"
            )
        lines.append("")

    lines += [
        "## 客戶端資源空白",
        "",
    ]
    if not empty:
        lines.append("（無）")
        lines.append("")
    else:
        lines += [
            f"共 **{len(empty)}** 筆。",
            "",
            "| ID | AegisName | R版名稱 | 客戶端名稱 | 部位 |",
            "|----|-----------|---------|------------|------|",
        ]
        for r in empty:
            lines.append(
                f"| {r['id']} | `{r['aegis']}` | {r['sname']} | {r['cname']} | {r['loc']} |"
            )
        lines.append("")

    lines += [
        "## 完整清單（R 版服飾）",
        "",
        "| ID | AegisName | R版名稱 | 部位 | View | 客戶端 | 客戶端名稱 | 資源 |",
        "|----|-----------|---------|------|------|--------|------------|------|",
    ]
    for r in rows:
        lines.append(
            f"| {r['id']} | `{r['aegis']}` | {r['sname']} | {r['loc']} | {r['view']} | {r['cstatus']} | {r['cname']} | {r['cres']} |"
        )
    lines += [
        "",
        "## 備註",
        "",
        "- 與 `服飾道具清單.md`（Pre-Re）分開；Pre-Re 正式 Costume 欄只有極少數。",
        "- 若要移植到本服：挑選 ID → 寫入 `db/import/item_db.yml`（含 Costume 部位與 View）→ `@reloaditemdb`，並確認精靈／圖示。",
        "",
    ]

    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"total={len(rows)} ok={len(ok)} miss={len(miss)} empty={len(empty)}")


if __name__ == "__main__":
    main()
