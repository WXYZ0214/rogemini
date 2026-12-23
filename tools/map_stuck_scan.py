# -*- coding: utf-8 -*-
"""
地圖卡點掃描（只讀）：伺服器 map_cache vs 客戶端／網頁 gat、傳送落點、刷怪範圍、孤島。

用法：
  python tools\\map_stuck_scan.py                       # 預設讀 開服（只讀）、自由仙境、D:\\web_grf_out
  python tools\\map_stuck_scan.py --server C:\\Users\\adi\\Desktop\\Pandas-1.2.4
  python tools\\map_stuck_scan.py --maps for_dun01,for_dun02 --no-web
輸出：--out 目錄（預設 %TEMP%\\map_stuck_scan）下 result.json、summary.txt。
只讀取檔案，不寫入伺服器／客戶端。
"""
import argparse, bisect, json, os, re, struct, sys, zlib
from collections import defaultdict

DESK = r"C:\Users\adi\Desktop"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from rsw_downgrade import parse_rsw
except Exception:
    parse_rsw = None


# ---------------- GRF ----------------
class Grf:
    def __init__(self, path, want):
        self.path = path
        self.f = open(path, "rb")
        h = self.f.read(46)
        ver = struct.unpack("<I", h[42:46])[0]
        self.ver = ver
        if ver >= 0x300:
            off, n = struct.unpack("<QI", h[30:42])
            self.f.seek(46 + off + 4)
            ent_fmt, ent_len = "<IIIBQ", 21
        else:
            off, seed, cnt = struct.unpack("<III", h[30:42])
            n = cnt - seed - 7
            self.f.seek(46 + off)
            ent_fmt, ent_len = "<IIIBI", 17
        csize, usize = struct.unpack("<II", self.f.read(8))
        table = zlib.decompress(self.f.read(csize))
        self.entries, p = {}, 0
        for _ in range(n):
            e = table.index(b"\0", p)
            low = table[p:e].lower().replace(b"/", b"\\")
            cs, csa, rs, flags, offs = struct.unpack(ent_fmt, table[e + 1:e + 1 + ent_len])
            p = e + 1 + ent_len
            if flags & 1 and want(low):
                self.entries[low] = (cs, csa, rs, flags, offs)

    def read(self, key):
        cs, csa, rs, flags, offs = self.entries[key]
        if flags & 6:
            return b"ENCRYPTED"
        self.f.seek(46 + offs)
        data = self.f.read(csa)
        try:
            return zlib.decompress(data[:cs]) if cs != rs or rs != csa else data
        except zlib.error:
            return b"BADZLIB"


def want_map(low):
    if not low.startswith(b"data\\"):
        return False
    rest = low[5:]
    if b"\\" in rest:
        return False
    return rest.endswith((b".gat", b".rsw", b".gnd")) or rest == b"resnametable.txt"


class Source:
    """依優先序查檔：散檔 data\\ → GRF（依 INI 順序，先列先贏）"""

    def __init__(self, label, loose_roots, ini_path, grf_dir, max_key=None):
        self.label = label
        self.layers = []  # (name, kind, obj)
        for root in loose_roots:
            d = os.path.join(root, "data")
            idx = {}
            if os.path.isdir(d):
                for fn in os.listdir(d):
                    lf = fn.lower()
                    if lf.endswith((".gat", ".rsw", ".gnd")) or lf == "resnametable.txt":
                        idx[b"data\\" + lf.encode("latin-1", "replace")] = os.path.join(d, fn)
            self.layers.append(("loose:" + root, "loose", idx))
        order = []
        for line in open(ini_path, encoding="latin-1"):
            m = re.match(r"\s*(\d+)\s*=\s*(.+?)\s*$", line)
            if m:
                order.append((int(m.group(1)), m.group(2)))
        order.sort()
        for key, name in order:
            if max_key is not None and key > max_key:
                print("  %s: DATA.INI %d=%s 不會被讀，略過" % (label, key, name))
                continue
            if name.lower() == "data":
                continue
            p = os.path.join(grf_dir, name)
            if os.path.isfile(p):
                try:
                    self.layers.append((name, "grf", Grf(p, want_map)))
                except Exception as ex:
                    print("  GRF 讀取失敗", p, ex)
        self.resname = {}
        rn = self.get_raw(b"data\\resnametable.txt")
        if rn:
            for line in rn[1].decode("latin-1").splitlines():
                parts = line.split("#")
                if len(parts) >= 2 and parts[0].strip() and not line.startswith("//"):
                    self.resname[parts[0].strip().lower()] = parts[1].strip().lower()

    def get_raw(self, key):
        for name, kind, obj in self.layers:
            if kind == "loose" and key in obj:
                return name, open(obj[key], "rb").read()
            if kind == "grf" and key in obj.entries:
                return name, obj.read(key)
        return None

    def all_hits(self, key):
        out = []
        for name, kind, obj in self.layers:
            if kind == "loose" and key in obj:
                out.append(name)
            if kind == "grf" and key in obj.entries:
                out.append(name)
        return out

    def get(self, mapname, ext):
        fn = (mapname + ext).lower()
        fn = self.resname.get(fn, fn)
        key = b"data\\" + fn.encode("latin-1", "replace")
        r = self.get_raw(key)
        return r, self.all_hits(key)


