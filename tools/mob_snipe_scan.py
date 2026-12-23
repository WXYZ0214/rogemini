# -*- coding: utf-8 -*-
"""
卡點打怪掃描（cliff sniping / 怪物走不到但玩家打得到的位置）

用法（需 numpy + PyYAML；本機用 Python 3.14：py -3.14）：
  py -3.14 tools\\mob_snipe_scan.py                      全服有靜態刷怪的地圖，輸出排名
  py -3.14 tools\\mob_snipe_scan.py --maps for_dun01,for_dun02 --png
  py -3.14 tools\\mob_snipe_scan.py --range 14            改玩家射程（預設 9＝魔法／弓技常見）
  參數：
    --maps a,b      只掃指定地圖
    --range N       玩家射程（client 圓形距離，預設 9）
    --path N        怪物「繞路放棄」步數門檻（OFFICIAL_WALKPATH：>14 步且直線被擋就放棄；預設 15）
    --min-see N     一格至少看得到幾格「怪區」才算卡點（預設 8）
    --png           另存卡點圖到 backup\\snipe_png\\<map>.png（紅＝卡點、灰＝可走、黑＝牆、藍＝懸崖/虛空 type5）
    --csv PATH      輸出 CSV（預設 backup\\卡點打怪掃描_<日期>.csv）
    --root PATH     伺服器根目錄（預設本腳本上一層；可指向 開服 唯讀掃描）

判定（對照 src/map：battle_check_range、path_search_long、mob_ai_sub_hard rude-attacked）：
  P＝玩家站格（任何可走格；蝴蝶翅膀可隨機落地），M＝怪區格（有刷怪的連通區）
  1) 距離：玩家用 client 圓形距離 int(sqrt(dx^2+dy^2)) <= range
  2) 視線：P→M 直線中間格不能是 gat type1（牆）；type5（懸崖/虛空）可射穿
  3) 怪打不回：Chebyshev 距離 > 該圖「受害怪」最小 AttackRange
  4) 怪走不到（unit_can_reach_bl＋OFFICIAL_WALKPATH）：T＝P 朝怪的鄰格；
     不同連通區，或「M→T 直線有不可走格（含 type1/type5）且步數 > 14」→ 怪放棄追擊／觸發 rude attacked
  符合的 M 格數 >= min-see 的 P 記為卡點格。
  受害怪＝會移動且沒有 rudeattacked 技能的怪（有 rudeattacked 瞬移的官方怪會自己逃走）。
限制：只看靜態刷怪行與腳本內字面地圖名的 monster/areamonster；副本 instance 動態圖名不在內。
"""
import argparse
import csv
import datetime
import math
import os
import re
import struct
import sys
import zlib

import numpy as np
import yaml

try:
    from yaml import CSafeLoader as YLoader
except ImportError:  # pragma: no cover
    from yaml import SafeLoader as YLoader

HERE = os.path.dirname(os.path.abspath(__file__))

# ----------------------------------------------------------------- mapcache
def load_mapcache(root):
    maps = {}
    for rel in ("db/import/map_cache.dat", "db/re/map_cache.dat", "db/map_cache.dat"):
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            continue
        data = open(path, "rb").read()
        _size, count = struct.unpack_from("<IH", data, 0)
        p = 8
        for _ in range(count):
            name = data[p:p + 12].split(b"\0", 1)[0].decode("latin-1")
            xs, ys, ln = struct.unpack_from("<hhi", data, p + 12)
            p += 20
            if name not in maps:  # 先載入者優先（import > re > db）
                maps[name] = (xs, ys, data[p:p + ln], rel)
            p += ln
    return maps


def decode_map(entry):
    xs, ys, blob, _ = entry
    raw = zlib.decompress(blob)
    g = np.frombuffer(raw[:xs * ys], dtype=np.uint8).reshape(ys, xs)  # [y, x]
    return g


# ----------------------------------------------------------------- npc spawns
def loaded_npc_files(root):
    files, deleted = [], set()
    seen = set()

    def walk(conf):
        p = os.path.join(root, conf)
        if conf in seen or not os.path.isfile(p):
            return
        seen.add(conf)
        raw = open(p, "rb").read()
        try:
            txt = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            txt = raw.decode("cp950", errors="replace")
        for line in txt.splitlines():
            s = line.strip()
            if s.startswith("//"):
                continue
            m = re.match(r"(npc|import|delnpc)\s*:\s*(.+?)\s*(//.*)?$", s)
            if not m:
                continue
            kind, val = m.group(1), m.group(2).replace("\\", "/")
            if kind == "import":
                walk(val)
            elif kind == "npc":
                files.append(val)
            else:
                deleted.add(val)

    walk("npc/re/scripts_main.conf")
    out, s2 = [], set()
    for f in files:
        if f in deleted or f in s2:
            continue
        s2.add(f)
        out.append(f)
    return out


