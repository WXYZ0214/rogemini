# -*- coding: utf-8 -*-
"""
產生技能查詢資料（資料庫網站「技能查詢」＋ Discord /查詢技能 共用）。

資料來源（全部只讀）：
  技能數值：正式服 開服\\db\\pre-re\\skill_db.yml ＋ db\\import\\skill_db.yml
  可學職業：開服 db\\pre-re＋import skill_tree.yml；自創 FR_* 技能讀 Pandas src\\map\\skill.cpp 的 skill_is_freero_job_allowed
  傷害公式：Pandas src\\map\\battle.cpp（以 Pre-Renewal 編譯條件展開 #ifdef RENEWAL）
            battle_calc_attack_skill_ratio（物理）、battle_calc_magic_attack 的 skillratio（魔法）、
            battle_calc_misc_attack（特殊）、battle_calc_skill_base_damage（基礎傷害特例）
  傷害調整：開服 db\\import\\skill_damage_db.txt（含地圖限定）
  中文名稱／說明：玩家下載的客戶端 htdocs\\patch\\...\\skillinfoz\\SkillID／SkillInfoList／SkillDescript.lub（Big5）
只收正式服 skill_db 有的技能（測服才有的不會出現）。
輸出：htdocs\\db\\data\\skills.json、dc機器人\\query_skills.json
用法：python 產生技能資料.py
"""
import ast, json, os, re, sys, time

import yaml

PANDAS = r"C:\Users\adi\Desktop\Pandas-1.2.4"
PROD = r"C:\Users\adi\Desktop\開服"
SKILLINFOZ = [r"C:\xampp\htdocs\patch\data\luafiles514\lua files\skillinfoz",
              r"C:\Users\adi\Desktop\自由仙境\data\luafiles514\lua files\skillinfoz"]
OUT_WEB = r"C:\xampp\htdocs\db\data\skills.json"
OUT_BOT = r"C:\Users\adi\Desktop\dc機器人\query_skills.json"

# 測試用：設定 SKILLGEN_TESTDIR 時全部改讀該資料夾的檔案
TEST = os.environ.get("SKILLGEN_TESTDIR")


def P(kind):
    if TEST:
        m = {"pre_db": "pre_skill_db.yml", "imp_db": "imp_skill_db.yml", "pre_tree": "pre_skill_tree.yml",
             "imp_tree": "imp_skill_tree.yml", "battle": "battle.cpp", "skillcpp": "skill.cpp",
             "dmg": "skill_damage_db.txt", "lubdir": "."}
        return os.path.join(TEST, m[kind])
    return {"pre_db": os.path.join(PROD, r"db\pre-re\skill_db.yml"),
            "imp_db": os.path.join(PROD, r"db\import\skill_db.yml"),
            "pre_tree": os.path.join(PROD, r"db\pre-re\skill_tree.yml"),
            "imp_tree": os.path.join(PROD, r"db\import\skill_tree.yml"),
            "battle": os.path.join(PANDAS, r"src\map\battle.cpp"),
            "skillcpp": os.path.join(PANDAS, r"src\map\skill.cpp"),
            "dmg": os.path.join(PROD, r"db\import\skill_damage_db.txt"),
            "lubdir": next((d for d in SKILLINFOZ if os.path.isfile(os.path.join(d, "SkillInfoList.lub"))), SKILLINFOZ[-1])}[kind]


def log(m):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), m), flush=True)


# ---------------------------------------------------------------- YAML
def load_yaml(path):
    s = open(path, encoding="utf-8-sig", errors="replace").read()
    s = re.sub(r"[\x80-\x9f\x00-\x08]", "", s)
    return yaml.load(s, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}


def merge_entry(dst, src):
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            merge_entry(dst[k], v)
        else:
            dst[k] = v


def load_skill_db():
    db = {}
    for f in ("pre_db", "imp_db"):
        for e in load_yaml(P(f)).get("Body") or []:
            if "Id" not in e:
                continue
            i = int(e["Id"])
            if i in db:
                merge_entry(db[i], e)
            else:
                db[i] = dict(e)
    return db


def per_level(v, key, maxlv):
    """skill_db 的數值可能是單一值或 [{Level, key}] 清單 → 長度 maxlv 的清單。"""
    if v is None:
        return None
    if isinstance(v, list):
        out, last = [None] * maxlv, None
        m = {int(x.get("Level", 0)): x.get(key) for x in v if isinstance(x, dict)}
        for lv in range(1, maxlv + 1):
            if lv in m:
                last = m[lv]
            out[lv - 1] = last
        return out
    return [v] * maxlv


