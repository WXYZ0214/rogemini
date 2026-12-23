# -*- coding: utf-8 -*-
"""掃描 NPC 腳本（*.txt）編碼健康度。唯讀，不修改任何檔案。

用法（在 Pandas-1.2.4 根目錄）：
    python tools\\check_npc_encoding.py                 # 掃 npc\\ 全部 .txt
    python tools\\check_npc_encoding.py npc\\custom      # 只掃某資料夾
    python tools\\check_npc_encoding.py 某檔.txt 另一檔.txt
    python tools\\check_npc_encoding.py --strict         # 「注意」也算失敗

回傳碼：0＝沒有嚴重問題；1＝有嚴重問題（--strict 時含注意）；2＝參數錯誤。

嚴重（該檔多半已壞，先從備份／正式服同版還原）：
  FFFD     含 UTF-8 替換字元 EF BF BD（Big5 檔被當 UTF-8 存過，中文已不可逆損壞）
  BOM      開頭有 UTF-8 BOM
注意（不一定壞，與備份比對確認）：
  UTF8     整檔是合法 UTF-8 且含中文（本服中文 NPC 應為 Big5；少數舊檔本來就是 UTF-8）
  MIXED    同一檔同時有 CRLF 與單獨 LF
  NOT950   無法以 CP950 嚴格解碼
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def inspect(data):
    severe, notice = [], []
    fffd = data.count(b"\xef\xbf\xbd")
    if fffd:
        severe.append("FFFD=%d" % fffd)
    if data.startswith(b"\xef\xbb\xbf"):
        severe.append("BOM")
    non_ascii = any(b > 0x7F for b in data)
    is_utf8 = False
    if non_ascii and not fffd:
        try:
            text = data.decode("utf-8")
            is_utf8 = True
            if any("\u4e00" <= c <= "\u9fff" for c in text):
                notice.append("UTF8")
        except UnicodeDecodeError:
            pass
    crlf = data.count(b"\r\n")
    lone_lf = data.count(b"\n") - crlf
    if crlf and lone_lf:
        notice.append("MIXED(CRLF=%d,LF=%d)" % (crlf, lone_lf))
    if non_ascii and not severe and not is_utf8:
        try:
            data.decode("cp950")
        except UnicodeDecodeError as e:
            notice.append("NOT950@%d" % e.start)
    return severe, notice


def iter_files(targets):
    for t in targets:
        if os.path.isfile(t):
            yield t
            continue
        for dirpath, _, names in os.walk(t):
            for n in names:
                if n.lower().endswith(".txt"):
                    yield os.path.join(dirpath, n)


def main(argv):
    strict = "--strict" in argv
    args = [a for a in argv if a != "--strict"]
    targets = [os.path.abspath(a) for a in args] or [os.path.join(ROOT, "npc")]
    for t in targets:
        if not os.path.exists(t):
            print("找不到：%s" % t)
            return 2
    total = bad = warn = 0
    for path in sorted(iter_files(targets)):
        total += 1
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError as e:
            print("[讀取失敗] %s：%s" % (path, e))
            continue
        severe, notice = inspect(data)
        rel = os.path.relpath(path, ROOT)
        if severe:
            bad += 1
            print("[嚴重] %s  %s" % (rel, " ".join(severe + notice)))
        elif notice:
            warn += 1
            print("[注意] %s  %s" % (rel, " ".join(notice)))
    print("掃描 %d 檔：嚴重 %d、注意 %d" % (total, bad, warn))
    return 1 if bad or (strict and warn) else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