def parse_gat(b):
    if not b or b[:4] != b"GRAT" or len(b) < 14:
        return None
    w, h = struct.unpack("<ii", b[6:14])
    need = 14 + w * h * 20
    if w <= 0 or h <= 0 or len(b) < need:
        return None
    return w, h, bytes(b[30:14 + w * h * 20:20])


def rsw_build(b):
    if not b or b[:4] != b"GRSW":
        return None
    major, minor = b[4], b[5]
    build = None
    if (major, minor) >= (2, 5):
        build = struct.unpack_from("<i", b, 6)[0]
    return "%d.%d%s" % (major, minor, "" if build is None else " b%d" % build)


# ---------------- server ----------------
WALK = {0: 1, 1: 0, 2: 1, 3: 1, 4: 1, 5: 0, 6: 1}
WALK_TBL = bytes(WALK.get(i, 0) for i in range(256))
RUN_RE = re.compile(b"\x01+")
WARP_SPRITES = {"WARPNPC", "HIDDEN_WARP_NPC", "45", "139", "GATE_SKYBLUE", "WARPNPC2"}


def read_mapcache(path):
    out = {}
    if not os.path.isfile(path):
        return out
    b = open(path, "rb").read()
    if len(b) < 8:
        return out
    cnt = struct.unpack_from("<H", b, 4)[0]
    p = 8
    for _ in range(cnt):
        name = b[p:p + 12].split(b"\0")[0].decode("latin-1")
        xs, ys, ln = struct.unpack_from("<hhi", b, p + 12)
        data = b[p + 20:p + 20 + ln]
        p += 20 + ln
        if name not in out:
            out[name] = (xs, ys, data)
    return out


def server_maps(root):
    maps = []
    seen = set()

    def rd(path):
        full = os.path.join(root, path)
        if not os.path.isfile(full):
            return
        for line in open(full, encoding="utf-8", errors="replace"):
            line = line.split("//")[0].strip()
            m = re.match(r"(map|delmap|import)\s*:\s*(\S+)", line)
            if not m:
                continue
            k, v = m.groups()
            if k == "import":
                rd(v)
            elif k == "map" and v not in seen:
                seen.add(v)
                maps.append(v)
            elif k == "delmap" and v in seen:
                seen.discard(v)
                maps.remove(v)

    rd("conf/maps_athena.conf")
    rd("conf/import/maps_athena.conf")
    return maps


def load_server_cells(root, names):
    caches = [read_mapcache(os.path.join(root, p)) for p in
              ("db/import/map_cache.dat", "db/re/map_cache.dat", "db/map_cache.dat")]
    res = {}
    for n in names:
        for i, c in enumerate(caches):
            if n in c:
                xs, ys, data = c[n]
                try:
                    cells = zlib.decompress(data)
                except zlib.error:
                    cells = None
                res[n] = (xs, ys, cells, ("import", "re", "db")[i])
                break
    return res