# ---------------------------------------------------------------- 中文對照
JOB_ZH = {
    "Novice": "初心者", "Swordman": "劍士", "Mage": "魔法師", "Archer": "弓箭手", "Acolyte": "服事", "Merchant": "商人",
    "Thief": "盜賊", "Knight": "騎士", "Priest": "祭司", "Wizard": "巫師", "Blacksmith": "鐵匠", "Hunter": "獵人",
    "Assassin": "刺客", "Crusader": "十字軍", "Monk": "武僧", "Sage": "賢者", "Rogue": "流氓", "Alchemist": "鍊金術師",
    "Bard": "詩人", "Dancer": "舞孃", "Novice_High": "進階初心者", "Swordman_High": "進階劍士", "Mage_High": "進階魔法師",
    "Archer_High": "進階弓箭手", "Acolyte_High": "進階服事", "Merchant_High": "進階商人", "Thief_High": "進階盜賊",
    "Lord_Knight": "騎士領主", "High_Priest": "神官", "High_Wizard": "超魔導士", "Whitesmith": "神工匠", "Sniper": "神射手",
    "Assassin_Cross": "十字刺客", "Paladin": "聖殿十字軍", "Champion": "武術宗師", "Professor": "智者", "Stalker": "神行太保",
    "Creator": "創造者", "Clown": "搞笑藝人", "Gypsy": "冷豔舞姬", "Supernovice": "超級初心者", "Super_Novice_E": "擴充超級初心者",
    "Taekwon": "跆拳少年", "Star_Gladiator": "拳聖", "Soul_Linker": "悟靈士", "Gunslinger": "槍手", "Ninja": "忍者",
    "Kagerou": "影狼", "Oboro": "朧", "Rebellion": "叛亂者", "Star_Emperor": "星帝", "Soul_Reaper": "靈魂收割者",
    "Gangsi": "殭屍", "Death_Knight": "死亡騎士", "Dark_Collector": "黑暗收藏家",
}
MAPID_ZH = {
    "SWORDMAN": "劍士系", "MAGE": "魔法師系", "ARCHER": "弓箭手系", "ACOLYTE": "服事系", "MERCHANT": "商人系", "THIEF": "盜賊系",
    "TAEKWON": "跆拳系", "GUNSLINGER": "槍手系", "NINJA": "忍者系", "NOVICE": "初心者系",
    "KNIGHT": "騎士／騎士領主", "CRUSADER": "十字軍／聖殿十字軍", "WIZARD": "巫師／超魔導士", "SAGE": "賢者／智者",
    "HUNTER": "獵人／神射手", "BARDDANCER": "詩人／舞孃系", "PRIEST": "祭司／神官", "MONK": "武僧／武術宗師",
    "BLACKSMITH": "鐵匠／神工匠", "ALCHEMIST": "鍊金術師／創造者", "ASSASSIN": "刺客／十字刺客", "ROGUE": "流氓／神行太保",
    "STAR_GLADIATOR": "拳聖", "SOUL_LINKER": "悟靈士", "SUPER_NOVICE": "超級初心者",
}
TYPE_ZH = {"Weapon": "物理", "Magic": "魔法", "Misc": "特殊", "None": "無"}
TARGET_ZH = {"Passive": "被動", "Attack": "攻擊目標", "Ground": "地面", "Self": "自身", "Support": "輔助目標", "Trap": "陷阱"}
ELE_ZH = {"Neutral": "無", "Water": "水", "Earth": "地", "Fire": "火", "Wind": "風", "Poison": "毒", "Holy": "聖",
          "Dark": "暗", "Ghost": "念", "Undead": "不死", "Weapon": "依武器屬性", "Endowed": "依附加屬性", "Random": "隨機"}


def job_tree():
    """技能 → 直接在其 Tree 中的職業（略過 Baby／騎乘版本）。"""
    trees = {}
    for f in ("pre_tree", "imp_tree"):
        for e in load_yaml(P(f)).get("Body") or []:
            job = e.get("Job")
            if not job:
                continue
            t = trees.setdefault(job, {})
            for s in e.get("Tree") or []:
                if not s.get("Name"):
                    continue
                if int(s.get("MaxLevel", 1) or 0) == 0:
                    t.pop(s["Name"], None)
                else:
                    t[s["Name"]] = int(s.get("MaxLevel", 1))
    out = {}
    for job, t in trees.items():
        if job.startswith("Baby") or job.startswith("Super_Baby") or re.search(r"\d$", job):
            continue
        for name, lv in t.items():
            out.setdefault(name, []).append(JOB_ZH.get(job, job))
    return out


def freero_jobs(src):
    """自創技能的職業限制（skill_is_freero_job_allowed）。"""
    m = re.search(r"static bool skill_is_freero_job_allowed\(.*?\n\}", src, re.S)
    out = {}
    if not m:
        return out
    pending = []
    for line in m.group(0).splitlines():
        c = re.match(r"\s*case\s+(\w+)\s*:", line)
        if c:
            pending.append(c.group(1))
            continue
        r = re.match(r"\s*return\s+(.+);", line)
        if r and pending:
            expr = r.group(1)
            parts = []
            for g in re.findall(r"MAPID_(\w+)", expr):
                parts.append(MAPID_ZH.get(g, g))
            sex = "（限男性）" if "SEX_MALE" in expr else "（限女性）" if "SEX_FEMALE" in expr else ""
            jobs = ["%s%s" % ("、".join(parts), sex)] if parts else (["所有職業"] if expr.strip() == "true" else [])
            for p in pending:
                out[p] = jobs
            pending = []
    return out


# ---------------------------------------------------------------- 客戶端 lub
def load_client():
    d = P("lubdir")
    try:
        from lupa import lua51
        lua = lua51.LuaRuntime(unpack_returned_tuples=True, encoding=None)
    except Exception:
        log("警告：沒有 lupa，略過客戶端說明")
        return {}, {}
    lua.execute(b"JOBID = setmetatable({}, {__index = function() return 0 end})")
    for f in ("SkillID.lub", "SkillInfoList.lub", "SkillDescript.lub"):
        p = os.path.join(d, f)
        if os.path.isfile(p):
            try:
                lua.execute(open(p, "rb").read())
            except Exception as e:
                log("警告：%s 讀取失敗：%s" % (f, e))
    g = lua.globals()

    def s(b):
        return b.decode("cp950", errors="replace") if isinstance(b, bytes) else str(b)

    names, descs = {}, {}
    info = g[b"SKILL_INFO_LIST"]
    if info is not None:
        for k, v in info.items():
            try:
                nm = v[b"SkillName"]
                if nm is not None:
                    names[int(k)] = s(nm)
            except Exception:
                pass
    de = g[b"SKILL_DESCRIPT"]
    if de is not None:
        for k, v in de.items():
            try:
                lines = [s(v[i]) for i in range(1, len(v) + 1)]
                descs[int(k)] = lines
            except Exception:
                pass
    return names, descs


