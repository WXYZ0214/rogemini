# -*- coding: utf-8 -*-
"""Compare missing costumes against grff KRO/TRO extracted data."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
MISS_MD = ROOT / "服飾_缺精靈清單.md"
IMPORT = ROOT / "db" / "import" / "item_db.yml"
MARKER_BEGIN = "# === BEGIN AutoImport RE Costumes"
MARKER_END = "# === END AutoImport RE Costumes"

SOURCES = {
    "KRO": Path(r"C:\Users\adi\Desktop\grff\KRODATAGRF\data"),
    "TRO": Path(r"C:\Users\adi\Desktop\grff\TRODATAGRF\data"),
    "TRO0": Path(r"C:\Users\adi\Desktop\grff\TRODATA0GRF\data"),
    "rogrf": Path(r"D:\rogrf\data"),
}

PREFIX_M = "³²"
PREFIX_F = "¿©"


def find_acc_files(data: Path):
    cands = [
        data / "luafiles514" / "lua files" / "datainfo" / "accessoryid.lub",
        data / "luafiles514" / "lua files" / "datainfo" / "AccessoryId.lub",
        data / "luafiles514" / "lua files" / "accessoryid.lub",
        data / "luafiles514" / "lua files" / "datainfo" / "accname.lub",
        data / "luafiles514" / "lua files" / "datainfo" / "AccName.lub",
        data / "luafiles514" / "lua files" / "accname.lub",
    ]
    aid = aname = None
    for p in cands:
        if not p.exists():
            continue
        n = p.name.lower()
        if n.startswith("accessoryid") and aid is None:
            aid = p
        if n.startswith("accname") and "eng" not in n and "_f" not in n and aname is None:
            aname = p
    # also case-insensitive scan datainfo
    info = data / "luafiles514" / "lua files" / "datainfo"
    if info.exists():
        for p in info.iterdir():
            n = p.name.lower()
            if n == "accessoryid.lub" or n == "accessoryid.lua":
                aid = p
            if n == "accname.lub" or n == "accname.lua":
                aname = p
    return aid, aname


def parse_maps(aid: Path, aname: Path):
    id_by_enum = {
        m.group(1): int(m.group(2))
        for m in re.finditer(
            r"(ACCESSORY_[A-Za-z0-9_]+)\s*=\s*(\d+)",
            aid.read_bytes().decode("latin-1"),
        )
    }
    name_by_view = {}
    for m in re.finditer(
        r"\[ACCESSORY_IDs\.(ACCESSORY_[A-Za-z0-9_]+)\]\s*=\s*\"([^\"]*)\"",
        aname.read_bytes().decode("latin-1"),
    ):
        vid = id_by_enum.get(m.group(1))
        if vid is not None:
            name_by_view[vid] = m.group(2)
    return id_by_enum, name_by_view


def acc_dirs(data: Path):
    sprite = data / "sprite"
    out = []
    if not sprite.exists():
        return out
    for d in sprite.iterdir():
        if d.is_dir() and d.name.startswith("¾Ç¼¼"):
            out.append(d)
    return out


def check_view(data: Path, vid: int, acc_name: str | None) -> bool:
    folders = acc_dirs(data)
    for acc in folders:
        male = acc / PREFIX_M
        female = acc / PREFIX_F
        stems_m = [f"{PREFIX_M}_{vid}"]
        stems_f = [f"{PREFIX_F}_{vid}"]
        if acc_name:
            stems_m.append(PREFIX_M + acc_name)
            stems_f.append(PREFIX_F + acc_name)
        for folder, stems in ((male, stems_m), (female, stems_f)):
            if not folder.exists():
                continue
            for stem in stems:
                if (folder / f"{stem}.spr").exists() and (folder / f"{stem}.act").exists():
                    return True
    return False


def load_missing_from_import():
    """Rebuild missing list: all imported costumes that fail on rogrf — use miss md IDs."""
    text = MISS_MD.read_text(encoding="utf-8")
    items = []
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) < 5 or parts[0] == "ID" or parts[0].startswith("---"):
            continue
        try:
            iid = int(parts[0])
        except ValueError:
            continue
        name = parts[1]
        view = int(parts[2]) if parts[2].isdigit() else None
        status = parts[4]
        items.append({"id": iid, "name": name, "view": view, "status": status})
    return items


def get_view_from_import(iid: int) -> int | None:
    # cache all
    return VIEW_CACHE.get(iid)


def build_view_cache():
    text = IMPORT.read_text(encoding="utf-8-sig", errors="replace")
    b0, b1 = text.find(MARKER_BEGIN), text.find(MARKER_END)
    block = text[b0:b1] if b0 >= 0 else text
    cache = {}
    parts = re.split(r"(?m)^  - Id:\s*", block)
    for part in parts[1:]:
        m = re.match(r"(\d+)", part)
        if not m:
            continue
        iid = int(m.group(1))
        vm = re.search(r"(?m)^    View:\s*(\d+)", part)
        cache[iid] = int(vm.group(1)) if vm else None
    return cache


def main():
    global VIEW_CACHE
    VIEW_CACHE = build_view_cache()
    missing = load_missing_from_import()
    print(f"missing items from md: {len(missing)}")

    # prepare source maps
    src_meta = {}
    for label, data in SOURCES.items():
        if not data.exists():
            print(label, "missing data path")
            continue
        aid, aname = find_acc_files(data)
        print(label, "aid", aid, "aname", aname, "accdirs", [p.name for p in acc_dirs(data)])
        if aid and aname:
            enums, names = parse_maps(aid, aname)
            src_meta[label] = {"names": names, "enums": len(enums), "data": data}
            print(f"  enums={len(enums)} accnames={len(names)}")
        else:
            src_meta[label] = {"names": {}, "enums": 0, "data": data}

    # check each missing
    summary = {k: {"found": 0, "still_miss": 0} for k in SOURCES}
    details = []
    for it in missing:
        iid = it["id"]
        vid = it["view"] if it["view"] is not None else VIEW_CACHE.get(iid)
        row = {"id": iid, "name": it["name"], "view": vid, "status0": it["status"]}
        for label, meta in src_meta.items():
            if vid is None:
                row[label] = "無View"
                summary[label]["still_miss"] += 1
                continue
            acc = meta["names"].get(vid)
            ok = check_view(meta["data"], vid, acc)
            if ok:
                row[label] = "有SPR"
                summary[label]["found"] += 1
            else:
                # has accname?
                if acc:
                    row[label] = "有名無檔"
                elif vid in meta["names"] or acc is not None:
                    row[label] = "缺"
                else:
                    row[label] = "無AccName"
                summary[label]["still_miss"] += 1
        details.append(row)

    print("\n== summary for missing 79 ==")
    for label, s in summary.items():
        print(label, s)

    # Also: how many of ALL 1403 OK on KRO vs rogrf
    # lighter: only report missing recovery potential
    out = ROOT / "服飾_缺精靈_grff對照.md"
    lines = [
        "# 缺精靈服飾 × grff（KRO／TRO）對照",
        "",
        "> 來源資料夾：`C:\\Users\\adi\\Desktop\\grff\\`",
        f"> 對照筆數：{len(missing)}（來自 `服飾_缺精靈清單.md`）",
        "",
        "## 摘要（這 79 筆裡各來源找得到 spr+act 的數量）",
        "",
        "| 來源 | 找得到 | 仍缺 |",
        "|------|--------|------|",
    ]
    for label, s in summary.items():
        lines.append(f"| {label} | {s['found']} | {s['still_miss']} |")
    lines += [
        "",
        "## 明細",
        "",
        "| ID | 名稱 | View | rogrf現況 | KRO | TRO | TRO0 |",
        "|----|------|------|-----------|-----|-----|------|",
    ]
    for r in details:
        lines.append(
            f"| {r['id']} | {r['name']} | {r['view'] if r['view'] is not None else ''} | {r['status0']} | "
            f"{r.get('KRO','')} | {r.get('TRO','')} | {r.get('TRO0','')} |"
        )
    lines += [
        "",
        "## 建議",
        "",
        "- 若 **KRO=有SPR**：可從 `grff\\KRODATAGRF\\data\\sprite\\¾Ç¼¼»ç¸®\\` 複製對應 `남/여` 的 `.spr`+`.act` 到 `D:\\rogrf`（與自由仙境 data／GRF）。",
        "- 若 **有名無檔**：AccName 有、圖沒拆到，再在該 GRF 原文搜尋。",
        "- 若 **無AccName**：需要較新的 `accname.lub`／`accessoryid.lub`（優先用 KRO 那份覆蓋或合併）。",
        "- **無View**：item_db 本身沒 View，補圖也對不到頭飾槽，需另查 R 版定義或當隱形件。",
        "",
    ]
    out.write_text("\n".join(lines), encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