# ---------------- connectivity ----------------
class Comp:
    """以列區段＋併查集算 4 連通區（rAthena 斜走需兩側皆可走，4 連通即等價）。"""

    def __init__(self, xs, ys, cells):
        self.xs, self.ys = xs, ys
        self.walk = bytes(cells).translate(WALK_TBL)
        self.rows = []  # per y: list of (x0,x1,run_id)
        parent = []

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        prev = []
        for y in range(ys):
            row = []
            base = y * xs
            for m in RUN_RE.finditer(self.walk, base, base + xs):
                rid = len(parent)
                parent.append(rid)
                row.append((m.start() - base, m.end() - 1 - base, rid))
            # union with prev row overlaps
            j = 0
            for (a0, a1, ra) in row:
                while j < len(prev) and prev[j][1] < a0:
                    j += 1
                k = j
                while k < len(prev) and prev[k][0] <= a1:
                    rb = prev[k][2]
                    fa, fb = find(ra), find(rb)
                    if fa != fb:
                        parent[fa] = fb
                    k += 1
            self.rows.append(row)
            prev = row
        self.size = defaultdict(int)
        self.root_of = {}
        for row in self.rows:
            for (a0, a1, r) in row:
                f = find(r)
                self.root_of[r] = f
                self.size[f] += a1 - a0 + 1
        self.starts = [[a for (a, _, _) in row] for row in self.rows]
        self.main = max(self.size, key=self.size.get) if self.size else None
        self.total = sum(self.size.values())

    def walkable(self, x, y):
        return 0 <= x < self.xs and 0 <= y < self.ys and self.walk[y * self.xs + x] == 1

    def comp(self, x, y):
        if not (0 <= x < self.xs and 0 <= y < self.ys):
            return None
        row = self.rows[y]
        i = bisect.bisect_right(self.starts[y], x) - 1
        if i >= 0 and row[i][0] <= x <= row[i][1]:
            return self.root_of[row[i][2]]
        return None

    def nearest_walk(self, x, y, rmax=10):
        for r in range(1, rmax + 1):
            for dy in range(-r, r + 1):
                for dx in (-r, r) if abs(dy) != r else range(-r, r + 1):
                    if self.walkable(x + dx, y + dy):
                        return (x + dx, y + dy, r)
        return None

    def rect_walk(self, x0, y0, x1, y1):
        n = 0
        comps = set()
        for y in range(max(0, y0), min(self.ys - 1, y1) + 1):
            base = y * self.xs
            for x in range(max(0, x0), min(self.xs - 1, x1) + 1):
                if self.walk[base + x]:
                    n += 1
                    comps.add(self.comp(x, y))
        return n, comps


def maze_metric(c, samples=60, view=14, limit=32, seed=1):
    """抽樣可走格 A，看畫面內（切比雪夫 ≤view）同連通區的格 B，有多少走不到（路徑步數 > limit，rAthena MAX_WALKPATH）。
    回傳 (被拒比例%, 抽樣對數)。比例高＝玩家點得到卻走不過去、掛機追怪常失敗。"""
    import random
    rnd = random.Random(seed)
    xs, ys, w = c.xs, c.ys, c.walk
    cells = [i for i in range(0, xs * ys, 7) if w[i]]
    if not cells:
        return None
    tot = bad = 0
    for _ in range(samples):
        i0 = rnd.choice(cells)
        x0, y0 = i0 % xs, i0 // xs
        k0 = c.comp(x0, y0)
        dist = {i0: 0}
        frontier = [i0]
        for d in range(1, limit + 1):
            nf = []
            for i in frontier:
                x, y = i % xs, i // xs
                for dx in (-1, 0, 1):
                    nx = x + dx
                    if nx < 0 or nx >= xs or abs(nx - x0) > view + limit:
                        continue
                    for dy in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        ny = y + dy
                        if ny < 0 or ny >= ys:
                            continue
                        j = ny * xs + nx
                        if j in dist or not w[j]:
                            continue
                        if dx and dy and not (w[y * xs + nx] and w[ny * xs + x]):
                            continue
                        dist[j] = d
                        nf.append(j)
            frontier = nf
            if not frontier:
                break
        for y in range(max(0, y0 - view), min(ys, y0 + view + 1)):
            for x in range(max(0, x0 - view), min(xs, x0 + view + 1)):
                j = y * xs + x
                if j == i0 or not w[j]:
                    continue
                if c.comp(x, y) != k0:
                    continue
                tot += 1
                if j not in dist:
                    bad += 1
    return (round(100.0 * bad / tot, 2) if tot else 0.0, tot)


# ---------------- NPC scan ----------------
def npc_files(root):
    files, dels = [], set()
    seen = set()

    def rd(path):
        full = os.path.join(root, path)
        if not os.path.isfile(full):
            return
        raw = open(full, "rb").read()
        try:
            txt = raw.decode("utf-8")
        except UnicodeDecodeError:
            txt = raw.decode("cp950", "replace")
        for line in txt.splitlines():
            s = line.strip()
            if s.startswith("//"):
                continue
            m = re.match(r"(npc|delnpc|import)\s*:\s*(.+?)\s*$", s)
            if not m:
                continue
            k, v = m.groups()
            v = v.split("//")[0].strip()
            if k == "import":
                rd(v)
            elif k == "npc":
                if v not in seen:
                    seen.add(v)
                    files.append(v)
            else:
                dels.add(v)

    rd("npc/re/scripts_main.conf")
    return [f for f in files if f not in dels]