# ---------------------------------------------------------------- C 原始碼處理
def preprocess(src):
    """以 Pre-Renewal 條件展開 #if 區塊（RENEWAL* 未定義，Pandas_* 視為已定義），保留行數。"""
    out, stack = [], []  # stack: (parent_active, this_active, any_taken)

    def cond_value(expr):
        expr = expr.strip()
        def dv(name):
            if name.startswith("RENEWAL"):
                return False
            return True
        e = re.sub(r"defined\s*\(\s*(\w+)\s*\)", lambda m: " %s " % dv(m.group(1)), expr)
        e = re.sub(r"defined\s+(\w+)", lambda m: " %s " % dv(m.group(1)), e)
        e = e.replace("&&", " and ").replace("||", " or ")
        e = re.sub(r"!(?!=)", " not ", e)
        e = re.sub(r"\b(RENEWAL\w*)\b", "False", e)
        e = re.sub(r"\b(?!True\b|False\b|and\b|or\b|not\b)[A-Za-z_]\w*\b", "True", e)
        try:
            return bool(eval(e, {}, {}))
        except Exception:
            return True

    active = True
    for line in src.split("\n"):
        st = line.strip()
        m = re.match(r"#\s*(ifdef|ifndef|if|elif|else|endif)\b(.*)", st)
        if m:
            d, rest = m.group(1), re.sub(r"//.*", "", m.group(2)).strip()
            if d in ("ifdef", "ifndef", "if"):
                if d == "ifdef":
                    v = not rest.startswith("RENEWAL")
                elif d == "ifndef":
                    v = rest.startswith("RENEWAL")
                else:
                    v = cond_value(rest)
                stack.append([active, active and v, v])
                active = active and v
            elif d == "elif" and stack:
                top = stack[-1]
                v = (not top[2]) and cond_value(rest)
                top[1] = top[0] and v
                top[2] = top[2] or v
                active = top[1]
            elif d == "else" and stack:
                top = stack[-1]
                top[1] = top[0] and not top[2]
                top[2] = True
                active = top[1]
            elif d == "endif" and stack:
                active = stack.pop()[0]
            out.append("")
            continue
        out.append(line if active else "")
    return "\n".join(out)


def match_brace(s, i):
    """s[i] == '{' → 對應 '}' 的位置（略過字串、字元與註解）。"""
    depth, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == '"' or c == "'":
            q = c
            i += 1
            while i < n and s[i] != q:
                i += 2 if s[i] == "\\" else 1
        elif s.startswith("//", i):
            i = s.find("\n", i)
            if i < 0:
                return n
            continue
        elif s.startswith("/*", i):
            i = s.find("*/", i) + 1
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n


def func_body(src, signature_re):
    m = re.search(signature_re, src)
    if not m:
        return ""
    seg = m.group(0)
    b = m.start() + seg.rfind("{") if "{" in seg else src.find("{", m.end())
    return src[b:match_brace(src, b) + 1]


def switches(body):
    """找出 body 內所有 switch(skill_id) {...}。回傳 [(start, inner_text)]。"""
    out = []
    for m in re.finditer(r"switch\s*\(\s*skill_id\s*\)\s*\{", body):
        b = m.end() - 1
        e = match_brace(body, b)
        out.append(body[b + 1:e])
    return out


def split_cases(sw):
    """switch 內文 → [(labels, body)]，只看最外層的 case。"""
    res, depth, i, n = [], 0, 0, len(sw)
    marks = []  # (pos_label_start, pos_body_start, label)
    while i < n:
        c = sw[i]
        if c == '"' or c == "'":
            q = c
            i += 1
            while i < n and sw[i] != q:
                i += 2 if sw[i] == "\\" else 1
            i += 1
            continue
        if sw.startswith("//", i):
            j = sw.find("\n", i)
            i = n if j < 0 else j
            continue
        if sw.startswith("/*", i):
            i = sw.find("*/", i) + 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif depth == 0:
            m = re.match(r"(case\s+(\w+)\s*:|default\s*:)", sw[i:])
            if m and (i == 0 or not (sw[i - 1].isalnum() or sw[i - 1] == "_")):
                marks.append((i, i + m.end(), m.group(2) or "default"))
                i += m.end()
                continue
        i += 1
    groups, labels = [], []
    for k, (ls, bs, lab) in enumerate(marks):
        end = marks[k + 1][0] if k + 1 < len(marks) else n
        body = sw[bs:end]
        labels.append(lab)
        if strip_comments(body).strip():
            groups.append((labels, body))
            labels = []
    if labels:
        groups.append((labels, ""))
    return groups


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def comments_of(t):
    cs = re.findall(r"//\s*([^\n]*)", t) + [x.strip() for x in re.findall(r"/\*(.*?)\*/", t, re.S)]
    out = []
    for c in cs:
        c = c.strip()
        if c and re.search(r"[\u4e00-\u9fff]", c):
            out.append(c)
    return out


