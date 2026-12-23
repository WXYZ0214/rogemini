# -*- coding: utf-8 -*-
"""補齊 C_Giant_White_Rabbit 缺的職業 .spr，並鏡到 CP950 ACP（煎粽）路徑。"""
from __future__ import annotations

import ctypes
import shutil
from pathlib import Path

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
MB = kernel32.MultiByteToWideChar
MB.argtypes = [
    ctypes.c_uint,
    ctypes.c_ulong,
    ctypes.c_char_p,
    ctypes.c_int,
    ctypes.c_wchar_p,
    ctypes.c_int,
]
MB.restype = ctypes.c_int


def mb(raw: bytes, cp: int = 0) -> str:
    n = MB(cp, 0, raw, len(raw), None, 0)
    buf = ctypes.create_unicode_buffer(n)
    MB(cp, 0, raw, len(raw), buf, n)
    return buf.value


def kr(s: str) -> str:
    return s.encode("cp949").decode("latin-1")


def component_to_acp(name: str) -> str:
    try:
        raw = name.encode("latin-1")
    except UnicodeEncodeError:
        return name
    if all(b < 128 for b in raw):
        return name
    return mb(raw, 0)


FREERO = Path(r"C:\Users\adi\Desktop") / "\u81ea\u7531\u4ed9\u5883"
PATCH = Path(r"C:\xampp\htdocs\patch")
ROGRF = Path(r"D:\rogrf")
WEBDATA = Path(r"C:\xampp\htdocs\webdata")

ROBE_KR = kr("\ub85c\ube0c")  # 로브
ROBE_ACP = mb("\ub85c\ube0c".encode("cp949"))
ROBE_NAME = "C_Giant_White_Rabbit"
ROBE_NAME_L = "c_giant_white_rabbit"


def gender_dirs(robe_dir: Path) -> list[Path]:
    if not robe_dir.is_dir():
        return []
    return [p for p in robe_dir.iterdir() if p.is_dir()]


def fill_missing_spr(src_gender: Path, dst_gender: Path) -> tuple[int, int]:
    """用 src 的 .spr 補 dst；若 dst 有 act 無 spr，優先用同名 spr；否則用根目錄共用 spr。"""
    dst_gender.mkdir(parents=True, exist_ok=True)
    copied = 0
    linked_root = 0
    root_spr = dst_gender.parent / f"{ROBE_NAME_L}.spr"
    if not root_spr.exists():
        root_spr = dst_gender.parent / f"{ROBE_NAME}.spr"
    src_root_spr = src_gender.parent / f"{ROBE_NAME_L}.spr"
    if not src_root_spr.exists():
        src_root_spr = src_gender.parent / f"{ROBE_NAME}.spr"

    # 1) copy every spr from src
    same_dir = False
    try:
        same_dir = src_gender.resolve() == dst_gender.resolve()
    except OSError:
        same_dir = False
    if src_gender.is_dir() and not same_dir:
        for spr in src_gender.glob("*.spr"):
            dst = dst_gender / spr.name
            if not dst.exists() or dst.stat().st_size != spr.stat().st_size:
                shutil.copy2(spr, dst)
                copied += 1

    # 2) for acts still without spr, clone root spr
    shared = None
    if src_root_spr.exists():
        shared = src_root_spr.read_bytes()
    elif root_spr.exists():
        shared = root_spr.read_bytes()

    if shared is not None:
        for act in dst_gender.glob("*.act"):
            spr = act.with_suffix(".spr")
            if not spr.exists():
                spr.write_bytes(shared)
                linked_root += 1
            # also ensure matching src-named spr if act name is KR
    return copied, linked_root


def mirror_robe_to_acp(kr_robe: Path, sprite_root: Path) -> int:
    """把 KR 로브/C_Giant_White_Rabbit 鏡到 ACP 煎粽/…（含小寫別名）。"""
    if not kr_robe.is_dir():
        return 0
    n = 0
    for case_name in (ROBE_NAME, ROBE_NAME_L):
        src = kr_robe.parent / case_name if case_name != kr_robe.name else kr_robe
        # prefer exact
        src = sprite_root / ROBE_KR / case_name
        if not src.is_dir():
            continue
        dst = sprite_root / ROBE_ACP / case_name
        if dst.exists():
            shutil.rmtree(dst)
        for path in src.rglob("*"):
            rel = path.relative_to(src)
            parts = [component_to_acp(p) for p in rel.parts]
            target = dst.joinpath(*parts)
            if path.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
                n += 1
        # root files
        for f in src.glob("*"):
            if f.is_file():
                (dst / f.name).write_bytes(f.read_bytes()) if not (dst / f.name).exists() else None
    return n


