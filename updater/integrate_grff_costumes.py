# -*- coding: utf-8 -*-
"""多線程整合 grff 服飾補丁 → 自由仙境 / rogrf / patch（只補缺檔）。"""
from __future__ import annotations

import builtins
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

def print(*a, **k):  # noqa: A001 — force flush for long jobs
    builtins.print(*a, **{**k, "flush": True})

GRFF = Path(r"C:\Users\adi\Desktop\grff")
SOURCES = [
    ("TRO0", GRFF / "TRODATA0GRF" / "data"),
    ("KRO", GRFF / "KRODATAGRF" / "data"),
    ("TRO", GRFF / "TRODATAGRF" / "data"),
]
DESTS = {
    "freero": Path(r"C:\Users\adi\Desktop\自由仙境\data"),
    "rogrf": Path(r"D:\rogrf\data"),
    "patch": Path(r"C:\xampp\htdocs\patch\data"),
}
ACC = "¾Ç¼¼»ç¸®"
ROBE = "·Îºê"
GENDERS = ("³²", "¿©", "³²_doram", "¿©_doram")
LUB_REL = Path("luafiles514") / "lua files" / "datainfo"
WORKERS = 32
REPORT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4\服飾_grff整合報告.md")


def list_files_lower(dir_path: Path) -> set[str]:
    if not dir_path.is_dir():
        return set()
    out = set()
    with os.scandir(dir_path) as it:
        for e in it:
            if e.is_file():
                out.add(e.name.lower())
    return out


def collect_acc_jobs() -> list[tuple[str, str, str]]:
    jobs: list[tuple[str, str, str]] = []
    for dest_label, dest_root in DESTS.items():
        for gender in GENDERS:
            dest_dir = dest_root / "sprite" / ACC / gender
            existing = list_files_lower(dest_dir)
            claimed: set[str] = set()
            for _src_label, src_root in SOURCES:
                src_dir = src_root / "sprite" / ACC / gender
                if not src_dir.is_dir():
                    continue
                with os.scandir(src_dir) as it:
                    for e in it:
                        if not e.is_file():
                            continue
                        name = e.name
                        low = name.lower()
                        if not (low.endswith(".spr") or low.endswith(".act")):
                            continue
                        if low in existing or low in claimed:
                            continue
                        claimed.add(low)
                        jobs.append((e.path, str(dest_dir / name), dest_label))
    return jobs


def index_existing_robe(dest_robe: Path) -> set[str]:
    """Relative paths with forward slashes, lowercased."""
    existing: set[str] = set()
    if not dest_robe.is_dir():
        return existing
    base = str(dest_robe)
    base_len = len(base) + 1
    for root, _dirs, files in os.walk(base):
        rel_root = root[base_len:].replace("\\", "/")
        for fn in files:
            low = fn.lower()
            if not (low.endswith(".spr") or low.endswith(".act")):
                continue
            rel = f"{rel_root}/{fn}".lower() if rel_root else fn.lower()
            existing.add(rel)
    return existing


def collect_robe_jobs() -> list[tuple[str, str, str]]:
    jobs: list[tuple[str, str, str]] = []
    print("  indexing dest robes...")
    dest_existing = {}
    for lab, root in DESTS.items():
        t0 = time.time()
        dest_existing[lab] = index_existing_robe(root / "sprite" / ROBE)
        print(f"    {lab}: {len(dest_existing[lab])} existing ({time.time()-t0:.1f}s)")

    claimed_by_dest: dict[str, set[str]] = {k: set() for k in DESTS}
    for src_label, src_root in SOURCES:
        src_robe = src_root / "sprite" / ROBE
        if not src_robe.is_dir():
            print(f"  skip robe source {src_label}")
            continue
        t0 = time.time()
        n_add = 0
        base = str(src_robe)
        base_len = len(base) + 1
        for root, _dirs, files in os.walk(base):
            rel_root = root[base_len:].replace("\\", "/")
            for fn in files:
                low = fn.lower()
                if not (low.endswith(".spr") or low.endswith(".act")):
                    continue
                rel = f"{rel_root}/{fn}" if rel_root else fn
                rel_l = rel.lower()
                src_path = os.path.join(root, fn)
                for dest_label, dest_root in DESTS.items():
                    if rel_l in dest_existing[dest_label] or rel_l in claimed_by_dest[dest_label]:
                        continue
                    claimed_by_dest[dest_label].add(rel_l)
                    dest_path = str(dest_root / "sprite" / ROBE / Path(rel))
                    jobs.append((src_path, dest_path, dest_label))
                    n_add += 1
        print(f"  source {src_label}: +{n_add} candidates ({time.time()-t0:.1f}s)")
    return jobs


def copy_one(src: str, dst: str) -> tuple[bool, str, str]:
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        return True, "", dst
    except Exception as e:
        return False, f"{src} -> {dst}: {e}", dst