# ---------------------------------------------------------------- 敘述解析
def parse_stmts(s):
    """極簡 C 敘述解析：回傳節點清單 ("simple", text) / ("if", cond, then, else) / ("block", list) / ("complex", text)。"""
    s = strip_comments(s)
    nodes, i, n = [], 0, len(s)

    def read_paren(j):
        depth = 0
        k = j
        while k < n:
            if s[k] == "(":
                depth += 1
            elif s[k] == ")":
                depth -= 1
                if depth == 0:
                    return s[j + 1:k], k + 1
            k += 1
        return s[j + 1:], n

    def one(j):
        while j < n and s[j].isspace():
            j += 1
        if j >= n:
            return None, n
        if s[j] == "{":
            e = match_brace(s, j)
            return ("block", parse_stmts(s[j + 1:e])), e + 1
        m = re.match(r"(if|for|while|switch)\s*\(", s[j:])
        if m:
            kw = m.group(1)
            cond, k = read_paren(j + m.end() - 1)
            then, k = one(k)
            if kw != "if":
                return ("complex", kw), k
            els = None
            m2 = re.match(r"\s*else\b", s[k:])
            if m2:
                els, k = one(k + m2.end())
            return ("if", cond.strip(), then, els), k
        m = re.match(r"do\b", s[j:])
        if m:
            return ("complex", "do"), n
        # 簡單敘述：讀到最外層分號
        depth, k = 0, j
        while k < n:
            c = s[k]
            if c in "({[":
                depth += 1
            elif c in ")}]":
                depth -= 1
            elif c == ";" and depth <= 0:
                break
            elif c == '"':
                k += 1
                while k < n and s[k] != '"':
                    k += 2 if s[k] == "\\" else 1
            k += 1
        return ("simple", " ".join(s[j:k].split())), k + 1

    while i < n:
        node, i = one(i)
        if node is None:
            break
        if node[0] == "simple" and node[1] in ("", "break", "return"):
            continue
        nodes.append(node)
    return nodes


class NotEval(Exception):
    pass


def c_to_py(expr):
    e = expr
    e = re.sub(r"static_cast<[^>]+>", "", e)
    e = re.sub(r"\(\s*(?:int|int64|int32|uint16|uint32|short|unsigned int|double|float|int16)\s*\)", "", e)
    e = e.replace("&&", " and ").replace("||", " or ")
    e = re.sub(r"!(?!=)", " not ", e)
    if "?" in e:
        raise NotEval()
    return e


def ev(expr, env):
    """以 C 整數規則求值；只允許 skill_lv、數字與已知函式。"""
    try:
        tree = ast.parse(c_to_py(expr).strip(), mode="eval")
    except Exception:
        raise NotEval()

    def go(nd):
        if isinstance(nd, ast.Expression):
            return go(nd.body)
        if isinstance(nd, ast.Constant) and isinstance(nd.value, (int, float)):
            return nd.value
        if isinstance(nd, ast.Name):
            if nd.id in env:
                return env[nd.id]
            raise NotEval()
        if isinstance(nd, ast.UnaryOp):
            v = go(nd.operand)
            if isinstance(nd.op, ast.USub):
                return -v
            if isinstance(nd.op, ast.UAdd):
                return v
            if isinstance(nd.op, ast.Not):
                return int(not v)
            raise NotEval()
        if isinstance(nd, ast.BinOp):
            a, b = go(nd.left), go(nd.right)
            if isinstance(nd.op, ast.Add):
                return a + b
            if isinstance(nd.op, ast.Sub):
                return a - b
            if isinstance(nd.op, ast.Mult):
                return a * b
            if isinstance(nd.op, ast.Div):
                if b == 0:
                    raise NotEval()
                if isinstance(a, int) and isinstance(b, int):
                    q = abs(a) // abs(b)
                    return q if (a >= 0) == (b >= 0) else -q
                return a / b
            if isinstance(nd.op, ast.Mod):
                return int(a - b * int(a / b))
            raise NotEval()
        if isinstance(nd, ast.Compare) and len(nd.ops) == 1:
            a, b = go(nd.left), go(nd.comparators[0])
            op = nd.ops[0]
            r = {ast.Lt: a < b, ast.LtE: a <= b, ast.Gt: a > b, ast.GtE: a >= b, ast.Eq: a == b, ast.NotEq: a != b}.get(type(op))
            if r is None:
                raise NotEval()
            return int(r)
        if isinstance(nd, ast.BoolOp):
            vals = [go(x) for x in nd.values]
            return int(all(vals)) if isinstance(nd.op, ast.And) else int(any(vals))
        if isinstance(nd, ast.Call) and isinstance(nd.func, ast.Name):
            f, args = nd.func.id, [go(x) for x in nd.args]
            if f == "fr_skill_lv_scale" and len(args) == 2:
                lv = min(5, max(1, args[1]))
                q = args[0] * (90 + 10 * lv) + 50
                return q // 100 if q >= 0 else -((-q) // 100)
            if f in ("min", "i64min", "umin") and args:
                return min(args)
            if f in ("max", "i64max", "umax") and args:
                return max(args)
            if f == "cap_value" and len(args) == 3:
                return min(max(args[0], args[1]), args[2])
            raise NotEval()
        raise NotEval()
    return go(tree)


