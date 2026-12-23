# -*- coding: utf-8 -*-
"""Cursor hook：保護 npc/**/*.txt（Big5／CP950＋CRLF）不被 UTF-8 工具寫壞。

  preToolUse   Write／StrReplace 等編輯工具要寫 npc/**/*.txt → 拒絕（改用位元組方式）
  postToolUse  編輯工具或 Shell 指令碰到 npc/**/*.txt → 檢查，不合格就把警告塞給 agent
  afterFileEdit 任何檔案編輯後 → 檢查，不合格寫 log

只讀檔、不修改 NPC 檔；任何例外都放行（fail open），不阻塞工作。
不合格寫一行到 logs/npc_encoding_guard.log。
"""
import datetime
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOG = os.path.join(ROOT, "logs", "npc_encoding_guard.log")
NPC_RE = re.compile(r"(^|[\\/])npc[\\/].+\.txt$", re.I)
NPC_IN_CMD_RE = re.compile(r"""(?:[A-Za-z]:)?[^\s'"`;|<>(),]*npc[\\/][^'"`;|<>\r\n]*?\.txt""", re.I)
EDIT_TOOL_RE = re.compile(r"write|replace|edit", re.I)
PATH_KEYS = ("path", "file_path", "target_file", "filePath", "target_notebook")

HOW_TO = (
    "npc/**/*.txt 是 Big5/CP950+CRLF，禁止用 Write/StrReplace 等 UTF-8 工具寫入。"
    "請改用位元組方式：PowerShell GetEncoding('ISO-8859-1') 讀寫、中文用 GetEncoding(950).GetBytes()；"
    "或 Python open(path,'rb') 做 bytes 替換（中文 .encode('cp950')）。先備份，改後驗 FFFD=0、無 BOM、無新增單獨 LF。"
    "見 AGENTS.md 與 .cursor/rules/encoding-and-file-ops.mdc。"
)


def log(event, tool, path, msg):
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("%s | %s | %s | %s | %s\n" % (
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), event, tool or "-", path, msg))
    except OSError:
        pass


def _mangle_key(s):
    return re.sub("[?\ufffd]+", "?", s)


def unmangle(p):
    """Windows 上 hook 的 stdin 經 PowerShell 轉碼，中文路徑會變成 UTF-8 被當 CP950 讀的亂碼；
    逐層到磁碟上找「同樣亂碼化後相同」的真實名稱。找不到就回原字串。"""
    if os.path.exists(p):
        return p
    drive, rest = os.path.splitdrive(p)
    cur = drive + os.sep if drive else ""
    for comp in [c for c in re.split(r"[\\/]+", rest) if c]:
        nxt = os.path.join(cur, comp) if cur else comp
        if not os.path.exists(nxt):
            try:
                names = os.listdir(cur or ".")
            except OSError:
                return p
            key = _mangle_key(comp)
            hits = [n for n in names
                    if _mangle_key(n.encode("utf-8").decode("cp950", "replace")) == key]
            if len(hits) != 1:
                return p
            nxt = os.path.join(cur, hits[0]) if cur else hits[0]
        cur = nxt
    return cur


def resolve(p, base):
    p = p.strip().strip('"').strip("'")
    if not os.path.isabs(p):
        p = os.path.join(base, p)
    return unmangle(os.path.normpath(p))


def recent_npc_files(seconds=300):
    """路徑還原失敗時的備援：找測服 npc/ 底下最近被改過的 .txt。"""
    now = datetime.datetime.now().timestamp()
    out = []
    for dirpath, _, names in os.walk(os.path.join(ROOT, "npc")):
        for n in names:
            if n.lower().endswith(".txt"):
                fp = os.path.join(dirpath, n)
                try:
                    if now - os.path.getmtime(fp) <= seconds:
                        out.append(fp)
                except OSError:
                    pass
    return out


def stats(data):
    crlf = data.count(b"\r\n")
    return {
        "fffd": data.count(b"\xef\xbf\xbd"),
        "bom": data.startswith(b"\xef\xbb\xbf"),
        "crlf": crlf,
        "lf": data.count(b"\n") - crlf,
        "utf8cjk": is_utf8_cjk(data),
    }


def is_utf8_cjk(data):
    if not any(b > 0x7F for b in data):
        return False
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return any("\u4e00" <= c <= "\u9fff" for c in text)


def newest_backup(path):
    cands = [c for c in glob.glob(glob.escape(path) + ".bak*") if os.path.isfile(c)]
    return max(cands, key=os.path.getmtime) if cands else None


