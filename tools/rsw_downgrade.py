# -*- coding: utf-8 -*-
"""RSW / GND / GAT 結構解析與 RSW 降版工具（自由仙境）

用法：
  python tools\\rsw_downgrade.py info <檔.rsw|.gnd|.gat> ...
      解析並列出結構（欄位偏移、物件統計、是否剛好讀到檔尾）。
  python tools\\rsw_downgrade.py convert <輸入.rsw> <輸出.rsw> [--build 185] [--to-25 <輸入.gnd> <輸出.gnd>]
      完整重寫 RSW：
        預設：RSW 2.6 build>=186 → 2.6 build 185（每個模型物件移除 build>=186 多出的 1 byte）
              2.7 → 2.6（另移除 header 的 2.7 額外陣列、模型的 2.7 額外 int32；會遺失資料，需加 --allow-27）
        --to-25：再降成 RSW 2.5（水面從 GND 1.8/1.9 搬回 RSW），GND 同時降為 1.7（移除檔尾水面區塊）
  python tools\\rsw_downgrade.py verify <原檔.rsw> <新檔.rsw> [<原.gnd> <新.gnd>]
      兩檔各自解析，逐欄比對；只允許「被移除的欄位」不同。
  python tools\\rsw_downgrade.py refs <檔.rsw> [<檔.gnd>]
      列出引用資源（模型、地面貼圖、音效、水面貼圖、ini/src）。

結構依據：
  roBrowserLegacy src/Loaders/World.js / Ground.js / Altitude.js，
  以及 freero.exe（2025-07-16）RSW 載入函式反組譯：模型物件在
  version==2.6 且 build>=186(0xBA) 時多讀 1 byte、version>=2.7 再多讀 1 個 int32；
  header 的 build 檢查函式（0x72BAD0）在本服 exe 已固定回傳「支援」。
"""
import struct
import sys
import os
import hashlib

MODEL_EXTRA_BUILD = 186  # 2.6 build >= 186 時模型多 1 byte
QUADTREE_NODES = 1365    # 2.1+ quadtree：4 層四分樹（1+4+16+64+256+1024）
QUADTREE_NODE_SIZE = 48  # 每節點 12 個 float（max xyz、min xyz、halfsize xyz、center xyz）


class Reader:
    def __init__(self, data):
        self.d = data
        self.p = 0

    def take(self, n):
        if self.p + n > len(self.d):
            raise ValueError("讀取越界：offset %d 需要 %d bytes，檔長 %d" % (self.p, n, len(self.d)))
        b = self.d[self.p:self.p + n]
        self.p += n
        return b

    def u8(self):
        return self.take(1)[0]

    def i32(self):
        return struct.unpack("<i", self.take(4))[0]

    def u32(self):
        return struct.unpack("<I", self.take(4))[0]

    def f32(self):
        return struct.unpack("<f", self.take(4))[0]

    def floats(self, n):
        return list(struct.unpack("<%df" % n, self.take(4 * n)))


def cstr(b):
    return b.split(b"\0", 1)[0]


def ver_ge(v, major, minor):
    return v >= (major, minor)


def model_has_extra(v, build):
    # 與 freero.exe 相同：major>2，或 2.6 以上且 build>=186
    return v[0] > 2 or (v >= (2, 6) and (build or 0) >= MODEL_EXTRA_BUILD)


# ---------------------------------------------------------------- RSW

