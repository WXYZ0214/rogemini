# -*- coding: utf-8 -*-
"""MobEditor 主介面（tkinter，免裝 PySide6）。"""

from __future__ import annotations

import copy
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from typing import Any, Callable

from .drops_conf import DropRateSettings, load_drop_rate_settings
from .fields import (
    CLASS_CHOICES,
    CLASS_LABELS,
    COMMON_MODES,
    COMMON_RACE_GROUPS,
    ELEMENT_CHOICES,
    ELEMENT_LABELS,
    FIELD_DEFS,
    RACE_CHOICES,
    RACE_LABELS,
    SIZE_CHOICES,
    SIZE_LABELS,
    choice_display,
    choice_key_from_display,
    choice_values,
    mode_label,
    race_group_label,
)
from .item_db import ItemDatabase
from .item_edit import ItemEditDatabase
from .item_tab import ItemEditorPanel
from .mob_db import MobDatabase, MobRecord
from .paths import find_server_root
from .report import show_changed_files
from .spawn_db import SpawnDatabase, SpawnLine


class DropEditor(ttk.LabelFrame):
    """一般／MVP 掉落編輯；顯示 ID＋繁中名＋Rate／基礎％／預估實際％。"""

    def __init__(
        self,
        master: tk.Misc,
        title: str,
        *,
        mvp: bool = False,
        get_item_db: Callable[[], ItemDatabase | None] | None = None,
        get_rate_settings: Callable[[], DropRateSettings | None] | None = None,
        get_mob_context: Callable[[], dict[str, bool]] | None = None,
        on_rate_settings_change: Callable[[], None] | None = None,
    ):
        super().__init__(master, text=title)
        self.mvp = mvp
        self.get_item_db = get_item_db or (lambda: None)
        self.get_rate_settings = get_rate_settings or (lambda: None)
        self.get_mob_context = get_mob_context or (lambda: {})
        self.on_rate_settings_change = on_rate_settings_change
        self.rows: list[dict[str, Any]] = []
        self._selected: int | None = None

        # 倍率列（僅一般掉落顯示完整說明；MVP 也顯示）
        rate_bar = ttk.Frame(self)
        rate_bar.pack(fill="x", padx=4, pady=2)
        ttk.Label(rate_bar, text="伺服器倍率（100＝1倍）：").pack(side="left")
        self.rate_var = tk.StringVar(value="100")
        self.rate_entry = ttk.Entry(rate_bar, textvariable=self.rate_var, width=8)
        self.rate_entry.pack(side="left")
        ttk.Button(rate_bar, text="套用／重算％", command=self._apply_rate_override).pack(side="left", padx=4)
        ttk.Button(rate_bar, text="重讀 conf", command=self._reload_hint).pack(side="left")
        self.rate_hint = tk.StringVar(value="")
        ttk.Label(rate_bar, textvariable=self.rate_hint, foreground="#555").pack(side="left", padx=6)

        tip = (
            "公式：基礎％＝資料庫Rate÷100；預估實際Rate＝clamp(Rate×倍率÷100, min, max)；"
            "預估％＝實際Rate÷100。存檔只寫原始 Rate。"
        )
        ttk.Label(self, text=tip, foreground="#666", wraplength=900).pack(anchor="w", padx=4)

        hdr = ttk.Frame(self)
        hdr.pack(fill="x", padx=4, pady=2)
        for text, w in (
            ("道具（Id／名稱／Aegis）", 28),
            ("ID｜繁中名", 22),
            ("Rate", 6),
            ("基礎％", 8),
            ("預估％", 10),
        ):
            ttk.Label(hdr, text=text, width=w).pack(side="left")
        if not mvp:
            ttk.Label(hdr, text="防偷", width=4).pack(side="left")
        ttk.Label(hdr, text="隨機選項組", width=12).pack(side="left")
        ttk.Label(hdr, text="索引", width=4).pack(side="left")

        self.list_frame = ttk.Frame(self)
        self.list_frame.pack(fill="both", expand=True, padx=4, pady=4)
        btn = ttk.Frame(self)
        btn.pack(fill="x", padx=4, pady=2)
        ttk.Button(btn, text="新增列", command=self.add_row).pack(side="left")
        ttk.Button(btn, text="刪除選中列", command=self.delete_selected).pack(side="left", padx=4)
        ttk.Button(btn, text="解析道具欄", command=self.resolve_all_items).pack(side="left", padx=4)

    def set_rate_display(self, settings: DropRateSettings | None) -> None:
        if not settings:
            self.rate_hint.set("尚未載入 drops.conf")
            return
        r = settings.ui_rate_override if settings.ui_rate_override is not None else settings.default_ui_rate()
        self.rate_var.set(str(r))
        common = settings.get_rate("item_rate_common", 100)
        rmin = settings.get_min("item_drop_common_min", 1)
        rmax = settings.get_max("item_drop_common_max", 10000)
        self.rate_hint.set(
            f"conf 普通倍率={common}（{common/100:.2f}倍）；"
            f"普通 min={rmin} max={rmax}（絕對 Rate，非倍率）"
        )

    def _apply_rate_override(self) -> None:
        settings = self.get_rate_settings()
        if not settings:
            return
        try:
            settings.ui_rate_override = int(self.rate_var.get().strip())
        except ValueError:
            messagebox.showerror("錯誤", "倍率請填整數（100＝1倍）。", parent=self)
            return
        self.refresh_pct_labels()
        if self.on_rate_settings_change:
            self.on_rate_settings_change()

    def _reload_hint(self) -> None:
        if self.on_rate_settings_change:
            self.on_rate_settings_change()
        else:
            self.refresh_pct_labels()

    def clear(self) -> None:
        for w in self.list_frame.winfo_children():
            w.destroy()
        self.rows.clear()
        self._selected = None

    def set_drops(self, drops: list[dict[str, Any]] | None) -> None:
        self.clear()
        for d in drops or []:
            self.add_row(d)

    def add_row(self, data: dict[str, Any] | None = None) -> None:
        data = data or {}
        idx = len(self.rows)
        fr = ttk.Frame(self.list_frame)
        fr.pack(fill="x", pady=1)
        item_raw = str(data.get("Item", ""))
        vars_row: dict[str, Any] = {
            "Item": tk.StringVar(value=item_raw),
            "Rate": tk.StringVar(value=str(data.get("Rate", 1))),
            "StealProtected": tk.BooleanVar(value=bool(data.get("StealProtected", False))),
            "RandomOptionGroup": tk.StringVar(value=str(data.get("RandomOptionGroup", "") or "")),
            "Index": tk.StringVar(value="" if data.get("Index") is None else str(data.get("Index"))),
            "info_label": tk.StringVar(value=""),
            "base_pct": tk.StringVar(value=""),
            "actual_pct": tk.StringVar(value=""),
            "frame": fr,
        }
        ent = ttk.Entry(fr, textvariable=vars_row["Item"], width=28)
        ent.pack(side="left")
        ent.bind("<FocusOut>", lambda _e, i=idx: self._on_item_changed(i))
        ent.bind("<Return>", lambda _e, i=idx: self._on_item_changed(i))

        ttk.Label(fr, textvariable=vars_row["info_label"], width=22, foreground="#063").pack(side="left")
        ttk.Label(fr, text="Rate").pack(side="left")
        rate_ent = ttk.Entry(fr, textvariable=vars_row["Rate"], width=6)
        rate_ent.pack(side="left")
        rate_ent.bind("<KeyRelease>", lambda _e, i=idx: self._update_row_pct(i))
        rate_ent.bind("<FocusOut>", lambda _e, i=idx: self._update_row_pct(i))

        ttk.Label(fr, textvariable=vars_row["base_pct"], width=8, foreground="#333").pack(side="left")
        ttk.Label(fr, textvariable=vars_row["actual_pct"], width=10, foreground="#a40").pack(side="left")

        if not self.mvp:
            ttk.Checkbutton(fr, text="防偷", variable=vars_row["StealProtected"]).pack(side="left")
        ttk.Label(fr, text="隨機選項").pack(side="left")
        ttk.Entry(fr, textvariable=vars_row["RandomOptionGroup"], width=10).pack(side="left")
        ttk.Label(fr, text="索引").pack(side="left")
        ttk.Entry(fr, textvariable=vars_row["Index"], width=4).pack(side="left")

        def select(_e=None, i=idx, frame=fr) -> None:
            self._selected = i
            for child in self.list_frame.winfo_children():
                child.configure(style="TFrame")
            try:
                frame.configure(relief="solid")
            except tk.TclError:
                pass

        fr.bind("<Button-1>", select)
        for child in fr.winfo_children():
            child.bind("<Button-1>", select)
        self.rows.append(vars_row)
        self._on_item_changed(idx)
        self._update_row_pct(idx)

    def _on_item_changed(self, idx: int) -> None:
        if not (0 <= idx < len(self.rows)):
            return
        row = self.rows[idx]
        raw = row["Item"].get().strip()
        idb = self.get_item_db()
        if not idb or not raw:
            row["info_label"].set("")
            self._update_row_pct(idx)
            return
        info = idb.resolve(raw)
        if info:
            # 寫回正確 AegisName（YAML Item 欄）
            if row["Item"].get().strip() != info.aegis:
                row["Item"].set(info.aegis)
            row["info_label"].set(f"{info.item_id}｜{info.name}")
            row["_item_type"] = info.type_name
        else:
            row["info_label"].set("（找不到道具）")
            row["_item_type"] = "Etc"
        self._update_row_pct(idx)

    def _update_row_pct(self, idx: int) -> None:
        if not (0 <= idx < len(self.rows)):
            return
        row = self.rows[idx]
        try:
            db_rate = int(row["Rate"].get().strip() or "0")
        except ValueError:
            row["base_pct"].set("？")
            row["actual_pct"].set("？")
            return
        settings = self.get_rate_settings()
        ctx = self.get_mob_context() or {}
        item_type = row.get("_item_type") or "Etc"
        if settings:
            est = settings.estimate(
                db_rate,
                item_type=str(item_type),
                mvp_section=self.mvp,
                mob_is_mvp=bool(ctx.get("is_mvp")),
                mob_is_boss=bool(ctx.get("is_boss")),
                is_treasure=bool(ctx.get("is_treasure")),
            )
            row["base_pct"].set(f"{est['base_pct']:.2f}%")
            row["actual_pct"].set(f"{est['actual_pct']:.2f}%")
        else:
            row["base_pct"].set(f"{db_rate / 100.0:.2f}%")
            row["actual_pct"].set("（無倍率）")

    def refresh_pct_labels(self) -> None:
        for i in range(len(self.rows)):
            self._update_row_pct(i)

    def resolve_all_items(self) -> None:
        for i in range(len(self.rows)):
            self._on_item_changed(i)

    def delete_selected(self) -> None:
        if self._selected is None or not (0 <= self._selected < len(self.rows)):
            messagebox.showinfo("提示", "請先點選要刪除的列。", parent=self)
            return
        if not messagebox.askyesno("確認刪除", "確定刪除此掉落列？", parent=self):
            return
        data = self.get_drops()
        del data[self._selected]
        self.set_drops(data)

    def get_drops(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        idb = self.get_item_db()
        for r in self.rows:
            item = r["Item"].get().strip()
            if not item:
                continue
            # 解析成 AegisName 再寫 YAML
            if idb:
                info = idb.resolve(item)
                if info:
                    item = info.aegis
            row: dict[str, Any] = {"Item": item}
            try:
                row["Rate"] = int(r["Rate"].get().strip() or "1")
            except ValueError:
                row["Rate"] = 1
            if not self.mvp and r["StealProtected"].get():
                row["StealProtected"] = True
            rog = r["RandomOptionGroup"].get().strip()
            if rog:
                row["RandomOptionGroup"] = rog
            idx = r["Index"].get().strip()
            if idx != "":
                try:
                    row["Index"] = int(idx)
                except ValueError:
                    pass
            out.append(row)
        return out


class MobEditorApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("自由仙境 MobEditor（測服）")
        self.geometry("1380x860")
        self.server_root: Path | None = None
        self.mob_db: MobDatabase | None = None
        self.spawn_db: SpawnDatabase | None = None
        self.item_db: ItemDatabase | None = None
        self.item_edit_db: ItemEditDatabase | None = None
        self.drop_rates: DropRateSettings | None = None
        self._form_vars: dict[str, tk.Variable] = {}
        self._choice_keys: dict[str, list[str]] = {
            "Size": SIZE_CHOICES,
            "Race": RACE_CHOICES,
            "Element": ELEMENT_CHOICES,
            "Class": CLASS_CHOICES,
        }
        self._choice_labels: dict[str, dict[str, str]] = {
            "Size": SIZE_LABELS,
            "Race": RACE_LABELS,
            "Element": ELEMENT_LABELS,
            "Class": CLASS_LABELS,
        }
        self._mode_vars: dict[str, tk.BooleanVar] = {}
        self._racegroup_vars: dict[str, tk.BooleanVar] = {}
        self._current_id: int | None = None
        self._is_new = False
        self._list_ids: list[int] = []
        self._scroll_canvases: list[tk.Canvas] = []

        self._build_ui()
        root = find_server_root()
        if root:
            self.set_root(root)
        else:
            self.after(100, self.choose_root)

    def _register_scroll_canvas(self, canvas: tk.Canvas) -> None:
        self._scroll_canvases.append(canvas)

        def _on_enter(_e: tk.Event) -> None:
            canvas.focus_set()

        canvas.bind("<Enter>", _on_enter)

    def _on_mousewheel(self, event: tk.Event) -> None:
        w = self.winfo_containing(event.x_root, event.y_root)
        while w is not None:
            if isinstance(w, tk.Canvas) and w in self._scroll_canvases:
                w.yview_scroll(int(-1 * (event.delta / 120)), "units")
                return
            w = getattr(w, "master", None)

    def _build_ui(self) -> None:
        top = ttk.Frame(self)
        top.pack(fill="x", padx=6, pady=4)
        ttk.Label(top, text="伺服器根目錄：").pack(side="left")
        self.root_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.root_var, width=70).pack(side="left", fill="x", expand=True)
        ttk.Button(top, text="瀏覽…", command=self.choose_root).pack(side="left", padx=4)
        ttk.Button(top, text="重新載入", command=self.reload_all).pack(side="left")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=6, pady=4)
        self.tab_mob = ttk.Frame(self.nb)
        self.tab_spawn_map = ttk.Frame(self.nb)
        self.tab_spawn_mob = ttk.Frame(self.nb)
        self.tab_item = ttk.Frame(self.nb)
        self.nb.add(self.tab_mob, text="魔物資料庫")
        self.nb.add(self.tab_spawn_map, text="生怪（依地圖）")
        self.nb.add(self.tab_spawn_mob, text="生怪（依魔物）")
        self.nb.add(self.tab_item, text="道具資料庫")

        self._build_mob_tab()
        self._build_spawn_map_tab()
        self._build_spawn_mob_tab()
        self._build_item_tab()
        self.bind_all("<MouseWheel>", self._on_mousewheel)

        status = ttk.Frame(self)
        status.pack(fill="x", padx=6, pady=2)
        self.status_var = tk.StringVar(value="就緒")
        ttk.Label(status, textvariable=self.status_var).pack(side="left")

    def _build_mob_tab(self) -> None:
        paned = ttk.Panedwindow(self.tab_mob, orient="horizontal")
        paned.pack(fill="both", expand=True)

        left = ttk.Frame(paned, width=360)
        right = ttk.Frame(paned)
        paned.add(left, weight=1)
        paned.add(right, weight=3)

        sf = ttk.Frame(left)
        sf.pack(fill="x", padx=4, pady=4)
        ttk.Label(sf, text="搜尋：").pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh_list())
        ttk.Entry(sf, textvariable=self.search_var).pack(side="left", fill="x", expand=True)

        lf = ttk.Frame(left)
        lf.pack(fill="both", expand=True, padx=4, pady=4)
        self.mob_list = tk.Listbox(lf, exportselection=False)
        ys = ttk.Scrollbar(lf, orient="vertical", command=self.mob_list.yview)
        self.mob_list.configure(yscrollcommand=ys.set)
        self.mob_list.pack(side="left", fill="both", expand=True)
        ys.pack(side="right", fill="y")
        self.mob_list.bind("<<ListboxSelect>>", self.on_select_mob)

        bf = ttk.Frame(left)
        bf.pack(fill="x", padx=4, pady=4)
        ttk.Button(bf, text="新增魔物", command=self.new_mob).pack(side="left")
        self.btn_delete = ttk.Button(bf, text="刪除（import）", command=self.delete_mob)
        self.btn_delete.pack(side="left", padx=4)

        canvas = tk.Canvas(right, highlightthickness=0)
        scroll = ttk.Scrollbar(right, orient="vertical", command=canvas.yview)
        self.form = ttk.Frame(canvas)
        self.form.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.create_window((0, 0), window=self.form, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self._register_scroll_canvas(canvas)

        self.source_var = tk.StringVar(value="")
        ttk.Label(self.form, textvariable=self.source_var, foreground="#333").grid(
            row=0, column=0, columnspan=3, sticky="w", padx=4, pady=4
        )

        row = 1
        for key, label, tip, default, ftype in FIELD_DEFS:
            ttk.Label(self.form, text=f"{label}（{key}）").grid(row=row, column=0, sticky="w", padx=4)
            if ftype == "choice":
                var = tk.StringVar()
                keys = self._choice_keys[key]
                labels = self._choice_labels[key]
                cb = ttk.Combobox(
                    self.form,
                    textvariable=var,
                    values=choice_values(keys, labels),
                    width=28,
                    state="readonly",
                )
                cb.grid(row=row, column=1, sticky="w", padx=4)
            else:
                var = tk.StringVar()
                ttk.Entry(self.form, textvariable=var, width=30).grid(row=row, column=1, sticky="w", padx=4)
            self._form_vars[key] = var
            tip_text = tip if not default else f"{tip} 預設：{default}"
            ttk.Label(self.form, text=tip_text, foreground="#666", wraplength=420).grid(
                row=row, column=2, sticky="w", padx=4
            )
            row += 1

        modes_fr = ttk.LabelFrame(self.form, text="Modes（行為旗標）")
        modes_fr.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=6)
        row += 1
        for i, name in enumerate(sorted(set(COMMON_MODES))):
            var = tk.BooleanVar(value=False)
            self._mode_vars[name] = var
            ttk.Checkbutton(modes_fr, text=mode_label(name), variable=var).grid(
                row=i // 3, column=i % 3, sticky="w", padx=2, pady=1
            )

        rg_fr = ttk.LabelFrame(self.form, text="RaceGroups（次要種族群組）")
        rg_fr.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=6)
        row += 1
        for i, name in enumerate(COMMON_RACE_GROUPS):
            var = tk.BooleanVar(value=False)
            self._racegroup_vars[name] = var
            ttk.Checkbutton(rg_fr, text=race_group_label(name), variable=var).grid(
                row=i // 3, column=i % 3, sticky="w", padx=2, pady=1
            )

        self.mvp_drops = DropEditor(
            self.form,
            "MvpDrops（MVP 掉落）",
            mvp=True,
            get_item_db=lambda: self.item_db,
            get_rate_settings=lambda: self.drop_rates,
            get_mob_context=self._mob_drop_context,
            on_rate_settings_change=self._sync_rate_ui,
        )
        self.mvp_drops.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=6)
        row += 1
        self.drops = DropEditor(
            self.form,
            "Drops（一般掉落）",
            mvp=False,
            get_item_db=lambda: self.item_db,
            get_rate_settings=lambda: self.drop_rates,
            get_mob_context=self._mob_drop_context,
            on_rate_settings_change=self._sync_rate_ui,
        )
        self.drops.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=6)
        row += 1

        save_fr = ttk.Frame(self.form)
        save_fr.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=10)
        ttk.Button(save_fr, text="儲存（會詢問 IMPORT / PRE-RE）", command=self.save_mob).pack(side="left")

    def _mob_drop_context(self) -> dict[str, bool]:
        # Modes.Mvp 或 MvpExp>0 → 用 *_mvp 倍率；否則 Class/Modes.Boss → *_boss
        class_key = choice_key_from_display(
            self._form_vars.get("Class", tk.StringVar()).get(),
            CLASS_CHOICES,
            CLASS_LABELS,
        )
        modes_mvp = bool(self._mode_vars.get("Mvp") and self._mode_vars["Mvp"].get())
        modes_boss = bool(self._mode_vars.get("Boss") and self._mode_vars["Boss"].get())
        try:
            mvp_exp = int(self._form_vars.get("MvpExp", tk.StringVar(value="0")).get() or "0")
        except ValueError:
            mvp_exp = 0
        is_mvp = modes_mvp or mvp_exp > 0
        is_boss = (not is_mvp) and (modes_boss or class_key == "Boss")
        is_treasure = bool(self._racegroup_vars.get("Treasure") and self._racegroup_vars["Treasure"].get())
        return {"is_mvp": is_mvp, "is_boss": is_boss, "is_treasure": is_treasure}

    def _sync_rate_ui(self) -> None:
        """倍率變更時同步兩個 DropEditor 並重算。"""
        if not self.drop_rates:
            return
        # 以一般掉落的輸入為準
        try:
            self.drop_rates.ui_rate_override = int(self.drops.rate_var.get().strip())
        except ValueError:
            pass
        self.drops.set_rate_display(self.drop_rates)
        self.mvp_drops.set_rate_display(self.drop_rates)
        self.mvp_drops.rate_var.set(self.drops.rate_var.get())
        self.drops.refresh_pct_labels()
        self.mvp_drops.refresh_pct_labels()

    def _build_spawn_map_tab(self) -> None:
        top = ttk.Frame(self.tab_spawn_map)
        top.pack(fill="x", padx=6, pady=4)
        ttk.Label(top, text="地圖：").pack(side="left")
        self.map_combo = ttk.Combobox(top, width=30)
        self.map_combo.pack(side="left")
        self.map_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_spawn_by_map())
        ttk.Button(top, text="重新整理清單", command=self.refresh_spawn_by_map).pack(side="left", padx=4)
        ttk.Label(top, text="提示：雙擊某一列 → 跳到魔物資料庫並載入該 MobId", foreground="#555").pack(
            side="left", padx=8
        )

        cols = ("file", "kind", "name", "id", "amount", "x", "y", "delay1", "delay2")
        self.spawn_map_tree = ttk.Treeview(self.tab_spawn_map, columns=cols, show="headings", height=18)
        headings = {
            "file": "檔案", "kind": "類型", "name": "名稱", "id": "MobId",
            "amount": "數量", "x": "X", "y": "Y", "delay1": "延遲1", "delay2": "延遲2",
        }
        for c in cols:
            self.spawn_map_tree.heading(c, text=headings[c])
            self.spawn_map_tree.column(c, width=90 if c != "file" else 280, stretch=True)
        self.spawn_map_tree.pack(fill="both", expand=True, padx=6, pady=4)
        self._spawn_map_refs: list[SpawnLine] = []

        edit = ttk.LabelFrame(self.tab_spawn_map, text="編輯選中列")
        edit.pack(fill="x", padx=6, pady=4)
        self.sm_vars = {
            k: tk.StringVar()
            for k in ("amount", "x", "y", "delay1", "delay2", "name", "kind")
        }
        for i, (k, label) in enumerate(
            [("amount", "數量"), ("x", "X"), ("y", "Y"), ("delay1", "延遲1"), ("delay2", "延遲2"), ("name", "名稱"), ("kind", "類型")]
        ):
            ttk.Label(edit, text=label).grid(row=0, column=i * 2, padx=2)
            ttk.Entry(edit, textvariable=self.sm_vars[k], width=10).grid(row=0, column=i * 2 + 1, padx=2)
        ttk.Button(edit, text="套用並存檔", command=self.save_spawn_from_map).grid(row=1, column=0, columnspan=4, pady=6)
        self.spawn_map_tree.bind("<<TreeviewSelect>>", self.on_select_spawn_map)
        self.spawn_map_tree.bind("<Double-1>", self.on_dbl_spawn_map)

    def _build_spawn_mob_tab(self) -> None:
        top = ttk.Frame(self.tab_spawn_mob)
        top.pack(fill="x", padx=6, pady=4)
        ttk.Label(top, text="魔物 Id：").pack(side="left")
        self.spawn_mob_id_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.spawn_mob_id_var, width=12).pack(side="left")
        ttk.Button(top, text="列出出現地圖", command=self.refresh_spawn_by_mob).pack(side="left", padx=4)
        ttk.Label(top, text="（也可從左側魔物清單選取後按此）").pack(side="left")
        ttk.Label(top, text="｜雙擊列 → 跳轉魔物資料庫", foreground="#555").pack(side="left", padx=6)

        cols = ("map", "file", "kind", "name", "amount", "x", "y", "delay1", "delay2")
        self.spawn_mob_tree = ttk.Treeview(self.tab_spawn_mob, columns=cols, show="headings", height=18)
        headings = {
            "map": "地圖", "file": "檔案", "kind": "類型", "name": "名稱",
            "amount": "數量", "x": "X", "y": "Y", "delay1": "延遲1", "delay2": "延遲2",
        }
        for c in cols:
            self.spawn_mob_tree.heading(c, text=headings[c])
            self.spawn_mob_tree.column(c, width=90 if c != "file" else 260)
        self.spawn_mob_tree.pack(fill="both", expand=True, padx=6, pady=4)
        self._spawn_mob_refs: list[SpawnLine] = []

        edit = ttk.LabelFrame(self.tab_spawn_mob, text="編輯選中列")
        edit.pack(fill="x", padx=6, pady=4)
        self.sb_vars = {
            k: tk.StringVar()
            for k in ("amount", "x", "y", "delay1", "delay2", "name", "kind", "map")
        }
        for i, (k, label) in enumerate(
            [("map", "地圖"), ("amount", "數量"), ("x", "X"), ("y", "Y"), ("delay1", "延遲1"), ("delay2", "延遲2"), ("name", "名稱"), ("kind", "類型")]
        ):
            ttk.Label(edit, text=label).grid(row=0, column=i * 2, padx=2)
            ttk.Entry(edit, textvariable=self.sb_vars[k], width=10).grid(row=0, column=i * 2 + 1, padx=2)
        ttk.Button(edit, text="套用並存檔", command=self.save_spawn_from_mob).grid(row=1, column=0, columnspan=4, pady=6)
        self.spawn_mob_tree.bind("<<TreeviewSelect>>", self.on_select_spawn_mob)
        self.spawn_mob_tree.bind("<Double-1>", self.on_dbl_spawn_mob)

    def _build_item_tab(self) -> None:
        self.item_panel = ItemEditorPanel(
            self.tab_item,
            get_item_edit_db=lambda: self.item_edit_db,
            get_mob_db=lambda: self.mob_db,
            set_status=lambda s: self.status_var.set(s),
            register_scroll_canvas=self._register_scroll_canvas,
        )
        self.item_panel.pack(fill="both", expand=True)

    # ----- root / load -----
    def choose_root(self) -> None:
        d = filedialog.askdirectory(title="選擇伺服器根目錄（含 db/ 的資料夾）")
        if d:
            self.set_root(Path(d))

    def set_root(self, root: Path) -> None:
        root = root.resolve()
        if not (root / "db").is_dir():
            messagebox.showerror("錯誤", f"找不到 db/：\n{root}", parent=self)
            return
        self.server_root = root
        self.root_var.set(str(root))
        self.reload_all()

    def reload_all(self) -> None:
        if not self.server_root:
            self.choose_root()
            return
        try:
            self.status_var.set("載入 mob_db…")
            self.update_idletasks()
            self.mob_db = MobDatabase(self.server_root)
            self.mob_db.load()
            self.status_var.set("載入 item_db…")
            self.update_idletasks()
            self.item_db = ItemDatabase(self.server_root)
            self.item_db.load()
            self.status_var.set("載入道具資料庫（編輯用）…")
            self.update_idletasks()
            self.item_edit_db = ItemEditDatabase(self.server_root)
            self.item_edit_db.load()
            self.status_var.set("載入掉落倍率…")
            self.update_idletasks()
            self.drop_rates = load_drop_rate_settings(self.server_root)
            self.drop_rates.ui_rate_override = self.drop_rates.default_ui_rate()
            self.drops.set_rate_display(self.drop_rates)
            self.mvp_drops.set_rate_display(self.drop_rates)
            self.status_var.set("載入生怪腳本…")
            self.update_idletasks()
            self.spawn_db = SpawnDatabase(self.server_root)
            self.spawn_db.load()
            self.refresh_list()
            self.item_panel.refresh_list()
            self.map_combo["values"] = self.spawn_db.maps()
            self.status_var.set(
                f"已載入 {len(self.mob_db.records)} 隻魔物、"
                f"{len(self.item_edit_db.index)} 項道具（顯示名 {len(self.item_db.by_id)}）、"
                f"{len(self.spawn_db.spawns)} 條生怪（{self.server_root}）"
            )
        except Exception as e:
            messagebox.showerror("載入失敗", str(e), parent=self)
            self.status_var.set("載入失敗")

    def refresh_list(self) -> None:
        if not self.mob_db:
            return
        q = self.search_var.get()
        records = self.mob_db.search(q)
        self.mob_list.delete(0, "end")
        self._list_ids = []
        for r in records:
            d = r.data
            name = d.get("Name", "")
            jname = d.get("JapaneseName", "") or ""
            aegis = d.get("AegisName", "")
            label = f"[{r.source_label}] {r.mob_id} | {name} | {jname} | {aegis}"
            self.mob_list.insert("end", label)
            self._list_ids.append(r.mob_id)

    def select_mob_by_id(self, mob_id: int, *, switch_tab: bool = True) -> bool:
        """依 MobId 選中並載入；找不到則 False。"""
        if not self.mob_db:
            return False
        rec = self.mob_db.get(mob_id)
        if not rec:
            messagebox.showwarning("找不到魔物", f"MobId {mob_id} 不在目前載入的 mob_db 中。", parent=self)
            return False
        if switch_tab:
            self.nb.select(self.tab_mob)
        # 搜尋欄清空以免被過濾掉
        if mob_id not in self._list_ids:
            self.search_var.set("")
            self.refresh_list()
        if mob_id in self._list_ids:
            idx = self._list_ids.index(mob_id)
            self.mob_list.selection_clear(0, "end")
            self.mob_list.selection_set(idx)
            self.mob_list.see(idx)
            self.mob_list.activate(idx)
        self._is_new = False
        self._current_id = mob_id
        self._fill_form(rec)
        self.spawn_mob_id_var.set(str(mob_id))
        self.btn_delete.configure(state=("normal" if rec.can_delete else "disabled"))
        self.status_var.set(f"已載入 MobId={mob_id}")
        return True

    def on_select_mob(self, _event=None) -> None:
        sel = self.mob_list.curselection()
        if not sel or not self.mob_db:
            return
        mob_id = self._list_ids[sel[0]]
        self.select_mob_by_id(mob_id, switch_tab=False)

    def on_dbl_spawn_map(self, _event=None) -> None:
        sel = self.spawn_map_tree.selection()
        if not sel:
            return
        s = self._spawn_map_refs[int(sel[0])]
        self.select_mob_by_id(int(s.mob_id), switch_tab=True)

    def on_dbl_spawn_mob(self, _event=None) -> None:
        # 依魔物分頁：列表本身已鎖定某 MobId
        try:
            mob_id = int(self.spawn_mob_id_var.get().strip())
        except ValueError:
            sel = self.spawn_mob_tree.selection()
            if not sel:
                return
            s = self._spawn_mob_refs[int(sel[0])]
            mob_id = int(s.mob_id)
        self.select_mob_by_id(mob_id, switch_tab=True)

    def _set_choice_var(self, key: str, english: str) -> None:
        keys = self._choice_keys[key]
        labels = self._choice_labels[key]
        eng = english.strip() if english else ""
        if eng in keys:
            self._form_vars[key].set(choice_display(eng, labels))
        elif eng:
            self._form_vars[key].set(eng)
        else:
            self._form_vars[key].set("")

    def _get_choice_key(self, key: str) -> str:
        return choice_key_from_display(
            self._form_vars[key].get(),
            self._choice_keys[key],
            self._choice_labels[key],
        )

    def _fill_form(self, rec: MobRecord) -> None:
        d = rec.data
        self.source_var.set(
            f"來源：{rec.source_label}　"
            f"pre-re={'是' if rec.in_prere else '否'}　"
            f"import 檔數={len(rec.import_files)}"
        )
        for key, *_rest in FIELD_DEFS:
            val = d.get(key, "")
            if val is None:
                val = ""
            if key in self._choice_keys:
                self._set_choice_var(key, str(val))
            else:
                self._form_vars[key].set(str(val))
        modes = d.get("Modes") or {}
        for name, var in self._mode_vars.items():
            var.set(bool(modes.get(name)))
        for name, val in modes.items():
            if name not in self._mode_vars and val:
                var = tk.BooleanVar(value=True)
                self._mode_vars[name] = var
        rgs = d.get("RaceGroups") or {}
        for name, var in self._racegroup_vars.items():
            var.set(bool(rgs.get(name)))
        self.mvp_drops.set_drops(d.get("MvpDrops") or [])
        self.drops.set_drops(d.get("Drops") or [])
        if self.drop_rates:
            self.drops.set_rate_display(self.drop_rates)
            self.mvp_drops.set_rate_display(self.drop_rates)

    def _collect_form(self) -> dict[str, Any]:
        entry: dict[str, Any] = {}
        for key, _label, _tip, _default, ftype in FIELD_DEFS:
            if key in self._choice_keys:
                raw = self._get_choice_key(key)
            else:
                raw = self._form_vars[key].get().strip()
            if raw == "":
                continue
            if ftype == "int" or key == "Id":
                try:
                    entry[key] = int(raw)
                except ValueError:
                    entry[key] = raw
            else:
                entry[key] = raw
        modes = {k: True for k, v in self._mode_vars.items() if v.get()}
        if modes:
            entry["Modes"] = modes
        rgs = {k: True for k, v in self._racegroup_vars.items() if v.get()}
        if rgs:
            entry["RaceGroups"] = rgs
        mvp = self.mvp_drops.get_drops()
        if mvp:
            entry["MvpDrops"] = mvp
        drops = self.drops.get_drops()
        if drops:
            entry["Drops"] = drops
        return entry

    def new_mob(self) -> None:
        self._is_new = True
        self._current_id = None
        self.source_var.set("來源：新增（將寫入 import）")
        for key, *_ in FIELD_DEFS:
            self._form_vars[key].set("")
        for v in self._mode_vars.values():
            v.set(False)
        for v in self._racegroup_vars.values():
            v.set(False)
        self.mvp_drops.clear()
        self.drops.clear()
        self.btn_delete.configure(state="disabled")
        self._form_vars["Level"].set("1")
        self._form_vars["Hp"].set("1")
        self._form_vars["Sp"].set("1")
        self._set_choice_var("Size", "Small")
        self._set_choice_var("Race", "Formless")
        self._set_choice_var("Element", "Neutral")
        self._form_vars["ElementLevel"].set("1")
        self._form_vars["Ai"].set("06")
        self._set_choice_var("Class", "Normal")
        self._form_vars["DamageTaken"].set("100")

    def save_mob(self) -> None:
        if not self.mob_db:
            return
        entry = self._collect_form()
        if "Id" not in entry:
            messagebox.showerror("錯誤", "請填 Id。", parent=self)
            return
        if self._is_new and ("AegisName" not in entry or "Name" not in entry):
            messagebox.showerror("錯誤", "新增魔物必須填 AegisName 與 Name。", parent=self)
            return
        mob_id = int(entry["Id"])
        if self._is_new and mob_id in self.mob_db.records:
            if not messagebox.askyesno(
                "Id 已存在",
                f"Id {mob_id} 已存在，仍要以「新增寫入 import」覆寫／合併嗎？",
                parent=self,
            ):
                return

        if self._is_new:
            target = "import"
        else:
            target = self._ask_save_target()
            if not target:
                return

        try:
            changed = self.mob_db.save_entry(entry, target, is_new=self._is_new)
            self._is_new = False
            self._current_id = mob_id
            self.refresh_list()
            if mob_id in self._list_ids:
                idx = self._list_ids.index(mob_id)
                self.mob_list.selection_clear(0, "end")
                self.mob_list.selection_set(idx)
                self.mob_list.see(idx)
                self.on_select_mob()
            self.status_var.set(f"已儲存 Id={mob_id} → {target}")
            show_changed_files(self, changed, title="儲存完成｜已修改的檔案")
        except Exception as e:
            messagebox.showerror("儲存失敗", str(e), parent=self)

    def _ask_save_target(self) -> str | None:
        win = tk.Toplevel(self)
        win.title("儲存目標")
        win.transient(self)
        win.grab_set()
        result: dict[str, str | None] = {"v": None}
        ttk.Label(
            win,
            text="請選擇寫入目標（必選）：\n\n"
            "IMPORT → db\\import\\mob_db.yml\n"
            "PRE-RE → db\\pre-re\\mob_db.yml",
            justify="left",
        ).pack(padx=16, pady=12)
        row = ttk.Frame(win)
        row.pack(pady=8)

        def pick(v: str) -> None:
            result["v"] = v
            win.destroy()

        ttk.Button(row, text="IMPORT", command=lambda: pick("import")).pack(side="left", padx=6)
        ttk.Button(row, text="PRE-RE", command=lambda: pick("pre-re")).pack(side="left", padx=6)
        ttk.Button(row, text="取消", command=win.destroy).pack(side="left", padx=6)
        win.wait_window()
        return result["v"]

    def delete_mob(self) -> None:
        if not self.mob_db or self._current_id is None:
            return
        rec = self.mob_db.get(self._current_id)
        if not rec or not rec.can_delete:
            messagebox.showwarning("無法刪除", "僅 pre-re 的魔物不可刪除。", parent=self)
            return
        msg = (
            f"確定從 import 刪除 Id={self._current_id}？\n"
            f"（{'將恢復為 pre-re' if rec.in_prere else '將完全移除'}）\n\n"
            + "\n".join(rec.import_files)
        )
        if not messagebox.askyesno("二次確認刪除", msg, parent=self):
            return
        try:
            changed = self.mob_db.delete_import(self._current_id)
            self.refresh_list()
            self.new_mob()
            self._is_new = False
            self.status_var.set("已刪除 import 條目")
            show_changed_files(self, changed, title="刪除完成｜已修改的檔案")
        except Exception as e:
            messagebox.showerror("刪除失敗", str(e), parent=self)

    # ----- spawns -----
    def refresh_spawn_by_map(self) -> None:
        if not self.spawn_db:
            return
        map_name = self.map_combo.get().strip()
        self.spawn_map_tree.delete(*self.spawn_map_tree.get_children())
        self._spawn_map_refs = self.spawn_db.by_map(map_name) if map_name else []
        for i, s in enumerate(self._spawn_map_refs):
            self.spawn_map_tree.insert(
                "",
                "end",
                iid=str(i),
                values=(
                    s.file,
                    s.kind,
                    s.name,
                    s.mob_id,
                    s.amount,
                    s.x,
                    s.y,
                    "" if s.delay1 is None else s.delay1,
                    "" if s.delay2 is None else s.delay2,
                ),
            )

    def on_select_spawn_map(self, _e=None) -> None:
        sel = self.spawn_map_tree.selection()
        if not sel:
            return
        s = self._spawn_map_refs[int(sel[0])]
        self.sm_vars["amount"].set(str(s.amount))
        self.sm_vars["x"].set(str(s.x))
        self.sm_vars["y"].set(str(s.y))
        self.sm_vars["delay1"].set("" if s.delay1 is None else str(s.delay1))
        self.sm_vars["delay2"].set("" if s.delay2 is None else str(s.delay2))
        self.sm_vars["name"].set(s.name)
        self.sm_vars["kind"].set(s.kind)

    def save_spawn_from_map(self) -> None:
        if not self.spawn_db:
            return
        sel = self.spawn_map_tree.selection()
        if not sel:
            messagebox.showinfo("提示", "請先選一列。", parent=self)
            return
        s = copy.copy(self._spawn_map_refs[int(sel[0])])
        try:
            s.amount = int(self.sm_vars["amount"].get())
            s.x = int(self.sm_vars["x"].get())
            s.y = int(self.sm_vars["y"].get())
            d1 = self.sm_vars["delay1"].get().strip()
            d2 = self.sm_vars["delay2"].get().strip()
            s.delay1 = int(d1) if d1 else None
            s.delay2 = int(d2) if d2 else None
            s.name = self.sm_vars["name"].get().strip() or s.name
            kind = self.sm_vars["kind"].get().strip()
            if kind in ("monster", "boss_monster"):
                s.kind = kind
        except ValueError:
            messagebox.showerror("錯誤", "數量／座標／延遲請填整數。", parent=self)
            return
        try:
            path = self.spawn_db.update_spawn(s)
            self.refresh_spawn_by_map()
            show_changed_files(self, [path], title="生怪已存檔｜已修改的檔案")
        except Exception as e:
            messagebox.showerror("存檔失敗", str(e), parent=self)

    def refresh_spawn_by_mob(self) -> None:
        if not self.spawn_db:
            return
        try:
            mob_id = int(self.spawn_mob_id_var.get().strip())
        except ValueError:
            messagebox.showerror("錯誤", "請輸入有效的魔物 Id。", parent=self)
            return
        self.spawn_mob_tree.delete(*self.spawn_mob_tree.get_children())
        self._spawn_mob_refs = self.spawn_db.by_mob(mob_id)
        for i, s in enumerate(self._spawn_mob_refs):
            self.spawn_mob_tree.insert(
                "",
                "end",
                iid=str(i),
                values=(
                    s.map,
                    s.file,
                    s.kind,
                    s.name,
                    s.amount,
                    s.x,
                    s.y,
                    "" if s.delay1 is None else s.delay1,
                    "" if s.delay2 is None else s.delay2,
                ),
            )
        self.status_var.set(f"Id={mob_id} 出現於 {len(self._spawn_mob_refs)} 條生怪")

    def on_select_spawn_mob(self, _e=None) -> None:
        sel = self.spawn_mob_tree.selection()
        if not sel:
            return
        s = self._spawn_mob_refs[int(sel[0])]
        self.sb_vars["map"].set(s.map)
        self.sb_vars["amount"].set(str(s.amount))
        self.sb_vars["x"].set(str(s.x))
        self.sb_vars["y"].set(str(s.y))
        self.sb_vars["delay1"].set("" if s.delay1 is None else str(s.delay1))
        self.sb_vars["delay2"].set("" if s.delay2 is None else str(s.delay2))
        self.sb_vars["name"].set(s.name)
        self.sb_vars["kind"].set(s.kind)

    def save_spawn_from_mob(self) -> None:
        if not self.spawn_db:
            return
        sel = self.spawn_mob_tree.selection()
        if not sel:
            messagebox.showinfo("提示", "請先選一列。", parent=self)
            return
        s = copy.copy(self._spawn_mob_refs[int(sel[0])])
        try:
            s.map = self.sb_vars["map"].get().strip() or s.map
            s.amount = int(self.sb_vars["amount"].get())
            s.x = int(self.sb_vars["x"].get())
            s.y = int(self.sb_vars["y"].get())
            d1 = self.sb_vars["delay1"].get().strip()
            d2 = self.sb_vars["delay2"].get().strip()
            s.delay1 = int(d1) if d1 else None
            s.delay2 = int(d2) if d2 else None
            s.name = self.sb_vars["name"].get().strip() or s.name
            kind = self.sb_vars["kind"].get().strip()
            if kind in ("monster", "boss_monster"):
                s.kind = kind
        except ValueError:
            messagebox.showerror("錯誤", "數量／座標／延遲請填整數。", parent=self)
            return
        try:
            path = self.spawn_db.update_spawn(s)
            self.refresh_spawn_by_mob()
            show_changed_files(self, [path], title="生怪已存檔｜已修改的檔案")
        except Exception as e:
            messagebox.showerror("存檔失敗", str(e), parent=self)


def main() -> None:
    app = MobEditorApp()
    app.mainloop()
