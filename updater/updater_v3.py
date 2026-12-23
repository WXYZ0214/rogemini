#!/usr/bin/env python3
"""
自由仙境更新登入器 v3（以 v2 updater.py 為基礎；v2 原始碼／exe 不動）

伺服器（patch 根目錄）：
  version.txt          單一數字
  filelist.txt         relative_path|md5|size（DATA.INI 一律最後處理）
  launcher_v3.json     更新器自我更新資訊（version／file／md5／size）
  DeleteList_v3.txt    v3 專用刪檔清單（UTF-8；只收精確相對檔名）

v3 新增：
  1. 自我更新：下載 <名>_new.exe → 驗 MD5／大小 → 自己改名 .old → 新檔改正式名 → 重新啟動；
     下次啟動刪 .old。失敗只記 log，繼續用舊版做一般更新。filelist 內的 v3 exe 一律略過。
  2. DeleteList_v3 嚴格刪檔：只在整批更新成功（DATA.INI 已換）後執行；見 validate_delete_entry。
  3. 下載穩定：每檔最多 4 次（重試 3 次）、MD5／大小不符重下、大檔 HTTP Range 續傳、
     先寫 .v3dl 暫存再驗證改名；單檔最終失敗不中止其他檔，但不換 DATA.INI、不寫 local_version。
  4. 更新前偵測同資料夾 freero.exe 是否執行中。

命令列（測試用；發布版預設正式網址）：
  --server URL        覆寫伺服器（亦可用環境變數 FREERO_UPDATER_SERVER）
  --game-dir PATH     指定遊戲資料夾（預設＝exe 所在資料夾）
  --cli               無視窗模式（結果寫 log；結束碼 0 成功／1 失敗／2 遊戲執行中／10 已自我更新並重啟）
  --dry-run           唯讀模擬：只比對、不下載、不寫入、不刪檔
  --no-self-update    不檢查更新器新版
  --log PATH          另存 log 到指定檔
"""

import argparse
import configparser
import ctypes
import hashlib
import json
import os
import queue
import stat
import subprocess
import sys
import threading
import time
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

APP_VERSION = "3.0.1"
APP_TITLE = "自由仙境更新登入器 v3"
CANONICAL_EXE = "自由仙境更新登入器_v3.exe"
DEFAULT_SERVER = "http://freero.duckdns.org/patch/"
LAUNCHER_INFO_NAME = "launcher_v3.json"
DELETE_LIST_NAME = "DeleteList_v3.txt"
LOG_NAME = "updater_v3.log"
KEEP_FLAG = "KEEP_WEB_SPRITES.flag"
USER_AGENT = f"FreeROUpdater/{APP_VERSION}"

PART_SUFFIX = ".v3dl"
RESUME_MIN_SIZE = 4 * 1024 * 1024
MAX_ATTEMPTS = 4
MAX_LAUNCHER_SIZE = 200 * 1024 * 1024
MAX_DELETE_ENTRIES = 500
LOG_MAX_BYTES = 512 * 1024

ACCESS_DENIED_HINT = "請完全關閉 freero.exe 與遊戲後再更新"

# 只刪 v1 舊登入器；v2 由主人決定何時退場，v3 不刪
OLD_LAUNCHER_NAMES = (
    "自由仙境更新登入器.exe",
    "updater.exe",
)

SAFE_TMP_SUFFIXES = (
    ".grf.tmp",
    ".lub.tmp",
    ".ini.tmp",
    ".txt.tmp",
    ".xml.tmp",
    ".exe.tmp",
)

# DeleteList_v3 保護規則
DELETE_FORBIDDEN_CHARS = set('*?<>|"')
DELETE_PROTECTED_NAMES = {
    "data.ini",
    "freero.exe",
    "local_version.txt",
    "updater_config.ini",
    "version.txt",
    "patch_allow.txt",
    "freero_ui.ini",
    "deletelist.txt",
    "deletelist_v3.txt",
    "keep_web_sprites.flag",
    LOG_NAME.lower(),
}
DELETE_PROTECTED_EXTS = {".exe", ".dll", ".ini", ".conf", ".cfg", ".xml"}
DELETE_PROTECTED_NAME_MARKERS = ("updater", "launcher", "更新", "登入器")
DELETE_PROTECTED_TOP_DIRS = {"system", "systemen"}
DELETE_PROTECTED_PREFIXES = ("data\\sprite\\",)
# System\ 內預設全禁；日後真的要刪某支舊 iteminfo，才把精確相對路徑（小寫、反斜線）加進來
DELETE_SYSTEM_ALLOWED = frozenset()


class Cancelled(Exception):
    pass


class FileLockedError(Exception):
    pass


class DownloadError(Exception):
    pass


# ---------------------------------------------------------------------------
# 基本工具
# ---------------------------------------------------------------------------

def is_frozen():
    return bool(getattr(sys, "frozen", False))