def parse_rsw(data):
    r = Reader(data)
    o = {"fields": []}  # (offset, size, name)

    def mark(name, size):
        o["fields"].append((r.p, size, name))

    mark("magic", 4)
    if r.take(4) != b"GRSW":
        raise ValueError("不是 GRSW")
    mark("version(major,minor)", 2)
    major, minor = r.u8(), r.u8()
    v = (major, minor)
    o["version"] = v
    o["build"] = None
    o["flag"] = None
    if ver_ge(v, 2, 5):
        mark("build(int32)", 4)
        o["build"] = r.u32()
    if ver_ge(v, 2, 2):
        mark("flag(u8)", 1)
        o["flag"] = r.u8()
    for k in ("ini", "gnd", "gat"):
        mark(k + "[40]", 40)
        o[k] = r.take(40)
    o["src"] = None
    if ver_ge(v, 1, 4):
        mark("src[40]", 40)
        o["src"] = r.take(40)
    o["water"] = None
    if v < (2, 6):
        w = {}
        if ver_ge(v, 1, 3):
            mark("water.level(f)", 4)
            w["level"] = r.take(4)
        if ver_ge(v, 1, 8):
            mark("water.type,waveHeight,waveSpeed,wavePitch", 16)
            w["type"], w["waveHeight"], w["waveSpeed"], w["wavePitch"] = r.take(4), r.take(4), r.take(4), r.take(4)
        if ver_ge(v, 1, 9):
            mark("water.animSpeed(i)", 4)
            w["animSpeed"] = r.take(4)
        o["water"] = w
    o["light"] = None
    if ver_ge(v, 1, 5):
        mark("light.longitude,latitude(i,i) diffuse[3f] ambient[3f]", 32)
        o["light"] = r.take(32)
        if ver_ge(v, 1, 7):
            mark("light.intensity(f)", 4)
            o["light"] += r.take(4)
    o["ground"] = None
    if ver_ge(v, 1, 6):
        mark("ground.top,bottom,left,right(4i)", 16)
        o["ground"] = r.take(16)
    o["v27_list"] = None
    if ver_ge(v, 2, 7):
        mark("v2.7 count+int32[count]", None)
        n = r.i32()
        o["v27_list"] = [r.i32() for _ in range(n)]
    mark("object_count(i)", 4)
    count = r.i32()
    o["object_offset"] = r.p
    objs = []
    for _ in range(count):
        start = r.p
        t = r.i32()
        ob = {"type": t, "offset": start}
        if t == 1:
            if ver_ge(v, 1, 3):
                ob["name"] = r.take(40)
                ob["animType"] = r.take(4)
                ob["animSpeed"] = r.take(4)
                ob["blockType"] = r.take(4)
            ob["extra_b186"] = None
            if model_has_extra(v, o["build"]):
                ob["extra_b186"] = r.u8()
            ob["extra_v27"] = None
            if ver_ge(v, 2, 7):
                ob["extra_v27"] = r.take(4)
            ob["file"] = r.take(80)
            ob["node"] = r.take(80)
            ob["xform"] = r.take(36)  # pos[3f] rot[3f] scale[3f]
        elif t == 2:
            ob["name"] = r.take(80)
            ob["body"] = r.take(28)  # pos[3f] color[3] range(f)
        elif t == 3:
            ob["name"] = r.take(80)
            ob["file"] = r.take(80)
            ob["body"] = r.take(28)  # pos[3f] vol(f) width(i) height(i) range(f)
            ob["cycle"] = r.take(4) if ver_ge(v, 2, 0) else None
        elif t == 4:
            ob["name"] = r.take(80)
            ob["body"] = r.take(36)  # pos[3f] id(i) delay(f) param[4f]
        else:
            raise ValueError("未知物件型別 %d @ offset %d" % (t, start))
        ob["size"] = r.p - start
        objs.append(ob)
    o["objects"] = objs
    o["quadtree_offset"] = r.p
    o["quadtree"] = b""
    if ver_ge(v, 2, 1):
        o["quadtree"] = r.take(QUADTREE_NODES * QUADTREE_NODE_SIZE)
    o["trailing"] = data[r.p:]
    o["size"] = len(data)
    return o