# 原始碼 → 中文
ZH_SUB = [
    (r"rnd\(\)\s*%\s*100\s*<\s*(.+)$", r"機率 \1%"), (r"rnd\(\)\s*%\s*1000\s*<\s*(.+)$", r"機率 (\1)÷10%"),
    (r"status_get_(str|agi|vit|int|dex|luk)\s*\(\s*src\s*\)", lambda m: m.group(1).upper()),
    (r"sstatus->rhw\.ele\s*==\s*ELE_NEUTRAL", "武器為無屬性"), (r"sstatus->rhw\.ele", "武器屬性"),
    (r"skill_calc_heal\s*\([^)]*\)", "治癒量公式（與治癒術回復量相同）"),
    (r"\bskill_lv\b", "技能等級"),
    (r"status_get_lv\s*\(\s*src\s*\)|sd->status\.base_level", "角色等級"),
    (r"status_get_lv\s*\(\s*target\s*\)", "目標等級"),
    (r"sd->status\.job_level|status_get_job_lv\s*\(\s*src\s*\)", "職業等級"),
    (r"sstatus->int_", "INT"), (r"sstatus->str", "STR"), (r"sstatus->agi", "AGI"), (r"sstatus->vit", "VIT"),
    (r"sstatus->dex", "DEX"), (r"sstatus->luk", "LUK"),
    (r"tstatus->int_", "目標INT"), (r"tstatus->str", "目標STR"), (r"tstatus->agi", "目標AGI"), (r"tstatus->vit", "目標VIT"),
    (r"tstatus->dex", "目標DEX"), (r"tstatus->luk", "目標LUK"),
    (r"sstatus->max_hp", "最大HP"), (r"sstatus->max_sp", "最大SP"), (r"sstatus->hp", "目前HP"), (r"sstatus->sp", "目前SP"),
    (r"tstatus->max_hp", "目標最大HP"), (r"tstatus->hp", "目標目前HP"), (r"tstatus->def2|tstatus->def", "目標DEF"),
    (r"tstatus->mdef2|tstatus->mdef", "目標MDEF"), (r"sstatus->batk", "基礎ATK"), (r"sstatus->matk_max", "MATK上限"),
    (r"sstatus->matk_min", "MATK下限"), (r"sstatus->rhw\.atk", "武器ATK"),
    (r"tstatus->race\s*==\s*RC_(\w+)", r"目標種族＝\1"), (r"tstatus->def_ele\s*==\s*ELE_(\w+)", r"目標屬性＝\1"),
    (r"tstatus->size\s*==\s*SZ_(\w+)", r"目標體型＝\1"),
    (r"target->type\s*==\s*BL_PC", "目標是玩家"), (r"target->type\s*!=\s*BL_PC", "目標不是玩家"),
    (r"target->type\s*==\s*BL_MOB", "目標是怪物"), (r"\btsd\b(?!->)", "目標是玩家"),
    (r"status_get_class_\s*\(\s*target\s*\)\s*==\s*CLASS_BOSS", "目標是BOSS"),
    (r"map_flag_vs\s*\(\s*src->m\s*\)", "在 PVP／GVG 地圖"), (r"map_flag_gvg2?\s*\(\s*src->m\s*\)", "在 GVG 地圖"),
    (r"pc_checkskill\s*\(\s*sd\s*,\s*(\w+)\s*\)", r"已學\1的等級"),
    (r"sc->getSCE\s*\(\s*(SC_\w+)\s*\)->val(\d)", r"\1的數值\2"), (r"sc->getSCE\s*\(\s*(SC_\w+)\s*\)", r"自身有\1狀態"),
    (r"tsc->getSCE\s*\(\s*(SC_\w+)\s*\)->val(\d)", r"目標\1的數值\2"), (r"tsc->getSCE\s*\(\s*(SC_\w+)\s*\)", r"目標有\1狀態"),
    (r"sd->spiritball(_old)?", "氣球數"), (r"sd->status\.zeny", "持有Zeny"),
    (r"sd->weight", "目前負重"), (r"sd->max_weight", "最大負重"),
    (r"fr_skill_lv_scale\s*\(\s*([^,()]+)\s*,\s*技能等級\s*\)", r"[\1 依等級×1.0～1.4]"),
    (r"static_cast<[^>]+>", ""), (r"\(\s*(?:int|int64|short)\s*\)", ""),
    (r"&&", " 且 "), (r"\|\|", " 或 "), (r"\bsd\b(?!->)", "施放者是玩家"), (r"\bsc\b(?!->)", "有狀態"),
    (r"\bskillratio\b", "倍率"),
]


def zh(code):
    t = " ".join(code.split())
    t = re.sub(r"\bskill_id\s*==\s*(\w+)", r"本技能是\1", t)
    t = re.sub(r"\bskill_id\s*!=\s*(\w+)", r"本技能不是\1", t)
    for a, b in ZH_SUB:
        t = re.sub(a, b, t)
    t = re.sub(r"\s\*\s", "×", t)
    t = re.sub(r"\s/\s", "÷", t)
    return " ".join(t.split())


INTERNAL = re.compile(r"^(?:ad|wd|md)\.(?:div_|flag|type|amotion|dmotion|blewcount|miscflag|dmg_lv|isspdamage)\b|"
                      r"^(?:status_change_end|clif_|skill_break_equip|ShowDebug|ShowWarning)")


def pct(e):
    if "倍率" in e:
        return e
    return ("(%s)%%" % e) if re.search(r"[\s+\-×÷]", e.strip().lstrip("-")) else e + "%"