def parse_args(argv=None):
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--server")
    p.add_argument("--game-dir")
    p.add_argument("--cli", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-self-update", action="store_true")
    p.add_argument("--after-self-update", action="store_true")
    p.add_argument("--log")
    args, _unknown = p.parse_known_args(argv)
    return args


def default_game_dir():
    base = sys.executable if is_frozen() else __file__
    return os.path.dirname(os.path.abspath(base))


def parse_version(text):
    out = []
    for part in str(text).strip().split("."):
        try:
            out.append(int(part))
        except ValueError:
            out.append(0)
    while len(out) < 4:
        out.append(0)
    return tuple(out[:4])


def load_config(game_dir, args):
    cfg = configparser.ConfigParser()
    cfg.read(os.path.join(game_dir, "updater_config.ini"), encoding="utf-8")
    server = (
        args.server
        or os.environ.get("FREERO_UPDATER_SERVER")
        or cfg.get("Updater", "ServerURL", fallback=DEFAULT_SERVER)
    ).strip()
    if not server.endswith("/"):
        server += "/"

    def _int(key, fb):
        try:
            return cfg.getint("Updater", key, fallback=fb)
        except ValueError:
            return fb

    try:
        auto_start = cfg.getboolean("Updater", "AutoStart", fallback=False)
    except ValueError:
        auto_start = False
    return {
        "server_url": server,
        "game_exe": cfg.get("Updater", "GameExe", fallback="freero.exe").strip() or "freero.exe",
        "game_param": cfg.get("Updater", "GameParam", fallback=""),
        "auto_start": auto_start,
        "win_w": _int("WindowWidth", 520),
        "win_h": _int("WindowHeight", 420),
    }


def md5_file(path):
    if not os.path.isfile(path):
        return ""
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_access_denied(exc):
    if isinstance(exc, PermissionError):
        return True
    if isinstance(exc, OSError) and getattr(exc, "winerror", None) in (5, 32):
        return True
    msg = str(exc)
    return "WinError 5" in msg or "WinError 32" in msg or "存取被拒" in msg or "Access is denied" in msg


def replace_with_retry(tmp_path, dest_path, retries=3, delay_sec=0.8):
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            os.replace(tmp_path, dest_path)
            return
        except OSError as e:
            last_err = e
            if not _is_access_denied(e):
                raise
            if attempt < retries:
                time.sleep(delay_sec)
    raise FileLockedError(
        f"{ACCESS_DENIED_HINT}（檔案被佔用：{os.path.basename(dest_path)}）"
    ) from last_err


def write_text_atomic(path, text):
    tmp = path + ".v3tmp"
    with open(tmp, "wb") as f:
        f.write(text.encode("ascii", "ignore"))
    replace_with_retry(tmp, path)


def norm_rel(rel):
    s = rel.strip().replace("/", "\\")
    while s.startswith(".\\"):
        s = s[2:]
    return s.lower()


def is_safe_relpath(rel):
    """filelist／DeleteList 共用：拒絕絕對路徑、磁碟代號、..、空段、萬用字元。"""
    if not rel or ":" in rel or any(c in DELETE_FORBIDDEN_CHARS for c in rel):
        return False
    s = rel.replace("/", "\\")
    if s.startswith("\\") or s.endswith("\\"):
        return False
    for part in s.split("\\"):
        if part in ("", ".", ".."):
            return False
        if part != part.rstrip(" ."):
            return False
    return True


# ---------------------------------------------------------------------------
# Log
# ---------------------------------------------------------------------------

class Logger:
    def __init__(self, sinks=None, file_paths=None):
        self.sinks = list(sinks or [])
        self.files = []
        for path in file_paths or []:
            if not path:
                continue
            try:
                if os.path.isfile(path) and os.path.getsize(path) > LOG_MAX_BYTES:
                    os.remove(path)
                self.files.append(open(path, "a", encoding="utf-8"))
            except OSError:
                pass
        self.lock = threading.Lock()

    def __call__(self, msg):
        line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
        with self.lock:
            for f in self.files:
                try:
                    f.write(line + "\n")
                    f.flush()
                except OSError:
                    pass
            if sys.stdout is not None:
                try:
                    sys.stdout.write(line + "\n")
                    sys.stdout.flush()
                except Exception:
                    pass
        for sink in self.sinks:
            try:
                sink(msg)
            except Exception:
                pass

    def close(self):
        for f in self.files:
            try:
                f.close()
            except OSError:
                pass


# ---------------------------------------------------------------------------
# 網路
# ---------------------------------------------------------------------------

def _open(url, headers=None, timeout=30):
    h = {"User-Agent": USER_AGENT, "Cache-Control": "no-cache"}
    if headers:
        h.update(headers)
    return urlopen(Request(url, headers=h), timeout=timeout)


def download_text(url, timeout=15, retries=3):
    last = None
    for attempt in range(retries):
        try:
            with _open(url, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "ignore").lstrip("\ufeff").strip()
        except HTTPError as e:
            if e.code == 404:
                raise
            last = e
        except Exception as e:
            last = e
        if attempt + 1 < retries:
            time.sleep(1 + attempt)
    raise last


def _download_once(url, part, size, log, progress_cb, cancel_cb):
    existing = os.path.getsize(part) if os.path.isfile(part) else 0
    if existing and (size < RESUME_MIN_SIZE or existing > size):
        os.remove(part)
        existing = 0
    if existing and existing == size:
        return
    headers = {}
    if existing:
        headers["Range"] = f"bytes={existing}-"
    try:
        resp = _open(url, headers=headers, timeout=30)
    except HTTPError as e:
        if e.code == 416 and existing:
            os.remove(part)
            raise DownloadError("續傳位置無效，改從頭下載")
        raise
    with resp:
        mode, done = "wb", 0
        if existing:
            content_range = resp.headers.get("Content-Range", "") or ""
            if getattr(resp, "status", 200) == 206 and content_range.startswith(f"bytes {existing}-"):
                mode, done = "ab", existing
                log(f"  續傳：從 {existing / 1048576:.1f} MB 接著下載")
            else:
                log("  伺服器未接受續傳，改從頭下載")
        total = size if size >= 0 else int(resp.headers.get("Content-Length", 0) or 0)
        with open(part, mode) as f:
            while True:
                if cancel_cb():
                    raise Cancelled()
                chunk = resp.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                progress_cb(done, total)


def download_verified(url, dest, md5, size, log, progress_cb=lambda d, t: None,
                      cancel_cb=lambda: False, attempts=MAX_ATTEMPTS):
    """下載到 dest.v3dl → 驗大小／MD5 → 換成 dest。回傳成功時的嘗試次數。"""
    part = dest + PART_SUFFIX
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    last = None
    for attempt in range(1, attempts + 1):
        if cancel_cb():
            raise Cancelled()
        try:
            _download_once(url, part, size, log, progress_cb, cancel_cb)
            got = os.path.getsize(part)
            if size >= 0 and got != size:
                if got > size:
                    os.remove(part)
                raise DownloadError(f"大小不符（{got}/{size}）")
            if md5 and md5_file(part) != md5:
                os.remove(part)
                raise DownloadError("MD5 不符，重新下載")
            replace_with_retry(part, dest)
            return attempt
        except (Cancelled, FileLockedError):
            raise
        except Exception as e:
            last = e
            log(f"  第 {attempt}/{attempts} 次失敗：{e}")
            if attempt < attempts:
                time.sleep(min(2 ** (attempt - 1), 5))
    raise DownloadError(f"重試 {attempts} 次仍失敗：{last}")


# ---------------------------------------------------------------------------
# 遊戲執行中偵測（只看同資料夾）
# ---------------------------------------------------------------------------

class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", ctypes.c_ulong),
        ("cntUsage", ctypes.c_ulong),
        ("th32ProcessID", ctypes.c_ulong),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", ctypes.c_ulong),
        ("cntThreads", ctypes.c_ulong),
        ("th32ParentProcessID", ctypes.c_ulong),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", ctypes.c_ulong),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


def find_running_game(game_dir, exe_names):
    """回傳 [(pid, 路徑或說明)]：同資料夾、檔名符合的執行中進程。路徑讀不到時保守視為執行中。"""
    if os.name != "nt":
        return []
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PROCESSENTRY32W)]
    k32.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PROCESSENTRY32W)]
    k32.QueryFullProcessImageNameW.argtypes = [
        ctypes.c_void_p, ctypes.c_ulong, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_ulong)]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]

    names = {n.lower() for n in exe_names if n}
    target_dir = os.path.normcase(os.path.abspath(game_dir))
    hits = []
    snap = k32.CreateToolhelp32Snapshot(0x00000002, 0)
    if not snap or snap == ctypes.c_void_p(-1).value:
        return hits
    try:
        entry = _PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
        ok = k32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            if entry.szExeFile.lower() in names:
                pid = entry.th32ProcessID
                path = None
                h = k32.OpenProcess(0x1000, False, pid)
                if h:
                    try:
                        buf = ctypes.create_unicode_buffer(32768)
                        n = ctypes.c_ulong(32768)
                        if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                            path = buf.value
                    finally:
                        k32.CloseHandle(h)
                if path is None:
                    hits.append((pid, f"{entry.szExeFile}（無法確認路徑）"))
                elif os.path.normcase(os.path.dirname(path)) == target_dir:
                    hits.append((pid, path))
            ok = k32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k32.CloseHandle(snap)
    return hits


