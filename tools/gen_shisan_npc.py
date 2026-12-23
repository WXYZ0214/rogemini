# -*- coding: utf-8 -*-
"""Emit npc/custom/十三支.txt as CP950 from tools/shisan_npc_src.txt."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "tools" / "shisan_npc_src.txt"
OUT = ROOT / "npc" / "custom" / "十三支.txt"

def main():
    text = SRC.read_text(encoding="utf-8")
    OUT.write_bytes(text.encode("cp950"))
    print("OK", OUT, OUT.stat().st_size)

if __name__ == "__main__":
    main()
