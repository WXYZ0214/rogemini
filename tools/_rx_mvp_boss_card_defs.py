# -*- coding: utf-8 -*-
"""Build MVP / Boss card ID sets from merged mob_db + NPC spawn tables.

MVP mob (card source): MvpExp > 0 OR non-empty MvpDrops (mob_db after re+import merge).
MVP card: Type=Card and dropped (Drops or MvpDrops) by at least one MVP mob.

Boss mob (reference list, not menu): exists spawn (mob_id, map) with
  sum(amount) <= 5 AND respawn delay1 in [30min, 3h] (milliseconds).
Boss card: dropped by a Boss mob that is NOT an MVP mob.

Output under backup/rx_keep2_purge_plan_20261215/.
"""
from __future__ import annotations

import copy
import csv
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
PLAN = ROOT / "backup" / "rx_keep2_purge_plan_20261215"
OLD_TRUE = PLAN / "true_mvp_92_ids.txt"
LEGACY = ROOT / "backup" / "rx_npc_king_equipped_20261215" / "true_mvp_92_ids.txt"

BOSS_MIN_MS = 30 * 60 * 1000  # 1_800_000
BOSS_MAX_MS = 3 * 60 * 60 * 1000  # 10_800_000
MAX_DROPS = {"Drops": 10, "MvpDrops": 3}
USE_RENEWAL = True
MOB_DB_REL = "db/re/mob_db.yml" if USE_RENEWAL else "db/pre-re/mob_db.yml"
ITEM_DB_REL = "db/re/item_db.yml" if USE_RENEWAL else "db/pre-re/item_db.yml"
SCRIPTS_MAIN = "npc/re/scripts_main.conf" if USE_RENEWAL else "npc/pre-re/scripts_main.conf"

line_re = re.compile(
    r"^([A-Za-z0-9_@\-.]+)(?:,[^\t]*)?\t(monster|boss_monster|miniboss_monster)\t([^\t]*)\t([^\t\r\n]+)"
)


def load_yaml(path: Path):
    with path.open(encoding="utf-8-sig") as f:
        lines = [l for l in f.read().split("\n") if not l.lstrip().startswith("#")]
    return yaml.safe_load("\n".join(lines)) or {}


def yaml_chain(root: Path, rel: str, seen: set | None = None):
    seen = seen if seen is not None else set()
    path = root / rel.replace("/", "\\")
    if str(path).lower() in seen or not path.is_file():
        return []
    seen.add(str(path).lower())
    doc = load_yaml(path)
    out = [(rel, doc)]
    skip = "prerenewal" if USE_RENEWAL else "renewal"
    for imp in (doc.get("Footer") or {}).get("Imports") or []:
        mode = imp.get("Mode")
        if mode is not None and str(mode).lower() == skip:
            continue
        out += yaml_chain(root, imp["Path"], seen)
    return out


def merge_drops(old, new, maxn):
    slots = [None] * maxn
    for i, d in enumerate(old or []):
        if i < maxn:
            slots[i] = d
    i = next((n for n in range(maxn) if slots[n] is None), maxn)
    for d in new or []:
        d = dict(d)
        if "Index" in d:
            idx = int(d.pop("Index"))
        else:
            idx, i = i, i + 1
        if idx < maxn:
            slots[idx] = d
    return [d for d in slots if d is not None]


def deep_merge(dst, src):
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            deep_merge(dst[k], v)
        else:
            dst[k] = copy.deepcopy(v)


def merge_db(chain, kind):
    db = {}
    for _rel, doc in chain:
        for e in doc.get("Body") or []:
            eid = int(e["Id"])
            cur = db.setdefault(eid, {"Id": eid})
            for k, v in e.items():
                if kind == "mob" and k in MAX_DROPS:
                    cur[k] = merge_drops(cur.get(k), v, MAX_DROPS[k])
                elif isinstance(v, dict) and isinstance(cur.get(k), dict):
                    deep_merge(cur[k], v)
                else:
                    cur[k] = copy.deepcopy(v)
    return db


