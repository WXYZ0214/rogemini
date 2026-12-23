#!/usr/bin/env python3
"""
自由仙境 自動更新器（v2）
Auto Updater for 自由仙境 RO Client

Server structure:
  http://server/patch/
  ├── version.txt       (single number, e.g. "5")
  ├── filelist.txt      (one file per line: relative_path|md5|size)
  └── [files in relative paths]

Client structure:
  <game>/
  ├── 自由仙境更新登入器_v2.exe   （現行；啟動時會嘗試刪除舊登入器）
  ├── updater_config.ini
  ├── local_version.txt
  └── [game files...]

注意：設備序號綁定（介紹獎勵第二階段）已作廢，本更新器不再讀序號／呼叫 BindApi。

安全清理（第一階段）：僅刪舊登入器檔名＋根目錄／System 下明確備份／已知 tmp。
全 orphan（本地有、filelist 沒有）刪除列為第二階段，本版不做。
不掃 data\\（含 robe 散檔）、不刪 freero／GRF 本體／Setup／vc_redist。
"""

import hashlib
import os
import sys
import threading
import time
import configparser
import tkinter as tk
from tkinter import ttk
from urllib.parse import quote
from urllib.request import Request, urlopen

# GRF／遊戲檔被 freero.exe 鎖定時，os.replace(.tmp → 正式檔) 會 WinError 5
ACCESS_DENIED_HINT = "請完全關閉 freero.exe 與遊戲後再更新"

# 僅刪同目錄這些精確檔名（勿刪 v2 自己、勿刪 freero／Setup／vc_redist／GRF／data）
OLD_LAUNCHER_NAMES = (
    "自由仙境更新登入器.exe",
    "updater.exe",
)

# 下載殘留 .tmp：僅這些已知後綴（勿亂刪所有 *.tmp）
SAFE_TMP_SUFFIXES = (
    ".grf.tmp",
    ".lub.tmp",
    ".ini.tmp",
    ".txt.tmp",
    ".xml.tmp",
    ".exe.tmp",
)


def _is_access_denied(exc):
    if isinstance(exc, PermissionError):
        return True
    if isinstance(exc, OSError) and getattr(exc, "winerror", None) == 5:
        return True
    msg = str(exc)
    return "WinError 5" in msg or "存取被拒" in msg or "Access is denied" in msg


def replace_with_retry(tmp_path, dest_path, retries=3, delay_sec=0.8):
    """將 .tmp 換成正式檔；檔被鎖時重試數次後改拋明確中文錯誤。"""
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            os.replace(tmp_path, dest_path)
            return
        except (PermissionError, OSError) as e:
            last_err = e
            if not _is_access_denied(e):
                raise
            if attempt < retries:
                time.sleep(delay_sec)
                continue
            raise PermissionError(
                f"{ACCESS_DENIED_HINT}（檔案被佔用：{os.path.basename(dest_path)}）"
            ) from last_err

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


def load_config():
    config_path = os.path.join(get_game_dir(), "updater_config.ini")
    cfg = configparser.ConfigParser()
    cfg.read(config_path, encoding='utf-8')

    server_url = cfg.get('Updater', 'ServerURL', fallback='http://localhost/patch/')
    if not server_url.endswith('/'):
        server_url += '/'

    return {
        'server_url': server_url,
        'game_exe': cfg.get('Updater', 'GameExe', fallback='RagexeRE.exe'),
        'game_param': cfg.get('Updater', 'GameParam', fallback=''),
        'auto_start': cfg.getboolean('Updater', 'AutoStart', fallback=False),
        'win_w': cfg.getint('Updater', 'WindowWidth', fallback=520),
        'win_h': cfg.getint('Updater', 'WindowHeight', fallback=420),
    }


def get_game_dir():
    return os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__))


# ---------------------------------------------------------------------------
# Network helpers
# ---------------------------------------------------------------------------

def download_text(url, timeout=15):
    req = Request(url, headers={'User-Agent': 'ROUpdater/1.0'})
    with urlopen(req, timeout=timeout) as resp:
        return resp.read().decode('utf-8', 'ignore').strip()