# ---------------------------------------------------------------------------
# 啟動清理（沿用 v2；不刪 v2 exe）
# ---------------------------------------------------------------------------

def _try_unlink(path, log):
    try:
        os.remove(path)
        log(f"已刪除: {path}")
        return True
    except Exception as e:
        log(f"刪除失敗（略過）: {os.path.basename(path)} - {e}")
        return False


def _is_safe_backup_or_tmp_name(name):
    lower = name.lower()
    if lower.endswith(".bak") or lower.endswith(".disk_bak"):
        return True
    if ".bak_" in lower or ".backup_" in lower:
        return True
    if lower == "fs.grf.tmp":
        return True
    return any(lower.endswith(suf) for suf in SAFE_TMP_SUFFIXES)


def own_exe_names():
    names = {CANONICAL_EXE.lower()}
    if is_frozen():
        names.add(os.path.basename(sys.executable).lower())
    return names


def remove_old_launchers(game_dir, log):
    removed = 0
    mine = own_exe_names()
    for name in OLD_LAUNCHER_NAMES:
        if name.lower() in mine:
            continue
        path = os.path.join(game_dir, name)
        if os.path.isfile(path) and _try_unlink(path, log):
            removed += 1
    return removed


def safe_clean_extra_files(game_dir, log):
    removed = 0
    for folder in (game_dir, os.path.join(game_dir, "System")):
        if not os.path.isdir(folder):
            continue
        try:
            names = os.listdir(folder)
        except OSError as e:
            log(f"無法掃描目錄（略過）: {folder} - {e}")
            continue
        for name in names:
            if not _is_safe_backup_or_tmp_name(name):
                continue
            path = os.path.join(folder, name)
            if os.path.isfile(path) and _try_unlink(path, log):
                removed += 1
    return removed


def cleanup_self_update_leftovers(game_dir, log):
    """刪上次自我更新留下的 <名>.exe.old* 與殘留 <名>_new.exe（不刪自己）。"""
    if not is_frozen():
        return 0
    exe = os.path.abspath(sys.executable)
    exe_dir, exe_name = os.path.split(exe)
    stem = os.path.splitext(exe_name)[0]
    old_prefix = (exe_name + ".old").lower()
    new_names = {(stem + "_new.exe").lower(), (stem + "_new.exe" + PART_SUFFIX).lower()}
    removed = 0
    try:
        names = os.listdir(exe_dir)
    except OSError:
        return 0
    for name in names:
        low = name.lower()
        if low == exe_name.lower():
            continue
        if low.startswith(old_prefix) or low in new_names:
            path = os.path.join(exe_dir, name)
            if os.path.isfile(path) and _try_unlink(path, log):
                removed += 1
    return removed


