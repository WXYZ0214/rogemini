# -*- coding: utf-8 -*-
"""Rebuild C_Giant_White_Rabbit job .spr from official root spr (KRO md5)."""
from __future__ import annotations
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import ctypes
import hashlib
import shutil
from pathlib import Path

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
MB = kernel32.MultiByteToWideChar
MB.argtypes = [ctypes.c_uint, ctypes.c_ulong, ctypes.c_char_p, ctypes.c_int, ctypes.c_wchar_p, ctypes.c_int]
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

def md5b(b: bytes) -> str:
    return hashlib.md5(b).hexdigest()

FREERO = Path(r"C:\Users\adi\Desktop") / "\u81ea\u7531\u4ed9\u5883"
PATCH = Path(r"C:\xampp\htdocs\patch")
ROGRF = Path(r"D:\rogrf")
WEBDATA = Path(r"C:\xampp\htdocs\webdata")
KRO = Path(r"C:\Users\adi\Desktop\grff\KRODATAGRF")

ROBE_KR = kr("\ub85c\ube0c")
ROBE_ACP = mb("\ub85c\ube0c".encode("cp949"))
ROBE_NAME = "C_Giant_White_Rabbit"
ROBE_NAME_L = "c_giant_white_rabbit"

# Prefer KRO root spr
kro_root = KRO / "data" / "sprite" / ROBE_KR / ROBE_NAME / f"{ROBE_NAME_L}.spr"
if not kro_root.exists():
    kro_root = KRO / "data" / "sprite" / ROBE_KR / ROBE_NAME / f"{ROBE_NAME}.spr"
shared = kro_root.read_bytes()
print("KRO root", kro_root, "size", len(shared), "md5", md5b(shared))

targets = [
    FREERO / "data" / "sprite",
    PATCH / "data" / "sprite",
    ROGRF / "data" / "sprite",
    WEBDATA / "data" / "sprite",
]

def rebuild_kr(sprite_root: Path) -> tuple[int, int]:
    replaced = 0
    acts_filled = 0
    for case_name in (ROBE_NAME, ROBE_NAME_L):
        robe = sprite_root / ROBE_KR / case_name
        if not robe.is_dir():
            continue
        # ensure root spr is KRO
        for rn in (f"{ROBE_NAME_L}.spr", f"{ROBE_NAME}.spr"):
            rp = robe / rn
            rp.write_bytes(shared)
        # doram root if present keep shape but same pixels
        doram = robe / f"{ROBE_NAME_L}_doram.spr"
        if doram.exists() or True:
            # write doram alias too if act implies
            (robe / f"{ROBE_NAME_L}_doram.spr").write_bytes(shared)
        for g in [p for p in robe.iterdir() if p.is_dir()]:
            for act in g.glob("*.act"):
                spr = act.with_suffix(".spr")
                before = spr.read_bytes() if spr.exists() else None
                spr.write_bytes(shared)
                if before != shared:
                    replaced += 1
                else:
                    replaced += 0
                acts_filled += 1
            # also rewrite any orphan spr
            for spr in g.glob("*.spr"):
                if spr.read_bytes() != shared:
                    spr.write_bytes(shared)
                    replaced += 1
    return replaced, acts_filled

def mirror_acp(sprite_root: Path) -> int:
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
        for f in src.iterdir():
            if f.is_file():
                shutil.copy2(f, dst / f.name)
    return n

def verify(sprite_root: Path) -> None:
    nam = kr("\ub0a8")
    priest = kr("\ud504\ub9ac\uc2a4\ud2b8") + "_" + nam
    robe = sprite_root / ROBE_KR / ROBE_NAME / nam
    sp = robe / (priest + ".spr")
    print(" verify priest", sp.exists(), md5b(sp.read_bytes()) if sp.exists() else None, "expect", md5b(shared))
    # count mismatch
    bad = 0
    total = 0
    for g in (sprite_root / ROBE_KR / ROBE_NAME).iterdir():
        if not g.is_dir():
            continue
        for spr in g.glob("*.spr"):
            total += 1
            if spr.read_bytes() != shared:
                bad += 1
    print(" verify job spr total", total, "bad", bad)

for root in targets:
    print("\n===", root)
    if not root.exists():
        print(" skip")
        continue
    r, a = rebuild_kr(root)
    print(" replaced/wrote", r, "acts_seen", a)
    n = mirror_acp(root)
    print(" acp files", n)
    verify(root)

print("\nDONE")