def download_file(url, dest_path, chunk_size=65536, progress_cb=None):
    req = Request(url, headers={'User-Agent': 'ROUpdater/1.0'})
    with urlopen(req, timeout=60) as resp:
        total = int(resp.headers.get('Content-Length', 0))
        done = 0
        os.makedirs(os.path.dirname(dest_path) or '.', exist_ok=True)
        tmp_path = dest_path + '.tmp'
        with open(tmp_path, 'wb') as f:
            while True:
                chunk = resp.read(chunk_size)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if progress_cb:
                    progress_cb(done, total)
        # 下載完成後才替換；GRF 被 freero 鎖住時重試，避免直接 WinError 5
        replace_with_retry(tmp_path, dest_path, retries=3, delay_sec=0.8)


def md5_file(path):
    if not os.path.isfile(path):
        return ''
    h = hashlib.md5()
    with open(path, 'rb') as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Safe cleanup（第一階段；失敗只 log，不中斷）
# ---------------------------------------------------------------------------

def _self_exe_name():
    if getattr(sys, 'frozen', False):
        return os.path.basename(sys.executable)
    return os.path.basename(os.path.abspath(__file__))


def _try_unlink(path, log_cb=None):
    try:
        os.remove(path)
        if log_cb:
            log_cb(f"已刪除: {path}")
        return True
    except Exception as e:
        if log_cb:
            log_cb(f"刪除失敗（略過）: {os.path.basename(path)} - {e}")
        return False


def _is_safe_backup_or_tmp_name(name: str) -> bool:
    """僅允許明確備份／已知下載殘留 tmp 檔名。

    涵蓋：*.bak、*.disk_bak、*.bak_*（如 .bak_20260918）、*.backup_*、
    FS.grf.tmp、以及下載殘留 *.grf.tmp／*.lub.tmp 等。
    不涵蓋：一般 .tmp、無後綴的多餘 exe／目錄、data\\ 內檔（本函式只看檔名）。
    """
    lower = name.lower()
    if lower.endswith('.bak') or lower.endswith('.disk_bak'):
        return True
    # 工具常見：iteminfo_sak.lub.bak_20260918_181536、accname.lub.bak_grff_*
    if '.bak_' in lower:
        return True
    if '.backup_' in lower:
        return True
    if lower == 'fs.grf.tmp':
        return True
    return any(lower.endswith(suf) for suf in SAFE_TMP_SUFFIXES)


def remove_old_launchers(game_dir, log_cb=None):
    """刪同目錄舊登入器精確檔名；永不刪自己。"""
    self_name = _self_exe_name().lower()
    removed = 0
    for name in OLD_LAUNCHER_NAMES:
        if name.lower() == self_name:
            continue
        path = os.path.join(game_dir, name)
        if not os.path.isfile(path):
            continue
        if _try_unlink(path, log_cb):
            removed += 1
    return removed


def safe_clean_extra_files(game_dir, log_cb=None):
    """
    僅清根目錄與 System\\ 下明確備份／已知 tmp。
    不做全 orphan；不碰 data\\sprite\\로브、freero、GRF 本體、Setup、vc_redist。
    """
    removed = 0
    scan_dirs = [game_dir, os.path.join(game_dir, 'System')]
    for folder in scan_dirs:
        if not os.path.isdir(folder):
            continue
        try:
            names = os.listdir(folder)
        except OSError as e:
            if log_cb:
                log_cb(f"無法掃描目錄（略過）: {folder} - {e}")
            continue
        for name in names:
            if not _is_safe_backup_or_tmp_name(name):
                continue
            path = os.path.join(folder, name)
            if not os.path.isfile(path):
                continue
            if _try_unlink(path, log_cb):
                removed += 1
    return removed


def run_startup_cleanup(game_dir, log_cb=None):
    """啟動時：刪舊登入器＋安全清備份／tmp。回傳 (舊登入器數, 備份tmp數)。"""
    n_old = remove_old_launchers(game_dir, log_cb)
    n_safe = safe_clean_extra_files(game_dir, log_cb)
    return n_old, n_safe


# ---------------------------------------------------------------------------
# Updater logic
# ---------------------------------------------------------------------------

