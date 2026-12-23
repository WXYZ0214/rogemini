# -*- coding: utf-8 -*-
"""Align client SkillInfoList / SkillDescript with Pre-Re skill_tree + known RENEWAL-only effects.
Latin1 1:1 bytes; never decode whole file as Big5."""
from __future__ import annotations

import re
import shutil
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import yaml

PANDAS = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
CLIENT_DIR = Path(r"C:\Users\adi\Desktop\自由仙境\data\luafiles514\lua files\skillinfoz")
INFO = CLIENT_DIR / "SkillInfoList.lub"
DESC = CLIENT_DIR / "SkillDescript.lub"
TREE_PRE = PANDAS / "db" / "pre-re" / "skill_tree.yml"
REPORT = PANDAS / "updater" / "_skill_prere_fix_report.txt"

# Preferred home job for flat NeedSkillList (skill name prefix -> Job)
PREFIX_JOB = {
    "NV": "Novice",
    "SM": "Swordman",
    "MG": "Mage",
    "AL": "Acolyte",
    "AC": "Archer",
    "MC": "Merchant",
    "TF": "Thief",
    "KN": "Knight",
    "PR": "Priest",
    "WZ": "Wizard",
    "BS": "Blacksmith",
    "HT": "Hunter",
    "AS": "Assassin",
    "RG": "Rogue",
    "CR": "Crusader",  # Creator CR_* handled specially
    "MO": "Monk",
    "SA": "Sage",
    "AM": "Alchemist",
    "BA": "Bard",
    "DC": "Dancer",
    "BD": "Bard",
    "LK": "Lord_Knight",
    "HP": "High_Priest",
    "HW": "High_Wizard",
    "WS": "Whitesmith",
    "SN": "Sniper",
    "ASC": "Assassin_Cross",
    "ST": "Stalker",
    "PA": "Paladin",
    "CH": "Champion",
    "PF": "Professor",
    "CG": "Clown",
    "TK": "Taekwon",
    "SG": "Star_Gladiator",
    "SL": "Soul_Linker",
    "GS": "Gunslinger",
    "NJ": "Ninja",
    "ALL": "Priest",  # ALL_RESURRECTION
}

CREATOR_SKILLS = {
    "CR_FULLPROTECTION",
    "CR_ACIDDEMONSTRATION",
    "CR_SLIMPITCHER",
    "CR_ALCHEMY",
    "CR_SYNTHESISPOTION",
}

# JOBID used in NeedSkillList job tables (client)
JOB_TO_JOBID = {
    "Bard": "JT_BARD",
    "Dancer": "JT_DANCER",
    "Clown": "JT_CLOWN",
    "Gypsy": "JT_GYPSY",
    "Crusader": "JT_CRUSADER",
    "Rogue": "JT_ROGUE",
    "Hunter": "JT_HUNTER",
    "Archer": "JT_ARCHER",
    "Acolyte": "JT_ACOLYTE",
    "Priest": "JT_PRIEST",
    "Mage": "JT_MAGE",
    "Wizard": "JT_WIZARD",
    "Sage": "JT_SAGE",
}


def latin1_read(path: Path) -> str:
    return path.read_bytes().decode("latin-1")


def latin1_write(path: Path, text: str) -> None:
    path.write_bytes(text.encode("latin-1"))


def big5_latin1(s: str) -> str:
    """UTF-8 Chinese -> Latin1 string whose bytes are Big5."""
    return s.encode("cp950").decode("latin-1")


