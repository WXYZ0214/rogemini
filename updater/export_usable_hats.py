# -*- coding: utf-8 -*-
"""Build Desktop 頭飾.txt：確定可用頭飾 ID + 中文名（多執行緒）"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
CLIENT = Path(r"C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak.lub")
FU_SHI = ROOT / "服飾.md"
OUT = Path(r"C:\Users\adi\Desktop\頭飾.txt")
TMP = ROOT / "updater"

DN = re.compile(r"(?<![A-Za-z])identifiedDisplayName\s*=\s*\"([^\"]*)\"")
ROW = re.compile(
    r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*(頭上|頭中|頭下)\s*\|"
)


def extract_slot(slot: str) -> list[tuple[int, str, str]]:
    rows = []
    for line in FU_SHI.read_text(encoding="utf-8").splitlines():
        m = ROW.match(line)
        if not m:
            continue
        if m.group(3) != slot:
            continue
        iid = int(m.group(1))
        en = m.group(2).strip()
        en = re.sub(r"\s+#\s*!todo.*$", "", en).strip()
        rows.append((iid, en, slot))
    return rows


def load_client_names() -> dict[int, str]:
    t = CLIENT.read_bytes().decode("latin-1")
    matches = list(re.finditer(r"\[(\d+)\]\s*=\s*\{", t))
    out: dict[int, str] = {}
    for i, m in enumerate(matches):
        iid = int(m.group(1))
        end = matches[i + 1].start() if i + 1 < len(matches) else min(len(t), m.start() + 5000)
        b = t[m.start():end]
        dn = DN.search(b)
        if not dn:
            continue
        try:
            name = dn.group(1).encode("latin-1").decode("big5", errors="replace")
        except Exception:
            name = dn.group(1)
        name = name.replace("\r", "").replace("\n", " ").strip()
        if name:
            out[iid] = name
    return out


def load_yaml_names() -> dict[int, str]:
    """備援：yaml Name（多半英文）"""
    files = [
        ROOT / "db" / "import" / "item_db.yml",
        ROOT / "db" / "pre-re" / "item_db_equip.yml",
        ROOT / "db" / "pre-re" / "item_db_equip_zh.yml",
    ]
    out: dict[int, str] = {}
    id_re = re.compile(r"(?m)^  - Id:\s*(\d+)")
    name_re = re.compile(r"(?m)^    Name:\s*(.+)$")
    for f in files:
        if not f.exists():
            continue
        text = f.read_text(encoding="utf-8-sig", errors="replace")
        parts = re.split(r"(?m)^  - Id:\s*", text)
        for part in parts[1:]:
            m = re.match(r"(\d+)", part)
            if not m:
                continue
            iid = int(m.group(1))
            nm = name_re.search(part)
            if not nm:
                continue
            name = nm.group(1).strip().strip("'\"")
            if name and iid not in out:
                out[iid] = name
    return out


def main() -> None:
    TMP.mkdir(parents=True, exist_ok=True)
    slots = ["頭上", "頭中", "頭下"]
    by_slot: dict[str, list[tuple[int, str, str]]] = {}
    names: dict[int, str] = {}
    yaml_names: dict[int, str] = {}

    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = {
            ex.submit(extract_slot, s): ("slot", s) for s in slots
        }
        futs[ex.submit(load_client_names)] = ("client", None)
        futs[ex.submit(load_yaml_names)] = ("yaml", None)
        for fut in as_completed(futs):
            kind, key = futs[fut]
            if kind == "slot":
                by_slot[key] = fut.result()
                print(key, len(by_slot[key]))
            elif kind == "client":
                names = fut.result()
                print("client names", len(names))
            else:
                yaml_names = fut.result()
                print("yaml names", len(yaml_names))

    # intermediate dumps for subagent compatibility
    for s in slots:
        tag = {"頭上": "top", "頭中": "mid", "頭下": "low"}[s]
        lines = [f"{iid}\t{en}" for iid, en, _ in by_slot[s]]
        (TMP / f"_hat_{tag}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    all_rows: list[tuple[int, str, str, str]] = []
    missing_zh = 0
    for s in slots:
        for iid, en, slot in by_slot[s]:
            zh = names.get(iid) or ""
            if not zh or not re.search(r"[\u4e00-\u9fff]", zh):
                # 無中文時用 yaml／英文，並加標記
                zh = yaml_names.get(iid) or en
                if not re.search(r"[\u4e00-\u9fff]", zh):
                    missing_zh += 1
            all_rows.append((iid, zh, slot, en))

    all_rows.sort(key=lambda x: (x[2], x[0]))

    out_lines = [
        "# 確定可用頭飾（服飾 Costume）",
        f"# 來源：服飾.md 確定可用 ∩ 部位=頭上/頭中/頭下",
        f"# 共 {len(all_rows)} 筆（頭上 {len(by_slot['頭上'])}／頭中 {len(by_slot['頭中'])}／頭下 {len(by_slot['頭下'])}）",
        f"# 中文名來自 iteminfo_sak.lub；無中文時回退英文（約 {missing_zh} 筆）",
        "# 格式：編號\t中文名稱\t部位",
        "",
    ]
    for iid, zh, slot, _en in all_rows:
        out_lines.append(f"{iid}\t{zh}\t{slot}")

    OUT.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    print("wrote", OUT, "lines", len(all_rows), "missing_zh", missing_zh)


if __name__ == "__main__":
    main()
