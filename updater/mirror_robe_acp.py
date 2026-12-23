# -*- coding: utf-8 -*-
"""用 Windows MultiByteToWideChar(CP_ACP/950) 鏡像 robe，對齊台版客戶端 CreateFileA。"""
from __future__ import annotations

import ctypes
import shutil
from pathlib import Path

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
MultiByteToWideChar = kernel32.MultiByteToWideChar
MultiByteToWideChar.argtypes = [
    ctypes.c_uint,
    ctypes.c_ulong,
    ctypes.c_char_p,
    ctypes.c_int,
    ctypes.c_wchar_p,
    ctypes.c_int,
]
MultiByteToWideChar.restype = ctypes.c_int

CP_ACP = 0
CP950 = 950

ROBE = "C_First_Guild_Glory"
SRC_ROBE = "·Îºê"  # 로브 latin-1


def mbcs_to_unicode(raw: bytes, codepage: int = CP_ACP) -> str:
    if not raw:
        return ""
    # first get size
    n = MultiByteToWideChar(codepage, 0, raw, len(raw), None, 0)
    if n <= 0:
        raise ctypes.WinError(ctypes.get_last_error())
    buf = ctypes.create_unicode_buffer(n)
    r = MultiByteToWideChar(codepage, 0, raw, len(raw), buf, n)
    if r <= 0:
        raise ctypes.WinError(ctypes.get_last_error())
    return buf.value


def component_to_acp(name: str) -> str:
    try:
        raw = name.encode("latin-1")
    except UnicodeEncodeError:
        return name
    if all(b < 128 for b in raw):
        return name
    return mbcs_to_unicode(raw, CP_ACP)


def mirror_one(sprite_root: Path) -> int:
    src = sprite_root / SRC_ROBE / ROBE
    if not src.is_dir():
        raise SystemExit(f"missing {src}")
    robe_acp = component_to_acp(SRC_ROBE)
    print("robe ACP name:", repr(robe_acp), [hex(ord(c)) for c in robe_acp])
    dst = sprite_root / robe_acp / ROBE
    if dst.exists():
        shutil.rmtree(dst)
    n = 0
    for path in src.rglob("*"):
        rel = path.relative_to(src)
        try:
            parts = [component_to_acp(p) for p in rel.parts]
        except Exception as e:
            print("skip", rel, e)
            continue
        target = dst.joinpath(*parts)
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            n += 1
    # lowercase alias
    dst_l = sprite_root / robe_acp / ROBE.lower()
    if dst_l.resolve() != dst.resolve():
        if dst_l.exists():
            shutil.rmtree(dst_l)
        shutil.copytree(dst, dst_l)
    # verify female HW as client sees it
    female = component_to_acp("¿©")  # 여
    hw_stem = component_to_acp("하이위저드_여".encode("cp949").decode("latin-1"))
    probe = dst / female / (hw_stem + ".act")
    print("probe", probe.exists(), repr(str(probe)))
    return n


def main() -> None:
    # show ACP
    cp = kernel32.GetACP()
    print("GetACP", cp)
    for label, raw in [
        ("로브", "로브".encode("cp949")),
        ("여", "여".encode("cp949")),
        ("남", "남".encode("cp949")),
        ("하이위저드_여", "하이위저드_여".encode("cp949")),
    ]:
        print(label, "->", repr(mbcs_to_unicode(raw, CP_ACP)))

    targets = [
        Path(r"C:\Users\adi\Desktop\自由仙境\data\sprite"),
        Path(r"D:\rogrf\data\sprite"),
        Path(r"C:\xampp\htdocs\patch\data\sprite"),
    ]
    for t in targets:
        n = mirror_one(t)
        print(t, "files", n)
    print("OK")


if __name__ == "__main__":
    main()