def collect_tree(path: Path) -> dict[str, list[dict]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    skills: dict[str, list[dict]] = defaultdict(list)
    for job in data["Body"]:
        jn = job["Job"]
        for sk in job.get("Tree") or []:
            if sk.get("Exclude"):
                continue
            name = sk["Name"]
            req = [(r["Name"], int(r["Level"])) for r in (sk.get("Requires") or [])]
            skills[name].append(
                {
                    "Job": jn,
                    "MaxLevel": int(sk["MaxLevel"]),
                    "Requires": req,
                    "ReqSet": frozenset(req),
                }
            )
    return skills


def split_skid_sections(text: str) -> list[tuple[str | None, str]]:
    """Return [(skid_or_None, chunk)] preserving order. First chunk may be preamble."""
    parts = re.split(r"(\[SKID\.[A-Z0-9_]+\])", text)
    out: list[tuple[str | None, str]] = []
    i = 0
    if parts and not parts[0].startswith("[SKID."):
        out.append((None, parts[0]))
        i = 1
    while i < len(parts):
        marker = parts[i]
        body = parts[i + 1] if i + 1 < len(parts) else ""
        m = re.match(r"\[SKID\.([A-Z0-9_]+)\]", marker)
        out.append((m.group(1) if m else None, marker + body))
        i += 2
    return out


def extract_brace_block(s: str, open_idx: int) -> tuple[str, int]:
    """From index of '{', return (content_including_braces, end_index_after). ASCII-safe for NeedSkillList."""
    assert s[open_idx] == "{"
    depth = 0
    i = open_idx
    while i < len(s):
        c = s[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return s[open_idx : i + 1], i + 1
        i += 1
    raise ValueError("unclosed brace")


def parse_flat_needs(block: str) -> list[tuple[str, int]] | None:
    """Parse _NeedSkillList = { { SKID.X, n }, ... }. Return None if job-keyed or absent."""
    m = re.search(r"(_NeedSkillList)\s*=\s*\{", block)
    if not m:
        # job-keyed uses NeedSkillList without underscore often
        m2 = re.search(r"(?<![_A-Za-z])NeedSkillList\s*=\s*\{", block)
        if not m2:
            return []
        start = m2.end() - 1
        content, _ = extract_brace_block(block, start)
        if "JOBID." in content:
            return None  # job-keyed
        needs = [(a, int(b)) for a, b in re.findall(r"SKID\.([A-Z0-9_]+)\s*,\s*(\d+)", content)]
        return needs
    start = m.end() - 1
    content, _ = extract_brace_block(block, start)
    needs = [(a, int(b)) for a, b in re.findall(r"SKID\.([A-Z0-9_]+)\s*,\s*(\d+)", content)]
    return needs


def parse_job_needs(block: str) -> dict[str, list[tuple[str, int]]] | None:
    m = re.search(r"(?<![_A-Za-z])NeedSkillList\s*=\s*\{", block)
    if not m:
        return None
    start = m.end() - 1
    content, _ = extract_brace_block(block, start)
    if "JOBID." not in content:
        return None
    result: dict[str, list[tuple[str, int]]] = {}
    for jm in re.finditer(
        r"\[JOBID\.(JT_[A-Z0-9_]+)\]\s*=\s*\{([^}]*)\}", content
    ):
        jid = jm.group(1)
        needs = [(a, int(b)) for a, b in re.findall(r"SKID\.([A-Z0-9_]+)\s*,\s*(\d+)", jm.group(2))]
        result[jid] = needs
    return result


def format_flat_needs(needs: list[tuple[str, int]], indent: str = "\t\t") -> str:
    if not needs:
        return f"{indent}_NeedSkillList = {{\n{indent}}}"
    lines = [f"{indent}_NeedSkillList = {{"]
    for name, lv in needs:
        lines.append(f"{indent}\t{{ SKID.{name}, {lv} }},")
    # remove trailing comma style like original (keep commas)
    lines[-1] = lines[-1].rstrip(",")
    lines.append(f"{indent}}}")
    return "\n".join(lines)


def pick_canonical(name: str, variants: list[dict]) -> dict:
    """Pick one pre-re variant for flat NeedSkillList."""
    if name in CREATOR_SKILLS:
        for v in variants:
            if v["Job"] == "Creator":
                return v
    pref = None
    # multi-part prefixes first
    for p in ("ASC", "ALL"):
        if name.startswith(p + "_"):
            pref = PREFIX_JOB.get(p)
            break
    if pref is None:
        pref = PREFIX_JOB.get(name.split("_", 1)[0])

    # prefer preferred job
    if pref:
        for v in variants:
            if v["Job"] == pref:
                return v
    # skip baby / supernovice when alternatives exist
    filtered = [
        v
        for v in variants
        if not v["Job"].startswith("Baby")
        and v["Job"] not in ("Supernovice", "Super_Baby", "Super_Novice")
    ]
    pool = filtered or variants
    # for CG dual, prefer Clown
    for v in pool:
        if v["Job"] == "Clown":
            return v
    # prefer entry with most requires (more complete tree info)
    return max(pool, key=lambda v: (len(v["Requires"]), v["MaxLevel"]))


def needs_match_any(client_needs: list[tuple[str, int]], variants: list[dict]) -> bool:
    cs = frozenset(client_needs)
    return any(v["ReqSet"] == cs for v in variants)


def replace_flat_needskilllist(block: str, needs: list[tuple[str, int]]) -> str:
    """Replace _NeedSkillList or flat NeedSkillList; insert before closing if missing."""
    new_list = format_flat_needs(needs)

    m = re.search(r"_NeedSkillList\s*=\s*\{", block)
    if m:
        content, end = extract_brace_block(block, m.end() - 1)
        # keep key name _NeedSkillList
        return block[: m.start()] + new_list + block[end:]

    m = re.search(r"(?<![_A-Za-z])NeedSkillList\s*=\s*\{", block)
    if m:
        content, end = extract_brace_block(block, m.end() - 1)
        if "JOBID." in content:
            return block  # don't touch job-keyed here
        return block[: m.start()] + new_list + block[end:]

    # insert before final `},` or `}` of this skill table
    # block starts with [SKID.X] = { ... }
    # find last occurrence of pattern ending the table - insert before last `\n\t}`
    insert = ",\n" + new_list
    # Prefer insert after AttackRange line
    am = re.search(r"AttackRange\s*=\s*\{[^}]*\}", block)
    if am:
        pos = am.end()
        return block[:pos] + insert + block[pos:]
    # else before trailing close of outer table: last `\n\t}` before end
    idx = block.rfind("\n\t}")
    if idx >= 0:
        return block[:idx] + insert + block[idx:]
    return block


def fix_maxlv(block: str, maxlv: int) -> str:
    m = re.search(r"MaxLv\s*=\s*\d+", block)
    if m:
        return block[: m.start()] + f"MaxLv = {maxlv}" + block[m.end() :]
    return block


def fix_skillinfolist(text: str, tree: dict[str, list[dict]]) -> tuple[str, list[str]]:
    sections = split_skid_sections(text)
    log: list[str] = []
    out_parts: list[str] = []
    fixed = 0

    for skid, chunk in sections:
        if skid is None or skid not in tree:
            out_parts.append(chunk)
            continue

        variants = tree[skid]
        block = chunk
        changed = False

        # MaxLv
        mm = re.search(r"MaxLv\s*=\s*(\d+)", block)
        canon = pick_canonical(skid, variants)
        if mm and int(mm.group(1)) != canon["MaxLevel"]:
            # only fix if no variant matches current max
            if not any(v["MaxLevel"] == int(mm.group(1)) for v in variants):
                block = fix_maxlv(block, canon["MaxLevel"])
                changed = True
                log.append(f"MaxLv {skid}: {mm.group(1)} -> {canon['MaxLevel']}")

        job_needs = parse_job_needs(block)
        if job_needs is not None:
            # For job-keyed: ensure each JOBID matches corresponding pre-re job if present
            # Map JT_X -> Job name roughly
            jid_to_job = {v: k for k, v in JOB_TO_JOBID.items()}
            new_job_needs = dict(job_needs)
            job_changed = False
            for jid, needs in job_needs.items():
                jobname = jid_to_job.get(jid)
                if not jobname:
                    continue
                match_v = [v for v in variants if v["Job"] == jobname]
                if not match_v:
                    continue
                want = match_v[0]["Requires"]
                if frozenset(needs) != frozenset(want):
                    new_job_needs[jid] = want
                    job_changed = True
                    log.append(f"NeedSkillList(job) {skid}/{jid}: {needs} -> {want}")
            if job_changed:
                # rebuild NeedSkillList job table
                m = re.search(r"(?<![_A-Za-z])NeedSkillList\s*=\s*\{", block)
                assert m
                _, end = extract_brace_block(block, m.end() - 1)
                lines = ["NeedSkillList = {"]
                for jid, needs in new_job_needs.items():
                    lines.append(f"\t\t\t[JOBID.{jid}] = {{")
                    for n, lv in needs:
                        lines.append(f"\t\t\t\t{{ SKID.{n}, {lv} }},")
                    if needs:
                        lines[-1] = lines[-1].rstrip(",")
                    lines.append("\t\t\t},")
                lines[-1] = lines[-1].rstrip(",")
                lines.append("\t\t}")
                rebuilt = "\n".join(lines)
                block = block[: m.start()] + rebuilt + block[end:]
                changed = True
            out_parts.append(block)
            if changed:
                fixed += 1
            continue

        flat = parse_flat_needs(block)
        if flat is None:
            out_parts.append(block)
            continue

        # Dual-class skills that should be job-keyed (CG / BD shared)
        dual_jobs = [v for v in variants if v["Job"] in ("Clown", "Gypsy", "Bard", "Dancer")]
        if skid.startswith("CG_") and len({v["Job"] for v in dual_jobs}) >= 2:
            # build job-keyed from Clown + Gypsy
            clown = next((v for v in variants if v["Job"] == "Clown"), None)
            gypsy = next((v for v in variants if v["Job"] == "Gypsy"), None)
            if clown and gypsy:
                want_sets = {frozenset(clown["Requires"]), frozenset(gypsy["Requires"])}
                if frozenset(flat) not in want_sets or len(flat) < max(len(clown["Requires"]), len(gypsy["Requires"])):
                    lines = [
                        "NeedSkillList = {",
                        "\t\t\t[JOBID.JT_CLOWN] = {",
                    ]
                    for n, lv in clown["Requires"]:
                        lines.append(f"\t\t\t\t{{ SKID.{n}, {lv} }},")
                    if clown["Requires"]:
                        lines[-1] = lines[-1].rstrip(",")
                    lines += [
                        "\t\t\t},",
                        "\t\t\t[JOBID.JT_GYPSY] = {",
                    ]
                    for n, lv in gypsy["Requires"]:
                        lines.append(f"\t\t\t\t{{ SKID.{n}, {lv} }},")
                    if gypsy["Requires"]:
                        lines[-1] = lines[-1].rstrip(",")
                    lines += ["\t\t\t}", "\t\t}"]
                    rebuilt = "\n".join(lines)
                    # remove old flat list if any
                    m = re.search(r"_NeedSkillList\s*=\s*\{", block)
                    if m:
                        _, end = extract_brace_block(block, m.end() - 1)
                        block = block[: m.start()] + rebuilt + block[end:]
                    else:
                        m2 = re.search(r"(?<![_A-Za-z])NeedSkillList\s*=\s*\{", block)
                        if m2:
                            _, end = extract_brace_block(block, m2.end() - 1)
                            block = block[: m2.start()] + rebuilt + block[end:]
                        else:
                            am = re.search(r"AttackRange\s*=\s*\{[^}]*\}", block)
                            if am:
                                block = block[: am.end()] + ",\n\t\t" + rebuilt + block[am.end() :]
                    log.append(f"NeedSkillList {skid}: flat {flat} -> Clown/Gypsy job table")
                    changed = True
                    out_parts.append(block)
                    if changed:
                        fixed += 1
                    continue

        if needs_match_any(flat, variants):
            out_parts.append(block)
            continue

        want = canon["Requires"]
        # Special: if empty requires and client has empty, ok
        if frozenset(flat) == frozenset(want):
            out_parts.append(block)
            continue

        # Don't strip client empty when skill has no requires
        if not want and not flat:
            out_parts.append(block)
            continue

        # If client empty and want empty - ok; if want non-empty, set
        old = flat
        block = replace_flat_needskilllist(block, want)
        log.append(f"NeedSkillList {skid}: {old} -> {want} (via {canon['Job']})")
        changed = True
        fixed += 1
        out_parts.append(block)

    return "".join(out_parts), log


def extract_skillname_map(info_text: str) -> dict[str, str]:
    """SKID -> SkillName latin1 string (Big5 bytes)."""
    names: dict[str, str] = {}
    for skid, chunk in split_skid_sections(info_text):
        if not skid:
            continue
        # SkillName = "...."  — find by ASCII key then read until next ASCII pattern
        m = re.search(r'SkillName\s*=\s*"', chunk)
        if not m:
            continue
        start = m.end()
        # read until we hit '",' or '"\n' that ends string — but Big5 may contain 0x22.
        # Heuristic: SkillName is followed by MaxLv or SpAmount or NeedSkillList or }
        # Find next structural ASCII field
        rest = chunk[start:]
        end_m = re.search(
            r'"\s*,\s*\r?\n\s*(MaxLv|SpAmount|bSeperateLv|AttackRange|_NeedSkillList|NeedSkillList|SkillScale)\s*=',
            rest,
        )
        if not end_m:
            # truncated / broken entry
            continue
        names[skid] = rest[: end_m.start()]
    return names


def strip_skillname_paren(name_l1: str) -> str:
    """Remove trailing (English) from SkillName for 習得條件 display."""
    # operate on latin1; English paren is ASCII
    m = re.search(r"\s*\([A-Za-z0-9 '\-/]+\)$", name_l1)
    if m:
        return name_l1[: m.start()]
    return name_l1


def build_prereq_line(needs: list[tuple[str, int]], namemap: dict[str, str]) -> str | None:
    if not needs:
        return None
    parts = []
    for sk, lv in needs:
        sn = namemap.get(sk)
        if not sn:
            return None
        sn = strip_skillname_paren(sn)
        parts.append(f"{sn} {lv}")
    # 「習得條件 : A、B、C」
    joined = big5_latin1("、").join(parts)
    prefix = big5_latin1("^777777習得條件 : ")
    suffix = "^000000"
    return prefix + joined + suffix


def fix_descript_prereq(desc_text: str, info_text: str, tree: dict, info_log_skills: set[str]) -> tuple[str, list[str]]:
    namemap = extract_skillname_map(info_text)
    sections = split_skid_sections(desc_text)
    log: list[str] = []
    out: list[str] = []

    for skid, chunk in sections:
        if skid is None or skid not in tree:
            out.append(chunk)
            continue
        if skid not in info_log_skills and skid not in (
            "CR_SPEARQUICKEN",
            "KN_TWOHANDQUICKEN",
        ):
            # still may need effect fixes below handled separately
            pass

        variants = tree[skid]
        canon = pick_canonical(skid, variants)
        needs = canon["Requires"]
        line = build_prereq_line(needs, namemap)

        # Update 習得條件 line if present and we have a built line
        # Pattern: string containing Big5 習得條件
        marker = big5_latin1("習得條件")
        if line and marker in chunk:
            # replace the whole quoted string that contains 習得條件
            # find `"^777777` + 習得條件 ... `",`
            idx = chunk.find(marker)
            # walk back to opening quote
            q0 = chunk.rfind('"', 0, idx)
            q1 = chunk.find('"', idx)
            if q0 >= 0 and q1 > q0:
                old = chunk[q0 + 1 : q1]
                # only replace if skill was in fix set OR numbers differ
                chunk2 = chunk[: q0 + 1] + line + chunk[q1:]
                if chunk2 != chunk:
                    log.append(f"Descript prereq {skid}")
                    chunk = chunk2
        out.append(chunk)

    return "".join(out), log


def fix_spearquicken_descript(text: str) -> tuple[str, bool]:
    sections = split_skid_sections(text)
    out = []
    changed = False
    for skid, chunk in sections:
        if skid != "CR_SPEARQUICKEN":
            out.append(chunk)
            continue
        # Rebuild effect body (Big5 via helper)
        new_body = [
            "[SKID.CR_SPEARQUICKEN] = {",
            '\t\t"' + big5_latin1("長矛加速術") + '(Spear Quicken)",',
            '\t\t"MAX Lv : 10",',
            '\t\t"' + big5_latin1("^777777習得條件 : 長矛使用熟練度 10") + '^000000",',
            '\t\t"' + big5_latin1("系列 : ") + '^993300' + big5_latin1("主動") + '^000000",',
            '\t\t"' + big5_latin1("類型 : ") + '^777777' + big5_latin1("輔助") + '^000000",',
            '\t\t"' + big5_latin1("對像 : ") + '^777777' + big5_latin1("自己") + '^000000",',
            '\t\t"' + big5_latin1("內容 : ") + '^777777' + big5_latin1("裝備矛系列武器後可使用。") + '",',
            '\t\t"' + big5_latin1("使用時增加攻擊速度（雙持矛亦可）。") + '",',
            '\t\t"' + big5_latin1("依技能等級增加持續時間。") + '",',
            '\t\t"' + big5_latin1("卸除矛或換成其他系列武器時，就會解除效果。") + '^000000",',
            '\t\t"^ffffff_^000000",',
        ]
        for lv, sec in enumerate([30, 60, 90, 120, 150, 180, 210, 240, 270, 300], 1):
            new_body.append(
                f'\t\t"[Lv {lv}] : ^777777'
                + big5_latin1(f"持續時間: {sec}秒")
                + '^000000",'
            )
        new_body.append("\t},")
        # preserve trailing whitespace after block like original `\n\t`
        trail = ""
        if chunk.rstrip().endswith("},") or "}," in chunk:
            # keep newline after
            if chunk.endswith("\n"):
                trail = "\n"
            elif chunk.endswith("\r\n"):
                trail = "\r\n"
            else:
                # original sample had `\n\t`
                mtrail = re.search(r"\}\s*,\s*(\r?\n\t?)$", chunk)
                trail = mtrail.group(1) if mtrail else "\n\t"
        new_chunk = "\n".join(new_body) + trail
        if new_chunk != chunk:
            changed = True
        out.append(new_chunk)
    return "".join(out), changed


def fix_twohandquicken_descript(text: str) -> tuple[str, bool]:
    sections = split_skid_sections(text)
    out = []
    changed = False
    for skid, chunk in sections:
        if skid != "KN_TWOHANDQUICKEN":
            out.append(chunk)
            continue
        new_body = [
            "[SKID.KN_TWOHANDQUICKEN] = {",
            '\t\t"' + big5_latin1("雙手劍攻擊速度增加") + '(Two Hand Quicken)",',
            '\t\t"MAX Lv : 10",',
            '\t\t"' + big5_latin1("^777777習得條件 : 雙手劍使用熟練度 1") + '^000000",',
            '\t\t"' + big5_latin1("系列 : ") + '^993300' + big5_latin1("主動") + '^000000",',
            '\t\t"' + big5_latin1("類型 : ") + '^777777' + big5_latin1("增益") + '^000000",',
            '\t\t"' + big5_latin1("對像 : ") + '^777777' + big5_latin1("自己") + '^000000",',
            '\t\t"' + big5_latin1("內容 : ") + '^777777' + big5_latin1("雙手劍系列專屬技能。") + '",',
            '\t\t"' + big5_latin1("在一定時間內提升攻擊速度，如果換成雙手劍以外的武器或卸除裝備時，就會解除效果。") + '",',
            '\t\t"' + big5_latin1("也會被泥沼地、緩速術技能解除效果。") + '^000000",',
            '\t\t"^ffffff_^000000",',
        ]
        for lv, sec in enumerate([30, 60, 90, 120, 150, 180, 210, 240, 270, 300], 1):
            new_body.append(
                f'\t\t"[Lv {lv}] : ^777777'
                + big5_latin1(f"持續時間: {sec}秒")
                + '^000000",'
            )
        new_body.append("\t},")
        mtrail = re.search(r"\}\s*,\s*(\r?\n\t?)$", chunk)
        trail = mtrail.group(1) if mtrail else "\n\t"
        new_chunk = "\n".join(new_body) + trail
        if new_chunk != chunk:
            changed = True
        out.append(new_chunk)
    return "".join(out), changed


def main() -> None:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for p in (INFO, DESC):
        bak = p.with_suffix(p.suffix + f".bak_{stamp}")
        shutil.copy2(p, bak)
        print("backup", bak)

    tree = collect_tree(TREE_PRE)
    info_text = latin1_read(INFO)
    new_info, info_log = fix_skillinfolist(info_text, tree)
    latin1_write(INFO, new_info)
    print(f"SkillInfoList fixes: {len(info_log)}")

    # Re-read info for namemap after fixes
    info_text2 = latin1_read(INFO)
    fixed_skills = set()
    for line in info_log:
        m = re.search(r"(?:NeedSkillList|MaxLv)(?:\(job\))? ([A-Z0-9_]+)", line)
        if m:
            fixed_skills.add(m.group(1))

    desc = latin1_read(DESC)
    desc, ch1 = fix_spearquicken_descript(desc)
    desc, ch2 = fix_twohandquicken_descript(desc)
    # Update prereq lines for skills whose NeedSkillList changed
    desc2, desc_log = fix_descript_prereq(desc, info_text2, tree, fixed_skills)
    # Also always refresh prereq for all pre-re skills that have 習得條件 and mismatch
    # (broader pass): re-run with all tree skills
    desc2, desc_log2 = fix_descript_prereq(desc2, info_text2, tree, set(tree.keys()))
    latin1_write(DESC, desc2)

    report_lines = [
        f"time={stamp}",
        f"SkillInfoList changes={len(info_log)}",
        *info_log,
        "",
        f"CR_SPEARQUICKEN rebuilt={ch1}",
        f"KN_TWOHANDQUICKEN rebuilt={ch2}",
        f"Descript prereq updates={len(desc_log2)}",
        *desc_log2[:200],
        ("..." if len(desc_log2) > 200 else ""),
    ]
    REPORT.write_text("\n".join(report_lines), encoding="utf-8")
    print("report", REPORT)
    print("spear", ch1, "twohand", ch2, "desc_prereq", len(desc_log2))


if __name__ == "__main__":
    main()