class Updater:
    def __init__(self, config, log_cb, progress_cb, file_progress_cb, status_cb):
        self.cfg = config
        self.log = log_cb
        self.progress = progress_cb       # (current, total) for overall progress
        self.file_progress = file_progress_cb  # (done, total) for current file
        self.status = status_cb           # status text
        self.cancelled = False

    def cancel(self):
        self.cancelled = True

    def run(self):
        game_dir = get_game_dir()
        server = self.cfg['server_url']

        # 1) Fetch server version
        self.status("連線伺服器中...")
        try:
            remote_version = download_text(server + 'version.txt')
        except Exception as e:
            self.log(f"無法連線到伺服器: {e}")
            self.status("連線失敗")
            return False

        # 2) Read local version
        local_ver_path = os.path.join(game_dir, 'local_version.txt')
        local_version = '0'
        if os.path.isfile(local_ver_path):
            with open(local_ver_path, 'r') as f:
                local_version = f.read().strip()

        self.log(f"伺服器版本: {remote_version}  本地版本: {local_version}")

        if remote_version == local_version:
            self.status("已是最新版本")
            self.log("已是最新版本，無需更新。")
            return True

        # 3) Fetch file list
        self.status("取得檔案清單...")
        try:
            filelist_text = download_text(server + 'filelist.txt')
        except Exception as e:
            self.log(f"無法取得檔案清單: {e}")
            self.status("取得清單失敗")
            return False

        # Parse filelist: each line = relative_path|md5|size
        entries = []
        for line in filelist_text.splitlines():
            line = line.strip()
            if not line or line.startswith('#') or line.startswith(';'):
                continue
            parts = line.split('|')
            if len(parts) < 3:
                continue
            rel_path = parts[0].strip()
            remote_md5 = parts[1].strip().lower()
            try:
                remote_size = int(parts[2].strip())
            except ValueError:
                continue
            local_path = os.path.join(game_dir, rel_path.replace('/', os.sep))
            entries.append((rel_path, remote_md5, remote_size, local_path))

        self.log(f"伺服器清單 {len(entries)} 檔（精簡增量；只檢查缺少／變更）")
        self.status(f"比對本地檔案 0/{len(entries)}...")

        files_to_update = []
        skipped = 0
        for idx, (rel_path, remote_md5, remote_size, local_path) in enumerate(entries):
            if self.cancelled:
                self.log("更新已取消。")
                self.status("更新已取消")
                return False

            if idx % 50 == 0 or idx + 1 == len(entries):
                self.status(f"比對本地檔案 {idx + 1}/{len(entries)}...")
                self.progress(idx, max(len(entries), 1))

            # 快速路徑：存在且大小相同再算 MD5；缺檔或大小不同才下載
            if os.path.isfile(local_path):
                try:
                    local_size = os.path.getsize(local_path)
                except OSError:
                    local_size = -1
                if local_size == remote_size:
                    local_md5 = md5_file(local_path)
                    if local_md5 == remote_md5:
                        skipped += 1
                        continue

            files_to_update.append((rel_path, remote_md5, remote_size, local_path))

        if not files_to_update:
            self.log(f"全部齊全（已核對 {skipped} 檔），無需下載。")
            self.status("更新完成")
            with open(local_ver_path, 'w') as f:
                f.write(remote_version)
            return True

        total_bytes = sum(s for _, _, s, _ in files_to_update)
        self.log(
            f"需下載 {len(files_to_update)} 檔（約 {total_bytes / (1024 * 1024):.1f} MB）；"
            f"已略過相同 {skipped} 檔"
        )

        # 4) Download and update files
        total_files = len(files_to_update)
        for i, (rel_path, remote_md5, remote_size, local_path) in enumerate(files_to_update):
            if self.cancelled:
                self.log("更新已取消。")
                self.status("更新已取消")
                return False

            self.status(f"下載中: {rel_path} ({i+1}/{total_files})")
            self.progress(i, total_files)

            file_url = server + quote(rel_path.replace(os.sep, '/'))
            try:
                download_file(file_url, local_path,
                              progress_cb=lambda d, t: self.file_progress(d, t))
            except Exception as e:
                if _is_access_denied(e) or ACCESS_DENIED_HINT in str(e):
                    self.log(f"下載失敗: {rel_path} - {ACCESS_DENIED_HINT}")
                    self.log(f"（技術細節: {e}）")
                    self.status("存取被拒：請關閉遊戲後重試")
                else:
                    self.log(f"下載失敗: {rel_path} - {e}")
                    self.status("下載失敗")
                return False

            # Verify MD5
            local_md5 = md5_file(local_path)
            if local_md5 != remote_md5:
                self.log(f"MD5 驗證失敗: {rel_path}")
                self.status("檔案驗證失敗")
                return False

            self.log(f"已更新: {rel_path}")

        self.progress(total_files, total_files)

        # 5) Update local version
        with open(local_ver_path, 'w') as f:
            f.write(remote_version)

        self.log("更新完成！")
        self.status("更新完成")
        return True


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