def run_copies(jobs: list[tuple[str, str, str]], title: str) -> dict:
    stats = {k: {"ok": 0, "fail": 0} for k in DESTS}
    errors: list[str] = []
    t0 = time.time()
    total = len(jobs)
    print(f"{title}: {total} files, workers={WORKERS}")
    if total == 0:
        return {"stats": stats, "errors": errors, "total": 0, "sec": 0.0}
    # map dest path -> label
    lab_of = {d: lab for _s, d, lab in jobs}
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(copy_one, s, d) for s, d, _lab in jobs]
        done = 0
        for fut in as_completed(futs):
            ok, err, dst = fut.result()
            lab = lab_of.get(dst, "freero")
            if ok:
                stats[lab]["ok"] += 1
            else:
                stats[lab]["fail"] += 1
                if len(errors) < 40:
                    errors.append(err)
            done += 1
            if done % 5000 == 0 or done == total:
                print(f"  {title} progress {done}/{total}")
    sec = time.time() - t0
    print(f"  {title} finished in {sec:.1f}s")
    return {"stats": stats, "errors": errors, "total": total, "sec": sec}


def backup_and_install_lubs() -> list[str]:
    notes = []
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    tro = GRFF / "TRODATAGRF" / "data" / LUB_REL
    kro = GRFF / "KRODATAGRF" / "data" / LUB_REL
    names = ["accessoryid.lub", "accname.lub", "spriterobeid.lub", "spriterobename.lub"]
    for dest_label, dest_root in DESTS.items():
        dest_di = dest_root / LUB_REL
        dest_di.mkdir(parents=True, exist_ok=True)
        for name in names:
            src = tro / name if (tro / name).exists() else kro / name
            if not src.exists():
                notes.append(f"{dest_label}: NO SOURCE {name}")
                continue
            dests = [dest_di / name]
            if name == "accname.lub":
                dests.append(dest_di / "AccName.lub")
            for dest in dests:
                if dest.exists():
                    bak = Path(str(dest) + f".bak_grff_{stamp}")
                    if not bak.exists():
                        shutil.copy2(dest, bak)
                shutil.copy2(src, dest)
            pack = "TRO" if "trodatagrf" in str(src).lower() else "KRO"
            notes.append(f"{dest_label}: {name} <- {pack} ({src.stat().st_size} bytes)")
    return notes


def main():
    started = datetime.now()
    print("=== grff costume integrate ===")
    print("collect accessory...")
    t0 = time.time()
    acc_jobs = collect_acc_jobs()
    print(f"  accessory jobs: {len(acc_jobs)} ({time.time()-t0:.1f}s)")

    print("collect robe...")
    t0 = time.time()
    robe_jobs = collect_robe_jobs()
    print(f"  robe jobs: {len(robe_jobs)} ({time.time()-t0:.1f}s)")

    acc_res = run_copies(acc_jobs, "ACC")
    robe_res = run_copies(robe_jobs, "ROBE")

    print("install lubs...")
    lub_notes = backup_and_install_lubs()

    elapsed = (datetime.now() - started).total_seconds()
    lines = [
        "# grff 服飾補丁整合報告",
        "",
        f"> 時間：{started.strftime('%Y-%m-%d %H:%M:%S')}（總耗時約 {elapsed:.1f}s）",
        "> 來源：`C:\\Users\\adi\\Desktop\\grff`（順序 TRO0→KRO→TRO）",
        "> 目標：自由仙境 `data`、`D:\\rogrf\\data`、`patch\\data`",
        "> 策略：只補缺的 `.spr`／`.act`；lub 以 TRO 覆蓋（`.bak_grff_*`）",
        "",
        "## 頭飾",
        "",
        f"檔案數：{acc_res['total']}（{acc_res['sec']:.1f}s）",
        "",
        "| 目標 | 成功 | 失敗 |",
        "|------|------|------|",
    ]
    for lab in DESTS:
        st = acc_res["stats"][lab]
        lines.append(f"| {lab} | {st['ok']} | {st['fail']} |")
    lines += [
        "",
        "## 披風",
        "",
        f"檔案數：{robe_res['total']}（{robe_res['sec']:.1f}s）",
        "",
        "| 目標 | 成功 | 失敗 |",
        "|------|------|------|",
    ]
    for lab in DESTS:
        st = robe_res["stats"][lab]
        lines.append(f"| {lab} | {st['ok']} | {st['fail']} |")
    lines += ["", "## lub", ""]
    lines += [f"- {n}" for n in lub_notes]
    errs = acc_res["errors"] + robe_res["errors"]
    lines += ["", "## 錯誤", ""]
    if not errs:
        lines.append("（無）")
    for e in errs[:40]:
        lines.append(f"- {e}")
    lines += [
        "",
        "## 請你做",
        "",
        "1. 關閉 freero 再開",
        "2. 網頁清快取；玩家更新可跑 `發布客戶端更新.bat`",
        "3. `@reloaditemdb`（若尚未）",
        "",
        "工具：`updater/integrate_grff_costumes.py`",
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print("wrote", REPORT)
    print("TOTAL", elapsed, "s")


if __name__ == "__main__":
    main()