RE_HDR = re.compile(r"^([^\t,/][^\t,]*),(\d+),(\d+)(?:,(\d+))?(?:,(\d+))?\t(warp2?|monster|boss_monster|miniboss_monster)\t([^\t]*)\t(.*)$")
RE_HDR_NOXY = re.compile(r"^([^\t,/][^\t,]*)\t(monster|boss_monster|miniboss_monster)\t([^\t]*)\t(.*)$")
RE_TRIPLE = re.compile(r'(\w*)\s*\(?\s*"([A-Za-z0-9_@\-\.]{2,15})"\s*,\s*(\d+)\s*,\s*(\d+)\b')
RE_SCRIPTNPC = re.compile(r"^([^\t,/][^\t,]*),(\d+),(\d+),(\d+)\t(script(?:\(CLOAKED\))?|shop|cashshop|itemshop|pointshop|marketshop|duplicate\([^)]*\))\t([^\t]*)\t(.*)$")


def decode_npc(raw):
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp950", "replace")


def strip_comments(txt):
    txt = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), txt, flags=re.S)
    out = []
    for line in txt.splitlines():
        # 去行尾 // 註解（粗略：不在字串內）
        q = False
        cut = len(line)
        i = 0
        while i < len(line) - 1:
            c = line[i]
            if c == '"' and (i == 0 or line[i - 1] != "\\"):
                q = not q
            elif not q and c == "/" and line[i + 1] == "/":
                cut = i
                break
            i += 1
        out.append(line[:cut])
    return out


def scan_npcs(root, mapset):
    portals, spawns, warps, npcs = [], [], [], []
    files = npc_files(root)
    for rel in files:
        full = os.path.join(root, rel)
        if not os.path.isfile(full):
            continue
        lines = strip_comments(decode_npc(open(full, "rb").read()))
        for ln, line in enumerate(lines, 1):
            line = line.rstrip("\r")
            m = RE_HDR.match(line)
            if m:
                mp, x, y, a4, a5, kind, name, rest = m.groups()
                x, y = int(x), int(y)
                if kind.startswith("warp"):
                    mm = re.match(r"\s*(\d+),(\d+),([^,]+),(\d+),(\d+)", rest)
                    if mm:
                        portals.append(dict(file=rel, line=ln, map=mp, x=x, y=y, xs=int(mm.group(1)), ys=int(mm.group(2)),
                                            to=mm.group(3).strip(), tx=int(mm.group(4)), ty=int(mm.group(5)), name=name))
                else:
                    mm = re.match(r"\s*(-?\d+|[A-Za-z_]\w*),(\d+)", rest)
                    spawns.append(dict(file=rel, line=ln, map=mp, x=x, y=y, xs=int(a4 or 0), ys=int(a5 or 0),
                                       mob=mm.group(1) if mm else rest[:20], num=int(mm.group(2)) if mm else 0))
                continue
            m = RE_HDR_NOXY.match(line)
            if m:
                mp, kind, name, rest = m.groups()
                mm = re.match(r"\s*(-?\d+|[A-Za-z_]\w*),(\d+)", rest)
                spawns.append(dict(file=rel, line=ln, map=mp, x=0, y=0, xs=0, ys=0,
                                   mob=mm.group(1) if mm else rest[:20], num=int(mm.group(2)) if mm else 0))
                continue
            m = RE_SCRIPTNPC.match(line)
            if m:
                t = re.match(r"\s*[^,{\s]+,(\d+),(\d+)\s*(?:,\s*\{|$)", m.group(7))
                npcs.append(dict(file=rel, line=ln, map=m.group(1), x=int(m.group(2)), y=int(m.group(3)), name=m.group(6),
                                 txs=int(t.group(1)) if t else 0, tys=int(t.group(2)) if t else 0,
                                 sprite=m.group(7).split(",")[0].strip()))
            for t in RE_TRIPLE.finditer(line):
                kw, mp, x, y = t.group(1), t.group(2), int(t.group(3)), int(t.group(4))
                if mp not in mapset:
                    continue
                kwl = kw.lower()
                if kwl in ("monster", "areamonster", "getmapxy", "setcell", "checkcell", "getfreecell", "areawarp",
                           "areaannounce", "makeitem", "setwall", "delwall", "areapercentheal", "viewpoint",
                           "getareausers", "getareadropitem", "killmonster", "cleanarea", "unitwalk", "movenpc",
                           "mapannounce", "getunits", "getmapunits", "createnpc", "instance_mapname", "pcblockmove",
                           "areamobuseskill", "getareaunits", "bg_monster", "makepet", "setmapflag"):
                    if kwl not in ("monster",):
                        continue
                warps.append(dict(file=rel, line=ln, kw=kw, map=mp, x=x, y=y, src=line.strip()[:160]))
    return files, portals, spawns, warps, npcs


