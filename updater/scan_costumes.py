# -*- coding: utf-8 -*-
"""Scan server Costume_* items + client check; write 服飾道具清單.md"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
CLIENT = Path(r"C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak.lub")
OUT = ROOT / "服飾道具清單.md"

SERVER_FILES = [
    ROOT / "db" / "pre-re" / "item_db_equip.yml",
    ROOT / "db" / "pre-re" / "item_db_usable.yml",
    ROOT / "db" / "pre-re" / "item_db_etc.yml",
    ROOT / "db" / "import" / "item_db.yml",
]

LOC_MAP = {
    "Costume_Head_Top": "頭上",
    "Costume_Head_Mid": "頭中",
    "Costume_Head_Low": "頭下",
    "Costume_Garment": "時裝外套",
}

IR = re.compile(r'(?<![A-Za-z])identifiedResourceName\s*=\s*"([^"]*)"')
DN = re.compile(r'(?<![A-Za-z])identifiedDisplayName\s*=\s*"([^"]*)"')


def parse_server_costumes(text: str, src: str) -> dict[int, dict]:
    items = {}
    parts = re.split(r"(?m)^  - Id:\s*", text)
    for part in parts[1:]:
        m_id = re.match(r"(\d+)", part)
        if not m_id:
            continue
        iid = int(m_id.group(1))
        block = part
        aegis_m = re.search(r"(?m)^    AegisName:\s*(\S+)", block)
        name_m = re.search(r"(?m)^    Name:\s*(.+)$", block)
        locs = [loc for loc in LOC_MAP if re.search(rf"(?m)^      {loc}:\s*true", block)]
        flag_costume = bool(re.search(r"(?m)^      Costume:\s*true", block))
        name = name_m.group(1).strip().strip("'\"") if name_m else ""
        aegis = aegis_m.group(1) if aegis_m else ""
        view_m = re.search(r"(?m)^    View:\s*(\d+)", block)
        view = int(view_m.group(1)) if view_m else None
        name_hint = name.startswith("(服飾)") or name.startswith("(時裝)") or "服飾" in name[:6]
        if not (locs or flag_costume or name_hint):
            continue
        items[iid] = {
            "id": iid,
            "aegis": aegis,
            "name": name,
            "locs": locs,
            "view": view,
            "src": src,
        }
    return items


def load_all_server_ids() -> set[int]:
    ids: set[int] = set()
    for f in SERVER_FILES:
        if not f.exists():
            continue
        t = f.read_text(encoding="utf-8-sig", errors="replace")
        ids.update(int(x) for x in re.findall(r"(?m)^  - Id:\s*(\d+)", t))
    return ids


def load_client(path: Path) -> dict[int, dict]:
    t = path.read_bytes().decode("latin-1")
    matches = list(re.finditer(r"\[(\d+)\]\s*=\s*\{", t))
    out = {}
    for i, m in enumerate(matches):
        iid = int(m.group(1))
        end = matches[i + 1].start() if i + 1 < len(matches) else min(len(t), m.start() + 4000)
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
        costume = bool(re.search(r"costume\s*=\s*true", b, re.I))
        out[iid] = {
            "name": name,
            "resource": res,
            "resource_empty": res == "",
            "costume": costume,
            "present": True,
        }
    return out


def main():
    server: dict[int, dict] = {}
    for f in SERVER_FILES:
        if not f.exists():
            continue
        got = parse_server_costumes(
            f.read_text(encoding="utf-8-sig", errors="replace"), f.name
        )
        server.update(got)

    client = load_client(CLIENT)
    all_ids = load_all_server_ids()

    client_costume_ids = [iid for iid, c in client.items() if c["costume"]]
    client_only = [iid for iid in client_costume_ids if iid not in all_ids]
    client_and_server = [iid for iid in client_costume_ids if iid in all_ids]

    rows = []
    for iid in sorted(server):
        s = server[iid]
        c = client.get(iid)
        if not c:
            cstatus, cres, cname, note = "缺", "", "", "客戶端無定義"
        elif c["resource_empty"]:
            cstatus, cres, cname, note = "有但資源空白", "空白", c["name"], "identifiedResourceName 空白"
        else:
            cstatus, cres, cname, note = "有", "OK", c["name"], ""
        loc_zh = "、".join(LOC_MAP.get(x, x) for x in s["locs"]) or "名稱判斷"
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
                "note": note,
            }
        )

    missing = [r for r in rows if r["cstatus"] != "有"]
    ok = [r for r in rows if r["cstatus"] == "有"]
    today = datetime.now().strftime("%Y-%m-%d")

    lines = [
        "# 服飾道具清單（服務端 × 客戶端）",
        "",
        f"> 產生日期：{today}",
        ">",
        "> **服務端判定**：`Costume_Head_*`／`Costume_Garment` 裝備欄、或名稱以「(服飾)」「(時裝)」開頭。",
        f"> **客戶端對照**：`自由仙境\\System\\iteminfo_sak.lub`",
        "",
        "## 重點結論",
        "",
        f"- Pre-Re／import 正式登錄為**服飾裝備欄**的道具只有 **{len(rows)}** 件。",
        f"- 這 {len(rows)} 件在客戶端：完整 **{len(ok)}**、缺／異常 **{len(missing)}**。",
        f"- 客戶端 `costume = true` 共 **{len(client_costume_ids)}** 筆，其中服務端**完全沒有該 ID** 的有 **{len(client_only)}** 筆（僅客戶端資料，發不了／穿不了正式服飾欄）。",
        f"- 客戶端標服飾且服務端「有同 ID（任意類型）」：**{len(client_and_server)}** 筆（多數可能只是一般頭飾 ID，未必掛在 Costume 欄）。",
        "",
        "## 統計（服務端服飾）",
        "",
        "| 項目 | 數量 |",
        "|------|------|",
        f"| 服務端服飾 | {len(rows)} |",
        f"| 客戶端完整 | {len(ok)} |",
        f"| 客戶端缺／資源空白 | {len(missing)} |",
        "",
    ]

    if missing:
        lines += [
            "## 客戶端缺或異常",
            "",
            "| ID | AegisName | 服務端名稱 | 部位 | 客戶端 | 說明 |",
            "|----|-----------|------------|------|--------|------|",
        ]
        for r in missing:
            lines.append(
                f"| {r['id']} | `{r['aegis']}` | {r['sname']} | {r['loc']} | {r['cstatus']} | {r['note']} |"
            )
        lines.append("")

    lines += [
        "## 服務端服飾完整清單",
        "",
        "| ID | AegisName | 服務端名稱 | 部位 | View | 來源檔 | 客戶端 | 客戶端名稱 | 資源 |",
        "|----|-----------|------------|------|------|--------|--------|------------|------|",
    ]
    for r in rows:
        lines.append(
            f"| {r['id']} | `{r['aegis']}` | {r['sname']} | {r['loc']} | {r['view']} | `{r['src']}` | {r['cstatus']} | {r['cname']} | {r['cres']} |"
        )

    lines += [
        "",
        "## 客戶端大量服飾說明",
        "",
        "客戶端有大量 `costume = true`／名稱「(時裝)…」的定義（例如 65xxx），但 **Pre-Re 服務端幾乎沒掛 `Costume_*` 欄位**，",
        "所以遊戲內不能當正式服飾欄裝備發放／穿戴（除非之後把該 ID 寫進 `item_db` 並設 Costume 部位）。",
        "",
        "若要做「服飾抽獎／簽到限定服飾」，需要：",
        "1. 選定客戶端已有圖的 ID（或新 ID）",
        "2. 在 `db/import/item_db.yml` 新增 Armor + `Costume_Head_*`／`Costume_Garment`",
        "3. 確認 View／精靈檔齊全",
        "",
        "### 抽樣：客戶端有 costume、服務端無此 ID（前 40 筆）",
        "",
        "| ID | 客戶端名稱 |",
        "|----|------------|",
    ]
    for iid in sorted(client_only)[:40]:
        lines.append(f"| {iid} | {client[iid]['name']} |")
    if len(client_only) > 40:
        lines.append(f"| … | 其餘還有 {len(client_only) - 40} 筆 |")

    lines += [
        "",
        "## 備註",
        "",
        "- 本表不含 RE 資料庫（`db/re/`）的數千件 Costume（伺服器為 Pre-Re 模式不會載入）。",
        "- 可用箱子 `Louise_Costume_Box` 等「開出服飾」道具不列入裝備清單。",
        "",
    ]

    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"server_costumes={len(rows)} ok={len(ok)} missing={len(missing)}")
    print(f"client_costume={len(client_costume_ids)} client_only={len(client_only)}")


if __name__ == "__main__":
    main()