def write_rsw(o, version, build):
    v = version
    out = bytearray(b"GRSW")
    out += bytes(v)
    if ver_ge(v, 2, 5):
        out += struct.pack("<I", build)
    if ver_ge(v, 2, 2):
        out += bytes([o["flag"] or 0])
    out += o["ini"] + o["gnd"] + o["gat"]
    if ver_ge(v, 1, 4):
        out += o["src"]
    if v < (2, 6):
        w = o["water"]
        out += w["level"] + w["type"] + w["waveHeight"] + w["waveSpeed"] + w["wavePitch"] + w["animSpeed"]
    out += o["light"]
    out += o["ground"]
    if ver_ge(v, 2, 7):
        lst = o["v27_list"] or []
        out += struct.pack("<i", len(lst)) + b"".join(struct.pack("<i", x) for x in lst)
    out += struct.pack("<i", len(o["objects"]))
    for ob in o["objects"]:
        out += struct.pack("<i", ob["type"])
        t = ob["type"]
        if t == 1:
            out += ob["name"] + ob["animType"] + ob["animSpeed"] + ob["blockType"]
            if model_has_extra(v, build):
                out += bytes([ob["extra_b186"] or 0])
            if ver_ge(v, 2, 7):
                out += ob["extra_v27"] or b"\0\0\0\0"
            out += ob["file"] + ob["node"] + ob["xform"]
        elif t == 2:
            out += ob["name"] + ob["body"]
        elif t == 3:
            out += ob["name"] + ob["file"] + ob["body"]
            if ver_ge(v, 2, 0):
                out += ob["cycle"] or b"\0\0\0\0"
        elif t == 4:
            out += ob["name"] + ob["body"]
    out += o["quadtree"]
    out += o["trailing"]
    return bytes(out)


# ---------------------------------------------------------------- GND

def parse_gnd(data):
    r = Reader(data)
    o = {}
    if r.take(4) != b"GRGN":
        raise ValueError("不是 GRGN")
    o["version"] = (r.u8(), r.u8())
    o["width"], o["height"] = r.i32(), r.i32()
    o["zoom"] = r.f32()
    n, ln = r.i32(), r.i32()
    o["tex_count"], o["tex_len"] = n, ln
    o["textures"] = [cstr(r.take(ln)) for _ in range(n)]
    lm_count, px, py, cs = r.i32(), r.i32(), r.i32(), r.i32()
    o["lightmaps"] = (lm_count, px, py, cs)
    r.take(lm_count * px * py * cs * 4)
    tiles = r.i32()
    o["tile_count"] = tiles
    r.take(tiles * 40)
    o["surface_offset"] = r.p
    r.take(o["width"] * o["height"] * 28)
    o["water_offset"] = r.p
    o["water"] = None
    if o["version"] >= (1, 8):
        w = {}
        w["raw_global"] = r.take(24)  # level(f) type(i) waveHeight(f) waveSpeed(f) wavePitch(f) animSpeed(i)
        w["level"], w["type"], w["waveHeight"], w["waveSpeed"], w["wavePitch"], w["animSpeed"] = struct.unpack("<fifffi", w["raw_global"])
        w["splitW"], w["splitH"] = r.i32(), r.i32()
        w["zones"] = []
        if o["version"] >= (1, 9):
            for _ in range(w["splitW"] * w["splitH"]):
                w["zones"].append(r.take(24))
        o["water"] = w
    o["trailing"] = data[r.p:]
    o["size"] = len(data)
    return o


def gnd_strip_water(data, g):
    """GND 1.8/1.9 → 1.7：只截掉檔尾水面區塊並改版本號，其餘位元組不動。"""
    out = bytearray(data[:g["water_offset"]])
    out[4], out[5] = 1, 7
    return bytes(out)


# ---------------------------------------------------------------- GAT

def parse_gat(data):
    r = Reader(data)
    if r.take(4) != b"GRAT":
        raise ValueError("不是 GRAT")
    o = {"version": (r.u8(), r.u8())}
    o["width"], o["height"] = r.i32(), r.i32()
    r.take(o["width"] * o["height"] * 20)  # 4 個高度 float＋type int
    o["trailing"] = data[r.p:]
    o["size"] = len(data)
    return o


# ---------------------------------------------------------------- 報告／比對