RE_SPAWN = re.compile(
    r"^([A-Za-z0-9_@\-]+)(?:,(\d+),(\d+)(?:,(\d+),(\d+))?)?\t(?:monster|boss_monster|miniboss_monster)\t[^\t]*\t([A-Za-z0-9_]+),(\d+)")
RE_SC_MON = re.compile(
    rb'\bmonster\s+"([A-Za-z0-9_@\-]+)"\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*"[^"]*"\s*,\s*(\d+)\s*,\s*(\d+)')
RE_SC_AREA = re.compile(
    rb'\bareamonster\s+"([A-Za-z0-9_@\-]+)"\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*"[^"]*"\s*,\s*(\d+)\s*,\s*(\d+)')


def strip_block_comments(b):
    return re.sub(rb"/\*.*?\*/", b"", b, flags=re.S)


def parse_spawns(root, aegis2id):
    spawns = []  # (map, x, y, xs, ys, mob_id, amount, src, kind)
    for rel in loaded_npc_files(root):
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            continue
        raw = strip_block_comments(open(p, "rb").read())
        for line in raw.decode("latin-1").splitlines():
            if line.lstrip().startswith("//"):
                continue
            m = RE_SPAWN.match(line)
            if not m:
                continue
            mid = m.group(6)
            mid = int(mid) if mid.isdigit() else aegis2id.get(mid.upper())
            if not mid:
                continue
            x, y, xs, ys = (int(v) if v else 0 for v in m.group(2, 3, 4, 5))
            spawns.append((m.group(1), x, y, xs, ys, mid, int(m.group(7)), rel, "spawn"))
        for m in RE_SC_MON.finditer(raw):
            x, y = int(m.group(2)), int(m.group(3))
            spawns.append((m.group(1).decode(), max(x, 0), max(y, 0), 0, 0, int(m.group(4)),
                           int(m.group(5)), rel, "script"))
        for m in RE_SC_AREA.finditer(raw):
            x1, y1, x2, y2 = (int(m.group(i)) for i in (2, 3, 4, 5))
            spawns.append((m.group(1).decode(), (x1 + x2) // 2, (y1 + y2) // 2, abs(x2 - x1) // 2,
                           abs(y2 - y1) // 2, int(m.group(6)), int(m.group(7)), rel, "script"))
    return spawns


# ----------------------------------------------------------------- mob db
AI_MODE = {"01": 0x81, "02": 0x83, "03": 0x1089, "04": 0x3885, "05": 0x2085, "06": 0, "07": 0x108B,
           "08": 0x7085, "09": 0x3095, "10": 0x84, "11": 0x84, "12": 0x2085, "13": 0x308D, "17": 0x91,
           "19": 0x3095, "20": 0x3295, "21": 0x3695, "24": 0xA1, "25": 0x1, "26": 0xB695, "27": 0x8084}


def load_mob_db(root):
    mobs = {}
    for rel in ("db/re/mob_db.yml", "db/import/mob_db.yml", "db/import/mob_db_tw_name.yml"):
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            continue
        with open(p, "rb") as f:
            doc = yaml.load(f, Loader=YLoader)
        for e in (doc or {}).get("Body") or []:
            mid = e.get("Id")
            if mid is None:
                continue
            cur = mobs.setdefault(mid, {"Level": 1, "BaseExp": 0, "AttackRange": 1, "Ai": "06", "Modes": {}})
            for k, v in e.items():
                if k == "Modes" and isinstance(v, dict):
                    cur["Modes"] = {**cur["Modes"], **v}
                else:
                    cur[k] = v
    return mobs


def can_move(m):
    mode = AI_MODE.get(str(m.get("Ai", "06")).zfill(2), 0)
    modes = m.get("Modes") or {}
    if modes.get("CanMove") is True:
        mode |= 1
    if modes.get("CanMove") is False:
        mode &= ~1
    return bool(mode & 1)


def load_mob_skills(root):
    rude, ranged = {}, {}
    for rel in ("db/re/mob_skill_db.txt", "db/import/mob_skill_db.txt"):
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            continue
        for line in open(p, "rb").read().decode("latin-1").splitlines():
            if line.startswith("//") or not line.strip():
                continue
            c = line.split(",")
            if len(c) < 11 or not c[0].lstrip("-").isdigit():
                continue
            mid = int(c[0])
            if c[1] == "clear":
                rude.pop(mid, None)
                continue
            if c[10].strip() == "rudeattacked":
                rude.setdefault(mid, []).append(c[1].split("@")[-1] + "/" + c[2])
    return rude


# ----------------------------------------------------------------- geometry
def shift(a, dx, dy, fill=False):
    """回傳 b[y,x] = a[y+dy, x+dx]（越界 fill）"""
    h, w = a.shape
    b = np.full_like(a, fill)
    ys0, ys1 = max(0, -dy), min(h, h - dy)
    xs0, xs1 = max(0, -dx), min(w, w - dx)
    if ys0 < ys1 and xs0 < xs1:
        b[ys0:ys1, xs0:xs1] = a[ys0 + dy:ys1 + dy, xs0 + dx:xs1 + dx]
    return b


def line_cells(dx, dy):
    """模擬 path_search_long((0,0)->(dx,dy))，回傳會被檢查的中間格（相對 P）"""
    x0, y0, x1, y1 = 0, 0, dx, dy
    if x1 - x0 < 0:
        x0, y0, x1, y1 = x1, y1, x0, y0
    ddx = x1 - x0
    ddy = y1 - y0
    weight = ddx if ddx > abs(ddy) else abs(ddy)
    wx = wy = 0
    out = []
    while x0 != x1 or y0 != y1:
        wx += ddx
        wy += ddy
        if wx >= weight:
            wx -= weight
            x0 += 1
        if wy >= weight:
            wy -= weight
            y0 += 1
        elif wy < 0:
            wy += weight
            y0 -= 1
        if x0 != x1 or y0 != y1:
            out.append((x0, y0))
    return out


def label4(walk):
    """4 連通標記（rAthena 斜走需兩側正交格可走，故可達性＝4 連通）"""
    h, w = walk.shape
    lab = np.zeros((h, w), dtype=np.int32)
    flat_w = walk.ravel()
    flat = lab.ravel()
    n = 0
    for start in np.flatnonzero(flat_w):
        if flat[start]:
            continue
        n += 1
        stack = [start]
        flat[start] = n
        while stack:
            i = stack.pop()
            y, x = divmod(i, w)
            for j, ok in ((i - 1, x > 0), (i + 1, x < w - 1), (i - w, y > 0), (i + w, y < h - 1)):
                if ok and flat_w[j] and not flat[j]:
                    flat[j] = n
                    stack.append(j)
    return lab, n


def geo_windows(walk, pys, pxs, lim):
    """以 P 為中心 (2lim+1)^2 視窗，回傳 8 向不切角 BFS 步數（>lim 為 255）"""
    W = 2 * lim + 1
    pad = np.pad(walk, lim, constant_values=False)
    K = len(pys)
    win = np.empty((K, W, W), dtype=bool)
    for k in range(K):
        y, x = pys[k], pxs[k]
        win[k] = pad[y:y + W, x:x + W]
    dist = np.full((K, W, W), 255, dtype=np.uint8)
    cur = np.zeros((K, W, W), dtype=bool)
    cur[:, lim, lim] = True
    dist[:, lim, lim] = 0
    seen = cur.copy()

    def sh(a, dx, dy):  # b[...,y,x] = a[...,y-dy,x-dx]（往 +d 方向推）
        b = np.zeros_like(a)
        ys0, ys1 = max(0, dy), W + min(0, dy)
        xs0, xs1 = max(0, dx), W + min(0, dx)
        b[:, ys0:ys1, xs0:xs1] = a[:, ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
        return b

    for step in range(1, lim + 1):
        nxt = sh(cur, 1, 0) | sh(cur, -1, 0) | sh(cur, 0, 1) | sh(cur, 0, -1)
        for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            # 從 c 斜走到 c+d：需 c+(dx,0)、c+(0,dy) 可走
            ok = cur & sh(win, -dx, 0) & sh(win, 0, -dy)
            nxt |= sh(ok, dx, dy)
        nxt &= win & ~seen
        if not nxt.any():
            break
        dist[nxt] = step
        seen |= nxt
        cur = nxt
    return dist


# ----------------------------------------------------------------- exact A* (port of src/map/path.cpp)
def astar_len(walk, x0, y0, x1, y1):
    """逐行移植 path_search(flag=0)：曼哈頓×10 啟發、tp[32*32] 雜湊碰撞即失敗、BHEAP 同序。回傳步數或 None"""
    h, w = walk.shape
    if not (0 <= x1 < w and 0 <= y1 < h) or not walk[y1, x1]:
        return None
    xs, ys = w - 1, h - 1
    tp = {}  # idx -> [x, y, g, f, flag, parent_idx]
    heap = []

    def cmp(a, b):
        return tp[a][3] - tp[b][3]

    def siftdown(start, i):
        while i > start:
            p = (i - 1) // 2
            if cmp(heap[p], heap[i]) <= 0:
                break
            heap[p], heap[i] = heap[i], heap[p]
            i = p

    def siftup(i0):
        i = i0
        lc = i * 2 + 1
        while lc < len(heap):
            rc = i * 2 + 2
            if rc >= len(heap) or cmp(heap[lc], heap[rc]) < 0:
                heap[i], heap[lc] = heap[lc], heap[i]
                i = lc
            else:
                heap[i], heap[rc] = heap[rc], heap[i]
                i = rc
            lc = i * 2 + 1
        siftdown(i0, i)

    def push(n):
        heap.append(n)
        siftdown(0, len(heap) - 1)

    def heur(x, y):
        return 10 * (abs(x1 - x) + abs(y1 - y))

    def add(x, y, g, parent):
        i = (x + y * 32) & 1023
        n = tp.get(i)
        hc = heur(x, y)
        if n is not None and n[0] == x and n[1] == y:
            if g < n[2]:
                n[2], n[5], n[3] = g, parent, g + hc
                if n[4] == 1:
                    push(i)
                else:
                    if i not in heap:
                        return 1
                    k = heap.index(i)
                    siftdown(0, k)
                    siftup(k)
                n[4] = 0
            return 0
        if n is not None and (n[0] or n[1]):
            return 1
        tp[i] = [x, y, g, g + hc, 0, parent]
        push(i)
        return 0

    s = (x0 + y0 * 32) & 1023
    tp[s] = [x0, y0, 0, heur(x0, y0), 0, None]
    push(s)
    while True:
        if not heap:
            return None
        cur = heap[0]
        last = heap.pop()
        if heap:
            heap[0] = last
            siftup(0)
        n = tp[cur]
        x, y, g = n[0], n[1], n[2]
        n[4] = 1
        if x == x1 and y == y1:
            break
        N = y < ys and walk[y + 1, x]
        S = y > 0 and walk[y - 1, x]
        E = x < xs and walk[y, x + 1]
        Wd = x > 0 and walk[y, x - 1]
        e = 0
        if S and E and walk[y - 1, x + 1]:
            e += add(x + 1, y - 1, g + 14, cur)
        if E:
            e += add(x + 1, y, g + 10, cur)
        if N and E and walk[y + 1, x + 1]:
            e += add(x + 1, y + 1, g + 14, cur)
        if N:
            e += add(x, y + 1, g + 10, cur)
        if N and Wd and walk[y + 1, x - 1]:
            e += add(x - 1, y + 1, g + 14, cur)
        if Wd:
            e += add(x - 1, y, g + 10, cur)
        if S and Wd and walk[y - 1, x - 1]:
            e += add(x - 1, y - 1, g + 14, cur)
        if S:
            e += add(x, y - 1, g + 10, cur)
        if e:
            return None
    ln = 0
    k = cur
    while tp[k][5] is not None:
        k = tp[k][5]
        ln += 1
        if ln > 4096:
            return None
    return ln if ln <= 128 else None


def line_blocked(walk, x0, y0, x1, y1):
    """path_search_long(CELL_CHKNOPASS)：中間格有不可走即 True"""
    for cx, cy in line_cells(x1 - x0, y1 - y0):
        x, y = x0 + cx, y0 + cy
        if not (0 <= y < walk.shape[0] and 0 <= x < walk.shape[1]) or not walk[y, x]:
            return True
    return False


def mob_can_reach(walk, mx, my, px, py):
    """unit_can_reach_bl(mob→player) + OFFICIAL_WALKPATH（不含距離上限）"""
    if mx == px and my == py:
        return True
    sx, sy = _sgn(px - mx), _sgn(py - my)
    tx, ty = px - sx, py - sy
    h, w = walk.shape
    if not (0 <= tx < w and 0 <= ty < h and walk[ty, tx]):
        for i in range(8):
            tx, ty = px - DIRX[i], py - DIRY[i]
            if 0 <= tx < w and 0 <= ty < h and walk[ty, tx]:
                break
        else:
            return False
    ln = astar_len(walk, mx, my, tx, ty)
    if ln is None:
        return False
    if ln > 14 and line_blocked(walk, mx, my, tx, ty):
        return False
    return True


# ----------------------------------------------------------------- analysis
DIRX = (0, -1, -1, -1, 0, 1, 1, 1)
DIRY = (1, 1, 0, -1, -1, -1, 0, 1)


def _sgn(v):
    return (v > 0) - (v < 0)


def _any_cells(arr, base_dx, base_dy, cells):
    """OR_{c in cells} arr[P + base + c]（越界視為 True）"""
    h, w = arr.shape
    out = np.zeros((h, w), dtype=bool)
    for cx, cy in cells:
        out |= shift(arr, base_dx + cx, base_dy + cy, True)
    return out


def analyze_map(g, mob_mask_comp_ids, lab, rng, victim_range, path_lim, min_see, exact=False):
    """
    回傳 see[y,x]：玩家站 P 時，射程內、有視線、怪打不回、且怪「走不過來」的怪區格數。
    怪走不過來（對照 unit_can_reach_bl + OFFICIAL_WALKPATH）：
      T＝P 朝怪方向的鄰格（不可走則依 dirx/diry 順序找第一個可走鄰格）
      A* 步數 > 14 且 M→T 直線（path_search_long, CELL_CHKNOPASS）有不可走格 → 放棄
      不同連通區 → 放棄
    步數用 P 為中心的 BFS 近似：geo(P,M) > path_lim（預設 15）。
    """
    walk = (g != 1) & (g != 5)
    wall = (g == 1)
    nonwalk = ~walk
    mob_cells = np.isin(lab, list(mob_mask_comp_ids)) & walk
    h, w = g.shape
    offsets = []
    for dy in range(-rng, rng + 1):
        for dx in range(-rng, rng + 1):
            if int(math.sqrt(dx * dx + dy * dy)) > rng:
                continue
            if max(abs(dx), abs(dy)) <= victim_range:
                continue
            offsets.append((dx, dy))
    fb = np.full((h, w), -1, dtype=np.int8)
    for i in reversed(range(8)):
        fb[shift(walk, -DIRX[i], -DIRY[i])] = i
    fb_masks = [fb == i for i in range(8)]
    no_adj = fb < 0

    see_cross = np.zeros((h, w), dtype=np.int32)
    same_blocked = {}  # offset -> bool grid（同連通區、直線被擋，待 BFS 步數判定）
    for dx, dy in offsets:
        m = walk & shift(mob_cells, dx, dy)
        if not m.any():
            continue
        m &= ~_any_cells(wall, 0, 0, line_cells(dx, dy))  # 玩家視線（只有 type1 擋）
        if not m.any():
            continue
        sx, sy = _sgn(dx), _sgn(dy)
        t_ok = shift(walk, sx, sy, False)
        blk = np.zeros((h, w), dtype=bool)
        prim = m & t_ok
        if prim.any():
            blk |= prim & _any_cells(nonwalk, dx, dy, line_cells(sx - dx, sy - dy))
        rest = m & ~t_ok
        if rest.any():
            for i in range(8):
                sel = rest & fb_masks[i]
                if sel.any():
                    ex, ey = -DIRX[i], -DIRY[i]
                    blk |= sel & _any_cells(nonwalk, dx, dy, line_cells(ex - dx, ey - dy))
            blk |= rest & no_adj
        if not blk.any():
            continue
        diff = blk & ((lab != shift(lab, dx, dy, 0)) | no_adj)
        see_cross += diff
        same = blk & ~diff
        if same.any():
            same_blocked[(dx, dy)] = same

    see_same = np.zeros((h, w), dtype=np.int32)
    cand = np.zeros((h, w), dtype=bool)
    for v in same_blocked.values():
        cand |= v
    pys, pxs = np.nonzero(cand)
    idx = np.full((h, w), -1, dtype=np.int64)
    idx[pys, pxs] = np.arange(len(pys))
    CH = 4000
    lim = max(path_lim, rng + 1)
    for c0 in range(0, len(pys), CH):
        py, px = pys[c0:c0 + CH], pxs[c0:c0 + CH]
        dist = geo_windows(walk, py, px, lim)
        cnt = np.zeros(len(py), dtype=np.int32)
        for (dx, dy), grid in same_blocked.items():
            ok = grid[py, px]
            if not ok.any():
                continue
            far = dist[:, lim + dy, lim + dx] > path_lim
            cnt += ok & far
            if exact:
                # BFS 只給下限；邊界案例用 A* 逐對實算（伺服器 A* 啟發高估，實際步數常更長）
                for k in np.flatnonzero(ok & ~far):
                    x, y = int(px[k]), int(py[k])
                    if not mob_can_reach(walk, x + dx, y + dy, x, y):
                        cnt[k] += 1
        see_same[py, px] = cnt
    return walk, mob_cells, see_cross, see_same


def clusters(mask):
    lab, n = label8(mask)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        out.append((len(ys), int(xs.mean()), int(ys.mean()), int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())))
    out.sort(reverse=True)
    return out


def label8(mask):
    h, w = mask.shape
    lab = np.zeros((h, w), dtype=np.int32)
    n = 0
    for sy, sx in zip(*np.nonzero(mask)):
        if lab[sy, sx]:
            continue
        n += 1
        lab[sy, sx] = n
        st = [(sy, sx)]
        while st:
            y, x = st.pop()
            for yy in (y - 1, y, y + 1):
                for xx in (x - 1, x, x + 1):
                    if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not lab[yy, xx]:
                        lab[yy, xx] = n
                        st.append((yy, xx))
    return lab, n


def write_png(path, g, snipe, mob_cells):
    h, w = g.shape
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[(g != 1) & (g != 5)] = (150, 150, 150)
    img[mob_cells] = (120, 170, 120)
    img[g == 5] = (40, 60, 130)
    img[g == 1] = (0, 0, 0)
    img[snipe] = (255, 40, 40)
    img = img[::-1]  # y 軸翻轉：上＝北
    sc = 3
    img = img.repeat(sc, 0).repeat(sc, 1)
    hh, ww = img.shape[:2]
    rows = b"".join(b"\0" + img[i].tobytes() for i in range(hh))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", ww, hh, 8, 2, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(png)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(HERE))
    ap.add_argument("--maps", default="")
    ap.add_argument("--range", type=int, default=9)
    ap.add_argument("--path", type=int, default=15)
    ap.add_argument("--min-see", type=int, default=8)
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--exact", action="store_true")
    ap.add_argument("--csv", default="")
    a = ap.parse_args()
    root = a.root
    today = datetime.date.today().strftime("%Y%m%d")
    csv_path = a.csv or os.path.join(root, "backup", f"卡點打怪掃描_{today}.csv")

    print("載入 mapcache / mob_db / mob_skill / 刷怪…", flush=True)
    mc = load_mapcache(root)
    mobs = load_mob_db(root)
    aegis2id = {str(v.get("AegisName", "")).upper(): k for k, v in mobs.items()}
    rude = load_mob_skills(root)
    spawns = parse_spawns(root, aegis2id)
    want = {s.strip() for s in a.maps.split(",") if s.strip()}
    bymap = {}
    for s in spawns:
        if want and s[0] not in want:
            continue
        bymap.setdefault(s[0], []).append(s)

    rows = []
    for mi, (mname, sp) in enumerate(sorted(bymap.items())):
        if mname not in mc:
            continue
        g = decode_map(mc[mname])
        walk = (g != 1) & (g != 5)
        lab, ncomp = label4(walk)
        sizes = np.bincount(lab.ravel())
        sizes[0] = 0
        total_walk = int(walk.sum())
        # 怪區：刷怪點所在連通區（整圖隨機刷的話取「大區」）
        comps = set()
        victims, all_m = [], []
        for (_m, x, y, xs, ys, mid, amt, rel, kind) in sp:
            md = mobs.get(mid)
            if not md:
                continue
            all_m.append((mid, amt))
            if can_move(md) and mid not in rude:
                victims.append((mid, amt))
            if x == 0 and y == 0:
                big = max(200, int(sizes.max() * 0.10))
                comps |= {int(i) for i in np.flatnonzero(sizes >= big)}
            else:
                x0, x1 = max(0, x - max(xs, 0)), min(g.shape[1] - 1, x + max(xs, 0))
                y0, y1 = max(0, y - max(ys, 0)), min(g.shape[0] - 1, y + max(ys, 0))
                ids = np.unique(lab[y0:y1 + 1, x0:x1 + 1])
                comps |= {int(i) for i in ids if i}
        if not victims or not comps:
            continue
        vrange = min(int(mobs[v].get("AttackRange", 1)) for v, _ in victims)
        if vrange >= a.range:
            continue
        # 裁到可走範圍外框（加速；座標仍用原圖）
        wy, wx = np.nonzero(walk)
        y0c, y1c = max(0, wy.min() - a.range - 2), min(g.shape[0], wy.max() + a.range + 3)
        x0c, x1c = max(0, wx.min() - a.range - 2), min(g.shape[1], wx.max() + a.range + 3)
        _w, _m, sc_c, ss_c = analyze_map(g[y0c:y1c, x0c:x1c], comps, lab[y0c:y1c, x0c:x1c], a.range, vrange,
                                         a.path, a.min_see, exact=a.exact)
        mob_cells = np.zeros(g.shape, dtype=bool)
        see_cross = np.zeros(g.shape, dtype=np.int32)
        see_same = np.zeros(g.shape, dtype=np.int32)
        mob_cells[y0c:y1c, x0c:x1c] = _m
        see_cross[y0c:y1c, x0c:x1c] = sc_c
        see_same[y0c:y1c, x0c:x1c] = ss_c
        see = see_cross + see_same
        snipe = (see >= a.min_see) & walk
        # 卡點格本身在怪區大連通區＝「繞路型」，否則「孤島型」
        island = snipe & ~mob_cells
        detour = snipe & mob_cells
        cl = clusters(snipe)
        vamt = sum(n for _, n in victims)
        aamt = sum(n for _, n in all_m) or 1
        lv_max = max(int(mobs[v].get("Level", 1)) for v, _ in victims)
        lv_avg = sum(int(mobs[v].get("Level", 1)) * n for v, n in victims) / max(vamt, 1)
        exp_avg = sum(int(mobs[v].get("BaseExp", 0)) * n for v, n in victims) / max(vamt, 1)
        n_snipe = int(snipe.sum())
        score = 0.0
        if n_snipe:
            score = (lv_avg ** 2) / 100.0 * math.log2(1 + int(island.sum()) + 0.3 * int(detour.sum())) \
                * (vamt / aamt)
        rude_list = sorted({f"{mid}:{'|'.join(rude[mid][:2])}" for mid, _ in all_m if mid in rude})
        top = "; ".join(f"({c[1]},{c[2]})x{c[0]}[{c[3]}-{c[5]},{c[4]}-{c[6]}]" for c in cl[:6])
        files = sorted({s[7] for s in sp})
        rows.append(dict(map=mname, score=round(score, 1), snipe_cells=n_snipe, island_cells=int(island.sum()),
                         detour_cells=int(detour.sum()), clusters=len(cl), max_see=int(see.max()),
                         victim_lv_max=lv_max, victim_lv_avg=round(lv_avg), victim_exp_avg=round(exp_avg),
                         victim_range=vrange, victim_share=round(vamt / aamt, 2), walkable=total_walk,
                         components=ncomp, top_clusters=top, rude_mobs=" ".join(rude_list)[:300],
                         spawn_files=" ".join(files)[:300]))
        print(f"[{mi + 1}/{len(bymap)}] {mname}: 卡點格 {n_snipe}（孤島 {int(island.sum())}／繞路 {int(detour.sum())}）"
              f" 受害怪 Lv{round(lv_avg)} score={round(score, 1)}", flush=True)
        if a.png and n_snipe:
            write_png(os.path.join(root, "backup", "snipe_png", f"{mname}.png"), g, snipe, mob_cells)

    rows.sort(key=lambda r: -r["score"])
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    if rows:
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            wr.writeheader()
            wr.writerows(rows)
    print(f"\n完成：{len(rows)} 張圖，CSV → {csv_path}")
    for r in rows[:25]:
        print(f"{r['map']:<14} score={r['score']:<8} 卡點={r['snipe_cells']:<6} 孤島={r['island_cells']:<6}"
              f" 繞路={r['detour_cells']:<6} Lv{r['victim_lv_avg']:<4} 範例 {r['top_clusters'][:90]}")


if __name__ == "__main__":
    main()