def run_startup_cleanup(game_dir, log, skip_self_leftovers=False):
    # 剛自我更新完重啟時，舊進程可能還佔著 .old；留到下次啟動再刪
    n_self = 0 if skip_self_leftovers else cleanup_self_update_leftovers(game_dir, log)
    n_old = remove_old_launchers(game_dir, log)
    if os.path.exists(os.path.join(game_dir, KEEP_FLAG)):
        n_safe = 0
        log(f"偵測到 {KEEP_FLAG}（主人本機）：不清備份檔")
    else:
        n_safe = safe_clean_extra_files(game_dir, log)
    return n_old + n_self, n_safe


# ---------------------------------------------------------------------------
# DeleteList_v3
# ---------------------------------------------------------------------------

def read_data_ini_grfs(game_dir):
    grfs = set()
    try:
        with open(os.path.join(game_dir, "DATA.INI"), "rb") as f:
            text = f.read().decode("latin-1")
    except OSError:
        return grfs
    for line in text.splitlines():
        line = line.strip()
        if not line or line[0] in "[;#" or "=" not in line:
            continue
        value = line.split("=", 1)[1].strip().strip('"')
        if value:
            grfs.add(norm_rel(value))
    return grfs


def _has_reparse_point(game_dir, parts):
    cur = game_dir
    for part in parts:
        cur = os.path.join(cur, part)
        try:
            st = os.lstat(cur)
        except FileNotFoundError:
            return False
        except OSError:
            return True
        if stat.S_ISLNK(st.st_mode):
            return True
        if getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
            return True
    return False


def validate_delete_entry(raw, game_dir, protected_grfs):
    """回傳 (動作, 原因, 完整路徑)。動作：delete／missing／reject。"""
    rel = raw.strip()
    if not rel:
        return "reject", "空白", None
    if any(c in DELETE_FORBIDDEN_CHARS for c in rel):
        return "reject", "不支援萬用字元", None
    if ":" in rel or rel.startswith(("\\", "/")):
        return "reject", "不接受絕對路徑", None
    if rel.replace("/", "\\").endswith("\\"):
        return "reject", "不接受資料夾", None
    if not is_safe_relpath(rel):
        return "reject", "路徑不合法（.. 或空段）", None
    s = rel.replace("/", "\\")
    parts = s.split("\\")
    low = s.lower()
    name = parts[-1].lower()
    ext = os.path.splitext(name)[1]
    if name in DELETE_PROTECTED_NAMES:
        return "reject", "受保護檔名", None
    if any(m in name for m in DELETE_PROTECTED_NAME_MARKERS):
        return "reject", "受保護（更新器）", None
    if ext in DELETE_PROTECTED_EXTS:
        return "reject", f"受保護副檔名 {ext}", None
    if low in protected_grfs:
        return "reject", "DATA.INI 目前使用中的 GRF", None
    if parts[0].lower() in DELETE_PROTECTED_TOP_DIRS and low not in DELETE_SYSTEM_ALLOWED:
        return "reject", "System 資料夾受保護", None
    if any(low.startswith(p) for p in DELETE_PROTECTED_PREFIXES):
        return "reject", "data\\sprite 受保護", None
    if _has_reparse_point(game_dir, parts):
        return "reject", "路徑含符號連結／接合點", None
    full = os.path.join(game_dir, s)
    base = os.path.realpath(game_dir)
    real = os.path.realpath(full)
    try:
        inside = os.path.normcase(os.path.commonpath([real, base])) == os.path.normcase(base)
    except ValueError:
        inside = False
    if not inside or os.path.normcase(real) == os.path.normcase(base):
        return "reject", "不在遊戲資料夾內", None
    if not os.path.lexists(full):
        return "missing", "本機沒有此檔", full
    if not os.path.isfile(full):
        return "reject", "不是一般檔案", None
    return "delete", "", full


def parse_delete_list(text):
    entries = []
    for line in text.splitlines():
        line = line.strip().lstrip("\ufeff")
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        entries.append(line)
    return entries[:MAX_DELETE_ENTRIES]


def run_delete_list(game_dir, server, log, dry_run=False, text=None):
    """回傳 (已刪, 拒絕, 失敗)。任何錯誤只 log，不影響更新結果。"""
    deleted = rejected = failed = 0
    if os.path.exists(os.path.join(game_dir, KEEP_FLAG)):
        log(f"偵測到 {KEEP_FLAG}（主人本機）：DeleteList 整個不執行")
        return 0, 0, 0
    if text is None:
        try:
            text = download_text(server + DELETE_LIST_NAME, timeout=15, retries=2)
        except HTTPError as e:
            log(f"伺服器沒有 {DELETE_LIST_NAME}（HTTP {e.code}），略過刪檔")
            return 0, 0, 0
        except Exception as e:
            log(f"取得 {DELETE_LIST_NAME} 失敗（略過刪檔）：{e}")
            return 0, 0, 0
    entries = parse_delete_list(text)
    if not entries:
        return 0, 0, 0
    grfs = read_data_ini_grfs(game_dir)
    log(f"--- 刪除舊檔（{DELETE_LIST_NAME}，{len(entries)} 項）---")
    for raw in entries:
        action, reason, full = validate_delete_entry(raw, game_dir, grfs)
        if action == "reject":
            rejected += 1
            log(f"  拒絕：{raw}（{reason}）")
        elif action == "missing":
            continue
        elif dry_run:
            deleted += 1
            log(f"  （模擬）會刪除：{raw}")
        else:
            try:
                os.remove(full)
                deleted += 1
                log(f"  已刪除：{raw}")
            except Exception as e:
                failed += 1
                log(f"  刪除失敗（略過）：{raw} - {e}")
    return deleted, rejected, failed


# ---------------------------------------------------------------------------
# 自我更新
# ---------------------------------------------------------------------------