def rsw_summary(o):
    from collections import Counter
    c = Counter(ob["type"] for ob in o["objects"])
    sizes = Counter((ob["type"], ob["size"]) for ob in o["objects"])
    extra = Counter(ob.get("extra_b186") for ob in o["objects"] if ob["type"] == 1)
    return {
        "version": "%d.%d" % o["version"], "build": o["build"], "flag": o["flag"],
        "ini": cstr(o["ini"]), "gnd": cstr(o["gnd"]), "gat": cstr(o["gat"]), "src": cstr(o["src"] or b""),
        "objects": len(o["objects"]), "models": c[1], "lights": c[2], "sounds": c[3], "effects": c[4],
        "object_sizes": dict(sizes), "model_extra_byte_values": dict(extra),
        "object_offset": o["object_offset"], "quadtree_offset": o["quadtree_offset"],
        "quadtree_bytes": len(o["quadtree"]), "trailing_bytes": len(o["trailing"]), "size": o["size"],
    }


def rsw_semantic(o):
    """比對用：去掉版本相關欄位後的內容。"""
    objs = []
    for ob in o["objects"]:
        objs.append(tuple((k, ob[k]) for k in sorted(ob) if k not in ("offset", "size", "extra_b186", "extra_v27")))
    return {
        "flag": o["flag"], "ini": o["ini"], "gnd": o["gnd"], "gat": o["gat"], "src": o["src"],
        "light": o["light"], "ground": o["ground"], "objects": objs,
        "quadtree": o["quadtree"], "trailing": o["trailing"],
    }


def verify(orig_path, new_path, gnd_orig=None, gnd_new=None):
    a = parse_rsw(open(orig_path, "rb").read())
    b = parse_rsw(open(new_path, "rb").read())
    sa, sb = rsw_semantic(a), rsw_semantic(b)
    problems = []
    for k in sa:
        if k == "objects":
            if len(sa[k]) != len(sb[k]):
                problems.append("物件數不同 %d vs %d" % (len(sa[k]), len(sb[k])))
            else:
                diff = sum(1 for x, y in zip(sa[k], sb[k]) if x != y)
                if diff:
                    problems.append("物件內容不同 %d 個" % diff)
        elif sa[k] != sb[k]:
            problems.append("欄位不同：" + k)
    # 水面：原 2.6 → 新 2.5 時比對 GND 水面＝新 RSW 水面
    if gnd_orig and b["version"] < (2, 6):
        g = parse_gnd(open(gnd_orig, "rb").read())
        w = b["water"]
        raw = w["level"] + w["type"] + w["waveHeight"] + w["waveSpeed"] + w["wavePitch"] + w["animSpeed"]
        if raw != g["water"]["raw_global"]:
            problems.append("RSW 2.5 水面與原 GND 水面不同")
        if gnd_new:
            gn = open(gnd_new, "rb").read()
            go = open(gnd_orig, "rb").read()
            if gn[6:] != go[6:g["water_offset"]]:
                problems.append("GND 主體（水面前）位元組不同")
    for p, o in ((orig_path, a), (new_path, b)):
        if o["trailing"]:
            problems.append("%s 檔尾多 %d bytes 無法解釋" % (os.path.basename(p), len(o["trailing"])))
    return a, b, problems


def refs(rsw, gnd=None):
    out = {"model": set(), "texture": set(), "wav": set(), "other": set()}
    for ob in rsw["objects"]:
        if ob["type"] == 1:
            out["model"].add(cstr(ob["file"]))
        elif ob["type"] == 3:
            out["wav"].add(cstr(ob["file"]))
    for k in ("ini", "src"):
        if rsw.get(k) and cstr(rsw[k]):
            out["other"].add(cstr(rsw[k]))
    if gnd:
        for t in gnd["textures"]:
            out["texture"].add(t)
    return out


def md5(b):
    return hashlib.md5(b).hexdigest().upper()


# ---------------------------------------------------------------- CLI