def strip_comments(t: str) -> str:
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def conf_entries(root: Path, rel: str, seen: set | None = None):
    seen = seen if seen is not None else set()
    p = root / rel.replace("/", "\\")
    if str(p).lower() in seen or not p.is_file():
        return
    seen.add(str(p).lower())
    raw = p.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp950", errors="replace")
    for line in strip_comments(text).splitlines():
        m = re.match(r"\s*(\w+)\s*:\s*(.+?)\s*$", line)
        if not m:
            continue
        k, v = m.group(1).lower(), m.group(2)
        if k == "import":
            yield from conf_entries(root, v, seen)
        else:
            yield k, v


def load_items(chain) -> tuple[dict[str, int], set[int]]:
    """aegis upper -> id, card nameids."""
    by_aegis: dict[str, int] = {}
    cards: set[int] = set()
    for _rel, doc in chain:
        for block in doc.get("Body") or []:
            if not isinstance(block, dict) or "Id" not in block:
                continue
            iid = int(block["Id"])
            ag = (block.get("AegisName") or "").upper()
            if ag:
                by_aegis[ag] = iid
            typ = block.get("Type")
            if typ == "Card":
                cards.add(iid)
    return by_aegis, cards


def is_mvp_mob(m: dict) -> tuple[bool, str]:
    mvp_exp = int(m.get("MvpExp") or 0)
    mvp_drops = m.get("MvpDrops") or []
    if mvp_exp > 0:
        return True, f"MvpExp={mvp_exp}"
    if mvp_drops:
        return True, f"MvpDrops={len(mvp_drops)}"
    return False, ""


def drop_items(m: dict) -> list[str]:
    out = []
    for key in ("Drops", "MvpDrops"):
        for d in m.get(key) or []:
            it = d.get("Item")
            if it:
                out.append(str(it))
    return out


def parse_spawns(root: Path, mob_ids: set[int], by_aegis: dict[str, int]):
    maps_loaded = {v.lower() for _, v in conf_entries(root, "conf/maps_athena.conf") if _ == "map"}
    files: list[str] = []
    for k, v in conf_entries(root, SCRIPTS_MAIN):
        v = v.replace("\\", "/")
        if k == "npc" and v.lower() == "clear":
            files = []
        elif k == "npc" and v.lower() not in {f.lower() for f in files}:
            files.append(v)
        elif k == "delnpc":
            files = [f for f in files if f.lower() != v.lower()]

    # (mid, map) -> [total_num, min_delay1, boss_flag]
    agg: dict[tuple[int, str], list] = {}
    spawn_lines = 0
    for f in files:
        p = root / f.replace("/", "\\")
        if not p.is_file():
            continue
        text = strip_comments(p.read_bytes().decode("latin-1"))
        for line in text.splitlines():
            m = line_re.match(line.strip(" "))
            if not m or m.group(1).lower() not in maps_loaded:
                continue
            w4 = m.group(4).split(",")
            if len(w4) < 2:
                continue
            sprite = w4[0].strip()
            try:
                mid = int(sprite, 0)
            except ValueError:
                mid = by_aegis.get(sprite.upper(), 0)
            try:
                num = int(w4[1])
                d1 = int(w4[2]) if len(w4) > 2 and w4[2].strip() else 5000
            except ValueError:
                continue
            if not mid or mid not in mob_ids or num < 1:
                continue
            spawn_lines += 1
            key = (mid, m.group(1).lower())
            a = agg.setdefault(key, [0, d1, False])
            a[0] += num
            a[1] = min(a[1], d1)
            if m.group(2) == "boss_monster":
                a[2] = True

    boss_mobs: set[int] = set()
    boss_evidence: dict[int, list] = defaultdict(list)
    for (mid, mp), (num, d1, _boss) in agg.items():
        if num <= 5 and BOSS_MIN_MS <= d1 <= BOSS_MAX_MS:
            boss_mobs.add(mid)
            boss_evidence[mid].append({"map": mp, "num": num, "delay1_ms": d1})
    return boss_mobs, boss_evidence, len(files), spawn_lines


