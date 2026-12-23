# -*- coding: utf-8 -*-
"""Name Graphify communities from dominant source files, locally, no LLM.

Writes graphify-out/.graphify_labels.json (+ .sig), updates community_name
in graph.json, and patches GRAPH_REPORT.md. Then run:
  graphify export html --graph ... --labels ...
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HINTS = {
    "skill.cpp": "技能",
    "skill.hpp": "技能",
    "battle.cpp": "戰鬥計算",
    "battle.hpp": "戰鬥計算",
    "pc.cpp": "角色",
    "pc.hpp": "角色",
    "mob.cpp": "魔物",
    "mob.hpp": "魔物",
    "npc.cpp": "NPC",
    "npc.hpp": "NPC",
    "script.cpp": "腳本引擎",
    "script.hpp": "腳本引擎",
    "clif.cpp": "封包/畫面",
    "clif.hpp": "封包/畫面",
    "status.cpp": "狀態",
    "status.hpp": "狀態",
    "itemdb.cpp": "物品",
    "itemdb.hpp": "物品",
    "map.cpp": "地圖",
    "map.hpp": "地圖",
    "char.cpp": "角色伺服器",
    "char.hpp": "角色伺服器",
    "login.cpp": "登入伺服器",
    "login.hpp": "登入伺服器",
    "guild.cpp": "公會",
    "guild.hpp": "公會",
    "party.cpp": "隊伍",
    "party.hpp": "隊伍",
    "trade.cpp": "交易",
    "vending.cpp": "擺攤",
    "buyingstore.cpp": "收購",
    "searchstore.cpp": "搜尋商店",
    "cashshop.cpp": "商城",
    "storage.cpp": "倉庫",
    "int_storage.cpp": "倉庫",
    "int_storage.hpp": "倉庫",
    "pet.cpp": "寵物",
    "pet.hpp": "寵物",
    "homunculus.cpp": "人工生命體",
    "homunculus.hpp": "人工生命體",
    "mercenary.cpp": "傭兵",
    "mercenary.hpp": "傭兵",
    "elemental.cpp": "元素精靈",
    "elemental.hpp": "元素精靈",
    "achievement.cpp": "成就",
    "achievement.hpp": "成就",
    "quest.cpp": "任務",
    "quest.hpp": "任務",
    "atcommand.cpp": "GM指令",
    "atcommand.hpp": "GM指令",
    "unit.cpp": "單位",
    "unit.hpp": "單位",
    "path.cpp": "尋路",
    "path.hpp": "尋路",
    "packets_struct.hpp": "封包結構",
    "packets.hpp": "封包",
    "intif.cpp": "伺服器間通訊",
    "intif.hpp": "伺服器間通訊",
    "chrif.cpp": "與角色伺服器通訊",
    "chrif.hpp": "與角色伺服器通訊",
    "log.cpp": "日誌",
    "log.hpp": "日誌",
    "timer.cpp": "計時器",
    "timer.hpp": "計時器",
    "socket.cpp": "網路連線",
    "socket.hpp": "網路連線",
    "instance.cpp": "副本",
    "instance.hpp": "副本",
    "battleground.cpp": "戰場",
    "battleground.hpp": "戰場",
    "mail.cpp": "郵件",
    "mail.hpp": "郵件",
    "rodex.cpp": "郵件",
    "clan.cpp": "氏族",
    "clan.hpp": "氏族",
    "channel.cpp": "頻道",
    "channel.hpp": "頻道",
    "chat.cpp": "聊天室",
    "chat.hpp": "聊天室",
    "sql.cpp": "資料庫",
    "sql.hpp": "資料庫",
    "core.cpp": "核心啟動",
    "showmsg.cpp": "訊息輸出",
    "conf.cpp": "設定",
    "mmo.hpp": "共用結構",
    "pc_groups.cpp": "權限組",
    "npc_chat.cpp": "NPC對話",
    "duel.cpp": "決鬥",
    "web.cpp": "Web伺服器",
    "http.cpp": "HTTP",
    "auth.cpp": "認證",
    "ipban.cpp": "IP封鎖",
    "account.cpp": "帳號",
    "loginlog.cpp": "登入紀錄",
    "int_guild.cpp": "公會資料",
    "int_party.cpp": "隊伍資料",
    "int_pet.cpp": "寵物資料",
    "int_mail.cpp": "郵件資料",
    "int_auction.cpp": "拍賣",
    "int_achievement.cpp": "成就資料",
    "int_clan.cpp": "氏族資料",
    "mapreg.cpp": "伺服器變數",
    "navi.cpp": "導航",
    "macro.cpp": "外掛偵測",
}

GENERIC_TOKENS = {
    "get", "set", "is", "to", "on", "map", "int", "std", "the", "and", "for",
    "new", "old", "tmp", "var", "val", "type", "data", "info", "name", "item",
    "flag", "func", "init", "free", "read", "file", "count", "index", "result",
    "amount", "slot", "packettype", "packetlength", "packet", "skill", "value",
    "size", "list", "node", "item", "id", "aid", "gid", "len", "pos", "str",
    "none", "true", "false", "vector", "string", "block", "timer", "func",
    "clear", "add", "sub", "parsebodynode", "getdefaultlocation",
}

IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def file_caption(path: str) -> str:
    base = Path(path.replace("\\", "/")).name
    hint = HINTS.get(base)
    if hint:
        return f"{base}（{hint}）"
    return base


def clean_label(text: str) -> str:
    text = (text or "").strip()
    if text.endswith("()"):
        text = text[:-2]
    return text


def is_type_name(lab: str) -> bool:
    if not lab or " " in lab or lab.startswith("."):
        return False
    if lab.startswith(("e_", "s_", "efst_", "sc_", "PACKET_")):
        return True
    if lab.endswith(("_type", "_types", "Database", "Type")):
        return True
    if re.match(r"^[A-Z][A-Za-z0-9]+$", lab) and "_" in lab:
        return True
    return False


def structural_hub(members: list[dict]) -> str | None:
    scored: list[tuple[int, str]] = []
    for m in members:
        lab = clean_label(m.get("label") or m.get("_cpp_qualified") or "")
        if not lab:
            continue
        fields = m.get("_cpp_fields") or {}
        lookup = m.get("_cpp_lookup") or {}
        members_n = len(lookup.get("members") or [])
        score = len(fields) * 3 + members_n * 3
        if is_type_name(lab):
            score += 80 + min(members_n, 200)
        if m.get("_cpp_class_kind") == "definition":
            score += 8
        if score >= 80 or (is_type_name(lab) and score >= 80):
            scored.append((score, lab))
        elif is_type_name(lab) and members_n:
            scored.append((score, lab))
        elif is_type_name(lab) and lab.startswith(("e_", "s_", "efst_", "sc_")):
            scored.append((max(score, 90), lab))
    if not scored:
        return None
    scored.sort(key=lambda x: (-x[0], x[1]))
    return scored[0][1]


def token_counter(members: list[dict]) -> Counter:
    pref: Counter[str] = Counter()
    for m in members:
        texts = [
            clean_label(m.get("label") or ""),
            clean_label(m.get("_cpp_qualified") or ""),
            str(m.get("id") or ""),
        ]
        for text in texts:
            if not text:
                continue
            parts = [p for p in IDENT_RE.findall(text) if p]
            for ident in parts[:3]:
                if len(ident) < 2:
                    continue
                pref[ident] += 1
                bits = ident.split("_")
                if bits[0]:
                    pref[bits[0]] += 1
                if len(bits) >= 2 and bits[0] and bits[1]:
                    pref[f"{bits[0]}_{bits[1]}"] += 2
    return pref


def best_token(members: list[dict], others: Counter | None = None) -> str | None:
    mine = token_counter(members)
    if not mine:
        return None
    best = None
    best_score = 0.0
    n = len(members)
    for token, cnt in mine.items():
        if token.lower() in GENERIC_TOKENS or len(token) < 2:
            continue
        other = (others or Counter()).get(token, 0)
        # prefer tokens that are common here and rare elsewhere
        score = cnt * (cnt / (other + 1.0))
        if is_type_name(token):
            score *= 2.5
        if "_" in token:
            score *= 1.3
        if cnt < max(3, int(0.04 * n)) and not is_type_name(token):
            continue
        if score > best_score:
            best_score = score
            best = token
    return best


def file_stats(members: list[dict]) -> tuple[list[tuple[str, int]], int, int]:
    files: Counter[str] = Counter()
    for m in members:
        sf = (m.get("source_file") or "").replace("\\", "/").strip()
        if sf:
            files[sf] += 1
    return files.most_common(), sum(files.values()), len(members)


def raw_name(members: list[dict]) -> str:
    ranked, with_file, n = file_stats(members)
    hub = structural_hub(members)

    if with_file < max(5, int(0.3 * n)) or not ranked:
        if hub:
            return f"無檔名（{hub}）"
        token = best_token(members)
        if token:
            return f"無檔名（{token}）"
        return "跨檔函式（無來源路徑）"

    top_path, top_cnt = ranked[0]
    top_share = top_cnt / n
    if top_share < 0.25:
        parts = [file_caption(p) for p, c in ranked[:2] if c >= max(5, int(0.08 * n))]
        if len(parts) >= 2:
            name = " + ".join(parts) + " 等"
        elif parts:
            name = parts[0] + " 等"
        else:
            name = "多檔混合"
        if hub:
            name = f"{name}·{hub}"
        return name

    parts = [file_caption(top_path)]
    if top_share < 0.55 and len(ranked) > 1:
        second_path, second_cnt = ranked[1]
        if second_cnt >= max(5, int(0.08 * n)):
            parts.append(file_caption(second_path))
    name = " + ".join(parts)
    if top_share < 0.45 and len(parts) >= 2:
        name += " 等"
    # Keep well-known enum/struct names in the title even without a collision
    # (e.g. status.hpp has both efst_type and sc_type communities).
    if hub and is_type_name(hub) and hub not in name and (
        hub.startswith(("e_", "s_", "efst_", "sc_", "PACKET_"))
        or hub.endswith(("_type", "_types", "Database"))
        or hub in {"Battle_Config", "map_session_data"}
    ):
        name = f"{name}·{hub}"
    return name


def unique_names(comms: dict[int, list[dict]]) -> dict[int, str]:
    names = {cid: raw_name(members) for cid, members in comms.items()}

    def collision_groups(current: dict[int, str]) -> list[list[int]]:
        groups: dict[str, list[int]] = defaultdict(list)
        for cid, name in current.items():
            groups[name].append(cid)
        return [v for v in groups.values() if len(v) > 1]

    for group in collision_groups(names):
        others_all = Counter()
        counters = {}
        for cid in group:
            counters[cid] = token_counter(comms[cid])
            others_all.update(counters[cid])
        used: set[str] = set()
        # Keep the largest community's short file name; only suffix the rest.
        ordered = sorted(group, key=lambda c: (-len(comms[c]), c))
        used.add(names[ordered[0]])
        for cid in ordered[1:]:
            hub = structural_hub(comms[cid])
            others = others_all - counters[cid]
            token = None
            if hub and hub not in names[cid]:
                token = hub
            if not token:
                token = best_token(comms[cid], others)
            if token and token not in names[cid]:
                candidate = f"{names[cid]}·{token}"
                if candidate not in used:
                    names[cid] = candidate
                    used.add(candidate)
                    used.add(token)

    for group in collision_groups(names):
        for cid in group:
            ranked, _, _ = file_stats(comms[cid])
            if not ranked:
                continue
            top = ranked[0][0]
            parent = str(Path(top).parent).replace("\\", "/")
            base = Path(top).name
            if parent and parent not in (".", "") and not names[cid].startswith(parent + "/"):
                names[cid] = names[cid].replace(base, f"{parent}/{base}", 1)

    for group in collision_groups(names):
        for cid in sorted(group):
            names[cid] = f"{names[cid]} #{cid}"

    return names


def member_sigs(comms: dict[int, list[dict]]) -> dict[int, str]:
    sigs: dict[int, str] = {}
    for cid, members in comms.items():
        h = hashlib.sha256()
        for nid in sorted(str(m.get("id")) for m in members):
            h.update(nid.encode("utf-8", "replace"))
            h.update(b"\x00")
        sigs[cid] = h.hexdigest()[:16]
    return sigs


def patch_report(text: str, names: dict[int, str]) -> str:
    # Only rewrite the official heading and nav list lines. A blanket
    # "Community N" replace would also eat the "### Community N -" prefix.
    for cid in sorted(names, reverse=True):
        label = names[cid]
        text = re.sub(
            rf'^### Community {cid} - "[^"]*"',
            f'### Community {cid} - "{label}"',
            text,
            flags=re.M,
        )
        text = re.sub(
            rf'^- Community {cid}$',
            f'- {label}',
            text,
            flags=re.M,
        )
    return text


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
    out = root / "graphify-out"
    graph_path = out / "graph.json"
    if not graph_path.exists():
        print(f"找不到 {graph_path}，請先跑 Graphify 掃描。", file=sys.stderr)
        return 1

    data = json.loads(graph_path.read_text(encoding="utf-8"))
    comms: dict[int, list[dict]] = defaultdict(list)
    for node in data.get("nodes") or []:
        try:
            cid = int(node.get("community"))
        except (TypeError, ValueError):
            continue
        comms[cid].append(node)
    if not comms:
        print("graph.json 裡沒有 community 資料。", file=sys.stderr)
        return 1

    names = unique_names(comms)
    if len(set(names.values())) != len(names):
        print("警告：命名後仍有重複名稱。", file=sys.stderr)

    labels_obj = {str(cid): names[cid] for cid in sorted(names)}
    sigs_obj = {str(cid): sig for cid, sig in sorted(member_sigs(comms).items())}
    (out / ".graphify_labels.json").write_text(
        json.dumps(labels_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out / ".graphify_labels.json.sig").write_text(
        json.dumps(sigs_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    changed = 0
    for node in data.get("nodes") or []:
        try:
            cid = int(node.get("community"))
        except (TypeError, ValueError):
            continue
        new = names.get(cid)
        if new and node.get("community_name") != new:
            node["community_name"] = new
            changed += 1
    tmp = graph_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(graph_path)

    report_path = out / "GRAPH_REPORT.md"
    if report_path.exists():
        # Always patch from current headings; if an older name is already there,
        # the ### line is rewritten, then leftover "Community N" are replaced.
        report_path.write_text(
            patch_report(report_path.read_text(encoding="utf-8"), names),
            encoding="utf-8",
        )

    hashed = sum(1 for v in names.values() if " #" in v)
    print(f"已為 {len(names)} 個群落命名（更新 {changed} 個節點名稱，其中 {hashed} 個仍用編號區分）。")
    print("最大群落名稱：")
    for cid, members in sorted(comms.items(), key=lambda x: -len(x[1]))[:15]:
        print(f"  Community {cid}  ({len(members)} 節點)  ->  {names[cid]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
