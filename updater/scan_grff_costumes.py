# -*- coding: utf-8 -*-
"""多線程掃描 Desktop\\grff 服飾相關資源（頭飾／披風／AccName）。"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

ROOT_GRFF = Path(r"C:\Users\adi\Desktop\grff")
OUT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4\服飾_grff資源清單.md")
OUT_ACC = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4\服飾_grff_AccName清單.md")
OUT_ROBE = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4\服飾_grff_披風清單.md")

PACKS = {
    "KRO": ROOT_GRFF / "KRODATAGRF" / "data",
    "TRO": ROOT_GRFF / "TRODATAGRF" / "data",
    "TRO0": ROOT_GRFF / "TRODATA0GRF" / "data",
}

# CP949 folder name bytes as latin-1 mojibake
ACC_DIR = "¾Ç¼¼»ç¸®"  # 악세사리
ROBE_DIR = "·Îºê"  # 로브
MALE = "³²"  # 남
FEMALE = "¿©"  # 여


def cp949_name(name: str) -> str:
    try:
        return name.encode("latin-1").decode("cp949")
    except Exception:
        return name


def extract_ascii_strings(data: bytes, min_len: int = 3) -> list[str]:
    out: list[str] = []
    cur = bytearray()
    for b in data:
        if 32 <= b < 127:
            cur.append(b)
        else:
            if len(cur) >= min_len:
                out.append(cur.decode("ascii"))
            cur = bytearray()
    if len(cur) >= min_len:
        out.append(cur.decode("ascii"))
    return out


def extract_cp949_fragments(data: bytes) -> list[str]:
    """Pull latin-1-safe AccName style tokens (_xxx) already covered; also keep raw for count."""
    return []


def count_spr_in_dir(d: Path) -> tuple[str, int, int]:
    """Return (label, spr_count, act_count)."""
    if not d.exists():
        return (str(d), 0, 0)
    spr = act = 0
    try:
        for p in d.iterdir():
            n = p.name.lower()
            if n.endswith(".spr"):
                spr += 1
            elif n.endswith(".act"):
                act += 1
    except OSError:
        pass
    return (str(d), spr, act)


def list_spr_stems(d: Path) -> list[str]:
    if not d.exists():
        return []
    stems = []
    try:
        for p in d.iterdir():
            if p.suffix.lower() == ".spr":
                stems.append(p.stem)
    except OSError:
        pass
    return stems


def list_robe_folders(robe_root: Path) -> list[tuple[str, int]]:
    """(folder_name, spr_count_recursive)."""
    if not robe_root.exists():
        return []
    rows = []
    try:
        subs = [p for p in robe_root.iterdir() if p.is_dir()]
    except OSError:
        return []
    # parallel count per subfolder
    def one(sub: Path) -> tuple[str, int]:
        n = 0
        try:
            for _ in sub.rglob("*.spr"):
                n += 1
        except OSError:
            pass
        return (sub.name, n)

    with ThreadPoolExecutor(max_workers=16) as ex:
        futs = [ex.submit(one, s) for s in subs]
        for f in as_completed(futs):
            rows.append(f.result())
    rows.sort(key=lambda x: x[0].lower())
    return rows


def parse_accessory_lub(path: Path) -> dict:
    """From bytecode lub: ACCESSORY_* enums and _AccName string tokens."""
    if not path.exists():
        return {"ids": [], "names": [], "bytecode": False, "size": 0}
    data = path.read_bytes()
    strings = extract_ascii_strings(data, 3)
    ids = sorted({s for s in strings if s.startswith("ACCESSORY_")})
    # AccName values typically "_Something"
    names = sorted(
        {
            s
            for s in strings
            if s.startswith("_")
            and 2 < len(s) < 120
            and not s.startswith("__")
            and re.match(r"^_[A-Za-z0-9_\-\.]+$", s)
        }
    )
    return {
        "ids": ids,
        "names": names,
        "bytecode": data[:4] == b"\x1bLua",
        "size": len(data),
        "src_hint": next((s for s in strings if "PatchTemp" in s or "AccName" in s or "AccessoryId" in s), ""),
    }


def scan_pack(label: str, data_root: Path) -> dict:
    sprite = data_root / "sprite"
    acc = sprite / ACC_DIR
    robe = sprite / ROBE_DIR
    male = acc / MALE
    female = acc / FEMALE
    male_d = acc / f"{MALE}_doram"
    female_d = acc / f"{FEMALE}_doram"

    jobs = {
        "male": male,
        "female": female,
        "male_doram": male_d,
        "female_doram": female_d,
    }

    counts = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(count_spr_in_dir, path): key for key, path in jobs.items()}
        for f in as_completed(futs):
            key = futs[f]
            _, spr, act = f.result()
            counts[key] = {"spr": spr, "act": act}

    # robe folders (already multithreaded inside)
    robe_folders = list_robe_folders(robe) if robe.exists() else []
    robe_spr_total = sum(n for _, n in robe_folders)

    di = data_root / "luafiles514" / "lua files" / "datainfo"
    lubs = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {
            ex.submit(parse_accessory_lub, di / name): name
            for name in (
                "accessoryid.lub",
                "accname.lub",
                "spriterobeid.lub",
                "spriterobename.lub",
            )
        }
        for f in as_completed(futs):
            lubs[futs[f]] = f.result()

    # sample male stems (first 20 sorted) for quick peek — full list too big for summary
    male_stems = []
    if male.exists():
        with ThreadPoolExecutor(max_workers=1) as ex:
            male_stems = ex.submit(list_spr_stems, male).result()
        male_stems.sort()

    return {
        "label": label,
        "exists": data_root.exists(),
        "acc_exists": acc.exists(),
        "robe_exists": robe.exists(),
        "counts": counts,
        "robe_folders": robe_folders,
        "robe_spr_total": robe_spr_total,
        "robe_folder_count": len(robe_folders),
        "lubs": lubs,
        "male_stem_count": len(male_stems),
        "male_stems_sample": male_stems[:30],
        "male_stems_all": male_stems,
    }


def main():
    started = datetime.now()
    results = {}

    # scan three packs in parallel
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(scan_pack, label, root): label for label, root in PACKS.items()}
        for f in as_completed(futs):
            label = futs[f]
            results[label] = f.result()
            print(f"done {label}")

    # Prefer KRO AccName/id for master lists; note TRO extras
    kro = results.get("KRO", {})
    tro = results.get("TRO", {})
    kro_ids = set((kro.get("lubs") or {}).get("accessoryid.lub", {}).get("ids") or [])
    tro_ids = set((tro.get("lubs") or {}).get("accessoryid.lub", {}).get("ids") or [])
    kro_names = set((kro.get("lubs") or {}).get("accname.lub", {}).get("names") or [])
    tro_names = set((tro.get("lubs") or {}).get("accname.lub", {}).get("names") or [])

    only_tro_ids = sorted(tro_ids - kro_ids)
    only_kro_ids = sorted(kro_ids - tro_ids)
    only_tro_names = sorted(tro_names - kro_names)
    only_kro_names = sorted(kro_names - tro_names)

    today = datetime.now().strftime("%Y-%m-%d %H:%M")
    elapsed = (datetime.now() - started).total_seconds()

    lines = [
        "# grff 服飾資源清單（多線程掃描）",
        "",
        f"> 掃描時間：{today}（耗時約 {elapsed:.1f}s）",
        f"> 路徑：`C:\\Users\\adi\\Desktop\\grff`",
        ">",
        "> **說明**：此處是客戶端拆包（精靈／對照表），**不是**服務端道具 ID 清單。",
        "> 頭飾靠 `악세사리` + `accname.lub`／`accessoryid.lub`；披風／翅膀靠 `로브` + `spriterobe*.lub`。",
        "",
        "## 三包總覽",
        "",
        "| 包 | 男頭飾.spr | 女頭飾.spr | 男doram | 女doram | 披風資料夾 | 披風.spr合計 | ACCESSORY_枚舉 | AccName(_*) |",
        "|----|------------|------------|---------|---------|------------|--------------|----------------|-------------|",
    ]

    for label in ("KRO", "TRO", "TRO0"):
        r = results[label]
        c = r.get("counts") or {}
        lubs = r.get("lubs") or {}
        acc_ids = len((lubs.get("accessoryid.lub") or {}).get("ids") or [])
        acc_names = len((lubs.get("accname.lub") or {}).get("names") or [])
        lines.append(
            "| {label} | {m} | {f} | {md} | {fd} | {rf} | {rs} | {ai} | {an} |".format(
                label=label,
                m=(c.get("male") or {}).get("spr", 0),
                f=(c.get("female") or {}).get("spr", 0),
                md=(c.get("male_doram") or {}).get("spr", 0),
                fd=(c.get("female_doram") or {}).get("spr", 0),
                rf=r.get("robe_folder_count", 0),
                rs=r.get("robe_spr_total", 0),
                ai=acc_ids,
                an=acc_names,
            )
        )

    lines += [
        "",
        "### 包內容簡述",
        "",
        "- **KRODATAGRF**：韓版正式包；頭飾約 1800+、披風資料夾約 190+（`.spr` 很多，含職業動作變體）。",
        "- **TRODATAGRF**：台版；頭飾檔較少，**披風資料夾較多**（含 RTC／台版限定）。",
        "- **TRODATA0GRF**：台版另一包；有頭飾、**無로브／無 datainfo lub**（本掃描結果）。",
        "",
        "## KRO vs TRO（對照表差異）",
        "",
        f"| 項目 | 數量 |",
        f"|------|------|",
        f"| 僅 TRO 多出的 ACCESSORY_ | {len(only_tro_ids)} |",
        f"| 僅 KRO 多出的 ACCESSORY_ | {len(only_kro_ids)} |",
        f"| 僅 TRO 多出的 AccName `_` | {len(only_tro_names)} |",
        f"| 僅 KRO 多出的 AccName `_` | {len(only_kro_names)} |",
        "",
    ]

    if only_tro_ids:
        lines.append("### 僅 TRO 有的 ACCESSORY_（前 50）")
        lines.append("")
        for x in only_tro_ids[:50]:
            lines.append(f"- `{x}`")
        if len(only_tro_ids) > 50:
            lines.append(f"- … 其餘 {len(only_tro_ids) - 50} 筆見完整 Acc 清單檔")
        lines.append("")

    lines += [
        "## 詳細清單檔",
        "",
        f"- 頭飾枚舉／AccName：`{OUT_ACC.name}`",
        f"- 披風資料夾：`{OUT_ROBE.name}`",
        "",
        "## 各包頭飾檔名抽樣（男，前 30）",
        "",
    ]
    for label in ("KRO", "TRO", "TRO0"):
        r = results[label]
        lines.append(f"### {label}（共 {r.get('male_stem_count', 0)}）")
        lines.append("")
        for s in r.get("male_stems_sample") or []:
            lines.append(f"- `{s}`")
        lines.append("")

    lines += [
        "## 路徑速查",
        "",
        "```",
        r"grff\KRODATAGRF\data\sprite\악세사리\남|여",
        "grff\\KRODATAGRF\\data\\sprite\\로브\\<披風名>\\",
        r"grff\KRODATAGRF\data\luafiles514\lua files\datainfo\accessoryid.lub",
        r"grff\KRODATAGRF\data\luafiles514\lua files\datainfo\accname.lub",
        r"grff\*\...\spriterobeid.lub / spriterobename.lub",
        "```",
        "",
        "## 備註",
        "",
        "- `accname.lub`／`accessoryid.lub` 為 **Lua bytecode**；本掃描從字串池抽出 `ACCESSORY_*` 與 `_AccName`。",
        "- 完整道具中文名仍要以客戶端 `iteminfo` + 服務端 `item_db` 為準。",
        "- 工具：`updater/scan_grff_costumes.py`（ThreadPoolExecutor）",
        "",
    ]
    OUT.write_text("\n".join(lines), encoding="utf-8")

    # AccName full list (KRO primary + TRO-only appendix)
    acc_lines = [
        "# grff AccName／ACCESSORY 完整清單",
        "",
        f"> 產生：{today}",
        f"> 主來源：KRO `accessoryid.lub`／`accname.lub`；附 TRO 獨有項。",
        "",
        f"## KRO ACCESSORY_（{len(kro_ids)}）",
        "",
    ]
    for x in sorted(kro_ids):
        acc_lines.append(f"- `{x}`")
    acc_lines += ["", f"## KRO AccName `_`（{len(kro_names)}）", ""]
    for x in sorted(kro_names):
        acc_lines.append(f"- `{x}`")
    acc_lines += ["", f"## 僅 TRO ACCESSORY_（{len(only_tro_ids)}）", ""]
    for x in only_tro_ids:
        acc_lines.append(f"- `{x}`")
    acc_lines += ["", f"## 僅 TRO AccName（{len(only_tro_names)}）", ""]
    for x in only_tro_names:
        acc_lines.append(f"- `{x}`")
    acc_lines.append("")
    OUT_ACC.write_text("\n".join(acc_lines), encoding="utf-8")

    # Robe lists
    robe_lines = [
        "# grff 披風／翅膀（로브）資料夾清單",
        "",
        f"> 產生：{today}",
        "",
    ]
    for label in ("KRO", "TRO", "TRO0"):
        r = results[label]
        folders = r.get("robe_folders") or []
        robe_lines += [
            f"## {label}（{len(folders)} 資料夾，.spr 合計 {r.get('robe_spr_total', 0)}）",
            "",
            "| 資料夾 | .spr 數 |",
            "|--------|---------|",
        ]
        if not folders:
            robe_lines.append("| （無로브） | 0 |")
        else:
            for name, n in folders:
                robe_lines.append(f"| `{name}` | {n} |")
        robe_lines.append("")
    OUT_ROBE.write_text("\n".join(robe_lines), encoding="utf-8")

    print(f"wrote {OUT}")
    print(f"wrote {OUT_ACC}")
    print(f"wrote {OUT_ROBE}")
    print(f"elapsed {elapsed:.1f}s")


if __name__ == "__main__":
    main()