def describe(nodes, indent=0):
    """把敘述節點翻成中文行。"""
    lines = []
    pad = "　" * indent
    for nd in nodes:
        if nd[0] == "simple":
            t = nd[1]
            m = re.match(r"skillratio\s*([+\-*/]?=)\s*(.+)$", t)
            if m:
                op, e = m.group(1), zh(m.group(2))
                lines.append(pad + {"+=": "倍率 ＋ %s" % pct(e), "-=": "倍率 － %s" % pct(e), "*=": "倍率 × %s" % e,
                                    "/=": "倍率 ÷ %s" % e, "=": "倍率 ＝ %s" % pct(e)}[op])
            elif re.match(r"RE_LVL_\w+\(", t) or INTERNAL.match(t):
                continue
            else:
                lines.append(pad + zh(t))
        elif nd[0] == "if":
            cond = nd[1].strip()
            while True:
                c2 = re.sub(r"^\(?\s*(?:sc|tsc|sd|tsd|sce|tsce)\s*&&\s*", "", cond)
                if c2 == cond:
                    break
                cond = c2
            if cond in ("sc", "tsc", "sce") and not nd[3]:
                lines += describe([nd[2]] if nd[2] else [], indent)
                continue
            lines.append(pad + "若 %s：" % zh(cond))
            lines += describe([nd[2]] if nd[2] else [], indent + 1)
            if nd[3]:
                lines.append(pad + "否則：")
                lines += describe([nd[3]], indent + 1)
        elif nd[0] == "block":
            lines += describe(nd[1], indent)
        else:
            lines.append(pad + "（含迴圈等複雜計算）")
    return lines


def flatten(nodes):
    for nd in nodes:
        if nd[0] == "block":
            yield from flatten(nd[1])
        else:
            yield nd


def eval_ratio(nodes, lv, base=100, var="skillratio"):
    """逐等級求值。回傳 (值, 是否完全確定)。條件不能求值時只算無條件部分。"""
    env = {"skill_lv": lv}
    val = base
    exact = True
    depth = [0]
    eval_ratio.base_ok = True

    def fail():
        nonlocal exact
        exact = False
        if depth[0] == 0:
            eval_ratio.base_ok = False

    def run(ns):
        nonlocal val, exact
        for nd in ns:
            if nd[0] == "block":
                run(nd[1])
            elif nd[0] == "simple":
                t = nd[1]
                if re.match(r"RE_LVL_\w+\(", t):
                    continue
                m = re.match(r"%s\s*([+\-*/]?=)\s*(.+)$" % var, t)
                if m:
                    try:
                        x = ev(m.group(2), env)
                    except NotEval:
                        fail()
                        continue
                    op = m.group(1)
                    if op == "+=":
                        val += x
                    elif op == "-=":
                        val -= x
                    elif op == "*=":
                        val *= x
                    elif op == "/=":
                        val = int(val / x) if x else val
                    else:
                        val = x
                    continue
                m = re.match(r"(?:const\s+)?(?:int|int64|int32|uint16|short|auto)\s+(\w+)\s*=\s*(.+)$", t)
                if m:
                    try:
                        env[m.group(1)] = ev(m.group(2), env)
                    except NotEval:
                        fail()
                    continue
                fail()
            elif nd[0] == "if":
                try:
                    c = ev(nd[1], env)
                except NotEval:
                    exact = False
                    continue
                depth[0] += 1
                if c:
                    run([nd[2]] if nd[2] else [])
                elif nd[3]:
                    run([nd[3]])
                depth[0] -= 1
            else:
                fail()
    run(nodes)
    return val, exact


def summarize(kind, vals):
    """數值清單 → 可讀公式。"""
    if not vals:
        return ""
    if len(vals) == 1 or len(set(vals)) == 1:
        return "%s %s%%" % (kind, vals[0])
    d = vals[1] - vals[0]
    if all(vals[i + 1] - vals[i] == d for i in range(len(vals) - 1)):
        a = vals[0] - d
        if a == 0:
            return "%s 技能等級×%s%%" % (kind, d)
        return "%s %s%% %s 技能等級×%s%%" % (kind, a, "+" if d > 0 else "-", abs(d))
    return "%s " % kind + "／".join("%s%%" % v for v in vals) + "（Lv1～%d）" % len(vals)


# ---------------------------------------------------------------- skill_damage_db
MAP_BITS = [(1, "一般地圖"), (2, "PVP"), (4, "GVG"), (8, "戰場")]
CASTER = {"BL_PC": "玩家", "BL_MOB": "怪物", "BL_PET": "寵物", "BL_HOM": "生命體", "BL_MER": "傭兵", "BL_ELEM": "精靈"}


def load_damage_db():
    out = {}
    p = P("dmg")
    if not os.path.isfile(p):
        return out
    for line in open(p, encoding="utf-8-sig", errors="replace"):
        line = line.split("//")[0].strip()
        if not line:
            continue
        a = [x.strip() for x in line.split(",")]
        if len(a) < 4:
            continue
        name, caster, mp = a[0], a[1], a[2]
        try:
            mpv = int(mp)
        except ValueError:
            mpv = 0
        maps = [n for b, n in MAP_BITS if mpv & b]
        if mpv >= 16:
            zones = [str(k - 4) for k in range(4, 32) if mpv & (1 << k)]
            maps.append("限制區域 " + "、".join(zones) + "（例如肉鴿副本）")
        try:
            cv = int(caster)
            who = "、".join(n for b, n in ((1, "玩家"), (2, "怪物"), (4, "寵物"), (8, "生命體"), (16, "傭兵"), (32, "精靈")) if cv & b)
        except ValueError:
            who = "、".join(CASTER.get(x.strip(), x.strip()) for x in caster.split("|"))
        tgt = ["打玩家", "打一般怪", "打BOSS", "打其他"]
        parts = []
        for k, v in enumerate(a[3:7]):
            try:
                iv = int(v)
            except ValueError:
                continue
            if iv:
                parts.append("%s %+d%%" % (tgt[k], iv))
        if parts:
            out.setdefault(name, []).append("%s施放、在%s：%s" % (who or "所有", "／".join(maps) or "所有地圖", "，".join(parts)))
    return out