def check_self_update(server, log, progress_cb=lambda d, t: None, cancel_cb=lambda: False,
                      dry_run=False):
    """有新版且換檔成功回傳新 exe 路徑；否則 None。任何失敗只 log。"""
    try:
        text = download_text(server + LAUNCHER_INFO_NAME, timeout=10, retries=2)
    except HTTPError as e:
        log(f"更新器版本 v{APP_VERSION}")
        return None
    except Exception:
        log(f"暫時無法檢查更新器新版，繼續使用 v{APP_VERSION}")
        return None
    try:
        info = json.loads(text)
        new_ver = str(info["version"]).strip()
        rel = str(info["file"]).strip()
        md5 = str(info["md5"]).strip().lower()
        size = int(info["size"])
    except Exception as e:
        log(f"更新器版本資訊格式錯誤（略過）：{e}")
        return None
    if parse_version(new_ver) <= parse_version(APP_VERSION):
        log(f"更新器已是最新（v{APP_VERSION}）")
        return None
    log(f"發現更新器新版 v{new_ver}（目前 v{APP_VERSION}）")
    if len(md5) != 32 or any(c not in "0123456789abcdef" for c in md5) \
            or not (0 < size <= MAX_LAUNCHER_SIZE) or not is_safe_relpath(rel):
        log("更新器版本資訊不合法（MD5／大小／路徑），略過自我更新")
        return None
    if dry_run:
        log("（模擬）不下載更新器新版")
        return None
    if not is_frozen():
        log("原始碼模式不做自我更新")
        return None

    exe = os.path.abspath(sys.executable)
    exe_dir, exe_name = os.path.split(exe)
    stem = os.path.splitext(exe_name)[0]
    new_path = os.path.join(exe_dir, stem + "_new.exe")
    try:
        download_verified(server + quote(rel.replace("\\", "/")), new_path, md5, size, log,
                          progress_cb=progress_cb, cancel_cb=cancel_cb)
    except Exception as e:
        log(f"更新器新版下載失敗，繼續用舊版更新：{e}")
        return None

    old_path = exe + ".old"
    n = 1
    while os.path.exists(old_path):
        try:
            os.remove(old_path)
        except OSError:
            old_path = f"{exe}.old{n}"
            n += 1
            if n > 20:
                log("無法準備 .old 檔名，略過自我更新")
                return None
    try:
        os.rename(exe, old_path)
    except OSError as e:
        log(f"無法改名目前的更新器（略過自我更新）：{e}")
        return None
    try:
        os.replace(new_path, exe)
    except OSError as e:
        log(f"換上新版失敗，還原舊版：{e}")
        try:
            os.rename(old_path, exe)
        except OSError as e2:
            log(f"還原失敗：{e2}（請手動把 {os.path.basename(old_path)} 改回 {exe_name}）")
        return None
    log(f"更新器已換成 v{new_ver}")
    return exe


SE_ERR_ACCESSDENIED = 5


def shell_launch(exe, param, cwd):
    """用 ShellExecuteW 開遊戲：freero.exe 的 manifest 要求系統管理員，CreateProcess 會 WinError 740，
    ShellExecute "open" 會自動跳 UAC。回傳值 >32 成功；5＝使用者在 UAC 按「否」。"""
    shell32 = ctypes.WinDLL("shell32")
    fn = shell32.ShellExecuteW
    fn.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p,
                   ctypes.c_wchar_p, ctypes.c_int]
    fn.restype = ctypes.c_void_p
    return int(fn(None, "open", exe, param or None, cwd, 1) or 0)


def relaunch(exe, log):
    argv = [a for a in sys.argv[1:] if a != "--after-self-update"]
    env = os.environ.copy()
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    try:
        subprocess.Popen([exe] + argv + ["--after-self-update"], cwd=os.path.dirname(exe), env=env,
                         close_fds=True, creationflags=0x00000008 | 0x00000200)
        log("已重新啟動新版更新器")
        return True
    except Exception as e:
        log(f"重新啟動失敗（請手動重開更新器）：{e}")
        return False


# ---------------------------------------------------------------------------
# 一般更新
# ---------------------------------------------------------------------------

def parse_filelist(text, log):
    entries, bad = [], 0
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        parts = line.split("|")
        if len(parts) < 3:
            continue
        rel = parts[0].strip()
        md5 = parts[1].strip().lower()
        try:
            size = int(parts[2].strip())
        except ValueError:
            bad += 1
            continue
        if not is_safe_relpath(rel):
            bad += 1
            continue
        entries.append((rel, md5, size))
    if bad:
        log(f"清單有 {bad} 行格式／路徑不合法，已略過")
    return entries


