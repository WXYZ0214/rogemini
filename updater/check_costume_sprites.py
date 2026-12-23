# -*- coding: utf-8 -*-
"""
重檢 Costume 穿戴精靈（整合 grff 後），並重寫 服飾.md＝確定可用清單。
- AccName：TRO bytecode 字串對 + 舊版反編譯 bak 補齊 View
- 精靈：自由仙境 data ∪ D:\\rogrf data（任一端有 spr+act 即 OK）
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
IMPORT = ROOT / "db" / "import" / "item_db.yml"
PRE_EQUIP = ROOT / "db" / "pre-re" / "item_db_equip.yml"
DI = Path(r"D:\rogrf\data\luafiles514\lua files\datainfo")
ACC_ID_BAK = DI / "accessoryid.lub.bak_grff_20260822_222020"
ACC_NAME_BAK = DI / "accname.lub.bak_grff_20260822_222020"
ACC_ID_BC = DI / "accessoryid.lub"
ACC_NAME_BC = DI / "accname.lub"

SPRITE_ROOTS = [
    Path(r"D:\rogrf\data\sprite") / "¾Ç¼¼»ç¸®",
    Path(r"C:\Users\adi\Desktop\自由仙境\data\sprite") / "¾Ç¼¼»ç¸®",
]
PREFIX_M = "³²"
PREFIX_F = "¿©"

MARKER_BEGIN = "# === BEGIN AutoImport RE Costumes"
MARKER_END = "# === END AutoImport RE Costumes"
LOC_KEYS = (
    "Costume_Head_Top",
    "Costume_Head_Mid",
    "Costume_Head_Low",
    "Costume_Garment",
)
LOC_ZH = {
    "Costume_Head_Top": "頭上",
    "Costume_Head_Mid": "頭中",
    "Costume_Head_Low": "頭下",
    "Costume_Garment": "時裝外套",
}

OUT_MD = ROOT / "服飾.md"
OUT_MISS = ROOT / "服飾_缺精靈清單.md"


def parse_id_text(raw: str) -> dict[str, int]:
    return {
        m.group(1): int(m.group(2))
        for m in re.finditer(r"(ACCESSORY_[A-Za-z0-9_]+)\s*=\s*(\d+)", raw)
    }


def parse_name_text(raw: str, id_by_enum: dict[str, int]) -> dict[int, str]:
    out: dict[int, str] = {}
    for m in re.finditer(
        r"\[ACCESSORY_IDs\.(ACCESSORY_[A-Za-z0-9_]+)\]\s*=\s*\"([^\"]*)\"", raw
    ):
        enum, name = m.group(1), m.group(2)
        vid = id_by_enum.get(enum)
        if vid is not None:
            out[vid] = name
    return out


def parse_name_bytecode(path: Path) -> dict[str, str]:
    """ACCESSORY_XXX -> AccName (_…) from TRO bytecode."""
    data = path.read_bytes()
    pairs: dict[str, str] = {}
    for m in re.finditer(rb"ACCESSORY_[A-Za-z0-9_]+", data):
        enum = m.group().decode("ascii")
        if enum == "ACCESSORY_IDs":
            continue
        rest = data[m.end() : m.end() + 320]
        nm = re.search(rb"_[\x20-\xff]{1,100}\x00", rest)
        if nm:
            pairs[enum] = nm.group()[:-1].decode("latin-1")
    return pairs


def load_view_accname() -> dict[int, str]:
    """以反編譯 bak AccName 為準（與精靈檔名一致；TRO bytecode 字串鄰接解析會錯位）。"""
    id_by: dict[str, int] = {}
    if ACC_ID_BAK.exists():
        id_by.update(parse_id_text(ACC_ID_BAK.read_bytes().decode("latin-1")))
    lua = DI / "accessoryid.lua"
    if lua.exists():
        id_by.update(parse_id_text(lua.read_bytes().decode("latin-1")))

    name_by_view: dict[int, str] = {}
    if ACC_NAME_BAK.exists():
        name_by_view.update(
            parse_name_text(ACC_NAME_BAK.read_bytes().decode("latin-1"), id_by)
        )
    # 若目前 disk 上仍是可解析的文字版，再補缺
    if ACC_NAME_BC.exists() and ACC_NAME_BC.read_bytes()[:4] != b"\x1bLua":
        for vid, name in parse_name_text(
            ACC_NAME_BC.read_bytes().decode("latin-1"), id_by
        ).items():
            name_by_view.setdefault(vid, name)
    return name_by_view


def index_sprite_stems() -> tuple[set[str], set[str]]:
    """male/female stems（casefold）that have BOTH .spr and .act。"""
    male: set[str] = set()
    female: set[str] = set()
    for root in SPRITE_ROOTS:
        for prefix, bucket in ((PREFIX_M, male), (PREFIX_F, female)):
            folder = root / prefix
            if not folder.is_dir():
                continue
            sprs: set[str] = set()
            acts: set[str] = set()
            for p in folder.iterdir():
                if not p.is_file():
                    continue
                low = p.name.lower()
                stem_cf = p.stem.casefold()
                if low.endswith(".spr"):
                    sprs.add(stem_cf)
                elif low.endswith(".act"):
                    acts.add(stem_cf)
            bucket |= sprs & acts
    return male, female


def check_view(vid: int, acc_name: str | None, male: set[str], female: set[str]) -> dict:
    stems_m = [f"{PREFIX_M}_{vid}"]
    stems_f = [f"{PREFIX_F}_{vid}"]
    if acc_name:
        stems_m.append(PREFIX_M + acc_name)
        stems_f.append(PREFIX_F + acc_name)

    stems_m_cf = [s.casefold() for s in stems_m]
    stems_f_cf = [s.casefold() for s in stems_f]
    m_ok = any(s in male for s in stems_m_cf)
    f_ok = any(s in female for s in stems_f_cf)
    hit = []
    for s, cf in list(zip(stems_m, stems_m_cf)) + list(zip(stems_f, stems_f_cf)):
        if cf in male or cf in female:
            hit.append(s + ".spr")
    if m_ok or f_ok:
        status = "OK"
    else:
        status = "缺SPR"
    return {
        "status": status,
        "m_spr": m_ok,
        "f_spr": f_ok,
        "acc_base": acc_name or "",
        "hit": ",".join(hit[:4]),
    }


def parse_costumes(text: str) -> dict[int, dict]:
    items = {}
    parts = re.split(r"(?m)^  - Id:\s*", text)
    for part in parts[1:]:
        m = re.match(r"(\d+)", part)
        if not m:
            continue
        iid = int(m.group(1))
        locs = [k for k in LOC_KEYS if re.search(rf"(?m)^      {k}:\s*true", part)]
        if not locs:
            continue
        aegis = re.search(r"(?m)^    AegisName:\s*(\S+)", part)
        name = re.search(r"(?m)^    Name:\s*(.+)$", part)
        view = re.search(r"(?m)^    View:\s*(\d+)", part)
        items[iid] = {
            "aegis": aegis.group(1) if aegis else "",
            "name": name.group(1).strip().strip("'\"") if name else "",
            "loc": "、".join(LOC_ZH[k] for k in locs),
            "view": int(view.group(1)) if view else None,
            "is_garment": "Costume_Garment" in locs,
        }
    return items


def main():
    print("Load AccName map...")
    name_by_view = load_view_accname()
    print(f"  view->accname: {len(name_by_view)}")
    print("Index sprites (freero ∪ rogrf)...")
    male, female = index_sprite_stems()
    print(f"  male pairs={len(male)} female pairs={len(female)}")

    text = IMPORT.read_text(encoding="utf-8-sig", errors="replace")
    b0, b1 = text.find(MARKER_BEGIN), text.find(MARKER_END)
    imported = parse_costumes(text[b0:b1]) if b0 >= 0 else {}
    native = {
        k: v
        for k, v in parse_costumes(
            PRE_EQUIP.read_text(encoding="utf-8", errors="replace")
        ).items()
        if k in (19500, 19501, 19504, 19505, 19506, 19507)
    }
    all_items: dict[int, dict] = {}
    for iid, v in native.items():
        vv = dict(v)
        vv["src"] = "Pre-Re原有"
        all_items[iid] = vv
    for iid, v in imported.items():
        vv = dict(v)
        vv["src"] = "import(R版匯入)"
        all_items[iid] = vv

    rows_ok = []
    rows_bad = []
    stats = {"OK": 0, "缺SPR": 0, "無View": 0}
    for iid in sorted(all_items):
        s = all_items[iid]
        vid = s["view"]
        if vid is None:
            stats["無View"] += 1
            rows_bad.append((iid, s, {"status": "無View", "acc_base": "", "hit": "", "m_spr": False, "f_spr": False}))
            continue
        chk = check_view(vid, name_by_view.get(vid), male, female)
        stats[chk["status"]] = stats.get(chk["status"], 0) + 1
        if chk["status"] == "OK":
            rows_ok.append((iid, s, chk))
        else:
            rows_bad.append((iid, s, chk))

    today = datetime.now().strftime("%Y-%m-%d")
    lines = [
        "# 服飾（確定可用）",
        "",
        f"> 更新日期：{today}（已整合 grff 頭飾／AccName 後重檢）",
        ">",
        "> **本表只列「確定可用」**：服務端有 Costume 定義，且 `自由仙境\\data` 或 `D:\\rogrf` 找得到穿戴 `.spr`+`.act`。",
        ">",
        "> 精靈：`sprite\\악세사리\\남|여`　對照：TRO AccName + 既有 View 表",
        "> 判定：`남{AccName}` 或 `남_{ViewId}`（女同理）",
        "",
        "## 統計",
        "",
        "| 項目 | 數量 |",
        "|------|------|",
        f"| 服務端 Costume 合計 | {len(all_items)} |",
        f"| **確定可用（精靈 OK）** | **{stats['OK']}** |",
        f"| 缺精靈 | {stats['缺SPR']} |",
        f"| 無 View（隱形／特效／外套等） | {stats['無View']} |",
        "",
        f"> 不可用明細見 `服飾_缺精靈清單.md`（{len(rows_bad)} 筆）",
        "",
        "## 確定可用清單",
        "",
        "| ID | 名稱 | 部位 | View | AccName | 男 | 女 | 來源 |",
        "|----|------|------|------|---------|----|----|------|",
    ]
    for iid, s, chk in rows_ok:
        acc = chk.get("acc_base", "")
        try:
            acc_disp = acc.encode("latin-1").decode("cp949", errors="replace") if acc else ""
        except Exception:
            acc_disp = acc
        lines.append(
            f"| {iid} | {s['name']} | {s['loc']} | {s['view']} | {acc_disp} | "
            f"{'Y' if chk.get('m_spr') else 'N'} | {'Y' if chk.get('f_spr') else 'N'} | {s['src']} |"
        )

    lines += [
        "",
        "## 備註",
        "",
        "- 簽到／抽獎請只從本表「確定可用」挑選。",
        "- `無 View` 多為隱形帽／特效／披風類，不一定缺檔，但頭飾路徑檢查不到。",
        "- 桌面請重開 freero；玩家端需跑發布更新後才會拿到 patch 內精靈。",
        "",
    ]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")

    miss = [
        "# 服飾缺精靈／暫不可用",
        "",
        f"> {today}　共 {len(rows_bad)} 筆（未列入「確定可用」）",
        "",
        "| ID | 名稱 | 部位 | View | AccName | 狀態 | 來源 |",
        "|----|------|------|------|---------|------|------|",
    ]
    for iid, s, chk in rows_bad:
        acc = chk.get("acc_base", "")
        try:
            acc_disp = acc.encode("latin-1").decode("cp949", errors="replace") if acc else ""
        except Exception:
            acc_disp = acc
        miss.append(
            f"| {iid} | {s['name']} | {s['loc']} | {s['view'] if s['view'] is not None else ''} | "
            f"{acc_disp} | {chk['status']} | {s['src']} |"
        )
    OUT_MISS.write_text("\n".join(miss), encoding="utf-8")
    print("stats", stats, "ok", len(rows_ok), "bad", len(rows_bad))
    print("wrote", OUT_MD)
    print("wrote", OUT_MISS)


if __name__ == "__main__":
    main()