# ---------------------------------------------------------------- 主流程
def analyze_battle(src):
    src = preprocess(src)
    res = {"weapon": {}, "magic": {}, "misc": {}, "base": {}, "magic_special": {}}

    def best_switch(body, keyword):
        best, bestn = None, -1
        for sw in switches(body):
            cs = split_cases(sw)
            n = sum(1 for labs, b in cs if keyword in b and "default" not in labs)
            if n > bestn:
                best, bestn = cs, n
        return best or []

    w = func_body(src, r"static int battle_calc_attack_skill_ratio\s*\(")
    for labs, b in best_switch(w, "skillratio"):
        for l in labs:
            res["weapon"][l] = b
    m = func_body(src, r"\nstruct Damage battle_calc_magic_attack\s*\([^;{]*\)\s*\{")
    sws = switches(m)
    ratio_cs = best_switch(m, "skillratio")
    for labs, b in ratio_cs:
        for l in labs:
            res["magic"][l] = b
    ratio_labels = set(res["magic"])
    for sw in sws:
        for labs, b in split_cases(sw):
            if "default" in labs or any(l in ratio_labels for l in labs):
                continue
            if "ad.damage" in b or "MATK_ADD" in b:
                for l in labs:
                    res["magic_special"].setdefault(l, b)
    x = func_body(src, r"\nstruct Damage battle_calc_misc_attack\s*\([^;{]*\)\s*\{")
    for labs, b in best_switch(x, "md.damage"):
        for l in labs:
            res["misc"][l] = b
    bd = func_body(src, r"static void battle_calc_skill_base_damage\s*\(")
    for sw in switches(bd)[:1]:
        for labs, b in split_cases(sw):
            if "default" in labs:
                continue
            for l in labs:
                res["base"][l] = b
    return res


def formula_for(sk, maxlv, bat):
    name = sk.get("Name", "")
    typ = sk.get("Type")
    if not typ or typ == "None":
        return {"status": "none", "summary": "非傷害技能（效果請看說明）"}
    kind = {"Weapon": "ATK", "Magic": "MATK", "Misc": "特殊傷害"}.get(typ, typ)
    notes, cond_lines, status = [], [], "auto"
    levels = []
    body = bat["weapon"].get(name) if typ == "Weapon" else bat["magic"].get(name) if typ == "Magic" else None
    if typ == "Misc":
        b = bat["misc"].get(name)
        if b is None and (sk.get("DamageFlags") or {}).get("NoDamage"):
            return {"status": "none", "summary": "非傷害技能（效果請看說明）"}
        if b is None:
            return {"status": "unknown", "kind": kind, "summary": "無法自動判定（特殊傷害沒有對應的計算段落）"}
        nodes = parse_stmts(b)
        vals, exact_all = [], True
        for lv in range(1, maxlv + 1):
            v, ex = eval_ratio(nodes, lv, base=0, var="md.damage")
            vals.append(v)
            exact_all &= ex
        lines = describe(nodes)
        lines = [re.sub(r"^(\s*)md\.damage\s*([+\-*/]?=)\s*", lambda mm: mm.group(1) + "傷害 " + mm.group(2) + " ", l) for l in lines]
        notes = comments_of(b)
        if exact_all and any(vals):
            return {"status": "auto", "kind": kind, "summary": "固定傷害 " + "／".join(str(v) for v in vals) + ("（Lv1～%d）" % maxlv if maxlv > 1 else ""),
                    "levels": ["%d" % v for v in vals], "detail": lines, "notes": notes}
        return {"status": "partial", "kind": kind, "summary": "特殊傷害（依下列算式，數值與角色素質有關）", "detail": lines, "notes": notes}
    nodmg = bool((sk.get("DamageFlags") or {}).get("NoDamage"))
    extra0 = bat["base"].get(name) if typ == "Weapon" else bat["magic_special"].get(name) if typ == "Magic" else None
    if body is None and extra0 is None and nodmg:
        return {"status": "none", "summary": "非傷害技能（效果請看說明）"}
    if body is None:
        vals = [100] * maxlv
        summary = "%s 100%%（沒有額外倍率）" % kind
    else:
        nodes = parse_stmts(body)
        notes = comments_of(body)
        vals, base_ok = [], True
        for lv in range(1, maxlv + 1):
            v, ex = eval_ratio(nodes, lv)
            vals.append(v)
            base_ok &= eval_ratio.base_ok
            if not ex:
                status = "partial"
        summary = summarize(kind, vals)
        if status == "partial":
            cond_lines = describe(nodes)
            if base_ok:
                summary = "基本 " + summary + "，另有條件加成（見算式）"
            else:
                summary = "%s 倍率依角色數值計算（見算式）" % kind
                vals = []
    extra = bat["base"].get(name) if typ == "Weapon" else bat["magic_special"].get(name) if typ == "Magic" else None
    if extra is not None:
        status = "partial" if status == "auto" else status
        cond_lines = cond_lines + ["【基礎傷害特殊計算】"] + describe(parse_stmts(extra))
        notes += comments_of(extra)
        if body is None:
            summary = ("魔法" if typ == "Magic" else "物理") + "特殊計算（見算式）"
            vals = []
    r = {"status": status, "kind": kind, "summary": summary}
    if vals:
        r["levels"] = ["%s%%" % v for v in vals]
    if cond_lines:
        r["detail"] = [l for l in cond_lines if l.strip()]
    if notes:
        r["notes"] = notes
    return r


def fmt_ms(v):
    if v is None:
        return None
    try:
        v = int(v)
    except (TypeError, ValueError):
        return str(v)
    return ("%g 秒" % (v / 1000)) if v else "0"