def check(path):
    """回傳問題清單（空＝合格）。"""
    try:
        with open(path, "rb") as f:
            cur = stats(f.read())
    except OSError:
        return []
    probs = []
    if cur["fffd"]:
        probs.append("含 %d 個 UTF-8 替換字元 EF BF BD（中文已損壞）" % cur["fffd"])
    if cur["bom"]:
        probs.append("開頭有 UTF-8 BOM")
    base = None
    bak = newest_backup(path)
    if bak:
        try:
            with open(bak, "rb") as f:
                base = stats(f.read())
        except OSError:
            base = None
    if cur["lf"] and cur["crlf"]:
        if base is None:
            probs.append("混合換行：CRLF %d、單獨 LF %d（無備份可比）" % (cur["crlf"], cur["lf"]))
        elif cur["lf"] > base["lf"]:
            probs.append("單獨 LF 由 %d 增為 %d（原本 CRLF）" % (base["lf"], cur["lf"]))
    elif cur["lf"] and not cur["crlf"] and base and base["crlf"]:
        probs.append("整檔換行由 CRLF 變成 LF")
    if cur["utf8cjk"] and not (base and base["utf8cjk"]):
        probs.append("檔案變成 UTF-8 中文（應為 Big5/CP950）")
    return probs


def warn_text(path, probs):
    return (
        "⚠ NPC 編碼檢查不合格：%s → %s。立刻從備份（同目錄 .bak_*）或正式服同版以位元組還原，"
        "不要再用 UTF-8 工具存檔，也不要 reload 這支腳本。%s" % (path, "；".join(probs), HOW_TO)
    )


def tool_paths(data):
    ti = data.get("tool_input")
    if isinstance(ti, str):
        try:
            ti = json.loads(ti)
        except ValueError:
            ti = {}
    if not isinstance(ti, dict):
        return [], ""
    paths = [ti[k] for k in PATH_KEYS if isinstance(ti.get(k), str)]
    cmd = ti.get("command") if isinstance(ti.get("command"), str) else ""
    return paths, cmd


def main():
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    if len(sys.argv) > 2:
        # Cursor 在 Windows 用 PowerShell 5.1「Get-Content 無 -Encoding」讀 payload 再 pipe，
        # 中文會被當 CP950 讀壞（甚至吃掉引號）；hooks.json 改把 payload 檔路徑傳進來直接讀原始位元組。
        try:
            with open(sys.argv[2], "rb") as f:
                rawb = f.read()
        except OSError:
            rawb = b""
    else:
        rawb = sys.stdin.buffer.read()
    raw = rawb.decode("utf-8-sig", "replace")
    data = json.loads(raw) if raw.strip() else {}
    event = event or data.get("hook_event_name", "")
    roots = data.get("workspace_roots") or []
    base = data.get("cwd") or (roots[0] if roots else ROOT)
    if isinstance(base, str) and base.startswith("/") and len(base) > 2 and base[2] == ":":
        base = base[1:]
    tool = data.get("tool_name", "")

    if event == "preToolUse":
        paths, _ = tool_paths(data)
        if EDIT_TOOL_RE.search(tool or ""):
            for p in paths:
                if NPC_RE.search(p):
                    real = resolve(p, base)
                    log(event, tool, real, "已拒絕：UTF-8 編輯工具寫 Big5 NPC 檔")
                    return {
                        "permission": "deny",
                        "user_message": "已擋下：AI 想用 UTF-8 編輯工具改 Big5 NPC 檔（%s）" % os.path.basename(real),
                        "agent_message": "已拒絕寫入 %s。%s" % (real, HOW_TO),
                    }
        return {"permission": "allow"}

    if event == "postToolUse":
        paths, cmd = tool_paths(data)
        targets = [p for p in paths if NPC_RE.search(p)]
        if cmd:
            targets += [m.group(0) for m in NPC_IN_CMD_RE.finditer(cmd)]
        resolved = [resolve(t, base) for t in targets]
        if any(not os.path.isfile(p) for p in resolved):
            resolved = [p for p in resolved if os.path.isfile(p)] + recent_npc_files()
        msgs = []
        for p in dict.fromkeys(resolved):
            probs = check(p)
            if probs:
                log(event, tool, p, "；".join(probs))
                msgs.append(warn_text(p, probs))
        return {"additional_context": "\n".join(msgs)} if msgs else {}

    if event == "afterFileEdit":
        p = data.get("file_path") or ""
        if p and NPC_RE.search(p):
            p = resolve(p, base)
            for fp in [p] if os.path.isfile(p) else recent_npc_files():
                probs = check(fp)
                if probs:
                    log(event, tool, fp, "；".join(probs))
                    sys.stderr.write(warn_text(fp, probs) + "\n")
        return {}

    return {}


if __name__ == "__main__":
    try:
        out = main()
    except Exception as e:  # fail open
        try:
            log("error", "-", "-", repr(e))
        except Exception:
            pass
        out = {"permission": "allow"} if (len(sys.argv) > 1 and sys.argv[1] == "preToolUse") else {}
    sys.stdout.write(json.dumps(out, ensure_ascii=True))
    sys.stdout.flush()
    sys.exit(0)