class Updater:
    def __init__(self, config, game_dir, log, progress_cb, file_progress_cb, status_cb,
                 dry_run=False):
        self.cfg = config
        self.game_dir = game_dir
        self.log = log
        self.progress = progress_cb
        self.file_progress = file_progress_cb
        self.status = status_cb
        self.dry_run = dry_run
        self.cancelled = False
        self.failures = []

    def cancel(self):
        self.cancelled = True

    def _check_cancel(self):
        if self.cancelled:
            raise Cancelled()

    def _needs_update(self, local_path, md5, size):
        if not os.path.isfile(local_path):
            return True
        try:
            if os.path.getsize(local_path) != size:
                return True
        except OSError:
            return True
        return md5_file(local_path) != md5

    def _download(self, rel, md5, size, local_path):
        url = self.cfg["server_url"] + quote(rel.replace("\\", "/"))
        try:
            n = download_verified(url, local_path, md5, size, self.log,
                                  progress_cb=self.file_progress, cancel_cb=lambda: self.cancelled)
            self.log(f"已更新: {rel}" + (f"（第 {n} 次成功）" if n > 1 else ""))
            return True
        except Cancelled:
            raise
        except FileLockedError as e:
            self.log(f"下載失敗: {rel} - {e}")
            self.failures.append((rel, ACCESS_DENIED_HINT))
        except Exception as e:
            self.log(f"下載失敗: {rel} - {e}")
            self.failures.append((rel, str(e)))
        return False

    def _report_failures(self):
        self.log(f"=== 有 {len(self.failures)} 個檔案更新失敗（DATA.INI 未更換、版本未寫入）===")
        for rel, why in self.failures[:50]:
            self.log(f"  ✗ {rel}：{why}")
        if len(self.failures) > 50:
            self.log(f"  ...另有 {len(self.failures) - 50} 檔")
        self.log("請確認網路與遊戲已關閉後，再按「開始更新」重試（已下載的檔不會重下）。")
        if any(why == ACCESS_DENIED_HINT for _, why in self.failures):
            self.status("存取被拒：請關閉遊戲後重試")
        else:
            self.status(f"{len(self.failures)} 個檔案失敗，請重試")

    def run(self):
        try:
            return self._run()
        except Cancelled:
            self.log("更新已取消。")
            self.status("更新已取消")
            return False

    def _run(self):
        gd = self.game_dir
        server = self.cfg["server_url"]
        self.failures = []
        self.status("連線伺服器中...")
        try:
            remote_version = download_text(server + "version.txt")
        except Exception as e:
            self.log(f"無法連線到伺服器: {e}")
            self.status("連線失敗")
            return False

        local_ver_path = os.path.join(gd, "local_version.txt")
        local_version = "0"
        try:
            with open(local_ver_path, "rb") as f:
                local_version = f.read().decode("ascii", "ignore").lstrip("\ufeff").strip() or "0"
        except OSError:
            pass
        self.log(f"伺服器版本: {remote_version}  本地版本: {local_version}")

        if remote_version == local_version and not self.dry_run:
            self.status("已是最新版本")
            self.log("已是最新版本，無需更新。")
            self._post_success()
            return True

        self.status("取得檔案清單...")
        try:
            filelist_text = download_text(server + "filelist.txt", timeout=30)
        except Exception as e:
            self.log(f"無法取得檔案清單: {e}")
            self.status("取得清單失敗")
            return False

        entries = parse_filelist(filelist_text, self.log)
        mine = own_exe_names()
        normal, data_ini = [], None
        for rel, md5, size in entries:
            if os.path.basename(rel.replace("\\", "/")).lower() in mine and "/" not in rel.replace("\\", "/"):
                self.log(f"略過更新器本體（由自我更新處理）: {rel}")
                continue
            item = (rel, md5, size, os.path.join(gd, rel.replace("/", os.sep)))
            if norm_rel(rel) == "data.ini":
                data_ini = item
            else:
                normal.append(item)
        total_entries = len(normal) + (1 if data_ini else 0)
        self.log(f"伺服器清單 {total_entries} 檔（只檢查缺少／變更）")

        to_update, skipped = [], 0
        for idx, item in enumerate(normal):
            self._check_cancel()
            if idx % 50 == 0 or idx + 1 == len(normal):
                self.status(f"比對本地檔案 {idx + 1}/{total_entries}...")
                self.progress(idx, max(total_entries, 1))
            if self._needs_update(item[3], item[1], item[2]):
                to_update.append(item)
            else:
                skipped += 1
        data_ini_needed = bool(data_ini) and self._needs_update(data_ini[3], data_ini[1], data_ini[2])

        n_need = len(to_update) + (1 if data_ini_needed else 0)
        total_bytes = sum(i[2] for i in to_update) + (data_ini[2] if data_ini_needed else 0)
        self.log(f"需下載 {n_need} 檔（約 {total_bytes / 1048576:.1f} MB）；已略過相同 {skipped} 檔")

        if self.dry_run:
            for rel, _m, size, _p in (to_update + ([data_ini] if data_ini_needed else []))[:40]:
                self.log(f"  （模擬）需下載: {rel}（{size} B）")
            if n_need > 40:
                self.log(f"  ...另有 {n_need - 40} 檔")
            run_delete_list(gd, server, self.log, dry_run=True)
            self.status("模擬完成（未寫入任何檔案）")
            return True

        for i, (rel, md5, size, path) in enumerate(to_update):
            self._check_cancel()
            self.status(f"下載中: {rel} ({i + 1}/{n_need})")
            self.progress(i, max(n_need, 1))
            self._download(rel, md5, size, path)

        if self.failures:
            self._report_failures()
            return False

        # DATA.INI 一律最後：其他檔全部成功才換
        if data_ini_needed:
            self.status(f"下載中: {data_ini[0]} ({n_need}/{n_need})")
            if not self._download(*data_ini):
                self._report_failures()
                return False

        self.progress(1, 1)
        try:
            write_text_atomic(local_ver_path, remote_version)
        except Exception as e:
            self.log(f"寫入本地版本失敗（下次會再比對一次）：{e}")
        self.log("更新完成！")
        self.status("更新完成")
        self._post_success()
        return True

    def _post_success(self):
        try:
            d, r, f = run_delete_list(self.game_dir, self.cfg["server_url"], self.log)
            if d or r or f:
                self.log(f"刪除舊檔：刪除 {d}、拒絕 {r}、失敗 {f}")
        except Exception as e:
            self.log(f"刪除舊檔異常（略過）：{e}")


# ---------------------------------------------------------------------------
# 無視窗模式
# ---------------------------------------------------------------------------