def load_id_set(path: Path) -> set[int]:
    if not path.is_file():
        return set()
    raw = path.read_text(encoding="utf-8").strip()
    return {int(x) for x in raw.replace("\n", ",").split(",") if x.strip()}


def main():
    PLAN.mkdir(parents=True, exist_ok=True)
    mob_chain = yaml_chain(ROOT, MOB_DB_REL)
    item_chain = yaml_chain(ROOT, ITEM_DB_REL)
    mobs = merge_db(mob_chain, "mob")
    by_aegis, card_ids = load_items(item_chain)

    # Also merge item_db_etc / import for cards
    etc_chain = yaml_chain(ROOT, "db/re/item_db_etc.yml" if USE_RENEWAL else "db/pre-re/item_db_etc.yml")
    for _r, doc in etc_chain:
        for block in doc.get("Body") or []:
            if not isinstance(block, dict) or "Id" not in block:
                continue
            iid = int(block["Id"])
            ag = (block.get("AegisName") or "").upper()
            if ag:
                by_aegis[ag] = iid
            if block.get("Type") == "Card":
                card_ids.add(iid)
    import_chain = yaml_chain(ROOT, "db/import/item_db.yml")
    for _r, doc in import_chain:
        for block in doc.get("Body") or []:
            if not isinstance(block, dict) or "Id" not in block:
                continue
            iid = int(block["Id"])
            ag = (block.get("AegisName") or "").upper()
            if ag:
                by_aegis[ag] = iid
            if block.get("Type") == "Card":
                card_ids.add(iid)

    mob_ids = set(mobs.keys())
    boss_mobs, boss_evidence, n_files, n_lines = parse_spawns(ROOT, mob_ids, by_aegis)

    mvp_mobs: set[int] = set()
    mvp_mob_reason: dict[int, str] = {}
    card_from_mvp: dict[int, set[int]] = defaultdict(set)
    card_from_boss_only: dict[int, set[int]] = defaultdict(set)

    for mid, m in mobs.items():
        ok, reason = is_mvp_mob(m)
        if ok:
            mvp_mobs.add(mid)
            mvp_mob_reason[mid] = reason
        is_boss_spawn = mid in boss_mobs
        for ag in drop_items(m):
            iid = by_aegis.get(ag.upper())
            if not iid or iid not in card_ids:
                continue
            if ok:
                card_from_mvp[iid].add(mid)
            elif is_boss_spawn:
                card_from_boss_only[iid].add(mid)

    mvp_cards = set(card_from_mvp.keys())
    boss_cards = set(card_from_boss_only.keys()) - mvp_cards
    boss_mobs_non_mvp = boss_mobs - mvp_mobs

    old = load_id_set(OLD_TRUE) or load_id_set(LEGACY)
    added = sorted(mvp_cards - old)
    removed = sorted(old - mvp_cards)
    boss_only_in_old = sorted(old & boss_cards)

    def write_ids(path: Path, ids: set[int]):
        path.write_text(",".join(map(str, sorted(ids))) + "\n", encoding="utf-8")

    write_ids(PLAN / "mvp_by_mob_reward_exp.txt", mvp_cards)
    write_ids(PLAN / "boss_card_by_spawn_rule.txt", boss_cards)
    write_ids(PLAN / "boss_mob_ids_spawn_rule.txt", boss_mobs_non_mvp)

    with (PLAN / "mvp_card_diff_vs_true_mvp_92.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["change", "nameid", "note"])
        for nid in removed:
            note = "boss_only_spawn" if nid in boss_cards else "drop_source_not_mvp_reward_exp"
            w.writerow(["removed", nid, note])
        for nid in added:
            src = sorted(card_from_mvp[nid])
            w.writerow(["added", nid, f"mvp_mobs={src[:5]}"])

    policy = f"""# MVP / Boss 卡邊界（補償選卡用）

產生：`python tools/_rx_mvp_boss_card_defs.py`（{MOB_DB_REL} + import 合併；出沒={SCRIPTS_MAIN}）

## 補償選單口徑（主人定案）

- **可選卡** = 該帳 purge **實刪** nameid ∩ **MVP 卡**（下方定義）
- 選單**不含**純 Boss 卡（除非該卡同時為 MVP 卡）
- 同人先登入鎖、`#FR_RX_N_COMP2` 等邏輯不變

## MVP 魔物（掉落來源）

滿足任一（合併後 `mob_db` 單筆）：

| 條件 | YAML 欄位 |
|---|---|
| MVP 經驗 > 0 | `MvpExp` |
| 有 MVP 道具獎池 | `MvpDrops`（非空） |

**不採用**：僅 `Modes.Mvp` 而無 `MvpExp`／`MvpDrops`（例：部分活動王）。

## MVP 卡

- `item_db` `Type: Card`
- 且被至少一隻 **MVP 魔物** 的 `Drops` 或 `MvpDrops` 引用（AegisName）

## Boss 魔物（參考清單，非選單）

NPC 刷怪列：`地圖\\tx,y\\t(monster|boss_monster|miniboss_monster)\\t...\\tid,num,delay1,delay2`

- **重生 delay1**：毫秒（rAthena 慣例）；實際重生 ≈ `delay1 + rand(0, delay2)`，分類以 **delay1** 為準
- **30 分鐘** = `{BOSS_MIN_MS}` ms；**3 小時** = `{BOSS_MAX_MS}` ms
- 對每個 **(魔物 ID, 地圖)**：加總該圖所有刷怪列的 `num`；若 **≤5** 且 **delay1 ∈ [30分, 3小時]** → 該魔物算 **Boss 重生規則** 一員
- **Boss 魔物集合**：符合上式且 **不是** MVP 魔物

## Boss 卡（參考）

- 卡牌且僅由 **Boss 魔物**（非 MVP）掉落；檔名 `boss_card_by_spawn_rule.txt`

## 本次統計

| 項目 | 數量 |
|---|---:|
| 合併魔物筆數 | {len(mobs)} |
| MVP 魔物 | {len(mvp_mobs)} |
| Boss 魔物（重生規則、非 MVP） | {len(boss_mobs_non_mvp)} |
| MVP 卡 | {len(mvp_cards)} |
| Boss 卡（非 MVP） | {len(boss_cards)} |
| 舊 true_mvp_92 | {len(old)} |
| 新 − 舊（新增卡） | {len(added)} |
| 舊 − 新（剔除卡） | {len(removed)} |
| 舊清單中被剔為純 Boss | {len(boss_only_in_old)} |
| 掃描 spawn 腳本檔 | {n_files} 行有效 {n_lines} |

剔除: {", ".join(map(str, removed)) or "(無)"}
新增: {", ".join(map(str, added)) or "(無)"}
"""
    (PLAN / "mvp_card_policy.md").write_text(policy, encoding="utf-8")

    summary = {
        "mvp_mob_criteria": ["MvpExp>0", "MvpDrops non-empty"],
        "boss_spawn_delay1_ms_range": [BOSS_MIN_MS, BOSS_MAX_MS],
        "boss_spawn_max_per_map": 5,
        "mvp_mobs": len(mvp_mobs),
        "boss_mobs_non_mvp": len(boss_mobs_non_mvp),
        "mvp_cards": len(mvp_cards),
        "boss_cards": len(boss_cards),
        "old_true_mvp_92": len(old),
        "removed_from_old": removed,
        "added_to_new": added,
        "boss_only_removed_from_old": boss_only_in_old,
    }
    (PLAN / "mvp_boss_defs_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())