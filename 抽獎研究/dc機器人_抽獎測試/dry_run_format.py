# -*- coding: utf-8 -*-
"""Dry-run of Discord result message formatting / splitting. No posting."""
import random, sys
sys.stdout.reconfigure(encoding="utf-8")

DISCORD_MSG_MAX = 1900
DISCORD_HARD = 2000

def split_lines(header, lines, cont_prefix):
    chunks, buf, length = [], [header], len(header)
    for line in lines:
        add = 1 + len(line)
        if buf and length + add > DISCORD_MSG_MAX:
            chunks.append("\n".join(buf))
            cont = f"{cont_prefix}（續）"
            buf = [cont, line]
            length = len(cont) + 1 + len(line)
        else:
            buf.append(line)
            length += add
    if buf:
        chunks.append("\n".join(buf))
    if len(chunks) > 1:
        n = len(chunks)
        chunks[0] = chunks[0].replace(header, f"{header}（1/{n}）", 1)
        for i in range(1, n):
            chunks[i] = chunks[i].replace("（續）", f"（續 {i+1}/{n}）", 1)
    return chunks

prizes = ["黃金卡冊","女神頸鍊(7日)","雷神腰帶(7日)","100 P點",
          "雷神之錘(7日)","史雷普尼爾之靴(7日)","阿斯富力咖(7日)","布林喜德(7日)",
          "海爾伯樂神盾(7日)","耶夢加得法杖(7日)","神器 三十二朔月(7日)","補給品"]
jackpot = set(prizes) - {"100 P點","補給品"}

def run_case(n, seed=1):
    rng = random.Random(seed)
    results = []
    for i in range(n):
        # mix: mostly supply, some others
        r = rng.randint(1, 10000)
        if r <= 10: name = "黃金卡冊"
        elif r <= 20: name = "女神頸鍊(7日)"
        elif r <= 30: name = "雷神腰帶(7日)"
        elif r <= 130: name = "100 P點"
        elif r <= 530:
            name = prizes[4 + (r % 7)]
        else:
            name = "補給品"
        results.append((f"1{i:017d}", name))
    header = f"【每日抽獎】2026-12-01 開獎結果（共 {n} 人）"
    lines = [f"<@{did}>：{name}" for did,name in results]
    chunks = split_lines(header, lines, "【每日抽獎】2026-12-01 開獎結果")
    jacks = [(d,nm) for d,nm in results if nm in jackpot]
    jheader = f"【每日抽獎】2026-12-01 頭獎（共 {len(jacks)} 位）"
    jlines = [f"<@{d}> 抽中【{nm}】" for d,nm in jacks]
    jchunks = split_lines(jheader, jlines, "【每日抽獎】2026-12-01 頭獎") if jacks else []
    ok = all(len(c) <= DISCORD_HARD for c in chunks+jchunks)
    print(f"N={n} 閒聊則數={len(chunks)} 最長={max(len(c) for c in chunks)} 頭獎人數={len(jacks)} 頭獎則數={len(jchunks)} 皆<=2000={ok}")
    if n <= 3:
        for i,c in enumerate(chunks,1):
            print("--- chat", i, "len", len(c), "---")
            print(c)
        if jchunks:
            print("--- jackpot ---")
            print(jchunks[0])
    return ok

alls = True
for n in (0, 1, 3, 20, 80, 200, 500):
    if n == 0:
        msg = "【每日抽獎】2026-12-01 開獎結果：今天沒有人報名。"
        print(f"N=0 則數=1 長度={len(msg)} ok={len(msg)<=2000}")
        print(msg)
        continue
    alls = run_case(n) and alls
print("ALL_OK" if alls else "FAIL")