def run_cli(args):
    if sys.stdout is not None and hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except Exception:
            pass
    game_dir = os.path.abspath(args.game_dir) if args.game_dir else default_game_dir()
    cfg = load_config(game_dir, args)
    files = [args.log]
    if not args.dry_run:
        files.append(os.path.join(game_dir, LOG_NAME))
    log = Logger(file_paths=files)
    try:
        log(f"{APP_TITLE}（{APP_VERSION}，CLI{'／模擬' if args.dry_run else ''}）伺服器 {cfg['server_url']}")
        log(f"遊戲資料夾: {game_dir}")
        if args.after_self_update:
            log(f"已完成自我更新，目前版本 v{APP_VERSION}")
        if not args.dry_run:
            run_startup_cleanup(game_dir, log, skip_self_leftovers=args.after_self_update)
        if not (args.no_self_update or args.after_self_update):
            new_exe = check_self_update(cfg["server_url"], log, dry_run=args.dry_run)
            if new_exe and relaunch(new_exe, log):
                return 10
        running = find_running_game(game_dir, {cfg["game_exe"], "freero.exe"})
        if running:
            for pid, path in running:
                log(f"遊戲執行中（PID {pid}）：{path}")
            if not args.dry_run:
                log("請先關閉遊戲再更新。")
                return 2
        def cli_status(s):
            if not s.startswith(("比對本地檔案", "下載中")):
                log(f"[狀態] {s}")

        up = Updater(cfg, game_dir, log, lambda c, t: None, lambda d, t: None,
                     cli_status, dry_run=args.dry_run)
        ok = up.run()
        if not args.dry_run:
            run_startup_cleanup(game_dir, log, skip_self_leftovers=args.after_self_update)
        log(f"結果: {'成功' if ok else '失敗'}")
        return 0 if ok else 1
    finally:
        log.close()


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