def sync_tree(src_robe: Path, dst_robe: Path) -> None:
    dst_robe.mkdir(parents=True, exist_ok=True)
    # root files
    for f in src_robe.glob("*"):
        if f.is_file():
            shutil.copy2(f, dst_robe / f.name)
    for g in gender_dirs(src_robe):
        dg = dst_robe / g.name
        dg.mkdir(parents=True, exist_ok=True)
        for f in g.iterdir():
            if f.is_file():
                shutil.copy2(f, dg / f.name)


def verify(sprite_root: Path, label: str) -> None:
    nam_acp = mb("\ub0a8".encode("cp949"))
    nam_kr = kr("\ub0a8")
    priest = "\ud504\ub9ac\uc2a4\ud2b8"
    novice = "\ucd08\ubcf4\uc790"
    print(f"VERIFY {label}")
    for folder, g, tag in ((ROBE_ACP, nam_acp, "ACP"), (ROBE_KR, nam_kr, "KR")):
        base = sprite_root / folder / ROBE_NAME / g
        for j in (priest, novice):
            stem = (mb(j.encode("cp949")) if tag == "ACP" else kr(j)) + "_" + g
            spr = base / (stem + ".spr")
            act = base / (stem + ".act")
            print(
                f"  {tag} {j}: spr={spr.exists()}({spr.stat().st_size if spr.exists() else 0}) "
                f"act={act.exists()}({act.stat().st_size if act.exists() else 0})"
            )
        if base.is_dir():
            sprs = list(base.glob("*.spr"))
            acts = list(base.glob("*.act"))
            missing = sum(1 for a in acts if not a.with_suffix(".spr").exists())
            print(f"  {tag} spr={len(sprs)} act={len(acts)} act_wo_spr={missing}")


def main() -> None:
    print("ROBE_ACP", repr(ROBE_ACP))
    src_kr = ROGRF / "data" / "sprite" / ROBE_KR / ROBE_NAME
    if not src_kr.is_dir():
        src_kr = ROGRF / "data" / "sprite" / ROBE_KR / ROBE_NAME_L
    print("source", src_kr, "exists", src_kr.is_dir())
    if not src_kr.is_dir():
        raise SystemExit("missing rogrf KR white rabbit")

    # Also prefer uppercase name folder; ensure lowercase alias filled from same
    src_l = ROGRF / "data" / "sprite" / ROBE_KR / ROBE_NAME_L
    if src_l.is_dir() and src_kr.name != src_l.name:
        # merge any extra spr from lowercase into src_kr working copy later via fill
        pass

    targets = [
        FREERO / "data" / "sprite",
        PATCH / "data" / "sprite",
        ROGRF / "data" / "sprite",
        WEBDATA / "data" / "sprite",
    ]

    for sprite_root in targets:
        print("\n===", sprite_root)
        if not sprite_root.exists():
            print(" skip missing root")
            continue
        for case_name in (ROBE_NAME, ROBE_NAME_L):
            dst_kr = sprite_root / ROBE_KR / case_name
            # seed from rogrf KR (complete)
            src = ROGRF / "data" / "sprite" / ROBE_KR / case_name
            if not src.is_dir():
                src = src_kr if case_name == ROBE_NAME else (src_l if src_l.is_dir() else src_kr)
            if not src.is_dir():
                print("  no src for", case_name)
                continue
            dst_kr.mkdir(parents=True, exist_ok=True)
            same = src.resolve() == dst_kr.resolve()
            # copy root assets（src==dst 時略過）
            if not same:
                for f in src.glob("*"):
                    if f.is_file():
                        shutil.copy2(f, dst_kr / f.name)
            for g in gender_dirs(src if not same else dst_kr):
                dg = dst_kr / g.name
                c, l = fill_missing_spr(g if not same else dg, dg)
                if not same:
                    for act in g.glob("*.act"):
                        shutil.copy2(act, dg / act.name)
                print(f"  {case_name}/{g.name}: copied_spr={c} filled_from_root={l} total={len(list(dg.glob('*')))}")

        # rebuild ACP mirror from KR
        n = 0
        for case_name in (ROBE_NAME, ROBE_NAME_L):
            src = sprite_root / ROBE_KR / case_name
            if not src.is_dir():
                continue
            dst = sprite_root / ROBE_ACP / case_name
            if dst.exists():
                shutil.rmtree(dst)
            for path in src.rglob("*"):
                rel = path.relative_to(src)
                parts = [component_to_acp(p) for p in rel.parts]
                target = dst.joinpath(*parts)
                if path.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(path, target)
                    n += 1
            # root files at robe dir
            for f in src.iterdir():
                if f.is_file():
                    shutil.copy2(f, dst / f.name)
        print("  ACP mirrored files", n)
        verify(sprite_root, str(sprite_root))

    print("\nDONE")


if __name__ == "__main__":
    main()
