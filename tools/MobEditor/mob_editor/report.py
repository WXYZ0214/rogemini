# -*- coding: utf-8 -*-
"""存檔結果回報：顯示完整路徑並可複製到剪貼簿。"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from pathlib import Path


def show_changed_files(parent: tk.Misc | None, paths: list[str | Path], title: str = "已修改的檔案") -> None:
    """對話框列出本次寫入／刪改的完整絕對路徑，可一鍵複製。"""
    abs_paths: list[str] = []
    seen: set[str] = set()
    for p in paths:
        s = str(Path(p).resolve())
        if s not in seen:
            seen.add(s)
            abs_paths.append(s)

    if not abs_paths:
        messagebox.showinfo(title, "本次沒有檔案被修改。", parent=parent)
        return

    text = "\n".join(abs_paths)

    win = tk.Toplevel(parent)
    win.title(title)
    win.geometry("720x320")
    win.transient(parent)
    win.grab_set()

    ttk.Label(
        win,
        text="以下為本次寫入／刪改的完整路徑（方便複製到正式開服）：",
        wraplength=680,
    ).pack(anchor="w", padx=10, pady=(10, 4))

    frame = ttk.Frame(win)
    frame.pack(fill="both", expand=True, padx=10, pady=4)
    txt = tk.Text(frame, wrap="none", height=10)
    ys = ttk.Scrollbar(frame, orient="vertical", command=txt.yview)
    xs = ttk.Scrollbar(frame, orient="horizontal", command=txt.xview)
    txt.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
    txt.grid(row=0, column=0, sticky="nsew")
    ys.grid(row=0, column=1, sticky="ns")
    xs.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    txt.insert("1.0", text)
    txt.configure(state="disabled")

    btn_row = ttk.Frame(win)
    btn_row.pack(fill="x", padx=10, pady=10)

    def copy_all() -> None:
        win.clipboard_clear()
        win.clipboard_append(text)
        win.update()
        messagebox.showinfo("已複製", f"已複製 {len(abs_paths)} 條路徑到剪貼簿。", parent=win)

    ttk.Button(btn_row, text="一鍵複製路徑清單", command=copy_all).pack(side="left")
    ttk.Button(btn_row, text="關閉", command=win.destroy).pack(side="right")
    win.wait_window()
