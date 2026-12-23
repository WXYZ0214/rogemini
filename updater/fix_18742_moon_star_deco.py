# -*- coding: utf-8 -*-
"""補齊 18742 Costume Moon and Stars（View 881 / _MOON_STAR_DECO）缺 spr／act。"""
from __future__ import annotations

import ctypes
import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
PATCH = Path(r"C:\xampp\htdocs\patch")
ROGRF = Path(r"D:\rogrf")
WEBDATA = Path(r"C:\xampp\htdocs\webdata")
KRO = Path(r"C:\Users\adi\Desktop\grff\KRODATAGRF\data\sprite")

ACC = "악세사리".encode("cp949").decode("latin-1")
MALE = "남".encode("cp949").decode("latin-1")
FEMALE = "여".encode("cp949").decode("latin-1")

KR_STEM = "_" + "달과별의장식".encode("cp949").decode("latin-1")
# accname.lub 為 "_MOON_STAR_DECO"；勿再寫 _moon_star_deco（NTFS 大小寫不敏感會蓋成錯檔名）
ACC_STEMS = ["_MOON_STAR_DECO", "_881", KR_STEM]

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_MB = _kernel32.MultiByteToWideChar
_MB.argtypes = [
    ctypes.c_uint,
    ctypes.c_ulong,
    ctypes.c_char_p,
    ctypes.c_int,
    ctypes.c_wchar_p,
    ctypes.c_int,
]
_MB.restype = ctypes.c_int


def _mbcs_to_unicode(raw: bytes, codepage: int = 0) -> str:
    n = _MB(codepage, 0, raw, len(raw), None, 0)
    if n <= 0:
        raise ctypes.WinError(ctypes.get_last_error())
    buf = ctypes.create_unicode_buffer(n)
    if _MB(codepage, 0, raw, len(raw), buf, n) <= 0:
        raise ctypes.WinError(ctypes.get_last_error())
    return buf.value


def _component_to_acp(name: str) -> str:
    raw = name.encode("latin-1")
    if all(b < 128 for b in raw):
        return name
    return _mbcs_to_unicode(raw, 0)


ACC_ACP = _component_to_acp(ACC)
MALE_ACP = _component_to_acp(MALE)
FEMALE_ACP = _component_to_acp(FEMALE)


def _remove_legacy_lowercase_stem(sprite_root: Path) -> None:
    """移除舊版 _moon_star_deco 檔名（與 _MOON_STAR_DECO 在 Windows 上為同一 inode）。"""
    legacy = "_moon_star_deco"
    for acc_folder in (ACC, ACC_ACP):
        base = sprite_root / acc_folder
        if not base.is_dir():
            continue
        for gender_dir in base.iterdir():
            if not gender_dir.is_dir():
                continue
            for ext in (".spr", ".act"):
                p = gender_dir / f"{gender_dir.name}{legacy}{ext}"
                if p.is_file():
                    p.unlink()


def deploy_root(sprite_root: Path) -> list[Path]:
    written: list[Path] = []
    _remove_legacy_lowercase_stem(sprite_root)
    kro_acc = KRO / ACC
    for gender, gender_acp in ((MALE, MALE_ACP), (FEMALE, FEMALE_ACP)):
        src_spr = kro_acc / gender / f"{gender}{KR_STEM}.spr"
        src_act = kro_acc / gender / f"{gender}{KR_STEM}.act"
        if not src_spr.is_file() or not src_act.is_file():
            raise FileNotFoundError((src_spr, src_act))
        spr_b = src_spr.read_bytes()
        act_b = src_act.read_bytes()
        for stem in ACC_STEMS:
            for acc_folder, g in ((ACC, gender), (ACC_ACP, gender_acp)):
                d = sprite_root / acc_folder / g
                d.mkdir(parents=True, exist_ok=True)
                for ext, blob in ((".spr", spr_b), (".act", act_b)):
                    p = d / f"{g}{stem}{ext}"
                    p.write_bytes(blob)
                    written.append(p)
    return written


def main() -> None:
    targets = [
        FREERO / "data" / "sprite",
        PATCH / "data" / "sprite",
        ROGRF / "data" / "sprite",
        WEBDATA / "data" / "sprite",
    ]
    total = 0
    for t in targets:
        files = deploy_root(t)
        total += len(files)
        print("deployed", t, "files", len(files))
    print("total bytes written entries", total)


if __name__ == "__main__":
    main()