# ---------------- main ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", default=os.path.join(DESK, "開服"))
    ap.add_argument("--client", default=os.path.join(DESK, "自由仙境"))
    ap.add_argument("--web", default=r"D:\web_grf_out")
    ap.add_argument("--no-web", action="store_true")
    ap.add_argument("--no-client", action="store_true")
    ap.add_argument("--maps", default="")
    ap.add_argument("--maze", action="store_true", help="另算有刷怪地圖的迷宮度（較慢）")
    ap.add_argument("--out", default=os.path.join(os.environ.get("TEMP", "."), "map_stuck_scan"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    maps = server_maps(a.server)
    if a.maps:
        maps = [m for m in maps if m in set(a.maps.split(","))]
    print("伺服器地圖", len(maps))
    sc = load_server_cells(a.server, maps)
    print("map_cache 找到", len(sc))
    comps = {}
    for n, (xs, ys, cells, src) in sc.items():
        if cells and len(cells) == xs * ys:
            comps[n] = Comp(xs, ys, cells)

    result = {"maps": {}, "portals": [], "spawns": [], "warps": []}

    # client / web compare
    sources = []
    if not a.no_client:
        print("讀客戶端 GRF 索引…")
        # freero.exe 只讀 DATA.INI 的 0=～9=，10= 以後不會載入
        sources.append(Source("desktop", [a.client], os.path.join(a.client, "DATA.INI"), a.client, max_key=9))
    if not a.no_web and os.path.isdir(a.web):
        print("讀網頁 GRF 索引…")
        sources.append(Source("web", [a.client], os.path.join(a.web, "DATA.INI"), a.web))
    for n in maps:
        info = {"server": None}
        if n not in sc:
            info["server"] = "NO_MAPCACHE"
        else:
            xs, ys, cells, src = sc[n]
            c = comps.get(n)
            info["server"] = dict(xs=xs, ys=ys, cache=src, walk=c.total if c else None,
                                  comps=len(c.size) if c else None,
                                  main=c.size[c.main] if c and c.main is not None else 0)
        for s in sources:
            d = {}
            (rg, hits) = s.get(n, ".gat")
            rr, _ = s.get(n, ".rsw")
            rn, _ = s.get(n, ".gnd")
            d["gat_from"] = rg[0] if rg else None
            d["gat_hits"] = hits
            d["rsw"] = (rr[0], rsw_build(rr[1])) if rr else None
            if rr and parse_rsw and s.label == "desktop":
                try:
                    o = parse_rsw(rr[1])
                    cnt = defaultdict(int)
                    for ob in o["objects"]:
                        cnt[ob["type"]] += 1
                    d["rsw_objs"] = dict(model=cnt[1], light=cnt[2], sound=cnt[3], effect=cnt[4])
                except Exception as ex:
                    d["rsw_objs"] = "PARSE_FAIL: %s" % ex
            d["gnd"] = rn[0] if rn else None
            if rg:
                g = parse_gat(rg[1])
                if g is None:
                    d["gat"] = "UNREADABLE" if rg[1] not in (b"ENCRYPTED", b"BADZLIB") else rg[1].decode()
                else:
                    w, h, types = g
                    d["gat"] = dict(w=w, h=h)
                    if n in sc and sc[n][2]:
                        xs, ys, cells, _ = sc[n]
                        if (w, h) != (xs, ys):
                            d["gat"]["size_mismatch"] = True
                        else:
                            diff = 0
                            s_walk_c_block = 0
                            c_walk_s_block = 0
                            ex = []
                            swb = bytes(cells).translate(WALK_TBL)
                            cwb = types.translate(WALK_TBL)
                            if swb != cwb:
                                for i, (sw, cw) in enumerate(zip(swb, cwb)):
                                    if sw != cw:
                                        diff += 1
                                        if sw:
                                            s_walk_c_block += 1
                                        else:
                                            c_walk_s_block += 1
                                        if len(ex) < 5:
                                            ex.append((i % w, i // w, cells[i], types[i]))
                            cwalk = cwb.count(1)
                            d["gat"].update(diff=diff, srv_walk_cli_block=s_walk_c_block,
                                            cli_walk_srv_block=c_walk_s_block, cli_walk=cwalk, examples=ex)
                            # 次要來源是否不同（被覆蓋）
            info[s.label] = d
        result["maps"][n] = info

    # NPC
    print("掃 NPC…")
    mapset = set(maps)
    files, portals, spawns, warps, npcs = scan_npcs(a.server, mapset)
    print("NPC 檔", len(files), "portal", len(portals), "spawn", len(spawns), "script 座標", len(warps))

    # entries per map
    entries = defaultdict(list)
    for p in portals:
        entries[p["to"]].append((p["tx"], p["ty"]))
    for w in warps:
        if w["kw"].lower() != "monster":
            entries[w["map"]].append((w["x"], w["y"]))
    portal_by_map = defaultdict(list)
    for p in portals:
        portal_by_map[p["map"]].append(p)

    def check_dest(mp, x, y):
        c = comps.get(mp)
        if mp not in sc:
            return "NO_MAP"
        if c is None:
            return "NO_CELLS"
        if x == 0 and y == 0:
            return "RANDOM"
        if not (0 <= x < c.xs and 0 <= y < c.ys):
            return "OUT_OF_BOUNDS"
        if not c.walkable(x, y):
            nw = c.nearest_walk(x, y)
            return "BLOCKED(近可走 %s)" % (("%d,%d 距%d" % nw) if nw else "無")
        k = c.comp(x, y)
        if k != c.main:
            ex = comp_has_exit(mp, k)
            if ex:
                return "ISLAND_WITH_EXIT(%d格/主區%d；%s)" % (c.size[k], c.size[c.main], ex)
            return "ISLAND_NO_EXIT(%d格/主區%d)" % (c.size[k], c.size[c.main])
        return "OK"

    touch_by_map = defaultdict(list)
    npc_by_map = defaultdict(list)
    for q in npcs:
        npc_by_map[q["map"]].append(q)
        if q["txs"] or q["tys"]:
            touch_by_map[q["map"]].append(q)

    def in_portal(mp, x, y, exclude=None):
        hits = []
        for p in portal_by_map.get(mp, []):
            if p is exclude:
                continue
            if abs(x - p["x"]) <= p["xs"] and abs(y - p["y"]) <= p["ys"]:
                hits.append(p)
        for q in touch_by_map.get(mp, []):
            if q["sprite"] not in WARP_SPRITES:
                continue  # 只算傳送型 OnTouch（任務觸發型不算來回傳送）
            if abs(x - q["x"]) <= q["txs"] and abs(y - q["y"]) <= q["tys"]:
                hits.append(dict(file=q["file"], line=q["line"], x=q["x"], y=q["y"], to="(OnTouch NPC %s)" % q["name"],
                                 tx=0, ty=0))
        return hits

    def comp_has_exit(mp, k):
        c = comps[mp]
        for p in portal_by_map.get(mp, []):
            n, cs = c.rect_walk(p["x"] - p["xs"], p["y"] - p["ys"], p["x"] + p["xs"], p["y"] + p["ys"])
            if k in cs:
                return "portal %s:%d" % (p["file"], p["line"])
        for q in npc_by_map.get(mp, []):
            r = max(q["txs"], q["tys"], 3)
            n, cs = c.rect_walk(q["x"] - r, q["y"] - r, q["x"] + r, q["y"] + r)
            if k in cs:
                return "npc %s %s:%d" % (q["name"], q["file"], q["line"])
        return None

    for p in portals:
        st = check_dest(p["to"], p["tx"], p["ty"])
        loop = in_portal(p["to"], p["tx"], p["ty"])
        src_ok = check_dest(p["map"], p["x"], p["y"])
        r = dict(p, dest=st, src=src_ok)
        if loop:
            r["lands_in_portal"] = ["%s:%s(%d,%d)->%s,%d,%d" % (q["file"], q["line"], q["x"], q["y"], q["to"], q["tx"], q["ty"]) for q in loop]
        # 來源 portal 觸發區內有無可走格
        c = comps.get(p["map"])
        if c:
            n, _ = c.rect_walk(p["x"] - p["xs"], p["y"] - p["ys"], p["x"] + p["xs"], p["y"] + p["ys"])
            r["trigger_walk"] = n
        result["portals"].append(r)

    for w in warps:
        st = check_dest(w["map"], w["x"], w["y"])
        r = dict(w, dest=st)
        loop = in_portal(w["map"], w["x"], w["y"])
        if loop and w["kw"].lower() != "monster":
            r["lands_in_portal"] = ["%s:%s(%d,%d)->%s" % (q["file"], q["line"], q["x"], q["y"], q["to"]) for q in loop]
        result["warps"].append(r)

    for s in spawns:
        c = comps.get(s["map"])
        r = dict(s)
        if s["map"] not in sc:
            r["status"] = "NO_MAP"
        elif c is None:
            r["status"] = "NO_CELLS"
        elif s["x"] == 0 or s["y"] == 0 or (s["xs"] == 0 and s["ys"] == 0 and (s["x"] == 0 and s["y"] == 0)):
            r["status"] = "RANDOM"
        else:
            xs, ys = s["xs"], s["ys"]
            n, cs = c.rect_walk(s["x"] - xs, s["y"] - ys, s["x"] + xs, s["y"] + ys)
            r["walk_cells"] = n
            r["status"] = "OK" if n else "NO_WALKABLE"
            if n and c.main not in cs:
                r["status"] = "ISLAND_ONLY"
        result["spawns"].append(r)

    # 孤島／不可達比例（隨機刷怪會刷進玩家到不了的區塊）
    for n, c in comps.items():
        ent = entries.get(n, [])
        reach = set()
        for (x, y) in ent:
            k = c.comp(x, y)
            if k is not None:
                reach.add(k)
            else:
                nw = c.nearest_walk(x, y, 3)
                if nw:
                    reach.add(c.comp(nw[0], nw[1]))
        if not reach and c.main is not None:
            reach.add(c.main)  # 無已知入口時假設主區
        unreach = sum(sz for k, sz in c.size.items() if k not in reach)
        small = sorted((sz for k, sz in c.size.items() if k not in reach), reverse=True)[:5]
        mi = result["maps"].setdefault(n, {})
        mi["reach"] = dict(entries=len(ent), comps=len(c.size), reach_comps=len(reach),
                           unreach_cells=unreach, unreach_pct=round(100.0 * unreach / c.total, 2) if c.total else 0,
                           top_unreach=small)

    rand_spawn = defaultdict(int)
    for s in result["spawns"]:
        if s.get("status") == "RANDOM":
            rand_spawn[s["map"]] += s["num"]
    for n, v in rand_spawn.items():
        result["maps"].setdefault(n, {})["random_spawn_mobs"] = v

    if a.maze:
        print("算迷宮度（有刷怪的地圖）…")
        for n in sorted(rand_spawn):
            if n in comps:
                result["maps"][n]["maze"] = maze_metric(comps[n])

    with open(os.path.join(a.out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1, default=str)
    print("寫入", os.path.join(a.out, "result.json"))
    write_summary(result, os.path.join(a.out, "summary.txt"))
    print("寫入", os.path.join(a.out, "summary.txt"))


def write_summary(r, path):
    M = r["maps"]
    out = []
    P = out.append

    def blocked_dist(st):
        m = re.search(r"距(\d+)", st)
        return int(m.group(1)) if m else 99

    def serious(st):
        if st.startswith("BLOCKED"):
            return blocked_dist(st) >= 2
        return st.startswith(("ISLAND_NO_EXIT", "NO_MAP", "NO_CELLS"))

    P("### 1. 伺服器 vs 客戶端 gat 不一致（可走格不同／尺寸不同／缺檔）")
    for lab in ("desktop", "web"):
        miss, diff = [], []
        for n, i in M.items():
            d = i.get(lab)
            if not d:
                continue
            if not d.get("gat_from"):
                miss.append(n)
                continue
            g = d["gat"]
            if isinstance(g, dict) and (g.get("size_mismatch") or g.get("diff")):
                diff.append((n, g, d["gat_from"]))
        P("[%s] 不一致 %d 張：" % (lab, len(diff)))
        for n, g, src in sorted(diff, key=lambda t: -(t[1].get("diff") or 10 ** 9)):
            P("  %s 來源=%s %s" % (n, src, json.dumps(g, ensure_ascii=False)))
        P("[%s] 客戶端讀不到 gat %d 張：%s" % (lab, len(miss), " ".join(sorted(miss))))
    P("")
    P("### 2. 地圖傳送門（portal）落點問題")
    for p in r["portals"]:
        if serious(p["dest"]) or p.get("lands_in_portal") or p.get("trigger_walk") == 0:
            P("  %s:%d %s,%d,%d(%d,%d) -> %s,%d,%d | %s | 觸發區可走格=%s | 落點在傳送區=%s" % (
                p["file"], p["line"], p["map"], p["x"], p["y"], p["xs"], p["ys"], p["to"], p["tx"], p["ty"], p["dest"],
                p.get("trigger_walk"), p.get("lands_in_portal")))
    P("")
    P("### 3. 腳本 warp 類落點問題（BLOCKED 距≥2／孤島無出口／越界／落在傳送區）")
    for w in r["warps"]:
        if w["kw"].lower() == "monster":
            continue
        st = w["dest"]
        oob = st == "OUT_OF_BOUNDS" and w["x"] < 1000 and w["y"] < 1000
        if serious(st) or oob or w.get("lands_in_portal"):
            P("  %s:%d [%s] %s,%d,%d | %s | 傳送區=%s | %s" % (w["file"], w["line"], w["kw"], w["map"], w["x"], w["y"], st,
                                                         w.get("lands_in_portal"), w["src"][:120]))
    P("")
    P("### 3b. 腳本 warp 落點在牆上但旁邊 1 格可走（多半無感，列參考）")
    for w in r["warps"]:
        if w["kw"].lower() != "monster" and w["dest"].startswith("BLOCKED") and blocked_dist(w["dest"]) == 1:
            P("  %s:%d %s,%d,%d | %s" % (w["file"], w["line"], w["map"], w["x"], w["y"], w["dest"]))
    P("")
    P("### 4. 刷怪範圍問題（固定範圍內沒有可走格／只落在孤島）")
    for s in r["spawns"]:
        if s["status"] not in ("OK", "RANDOM"):
            P("  %s:%d %s,%d,%d,%d,%d mob=%s x%d | %s" % (s["file"], s["line"], s["map"], s["x"], s["y"], s["xs"], s["ys"],
                                                       s["mob"], s["num"], s["status"]))
    for w in r["warps"]:
        if w["kw"].lower() == "monster" and serious(w["dest"]):
            P("  [腳本 monster] %s:%d %s,%d,%d | %s" % (w["file"], w["line"], w["map"], w["x"], w["y"], w["dest"]))
    P("")
    P("### 5. 全圖隨機刷怪會刷進「沒入口可達」區塊的比例（掛機／玩家追不到的怪）")
    rows = []
    for n, i in M.items():
        rs, rc = i.get("random_spawn_mobs"), i.get("reach")
        if rs and rc and rc["unreach_pct"] > 0:
            rows.append((rc["unreach_pct"], n, rs, rc))
    for x in sorted(rows, reverse=True):
        P("  %6.2f%% %s 隨機怪=%d 區塊=%d 不可達格=%d 前5大=%s" % (x[0], x[1], x[2], x[3]["comps"], x[3]["unreach_cells"],
                                                       x[3]["top_unreach"]))
    P("")
    P("### 6. 迷宮度：畫面內同區塊的格子，32 步內走不到的比例（點了不動／掛機追怪失敗）")
    rows = [(i["maze"][0], n, i.get("random_spawn_mobs"), i["server"].get("walk")) for n, i in M.items() if i.get("maze")]
    for x in sorted(rows, reverse=True):
        if x[0] >= 3:
            P("  %6.2f%% %s 隨機怪=%s 可走格=%s" % x)
    P("")
    P("### 7. 地圖物件量（客戶端渲染負擔：特效＋光源多＝FPS 掉）前 40")
    rows = []
    for n, i in M.items():
        d = i.get("desktop") or {}
        o = d.get("rsw_objs")
        if isinstance(o, dict):
            rows.append((o["effect"] + o["light"] + o["model"], n, o, d.get("rsw"), i.get("random_spawn_mobs")))
        elif o:
            P("  RSW 解析失敗 %s %s %s" % (n, d.get("rsw"), o))
    for x in sorted(rows, key=lambda t: -t[0])[:40]:
        P("  %s %s rsw=%s 隨機怪=%s" % (x[1], x[2], x[3], x[4]))
    open(path, "w", encoding="utf-8").write("\n".join(out))


if __name__ == "__main__":
    main()