class UpdaterGUI:
    def __init__(self, args):
        import tkinter as tk
        from tkinter import ttk, messagebox
        self.tk, self.ttk, self.messagebox = tk, ttk, messagebox
        self.args = args
        self.game_dir = os.path.abspath(args.game_dir) if args.game_dir else default_game_dir()
        self.config = load_config(self.game_dir, args)
        self.ui_queue = queue.Queue()
        self.busy = False

        self.root = tk.Tk()
        self.root.title(f"{APP_TITLE}（{APP_VERSION}）")
        self.root.resizable(False, False)
        w = self.config["win_w"]
        h = max(self.config["win_h"], 470)
        self.root.configure(bg="#2b2b2b")
        try:
            base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
            self.root.iconbitmap(default=os.path.join(base, "updater.ico"))
        except Exception:
            pass
        self.root.update_idletasks()
        x = (self.root.winfo_screenwidth() - w) // 2
        y = (self.root.winfo_screenheight() - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self._build_ui()
        log_files = [args.log] + ([] if args.dry_run else [os.path.join(self.game_dir, LOG_NAME)])
        self.log = Logger(sinks=[lambda m: self.ui_queue.put(("log", m))], file_paths=log_files)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(50, self._pump)
        self.root.after(200, self._startup)

    def _build_ui(self):
        tk, ttk = self.tk, self.ttk
        bg, fg, accent = "#2b2b2b", "#e0e0e0", "#4a9eff"
        font = "Microsoft JhengHei"
        tk.Label(self.root, text=APP_TITLE, font=(font, 16, "bold"), bg=bg, fg=accent).pack(pady=(12, 0))
        tk.Label(self.root, text=f"版本 {APP_VERSION}", font=(font, 8), bg=bg, fg="#9a9a9a").pack()
        self.status_var = tk.StringVar(value="準備中...")
        tk.Label(self.root, textvariable=self.status_var, font=(font, 10), bg=bg, fg=fg).pack(pady=(4, 6))
        tk.Label(self.root, text="整體進度", font=(font, 9), bg=bg, fg=fg).pack(anchor="w", padx=30)
        self.overall_bar = ttk.Progressbar(self.root, length=460, mode="determinate")
        self.overall_bar.pack(padx=30, pady=(2, 6))
        tk.Label(self.root, text="檔案進度", font=(font, 9), bg=bg, fg=fg).pack(anchor="w", padx=30)
        self.file_bar = ttk.Progressbar(self.root, length=460, mode="determinate")
        self.file_bar.pack(padx=30, pady=(2, 6))
        self.log_text = tk.Text(self.root, width=62, height=9, font=("Consolas", 9),
                                bg="#1e1e1e", fg=fg, relief="flat", state="disabled")
        self.log_text.pack(padx=30, pady=(4, 6))

        frame = tk.Frame(self.root, bg=bg)
        frame.pack(pady=(4, 12))

        def btn(text, cmd, color, active, state="normal"):
            b = tk.Button(frame, text=text, width=11, font=(font, 10), command=cmd, bg=color, fg="white",
                          relief="flat", activebackground=active, activeforeground="white", state=state)
            b.pack(side="left", padx=4)
            return b

        self.start_btn = btn("開始更新", self.start_update, accent, "#3a8eef", "disabled")
        self.play_btn = btn("啟動遊戲", self.launch_game, "#28a745", "#1e8e34", "disabled")
        self.clean_btn = btn("清理多餘檔", self.manual_cleanup, "#fd7e14", "#e96b00", "disabled")
        self.close_btn = btn("關閉", self.close, "#6c757d", "#5a6268")

    # 背景執行緒只丟訊息進 queue，由主執行緒更新畫面
    def _pump(self):
        try:
            while True:
                kind, *data = self.ui_queue.get_nowait()
                if kind == "log":
                    self.log_text.config(state="normal")
                    self.log_text.insert("end", data[0] + "\n")
                    self.log_text.see("end")
                    self.log_text.config(state="disabled")
                elif kind == "status":
                    self.status_var.set(data[0])
                elif kind == "overall":
                    cur, total = data
                    if total > 0:
                        self.overall_bar["maximum"] = total
                        self.overall_bar["value"] = cur
                elif kind == "file":
                    done, total = data
                    if total > 0:
                        self.file_bar["maximum"] = total
                        self.file_bar["value"] = done
                elif kind == "call":
                    data[0]()
        except queue.Empty:
            pass
        self.root.after(50, self._pump)

    def set_status(self, text):
        self.ui_queue.put(("status", text))

    def set_overall(self, cur, total):
        self.ui_queue.put(("overall", cur, total))

    def set_file(self, done, total):
        self.ui_queue.put(("file", done, total))

    def call_ui(self, fn):
        self.ui_queue.put(("call", fn))

    def _set_buttons(self, enabled):
        state = "normal" if enabled else "disabled"
        self.start_btn.config(state=state)
        self.clean_btn.config(state=state)

    def _startup(self):
        self.log(f"{APP_TITLE}（{APP_VERSION}）伺服器 {self.config['server_url']}")
        if self.args.after_self_update:
            self.log(f"更新器已自動升級到 v{APP_VERSION}")
        if not self.args.dry_run:
            try:
                run_startup_cleanup(self.game_dir, self.log,
                                    skip_self_leftovers=self.args.after_self_update)
            except Exception as e:
                self.log(f"啟動清理異常（略過）: {e}")
        if self.args.no_self_update or self.args.after_self_update:
            self._ready()
            return
        self.set_status("檢查更新器新版本...")

        def worker():
            new_exe = None
            try:
                new_exe = check_self_update(self.config["server_url"], self.log,
                                            progress_cb=self.set_file, dry_run=self.args.dry_run)
            except Exception as e:
                self.log(f"自我更新異常（略過）：{e}")
            if new_exe and relaunch(new_exe, self.log):
                self.call_ui(self.close)
                return
            self.call_ui(self._ready)

        threading.Thread(target=worker, daemon=True).start()

    def _ready(self):
        self.set_status("準備更新，請按「開始更新」" if not self.args.dry_run else "模擬模式：按「開始更新」只比對")
        self._set_buttons(True)

    def _game_closed_or_cancel(self):
        names = {self.config["game_exe"], "freero.exe"}
        while True:
            running = find_running_game(self.game_dir, names)
            if not running:
                return True
            self.set_status("遊戲執行中，請先關閉 freero.exe")
            detail = "\n".join(f"PID {pid}：{path}" for pid, path in running[:5])
            again = self.messagebox.askretrycancel(
                APP_TITLE,
                "偵測到遊戲正在執行，更新會失敗。\n請先完全關閉遊戲，再按「重試」重新檢查。\n\n" + detail,
                parent=self.root)
            if not again:
                self.log("遊戲仍在執行，已取消更新。")
                self.set_status("已取消：請關閉遊戲後再更新")
                return False

    def manual_cleanup(self):
        self.clean_btn.config(state="disabled")
        try:
            n_old, n_safe = run_startup_cleanup(self.game_dir, self.log,
                                                skip_self_leftovers=self.args.after_self_update)
            self.log(f"清理完成：舊登入器 {n_old}、備份／tmp {n_safe}")
            self.set_status("已清理備份／舊登入器")
        except Exception as e:
            self.log(f"清理失敗（略過）: {e}")
        finally:
            self.clean_btn.config(state="normal")

    def start_update(self):
        if self.busy:
            return
        if not self.args.dry_run and not self._game_closed_or_cancel():
            return
        self.busy = True
        self._set_buttons(False)
        self.play_btn.config(state="disabled")
        self.overall_bar["value"] = 0
        self.file_bar["value"] = 0
        self.updater = Updater(self.config, self.game_dir, self.log, self.set_overall, self.set_file,
                               self.set_status, dry_run=self.args.dry_run)

        def worker():
            ok = False
            try:
                ok = self.updater.run()
            except Exception as e:
                self.log(f"更新異常：{e}")
                self.set_status("更新失敗")
            if not self.args.dry_run:
                try:
                    run_startup_cleanup(self.game_dir, self.log,
                                        skip_self_leftovers=self.args.after_self_update)
                except Exception as e:
                    self.log(f"更新後清理異常（略過）: {e}")

            def finish():
                self.busy = False
                self._set_buttons(True)
                if ok and not self.args.dry_run:
                    if self.config["auto_start"]:
                        self.log("自動啟動遊戲...")
                        self.root.after(500, self.launch_game)
                    else:
                        self.play_btn.config(state="normal")

            self.call_ui(finish)

        threading.Thread(target=worker, daemon=True).start()

    def launch_game(self):
        exe = os.path.join(self.game_dir, self.config["game_exe"])
        self.log(f"嘗試啟動: {exe}")
        if not os.path.isfile(exe):
            self.log(f"找不到遊戲主程式: {exe}")
            return
        try:
            code = shell_launch(exe, self.config["game_param"].strip(), self.game_dir)
        except Exception as e:
            self.log(f"啟動失敗: {e}")
            return
        if code > 32:
            self.close()
        elif code == SE_ERR_ACCESSDENIED:
            self.log("Windows 權限視窗按了「否」，遊戲沒有啟動。請再按「啟動遊戲」並選「是」。")
            self.set_status("遊戲未啟動（需要允許系統權限）")
        else:
            self.log(f"啟動失敗（錯誤碼 {code}），請直接開啟 {self.config['game_exe']}")

    def close(self):
        if self.busy and getattr(self, "updater", None):
            self.updater.cancel()
        try:
            self.log.close()
        except Exception:
            pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    args = parse_args()
    if args.cli:
        return run_cli(args)
    UpdaterGUI(args).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