def category(name, classes):
    if name.startswith("NPC_"):
        return "怪物技能"
    if name.startswith("GD_"):
        return "公會技能"
    if re.match(r"(HLIF|HAMI|HFLI|HVAN|MH)_", name):
        return "生命體技能"
    if re.match(r"(MER|MA|ML|MS)_", name):
        return "傭兵技能"
    if re.match(r"(EL|SU|ECL|ALL)_", name) and not classes:
        return "其他"
    if name.startswith("FR_"):
        return "自創技能"
    return "職業技能" if classes else "其他"


def main():
    t0 = time.time()
    db = load_skill_db()
    log("skill_db：%d 個技能（正式服 pre-re＋import）" % len(db))
    tree = job_tree()
    skill_src = open(P("skillcpp"), encoding="utf-8", errors="replace").read()
    frj = freero_jobs(skill_src)
    bat = analyze_battle(open(P("battle"), encoding="utf-8", errors="replace").read())
    log("battle.cpp：物理倍率 %d、魔法倍率 %d、特殊 %d、基礎傷害特例 %d" %
        (len(bat["weapon"]), len(bat["magic"]), len(bat["misc"]), len(bat["base"])))
    names, descs = load_client()
    dmg = load_damage_db()
    out, stat = [], {"auto": 0, "partial": 0, "unknown": 0, "none": 0}
    for sid in sorted(db):
        sk = db[sid]
        name = sk.get("Name", "")
        maxlv = max(1, int(sk.get("MaxLevel", 1) or 1))
        desc = descs.get(sid, [])
        zhname = names.get(sid, "") if re.search(r"[\u4e00-\u9fff]", names.get(sid, "")) else ""
        if desc and not zhname:
            zhname = re.sub(r"\^[0-9A-Fa-f]{6}", "", desc[0]).strip()
            zhname = re.sub(r"\s*[（(][A-Za-z][^()（）]*[)）]\s*$", "", zhname).strip()
        if not zhname or not re.search(r"[\u4e00-\u9fff]", zhname):
            n2 = names.get(sid, "")
            zhname = n2 if re.search(r"[\u4e00-\u9fff]", n2) else (zhname or n2 or sk.get("Description") or name)
        classes = sorted(set(tree.get(name, [])), key=lambda x: list(JOB_ZH.values()).index(x) if x in JOB_ZH.values() else 999)
        if name in frj:
            classes = frj[name] + ["（技能書學習）"]
        req = sk.get("Requires") or {}
        ele = per_level(sk.get("Element"), "Element", maxlv)
        rng = per_level(sk.get("Range"), "Size", maxlv)
        if rng:
            rng = ["依武器射程" if isinstance(r, int) and r < 0 else r for r in rng]
        hits = per_level(sk.get("HitCount"), "Count", maxlv)
        f = formula_for(sk, maxlv, bat)
        if hits and any(h and abs(int(h)) > 1 for h in hits):
            h = hits[-1]
            f.setdefault("notes", [])
            if int(h) > 0:
                f["hits"] = "每段各自計算，共 %s 段" % ("／".join(str(x) for x in hits) if len(set(hits)) > 1 else h)
            else:
                f["hits"] = "總傷害分成 %s 段顯示" % ("／".join(str(abs(int(x))) for x in hits) if len(set(hits)) > 1 else abs(int(h)))
        stat[f["status"]] += 1
        rec = {
            "id": sid, "aegis": name, "name": zhname, "en": sk.get("Description", ""),
            "cat": category(name, classes), "type": TYPE_ZH.get(sk.get("Type") or "None", sk.get("Type")),
            "target": TARGET_ZH.get(sk.get("TargetType") or "Passive", sk.get("TargetType")), "maxlv": maxlv,
            "classes": classes,
            "range": rng, "element": [ELE_ZH.get(str(e), str(e)) for e in ele] if ele else (["無"] if sk.get("Type") else None),
            "sp": per_level(req.get("SpCost"), "Amount", maxlv), "hp": per_level(req.get("HpCost"), "Amount", maxlv),
            "cast": [fmt_ms(x) for x in per_level(sk.get("CastTime"), "Time", maxlv) or []] or None,
            "delay": [fmt_ms(x) for x in per_level(sk.get("AfterCastActDelay"), "Time", maxlv) or []] or None,
            "cooldown": [fmt_ms(x) for x in per_level(sk.get("Cooldown"), "Time", maxlv) or []] or None,
            "splash": per_level(sk.get("SplashArea"), "Area", maxlv),
            "desc": desc[1:] if desc else [],
            "formula": f,
        }
        if name in dmg:
            rec["damage_adj"] = dmg[name]
        out.append({k: v for k, v in rec.items() if v not in (None, [], "")})
    meta = {"generated": time.strftime("%Y-%m-%d %H:%M"), "count": len(out), "formula_stat": stat,
            "source": "正式服 開服 db／Pandas battle.cpp（Pre-Re）／客戶端 skillinfoz"}
    data = {"meta": meta, "skills": out}
    outs = [os.path.join(TEST, "skills.json")] if TEST else [OUT_WEB, OUT_BOT]
    for p in outs:
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, p)
    log("完成：%d 個技能；公式 自動 %d、部分（含條件）%d、無法判定 %d、非傷害 %d；耗時 %.1f 秒" %
        (len(out), stat["auto"], stat["partial"], stat["unknown"], stat["none"], time.time() - t0))
    for p in outs:
        log("輸出：" + p)


if __name__ == "__main__":
    main()