class UpdaterGUI:
    def __init__(self):
        self.config = load_config()
        self.root = tk.Tk()
        self.root.title("自由仙境更新登入器 v2")
        self.root.resizable(False, False)
        w = self.config['win_w']
        h = max(self.config['win_h'], 450)
        self.root.geometry(f"{w}x{h}")
        self.root.configure(bg='#2b2b2b')

        # Center window
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

        self._build_ui()
        # 啟動後先做一次安全清理（舊登入器＋備份／tmp）；失敗不影響更新
        self.root.after(200, self._startup_cleanup)

    def _build_ui(self):
        bg = '#2b2b2b'
        fg = '#e0e0e0'
        accent = '#4a9eff'

        # Title
        title = tk.Label(self.root, text="自由仙境更新登入器 v2", font=('Microsoft JhengHei', 16, 'bold'),
                         bg=bg, fg=accent)
        title.pack(pady=(12, 6))

        # Status label
        self.status_var = tk.StringVar(value="準備更新...")
        self.status_label = tk.Label(self.root, textvariable=self.status_var,
                                     font=('Microsoft JhengHei', 10),
                                     bg=bg, fg=fg)
        self.status_label.pack(pady=(2, 6))

        # Overall progress
        tk.Label(self.root, text="整體進度", font=('Microsoft JhengHei', 9),
                 bg=bg, fg=fg).pack(anchor='w', padx=30)
        self.overall_bar = ttk.Progressbar(self.root, length=460, mode='determinate')
        self.overall_bar.pack(padx=30, pady=(2, 6))

        # File progress
        tk.Label(self.root, text="檔案進度", font=('Microsoft JhengHei', 9),
                 bg=bg, fg=fg).pack(anchor='w', padx=30)
        self.file_bar = ttk.Progressbar(self.root, length=460, mode='determinate')
        self.file_bar.pack(padx=30, pady=(2, 6))

        # Log text
        self.log_text = tk.Text(self.root, width=62, height=8, font=('Consolas', 9),
                                bg='#1e1e1e', fg=fg, relief='flat', state='disabled')
        self.log_text.pack(padx=30, pady=(4, 6))

        # Buttons
        btn_frame = tk.Frame(self.root, bg=bg)
        btn_frame.pack(pady=(4, 12))

        self.start_btn = tk.Button(btn_frame, text="開始更新", width=12,
                                   font=('Microsoft JhengHei', 10),
                                   command=self.start_update,
                                   bg=accent, fg='white', relief='flat',
                                   activebackground='#3a8eef', activeforeground='white')
        self.start_btn.pack(side='left', padx=5)

        self.play_btn = tk.Button(btn_frame, text="啟動遊戲", width=12,
                                  font=('Microsoft JhengHei', 10),
                                  command=self.launch_game,
                                  bg='#28a745', fg='white', relief='flat',
                                  activebackground='#1e8e34', activeforeground='white',
                                  state='disabled')
        self.play_btn.pack(side='left', padx=5)

        self.clean_btn = tk.Button(btn_frame, text="清理多餘檔", width=12,
                                   font=('Microsoft JhengHei', 10),
                                   command=self.manual_cleanup,
                                   bg='#fd7e14', fg='white', relief='flat',
                                   activebackground='#e96b00', activeforeground='white')
        self.clean_btn.pack(side='left', padx=5)

        self.close_btn = tk.Button(btn_frame, text="關閉", width=12,
                                   font=('Microsoft JhengHei', 10),
                                   command=self.root.destroy,
                                   bg='#6c757d', fg='white', relief='flat',
                                   activebackground='#5a6268', activeforeground='white')
        self.close_btn.pack(side='left', padx=5)

    def log(self, msg):
        self.log_text.config(state='normal')
        self.log_text.insert('end', msg + '\n')
        self.log_text.see('end')
        self.log_text.config(state='disabled')
        self.root.update_idletasks()

    def set_status(self, text):
        self.status_var.set(text)
        self.root.update_idletasks()

    def set_overall(self, current, total):
        if total > 0:
            self.overall_bar['maximum'] = total
            self.overall_bar['value'] = current
        self.root.update_idletasks()

    def set_file_progress(self, done, total):
        if total > 0:
            self.file_bar['maximum'] = total
            self.file_bar['value'] = done
        self.root.update_idletasks()

    def _do_cleanup(self, label="安全清理"):
        game_dir = get_game_dir()
        self.log(f"--- {label}（備份／舊登入器；不做全 orphan）---")
        n_old, n_safe = run_startup_cleanup(game_dir, log_cb=self.log)
        if n_old or n_safe:
            self.log(f"清理完成：舊登入器 {n_old}、備份／tmp {n_safe}")
        else:
            self.log("無需清理（無可刪的舊登入器／備份／tmp）。")
        return n_old, n_safe

    def _startup_cleanup(self):
        try:
            self._do_cleanup("啟動清理")
        except Exception as e:
            self.log(f"啟動清理異常（略過）: {e}")

    def manual_cleanup(self):
        self.clean_btn.config(state='disabled')
        try:
            self._do_cleanup("手動清理")
            self.set_status("已清理備份／舊登入器")
        except Exception as e:
            self.log(f"清理失敗（略過）: {e}")
        finally:
            self.clean_btn.config(state='normal')

    def start_update(self):
        self.start_btn.config(state='disabled')
        self.play_btn.config(state='disabled')
        self.clean_btn.config(state='disabled')
        self.overall_bar['value'] = 0
        self.file_bar['value'] = 0
        self.log_text.config(state='normal')
        self.log_text.delete('1.0', 'end')
        self.log_text.config(state='disabled')

        self.updater = Updater(
            self.config,
            log_cb=self.log,
            progress_cb=self.set_overall,
            file_progress_cb=self.set_file_progress,
            status_cb=self.set_status,
        )

        def worker():
            # 更新前再清一次（下載可能留下 .tmp）
            try:
                run_startup_cleanup(get_game_dir(), log_cb=self.log)
            except Exception as e:
                self.log(f"更新前清理異常（略過）: {e}")

            success = self.updater.run()

            # 更新後清下載殘留 tmp／備份
            try:
                n_old, n_safe = run_startup_cleanup(get_game_dir(), log_cb=self.log)
            except Exception as e:
                n_old, n_safe = 0, 0
                self.log(f"更新後清理異常（略過）: {e}")

            def finish():
                if success:
                    if n_old or n_safe:
                        self.log("已清理備份／舊登入器。")
                        self.set_status("更新完成（已清理備份／舊登入器）")
                    if self.config['auto_start']:
                        self.log("自動啟動遊戲...")
                        self.root.after(500, self.launch_game)
                    else:
                        self.play_btn.config(state='normal')
                self.start_btn.config(state='normal')
                self.clean_btn.config(state='normal')

            self.root.after(0, finish)

        t = threading.Thread(target=worker, daemon=True)
        t.start()

    def launch_game(self):
        game_dir = get_game_dir()
        exe = os.path.join(game_dir, self.config['game_exe'])
        param = self.config['game_param'].strip()
        self.log(f"嘗試啟動: {exe}")
        if os.path.isfile(exe):
            try:
                os.chdir(game_dir)
                if param:
                    os.system(f'""{exe}" {param}"')
                else:
                    os.startfile(exe)
                self.root.destroy()
            except Exception as e:
                self.log(f"啟動失敗: {e}")
        else:
            self.log(f"找不到遊戲主程式: {exe}")

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    app = UpdaterGUI()
    app.run()
