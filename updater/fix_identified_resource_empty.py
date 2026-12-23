# -*- coding: utf-8 -*-
"""Fix empty identifiedResourceName (bug: prior scripts matched unidentified...)."""
import re
import shutil
from datetime import datetime
from pathlib import Path

APPLE = bytes([0xBB, 0xE7, 0xB0, 0xFA]).decode("latin-1")  # 사과
IR_EMPTY = re.compile(r'(?<![A-Za-z])identifiedResourceName(\s*=\s*)""')
IR_ANY = re.compile(r'(?<![A-Za-z])identifiedResourceName\s*=\s*"([^"]*)"')
UR_ANY = re.compile(r'unidentifiedResourceName\s*=\s*"([^"]*)"')
# also fix resource literally 3243 (missing spr) -> apple
IR_3243 = re.compile(r'(?<![A-Za-z])identifiedResourceName(\s*=\s*)"3243"')


def fix_text(t: str) -> tuple[str, dict]:
    stats = {"empty_fixed": 0, "copied_from_unident": 0, "apple_fallback": 0, "fixed_3243": 0}

    # Process per-item blocks so we can copy from unidentified when useful
    parts = []
    matches = list(re.finditer(r"\[(\d+)\]\s*=\s*\{", t))
    if not matches:
        return t, stats

    # Keep preamble
    parts.append(t[: matches[0].start()])

    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(t)
        b = t[start:end]

        ir = IR_ANY.search(b)
        ur = UR_ANY.search(b)
        irv = ir.group(1) if ir else None
        urv = ur.group(1) if ur else None

        if irv == "3243":
            b2, n = IR_3243.subn(rf'identifiedResourceName\1"{APPLE}"', b, count=1)
            if n:
                b = b2
                stats["fixed_3243"] += 1

        ir = IR_ANY.search(b)
        irv = ir.group(1) if ir else None
        if irv == "":
            repl = urv if urv else APPLE
            if urv:
                stats["copied_from_unident"] += 1
            else:
                stats["apple_fallback"] += 1
            b2, n = IR_EMPTY.subn(rf'identifiedResourceName\1"{repl}"', b, count=1)
            if n:
                b = b2
                stats["empty_fixed"] += 1

        parts.append(b)

    return "".join(parts), stats


def verify(t: str) -> dict:
    last = {}
    for m in re.finditer(r"\[(\d+)\]\s*=\s*\{", t):
        iid = int(m.group(1))
        # block until next
        # use same split roughly
        last[iid] = m.start()
    # re-scan with block helper
    empty = []
    still_3243 = []
    sample_1174 = None
    matches = list(re.finditer(r"\[(\d+)\]\s*=\s*\{", t))
    for i, m in enumerate(matches):
        iid = int(m.group(1))
        end = matches[i + 1].start() if i + 1 < len(matches) else len(t)
        b = t[m.start() : end]
        ir = IR_ANY.search(b)
        irv = ir.group(1) if ir else None
        # track last
        if irv == "":
            # will overwrite; keep set of last empties after full pass
            pass
        # store last value
        if not hasattr(verify, "_last"):
            verify._last = {}
        verify._last[iid] = irv
        if iid == 1174:
            sample_1174 = irv
        if iid == 65394:
            verify._65394 = irv

    # clear and rebuild last properly
    last_ir = {}
    for i, m in enumerate(matches):
        iid = int(m.group(1))
        end = matches[i + 1].start() if i + 1 < len(matches) else len(t)
        b = t[m.start() : end]
        ir = IR_ANY.search(b)
        last_ir[iid] = ir.group(1) if ir else None

    empty = [i for i, v in last_ir.items() if v == ""]
    still_3243 = [i for i, v in last_ir.items() if v == "3243"]
    return {
        "empty_last": len(empty),
        "empty_sample": empty[:20],
        "still_3243": still_3243,
        "1174": last_ir.get(1174),
        "1177": last_ir.get(1177),
        "65394": last_ir.get(65394),
        "1174_hex": last_ir.get(1174, "").encode("latin-1").hex() if last_ir.get(1174) else None,
    }


def main():
    paths = [
        Path(r"C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak.lub"),
        Path(r"C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak2.lub"),
    ]
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    for path in paths:
        if not path.exists():
            print("skip missing", path)
            continue
        bak = path.with_suffix(path.suffix + f".backup_fix_ir_{ts}")
        shutil.copy2(path, bak)
        print(f"backup -> {bak.name}")
        raw = path.read_bytes()
        t = raw.decode("latin-1")
        before = verify(t)
        print(f"BEFORE {path.name}:", before)
        new_t, stats = fix_text(t)
        after = verify(new_t)
        print(f"STATS {path.name}:", stats)
        print(f"AFTER {path.name}:", after)
        path.write_bytes(new_t.encode("latin-1"))
        print(f"wrote {path.name} bytes={path.stat().st_size}")


if __name__ == "__main__":
    main()
