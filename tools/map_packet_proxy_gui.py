#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自由封包監控 — 圖形介面（轉發模式 或 直接掛鉤 EXE）。"""

from __future__ import annotations

import importlib
import os
import queue
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, scrolledtext, ttk

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from exe_packet_monitor import (
    ExePacketMonitor,
    ensure_frida,
    find_processes_by_exe,
    list_process_connections,
)
import map_packet_proxy as _mpp

DEFAULT_CLIENTINFO = _mpp.DEFAULT_CLIENTINFO
DEFAULT_LOG = _mpp.DEFAULT_LOG
LOG_MODE_ALL = _mpp.LOG_MODE_ALL
LOG_MODE_GUILD = _mpp.LOG_MODE_GUILD
LOG_MODE_SESSION = _mpp.LOG_MODE_SESSION
LOG_MODE_COMBAT = _mpp.LOG_MODE_COMBAT
ProxyConfig = _mpp.ProxyConfig
ProxyRunner = _mpp.ProxyRunner
patch_all_clientinfo_for_proxy = _mpp.patch_all_clientinfo_for_proxy
restore_all_clientinfo = _mpp.restore_all_clientinfo


def _reload_proxy_module() -> None:
    """停止後再開始時重載 map_packet_proxy，避免 pythonw 記憶體仍是舊碼。"""
    global DEFAULT_CLIENTINFO, DEFAULT_LOG
    global LOG_MODE_ALL, LOG_MODE_GUILD, LOG_MODE_SESSION, LOG_MODE_COMBAT
    global ProxyConfig, ProxyRunner
    global patch_all_clientinfo_for_proxy, restore_all_clientinfo
    global _mpp
    _mpp = importlib.reload(_mpp)
    DEFAULT_CLIENTINFO = _mpp.DEFAULT_CLIENTINFO
    DEFAULT_LOG = _mpp.DEFAULT_LOG
    LOG_MODE_ALL = _mpp.LOG_MODE_ALL
    LOG_MODE_GUILD = _mpp.LOG_MODE_GUILD
    LOG_MODE_SESSION = _mpp.LOG_MODE_SESSION
    LOG_MODE_COMBAT = _mpp.LOG_MODE_COMBAT
    ProxyConfig = _mpp.ProxyConfig
    ProxyRunner = _mpp.ProxyRunner
    patch_all_clientinfo_for_proxy = _mpp.patch_all_clientinfo_for_proxy
    restore_all_clientinfo = _mpp.restore_all_clientinfo

MODE_PROXY = "proxy"
MODE_HOOK = "hook"
APP_NAME = "自由封包監控"


def pip_python_executable() -> str:
    """pythonw 無法跑 pip，改用 python.exe。"""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        py = exe.with_name("python.exe")
        if py.is_file():
            return str(py)
    return sys.executable


class PacketProxyApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.minsize(860, 600)
        self.root.geometry("960x680")

        self.log_queue: queue.Queue[tuple[str, str]] = queue.Queue()
        self.status_queue: queue.Queue[str] = queue.Queue()
        self.runner: ProxyRunner | None = None
        self.hook: ExePacketMonitor | None = None

        self._build_ui()
        self.root.after(120, self._poll_queues)

    def _build_ui(self) -> None:
        top = ttk.LabelFrame(self.root, text="監控模式")
        top.pack(fill=tk.X, padx=8, pady=6)

        self.monitor_mode = tk.StringVar(value=MODE_PROXY)
        mode_row = ttk.Frame(top)
        mode_row.pack(fill=tk.X, padx=8, pady=4)
        ttk.Radiobutton(
            mode_row,
            text="TCP 轉發（推薦：freero 為 Win32，Frida 掛鉤常失敗）",
            variable=self.monitor_mode,
            value=MODE_PROXY,
            command=self._on_mode_change,
        ).pack(anchor=tk.W)
        ttk.Radiobutton(
            mode_row,
            text="掛鉤 EXE（需 32 位元 Frida；常出現找不到 frida-agent.dll）",
            variable=self.monitor_mode,
            value=MODE_HOOK,
            command=self._on_mode_change,
        ).pack(anchor=tk.W)

        proc = ttk.LabelFrame(self.root, text="目標程式")
        proc.pack(fill=tk.X, padx=8, pady=4)
        proc_row = ttk.Frame(proc)
        proc_row.pack(fill=tk.X, padx=8, pady=6)
        ttk.Label(proc_row, text="EXE 名稱").pack(side=tk.LEFT, padx=4)
        self.exe_name = tk.StringVar(value="freero.exe")
        ttk.Entry(proc_row, textvariable=self.exe_name, width=20).pack(side=tk.LEFT, padx=4)
        ttk.Button(proc_row, text="掃描進程", command=self.scan_processes).pack(side=tk.LEFT, padx=4)
        ttk.Button(proc_row, text="安裝 Frida", command=self.install_frida).pack(side=tk.LEFT, padx=4)
        self.proc_list_var = tk.StringVar(value="尚未掃描")
        ttk.Label(proc, textvariable=self.proc_list_var, justify=tk.LEFT).pack(
            anchor=tk.W, padx=8, pady=2
        )

        ports = ttk.LabelFrame(self.root, text="轉發埠（僅轉發模式）")
        ports.pack(fill=tk.X, padx=8, pady=4)
        self.port_frame = ports

        grid = ttk.Frame(ports)
        grid.pack(fill=tk.X, padx=8, pady=6)

        self.vars = {
            "login_listen": tk.StringVar(value="6902"),
            "login_target": tk.StringVar(value="6901"),
            "char_listen": tk.StringVar(value="6123"),
            "char_target": tk.StringVar(value="6122"),
            "map_listen": tk.StringVar(value="5123"),
            "map_target": tk.StringVar(value="5122"),
        }

        rows = [
            ("Login", "login_listen", "login_target"),
            ("Char", "char_listen", "char_target"),
            ("Map", "map_listen", "map_target"),
        ]
        for i, (label, listen_key, target_key) in enumerate(rows):
            ttk.Label(grid, text=label).grid(row=i, column=0, sticky=tk.W, padx=4, pady=2)
            ttk.Label(grid, text="監聽").grid(row=i, column=1, sticky=tk.W)
            ttk.Entry(grid, textvariable=self.vars[listen_key], width=8).grid(
                row=i, column=2, padx=4
            )
            ttk.Label(grid, text="->").grid(row=i, column=3)
            ttk.Label(grid, text="目標").grid(row=i, column=4, sticky=tk.W)
            ttk.Entry(grid, textvariable=self.vars[target_key], width=8).grid(
                row=i, column=5, padx=4
            )

        opts = ttk.Frame(self.root)
        opts.pack(fill=tk.X, padx=8, pady=4)
        self.map_only = tk.BooleanVar(value=False)
        ttk.Label(opts, text="記錄範圍").pack(side=tk.LEFT, padx=4)
        self.log_mode = tk.StringVar(value=LOG_MODE_SESSION)
        ttk.Combobox(
            opts,
            textvariable=self.log_mode,
            values=[LOG_MODE_SESSION, LOG_MODE_COMBAT, LOG_MODE_ALL, LOG_MODE_GUILD],
            state="readonly",
            width=12,
        ).pack(side=tk.LEFT, padx=4)
        ttk.Label(
            opts,
            text="session=地圖全記；combat=打怪優先(0x0437/0x08c8，略過0x0441)",
        ).pack(side=tk.LEFT, padx=4)
        ttk.Checkbutton(
            opts, text="僅 Map 層（進階轉發）", variable=self.map_only
        ).pack(side=tk.LEFT, padx=8)

        btns = ttk.Frame(self.root)
        btns.pack(fill=tk.X, padx=8, pady=4)
        self.btn_start = ttk.Button(btns, text="開始監控", command=self.start_monitor)
        self.btn_start.pack(side=tk.LEFT, padx=4)
        self.btn_stop = ttk.Button(
            btns, text="停止", command=self.stop_monitor, state=tk.DISABLED
        )
        self.btn_stop.pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="清除畫面", command=self.clear_log).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="開啟日誌檔", command=self.open_log).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="還原 clientinfo", command=self.restore_clientinfo).pack(
            side=tk.LEFT, padx=4
        )

        log_frame = ttk.LabelFrame(
            self.root, text="封包記錄（橙=公會，藍=登入，綠=戰鬥）"
        )
        log_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            wrap=tk.WORD,
            font=("Consolas", 10),
            state=tk.DISABLED,
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.log_text.tag_configure("guild", foreground="#CC6600", font=("Consolas", 10, "bold"))
        self.log_text.tag_configure("login", foreground="#0066AA")
        self.log_text.tag_configure("combat", foreground="#0A7A0A", font=("Consolas", 10, "bold"))
        self.log_text.tag_configure("status", foreground="#0066AA")
        self.log_text.tag_configure("raw", foreground="#888888")

        self.status_var = tk.StringVar(value="就緒")
        ttk.Label(self.root, textvariable=self.status_var, anchor=tk.W).pack(
            fill=tk.X, padx=10, pady=4
        )
        self._on_mode_change()

    def _on_mode_change(self) -> None:
        is_proxy = self.monitor_mode.get() == MODE_PROXY
        for child in self.port_frame.winfo_children():
            try:
                child.configure(state=tk.NORMAL if is_proxy else tk.DISABLED)
            except tk.TclError:
                pass

    def scan_processes(self) -> None:
        name = self.exe_name.get().strip() or "freero.exe"
        found = find_processes_by_exe(name)
        if not found:
            self.proc_list_var.set(f"未找到 {name}（請先啟動遊戲）")
            return
        parts = []
        for pid, path in found:
            parts.append(f"PID {pid}: {path}")
            for c in list_process_connections(pid):
                parts.append(f"  {c}")
        self.proc_list_var.set("\n".join(parts))

    def install_frida(self) -> None:
        py = pip_python_executable()
        try:
            subprocess.check_call(
                [py, "-m", "pip", "install", "frida==16.6.6", "psutil"],
            )
            ok, msg = ensure_frida()
            messagebox.showinfo(APP_NAME, msg if ok else "安裝完成，請重試掛鉤")
        except subprocess.CalledProcessError as exc:
            messagebox.showerror(
                APP_NAME + " 安裝失敗",
                f"請在命令列手動執行：\n{py} -m pip install frida==16.6.6 psutil\n\n{exc}",
            )

    def _poll_queues(self) -> None:
        while True:
            try:
                line, tag = self.log_queue.get_nowait()
                self._append_log(line, tag)
            except queue.Empty:
                break
        while True:
            try:
                msg = self.status_queue.get_nowait()
                self._append_log(msg, "status")
                self.status_var.set(msg)
            except queue.Empty:
                break
        self.root.after(120, self._poll_queues)

    def _append_log(self, line: str, tag: str = "none") -> None:
        self.log_text.configure(state=tk.NORMAL)
        use_tag = tag if tag in ("guild", "login", "combat", "status", "raw") else None
        if use_tag:
            self.log_text.insert(tk.END, line + "\n", use_tag)
        else:
            self.log_text.insert(tk.END, line + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _parse_int(self, key: str, label: str) -> int:
        try:
            return int(self.vars[key].get().strip())
        except ValueError:
            raise ValueError(f"{label} 埠必須是數字")

    def _make_config(self) -> ProxyConfig:
        return ProxyConfig(
            login_listen=self._parse_int("login_listen", "Login 監聽"),
            login_target=self._parse_int("login_target", "Login 目標"),
            char_listen=self._parse_int("char_listen", "Char 監聽"),
            char_target=self._parse_int("char_target", "Char 目標"),
            map_listen=self._parse_int("map_listen", "Map 監聽"),
            map_target=self._parse_int("map_target", "Map 目標"),
            log_path=DEFAULT_LOG,
            log_mode=self.log_mode.get(),
            map_only=self.map_only.get(),
        )

    def _callbacks(self) -> tuple:
        return (
            lambda line, tag: self.log_queue.put((line, tag)),
            lambda msg: self.status_queue.put(msg),
        )

    def start_monitor(self) -> None:
        if (self.runner and self.runner.running) or (self.hook and self.hook.running):
            return

        on_line, on_status = self._callbacks()
        mode = self.monitor_mode.get()

        if mode == MODE_HOOK:
            ok, msg = ensure_frida()
            if not ok:
                messagebox.showwarning("需要 Frida", msg + "\n\n請按「安裝 Frida」")
                return
            self.hook = ExePacketMonitor(
                exe_name=self.exe_name.get().strip() or "freero.exe",
                log_path=DEFAULT_LOG,
                log_mode=self.log_mode.get(),
                on_line=on_line,
                on_status=on_status,
            )
            ok, msg = self.hook.start()
            self._append_log(msg, "status")
            if not ok:
                messagebox.showerror("掛鉤失敗", msg)
                self.hook = None
                return
        else:
            try:
                _reload_proxy_module()
                config = self._make_config()
            except ValueError as exc:
                messagebox.showerror("設定錯誤", str(exc))
                return
            except Exception as exc:
                messagebox.showerror("重載失敗", f"無法重載 map_packet_proxy:\n{exc}")
                return
            proxy_py = TOOLS_DIR / "map_packet_proxy.py"
            try:
                mtime = proxy_py.stat().st_mtime
                from datetime import datetime as _dt

                self._append_log(
                    f"GUI 已重載 map_packet_proxy | {proxy_py} "
                    f"mtime={_dt.fromtimestamp(mtime):%Y-%m-%d %H:%M:%S}",
                    "status",
                )
            except OSError:
                pass
            if not config.map_only:
                ok, msg = patch_all_clientinfo_for_proxy(config.login_listen)
                self._append_log(msg, "status")
                if not ok:
                    messagebox.showwarning("clientinfo", msg)
                else:
                    messagebox.showinfo(
                        APP_NAME,
                        "已改 clientinfo + sclientinfo 本機測試 → "
                        f"{config.login_listen}\n\n"
                        "請完全關閉 freero.exe 後重開，\n"
                        "登入清單選「本機測試」（不要選 Free RO）。",
                    )
            self.runner = ProxyRunner(config, on_line=on_line, on_status=on_status)
            self.runner.start()

        self.btn_start.configure(state=tk.DISABLED)
        self.btn_stop.configure(state=tk.NORMAL)
        self.status_var.set("監控中…")

    def stop_monitor(self) -> None:
        if self.runner:
            self.runner.stop()
            self.runner = None
            ok, msg = restore_all_clientinfo()
            self._append_log(msg, "status")
        if self.hook:
            self.hook.stop()
            self.hook = None
        self.btn_start.configure(state=tk.NORMAL)
        self.btn_stop.configure(state=tk.DISABLED)
        self.status_var.set("已停止")

    def clear_log(self) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def open_log(self) -> None:
        if DEFAULT_LOG.is_file():
            os.startfile(str(DEFAULT_LOG))
        else:
            messagebox.showinfo("日誌", f"尚無日誌檔：{DEFAULT_LOG}")

    def restore_clientinfo(self) -> None:
        ok, msg = restore_all_clientinfo()
        self._append_log(msg, "status")
        if ok:
            messagebox.showinfo("clientinfo", msg)
        else:
            messagebox.showwarning("clientinfo", msg)

    def run(self) -> None:
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.mainloop()

    def _on_close(self) -> None:
        self.stop_monitor()
        self.root.destroy()


def run_gui() -> None:
    app = PacketProxyApp()
    app.run()


if __name__ == "__main__":
    run_gui()