def cmd_info(paths):
    for p in paths:
        d = open(p, "rb").read()
        ext = p.lower().rsplit(".", 1)[-1]
        print("==", p, len(d), "bytes", md5(d))
        if ext == "rsw":
            o = parse_rsw(d)
            for off, size, name in o["fields"]:
                print("  @%-5d %-5s %s" % (off, size if size is not None else "var", name))
            for k, v in rsw_summary(o).items():
                print("  %s: %s" % (k, v))
        elif ext == "gnd":
            o = parse_gnd(d)
            w = o["water"]
            print("  version %d.%d  %dx%d  zoom %.1f  textures %d  lightmaps %s  tiles %d  surface@%d water@%d trailing %d" % (
                o["version"] + (o["width"], o["height"], o["zoom"], o["tex_count"], o["lightmaps"], o["tile_count"],
                                o["surface_offset"], o["water_offset"], len(o["trailing"]))))
            if w:
                print("  water level %.3f type %d waveH %.3f speed %.3f pitch %.3f anim %d split %dx%d zones %d (distinct %d)" % (
                    w["level"], w["type"], w["waveHeight"], w["waveSpeed"], w["wavePitch"], w["animSpeed"],
                    w["splitW"], w["splitH"], len(w["zones"]), len(set(w["zones"]))))
        elif ext == "gat":
            o = parse_gat(d)
            print("  version %d.%d  %dx%d  trailing %d" % (o["version"] + (o["width"], o["height"], len(o["trailing"]))))


def cmd_convert(argv):
    src, dst = argv[0], argv[1]
    build = 185
    if "--build" in argv:
        build = int(argv[argv.index("--build") + 1])
    if build >= MODEL_EXTRA_BUILD:
        sys.exit("--build 必須 < %d" % MODEL_EXTRA_BUILD)
    o = parse_rsw(open(src, "rb").read())
    if o["trailing"]:
        sys.exit("原檔解析後仍有 %d bytes 無法解釋，停止" % len(o["trailing"]))
    if o["version"] > (2, 6) and "--allow-27" not in argv:
        sys.exit("原檔是 %d.%d：降到 2.6 會丟掉 2.7 專有資料，確定請加 --allow-27" % o["version"])
    if "--to-25" in argv:
        i = argv.index("--to-25")
        gsrc, gdst = argv[i + 1], argv[i + 2]
        gd = open(gsrc, "rb").read()
        g = parse_gnd(gd)
        if not g["water"]:
            sys.exit("GND 沒有水面資料（<1.8），不需 --to-25")
        if len(set(g["water"]["zones"])) > 1:
            print("警告：GND 1.9 有 %d 種不同分區水面，2.5 只能放一組（使用全域值）" % len(set(g["water"]["zones"])))
        raw = g["water"]["raw_global"]
        o["water"] = {"level": raw[0:4], "type": raw[4:8], "waveHeight": raw[8:12], "waveSpeed": raw[12:16],
                      "wavePitch": raw[16:20], "animSpeed": raw[20:24]}
        out = write_rsw(o, (2, 5), build)
        open(gdst, "wb").write(gnd_strip_water(gd, g))
        print("GND", gsrc, "→", gdst, "(1.7)")
    else:
        if o["version"] < (2, 6):
            sys.exit("原檔 %d.%d 已不含 build>=186 欄位，不需轉" % o["version"])
        out = write_rsw(o, (2, 6), build)
    open(dst, "wb").write(out)
    print("RSW", src, "→", dst, len(out), "bytes", md5(out))


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    cmd, argv = sys.argv[1], sys.argv[2:]
    if cmd == "info":
        cmd_info(argv)
    elif cmd == "convert":
        cmd_convert(argv)
    elif cmd == "verify":
        a, b, problems = verify(*argv[:4])
        print("原:", rsw_summary(a))
        print("新:", rsw_summary(b))
        print("結果:", "OK（只有版本相關欄位不同）" if not problems else problems)
        return 1 if problems else 0
    elif cmd == "refs":
        rsw = parse_rsw(open(argv[0], "rb").read())
        gnd = parse_gnd(open(argv[1], "rb").read()) if len(argv) > 1 else None
        for k, v in refs(rsw, gnd).items():
            for x in sorted(v):
                print(k, x.decode("cp949", "replace"))
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
