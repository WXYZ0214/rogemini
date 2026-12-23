# -*- coding: utf-8 -*-
"""道具資料庫分頁 UI。"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable

from .item_edit import (
    COMMON_FLAG_KEYS,
    COMMON_NOUSE_KEYS,
    COMMON_STACK_BOOLS,
    COMMON_TRADE_KEYS,
    FLAG_LABELS,
    ITEM_BOOL_SCALARS,
    ITEM_SCALAR_FIELDS,
    NESTED_YAML_KEYS,
    NOUSE_LABELS,
    SCRIPT_KEYS,
    STACK_LABELS,
    TRADE_LABELS,
    ItemEditDatabase,
    ItemRecord,
    dump_nested_yaml,
    find_mobs_dropping_item,
    load_nested_yaml,
)
from .report import show_changed_files


TYPE_CHOICES = [
    "",
    "Healing",
    "Usable",
    "Etc",
    "Armor",
    "Weapon",
    "Card",
    "Petegg",
    "Petarmor",
    "Ammo",
    "Delayconsume",
    "Shadowgear",
    "Cash",
]

GENDER_CHOICES = ["", "Both", "Male", "Female"]


class ItemEditorPanel(ttk.Frame):
    """第 4 分頁：道具資料庫。"""

    def __init__(
        self,
        master: tk.Misc,
        *,
        get_item_edit_db: Callable[[], ItemEditDatabase | None],
        get_mob_db: Callable[[], Any],
        set_status: Callable[[str], None],
        register_scroll_canvas: Callable[[tk.Canvas], None] | None = None,
    ):
        super().__init__(master)
        self.get_item_edit_db = get_item_edit_db
        self.get_mob_db = get_mob_db
        self.set_status = set_status
        self.register_scroll_canvas = register_scroll_canvas
        self._list_ids: list[int] = []
        self._current_id: int | None = None
        self._is_new = False
        self._scalar_vars: dict[str, tk.StringVar] = {}
        self._bool_vars: dict[str, tk.BooleanVar] = {}
        self._flag_vars: dict[str, tk.BooleanVar] = {}
        self._trade_vars: dict[str, tk.BooleanVar] = {}
        self._nouse_vars: dict[str, tk.BooleanVar] = {}
        self._stack_bool_vars: dict[str, tk.BooleanVar] = {}
        self._script_texts: dict[str, tk.Text] = {}
        self._nested_texts: dict[str, tk.Text] = {}

        self._build()

    def _build(self) -> None:
        paned = ttk.Panedwindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True)

        left = ttk.Frame(paned, width=380)
        right = ttk.Frame(paned)
        paned.add(left, weight=1)
        paned.add(right, weight=3)

        sf = ttk.Frame(left)
        sf.pack(fill="x", padx=4, pady=4)
        ttk.Label(sf, text="搜尋（ID／Aegis／名稱）：").pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh_list())
        ttk.Entry(sf, textvariable=self.search_var).pack(side="left", fill="x", expand=True)

        tip = ttk.Label(
            left,
            text="寫入目標固定：db/import/item_db.yml（官方道具＝import 覆寫）\n"
            "不改 iteminfo_sak.lub、不自動 @reloaditemdb",
            foreground="#555",
            justify="left",
        )
        tip.pack(anchor="w", padx=4)

        lf = ttk.Frame(left)
        lf.pack(fill="both", expand=True, padx=4, pady=4)
        self.item_list = tk.Listbox(lf, exportselection=False)
        ys = ttk.Scrollbar(lf, orient="vertical", command=self.item_list.yview)
        self.item_list.configure(yscrollcommand=ys.set)
        self.item_list.pack(side="left", fill="both", expand=True)
        ys.pack(side="right", fill="y")
        self.item_list.bind("<<ListboxSelect>>", self.on_select)

        bf = ttk.Frame(left)
        bf.pack(fill="x", padx=4, pady=4)
        ttk.Button(bf, text="新增空白道具", command=self.new_blank).pack(side="left")
        ttk.Button(bf, text="另存新 Id…", command=self.save_as_new).pack(side="left", padx=4)
        self.btn_delete = ttk.Button(bf, text="刪除 import 覆寫", command=self.delete_import)
        self.btn_delete.pack(side="left", padx=4)

        canvas = tk.Canvas(right, highlightthickness=0)
        scroll = ttk.Scrollbar(right, orient="vertical", command=canvas.yview)
        self.form = ttk.Frame(canvas)
        self.form.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.form, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        if self.register_scroll_canvas:
            self.register_scroll_canvas(canvas)

        self.source_var = tk.StringVar(value="")
        ttk.Label(self.form, textvariable=self.source_var, foreground="#333").grid(
            row=0, column=0, columnspan=3, sticky="w", padx=4, pady=4
        )

        row = 1
        basic = ttk.LabelFrame(self.form, text="基本欄位")
        basic.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=4)
        row += 1
        br = 0
        for key, label, tip_s in ITEM_SCALAR_FIELDS:
            ttk.Label(basic, text=f"{label}（{key}）").grid(row=br, column=0, sticky="w", padx=4, pady=1)
            var = tk.StringVar()
            self._scalar_vars[key] = var
            if key == "Type":
                cb = ttk.Combobox(basic, textvariable=var, values=TYPE_CHOICES, width=28)
                cb.grid(row=br, column=1, sticky="w", padx=4)
            elif key == "Gender":
                cb = ttk.Combobox(basic, textvariable=var, values=GENDER_CHOICES, width=28)
                cb.grid(row=br, column=1, sticky="w", padx=4)
            else:
                ttk.Entry(basic, textvariable=var, width=30).grid(row=br, column=1, sticky="w", padx=4)
            ttk.Label(basic, text=tip_s, foreground="#666", wraplength=420).grid(
                row=br, column=2, sticky="w", padx=4
            )
            br += 1

        for key, label, tip_s in ITEM_BOOL_SCALARS:
            var = tk.BooleanVar(value=False)
            self._bool_vars[key] = var
            ttk.Checkbutton(basic, text=f"{label}（{key}）", variable=var).grid(
                row=br, column=0, columnspan=2, sticky="w", padx=4
            )
            ttk.Label(basic, text=tip_s, foreground="#666").grid(row=br, column=2, sticky="w", padx=4)
            br += 1

        flags_fr = ttk.LabelFrame(self.form, text="Flags（道具旗標）")
        flags_fr.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=4)
        row += 1
        for i, name in enumerate(COMMON_FLAG_KEYS):
            var = tk.BooleanVar(value=False)
            self._flag_vars[name] = var
            zh = FLAG_LABELS.get(name, name)
            ttk.Checkbutton(flags_fr, text=f"{zh}（{name}）", variable=var).grid(
                row=i // 3, column=i % 3, sticky="w", padx=2, pady=1
            )
        ttk.Label(flags_fr, text="DropEffect：").grid(row=10, column=0, sticky="w", padx=4)
        self.drop_effect_var = tk.StringVar()
        ttk.Entry(flags_fr, textvariable=self.drop_effect_var, width=20).grid(
            row=10, column=1, sticky="w", padx=4
        )

        trade_fr = ttk.LabelFrame(self.form, text="Trade（交易／倉庫限制）")
        trade_fr.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=4)
        row += 1
        for i, name in enumerate(COMMON_TRADE_KEYS):
            var = tk.BooleanVar(value=False)
            self._trade_vars[name] = var
            zh = TRADE_LABELS.get(name, name)
            ttk.Checkbutton(trade_fr, text=f"{zh}（{name}）", variable=var).grid(
                row=i // 3, column=i % 3, sticky="w", padx=2, pady=1
            )
        ttk.Label(trade_fr, text="Override（群組等級可覆寫）：").grid(row=10, column=0, sticky="w", padx=4)
        self.trade_override_var = tk.StringVar()
        ttk.Entry(trade_fr, textvariable=self.trade_override_var, width=10).grid(
            row=10, column=1, sticky="w", padx=4
        )

        delay_fr = ttk.LabelFrame(self.form, text="Delay（使用冷卻）")
        delay_fr.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=4)
        row += 1
        self.delay_duration_var = tk.StringVar()
        self.delay_status_var = tk.StringVar()
        ttk.Label(delay_fr, text="Duration（毫秒）").grid(row=0, column=0, sticky="w", padx=4)
        ttk.Entry(delay_fr, textvariable=self.delay_duration_var, width=12).grid(
            row=0, column=1, sticky="w", padx=4
        )
        ttk.Label(delay_fr, text="Status").grid(row=0, column=2, sticky="w", padx=4)
        ttk.Entry(delay_fr, textvariable=self.delay_status_var, width=24).grid(
            row=0, column=3, sticky="w", padx=4
        )

        stack_fr = ttk.LabelFrame(self.form, text="Stack（堆疊）")
        stack_fr.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=4)
        row += 1
        self.stack_amount_var = tk.StringVar()
        ttk.Label(stack_fr, text="Amount").grid(row=0, column=0, sticky="w", padx=4)
        ttk.Entry(stack_fr, textvariable=self.stack_amount_var, width=10).grid(
            row=0, column=1, sticky="w", padx=4
        )
        for i, name in enumerate(COMMON_STACK_BOOLS):
            var = tk.BooleanVar(value=False)
            self._stack_bool_vars[name] = var
            zh = STACK_LABELS.get(name, name)
            ttk.Checkbutton(stack_fr, text=f"{zh}（{name}）", variable=var).grid(
                row=1 + i // 2, column=(i % 2) * 2, sticky="w", padx=4
            )

        nouse_fr = ttk.LabelFrame(self.form, text="NoUse（使用限制）")
        nouse_fr.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=4)
        row += 1
        for i, name in enumerate(COMMON_NOUSE_KEYS):
            var = tk.BooleanVar(value=False)
            self._nouse_vars[name] = var
            zh = NOUSE_LABELS.get(name, name)
            ttk.Checkbutton(nouse_fr, text=f"{zh}（{name}）", variable=var).grid(
                row=0, column=i, sticky="w", padx=4
            )
        ttk.Label(nouse_fr, text="Override：").grid(row=1, column=0, sticky="w", padx=4)
        self.nouse_override_var = tk.StringVar()
        ttk.Entry(nouse_fr, textvariable=self.nouse_override_var, width=10).grid(
            row=1, column=1, sticky="w", padx=4
        )

        for key, title in (
            ("Jobs", "Jobs（職業，YAML 片段）"),
            ("Classes", "Classes（進階職業，YAML 片段）"),
            ("Locations", "Locations（裝備位置，YAML 片段）"),
        ):
            fr = ttk.LabelFrame(self.form, text=title)
            fr.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=4)
            row += 1
            txt = tk.Text(fr, height=5, width=90, wrap="none")
            txt.pack(fill="both", expand=True, padx=4, pady=4)
            self._nested_texts[key] = txt

        for key, title in (
            ("Script", "Script（使用／裝備腳本，多行）"),
            ("EquipScript", "EquipScript（裝備時）"),
            ("UnEquipScript", "UnEquipScript（卸下時）"),
        ):
            fr = ttk.LabelFrame(self.form, text=title)
            fr.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=4)
            row += 1
            txt = tk.Text(fr, height=10, width=90, wrap="none")
            ys2 = ttk.Scrollbar(fr, orient="vertical", command=txt.yview)
            txt.configure(yscrollcommand=ys2.set)
            txt.pack(side="left", fill="both", expand=True, padx=4, pady=4)
            ys2.pack(side="right", fill="y")
            self._script_texts[key] = txt

        drop_fr = ttk.LabelFrame(self.form, text="掉落反查（唯讀，掃已載入 mob_db）")
        drop_fr.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=4)
        row += 1
        self.drop_list = tk.Listbox(drop_fr, height=6)
        self.drop_list.pack(fill="both", expand=True, padx=4, pady=4)
        ttk.Button(drop_fr, text="重新掃描掉落", command=self.refresh_drop_lookup).pack(
            anchor="w", padx=4, pady=2
        )

        save_fr = ttk.Frame(self.form)
        save_fr.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=10)
        ttk.Button(
            save_fr,
            text="儲存到 import（db/import/item_db.yml）",
            command=self.save_item,
        ).pack(side="left")
        ttk.Label(
            save_fr,
            text="新增道具後請自行補 iteminfo／圖示／自創.md",
            foreground="#a40",
        ).pack(side="left", padx=8)

    # ----- list / load -----
    def refresh_list(self) -> None:
        db = self.get_item_edit_db()
        if not db:
            return
        q = self.search_var.get()
        records = db.search(q)
        # 搜尋空時不要一次塞六千筆卡 UI：只顯示前 2000＋提示
        self.item_list.delete(0, "end")
        self._list_ids = []
        limit = 5000 if q.strip() else 2000
        for i, r in enumerate(records):
            if i >= limit:
                self.item_list.insert(
                    "end",
                    f"… 其餘 {len(records) - limit} 筆請用搜尋過濾 …",
                )
                break
            label = f"[{r.source_label}] {r.item_id} | {r.name} | {r.aegis} | {r.type_name}"
            self.item_list.insert("end", label)
            self._list_ids.append(r.item_id)

    def on_select(self, _event=None) -> None:
        sel = self.item_list.curselection()
        if not sel or not self._list_ids:
            return
        idx = sel[0]
        if idx >= len(self._list_ids):
            return
        self.select_item(self._list_ids[idx])

    def select_item(self, item_id: int) -> bool:
        db = self.get_item_edit_db()
        if not db:
            return False
        rec = db.get(item_id)
        if not rec:
            messagebox.showwarning("找不到道具", f"Id={item_id} 無法解析。", parent=self)
            return False
        self._is_new = False
        self._current_id = item_id
        self._fill_form(rec)
        self.btn_delete.configure(state=("normal" if rec.can_delete_import else "disabled"))
        self.set_status(f"已載入道具 Id={item_id}")
        return True

    def _set_text(self, widget: tk.Text, value: str) -> None:
        widget.delete("1.0", "end")
        if value:
            widget.insert("1.0", value)

    def _get_text(self, widget: tk.Text) -> str:
        return widget.get("1.0", "end-1c")

    def _clear_form(self) -> None:
        for v in self._scalar_vars.values():
            v.set("")
        for v in self._bool_vars.values():
            v.set(False)
        for v in self._flag_vars.values():
            v.set(False)
        for v in self._trade_vars.values():
            v.set(False)
        for v in self._nouse_vars.values():
            v.set(False)
        for v in self._stack_bool_vars.values():
            v.set(False)
        self.drop_effect_var.set("")
        self.trade_override_var.set("")
        self.delay_duration_var.set("")
        self.delay_status_var.set("")
        self.stack_amount_var.set("")
        self.nouse_override_var.set("")
        for t in self._nested_texts.values():
            self._set_text(t, "")
        for t in self._script_texts.values():
            self._set_text(t, "")
        self.drop_list.delete(0, "end")
        self.source_var.set("")

    def _fill_form(self, rec: ItemRecord) -> None:
        d = rec.data
        self.source_var.set(
            f"來源：{rec.source_label}　"
            f"pre-re={'是' if rec.in_prere else '否'}　"
            f"import 檔數={len(rec.import_files)}"
        )
        for key, *_ in ITEM_SCALAR_FIELDS:
            val = d.get(key, "")
            self._scalar_vars[key].set("" if val is None else str(val))
        for key, *_ in ITEM_BOOL_SCALARS:
            self._bool_vars[key].set(bool(d.get(key)))

        flags = d.get("Flags") or {}
        if not isinstance(flags, dict):
            flags = {}
        for name, var in self._flag_vars.items():
            var.set(bool(flags.get(name)))
        # 動態出現但不在清單的 Flags → 盡量勾選／提示
        for name, val in flags.items():
            if name == "DropEffect":
                self.drop_effect_var.set("" if val in (None, False) else str(val))
            elif name not in self._flag_vars and val:
                var = tk.BooleanVar(value=True)
                self._flag_vars[name] = var
        if "DropEffect" not in flags:
            self.drop_effect_var.set("")

        trade = d.get("Trade") or {}
        if not isinstance(trade, dict):
            trade = {}
        for name, var in self._trade_vars.items():
            var.set(bool(trade.get(name)))
        for name, val in trade.items():
            if name == "Override":
                self.trade_override_var.set("" if val in (None, "") else str(val))
            elif name not in self._trade_vars and val:
                self._trade_vars[name] = tk.BooleanVar(value=True)
        if "Override" not in trade:
            self.trade_override_var.set("")

        delay = d.get("Delay") or {}
        if isinstance(delay, dict):
            self.delay_duration_var.set(
                "" if delay.get("Duration") in (None, "") else str(delay.get("Duration"))
            )
            self.delay_status_var.set("" if not delay.get("Status") else str(delay.get("Status")))
        else:
            self.delay_duration_var.set("")
            self.delay_status_var.set("")

        stack = d.get("Stack") or {}
        if isinstance(stack, dict):
            self.stack_amount_var.set(
                "" if stack.get("Amount") in (None, "") else str(stack.get("Amount"))
            )
            for name, var in self._stack_bool_vars.items():
                var.set(bool(stack.get(name)))
        else:
            self.stack_amount_var.set("")
            for var in self._stack_bool_vars.values():
                var.set(False)

        nouse = d.get("NoUse") or {}
        if isinstance(nouse, dict):
            for name, var in self._nouse_vars.items():
                var.set(bool(nouse.get(name)))
            self.nouse_override_var.set(
                "" if nouse.get("Override") in (None, "") else str(nouse.get("Override"))
            )
        else:
            for var in self._nouse_vars.values():
                var.set(False)
            self.nouse_override_var.set("")

        for key in NESTED_YAML_KEYS:
            self._set_text(self._nested_texts[key], dump_nested_yaml(d.get(key)))

        for key in SCRIPT_KEYS:
            val = d.get(key)
            self._set_text(self._script_texts[key], val if isinstance(val, str) else "")

        self.refresh_drop_lookup()

    def _collect_form(self) -> dict[str, Any]:
        entry: dict[str, Any] = {}
        for key, *_ in ITEM_SCALAR_FIELDS:
            raw = self._scalar_vars[key].get().strip()
            if raw == "":
                continue
            if key == "Id":
                entry[key] = int(raw)
            elif key in (
                "Buy",
                "Sell",
                "Weight",
                "Attack",
                "MagicAttack",
                "Defense",
                "Range",
                "Slots",
                "WeaponLevel",
                "ArmorLevel",
                "EquipLevelMin",
                "EquipLevelMax",
                "View",
            ):
                try:
                    entry[key] = int(raw)
                except ValueError:
                    entry[key] = raw
            else:
                entry[key] = raw

        for key, *_ in ITEM_BOOL_SCALARS:
            if self._bool_vars[key].get():
                entry[key] = True

        flags: dict[str, Any] = {k: True for k, v in self._flag_vars.items() if v.get()}
        de = self.drop_effect_var.get().strip()
        if de:
            flags["DropEffect"] = de
        if flags:
            entry["Flags"] = flags

        trade: dict[str, Any] = {k: True for k, v in self._trade_vars.items() if v.get()}
        ov = self.trade_override_var.get().strip()
        if ov:
            try:
                trade["Override"] = int(ov)
            except ValueError:
                trade["Override"] = ov
        if trade:
            entry["Trade"] = trade

        delay: dict[str, Any] = {}
        dd = self.delay_duration_var.get().strip()
        if dd:
            try:
                delay["Duration"] = int(dd)
            except ValueError:
                delay["Duration"] = dd
        ds = self.delay_status_var.get().strip()
        if ds:
            delay["Status"] = ds
        if delay:
            entry["Delay"] = delay

        stack: dict[str, Any] = {}
        sa = self.stack_amount_var.get().strip()
        if sa:
            try:
                stack["Amount"] = int(sa)
            except ValueError:
                stack["Amount"] = sa
        for k, v in self._stack_bool_vars.items():
            if v.get():
                stack[k] = True
        if stack:
            entry["Stack"] = stack

        nouse: dict[str, Any] = {k: True for k, v in self._nouse_vars.items() if v.get()}
        nov = self.nouse_override_var.get().strip()
        if nov:
            try:
                nouse["Override"] = int(nov)
            except ValueError:
                nouse["Override"] = nov
        if nouse:
            entry["NoUse"] = nouse

        for key in NESTED_YAML_KEYS:
            raw = self._get_text(self._nested_texts[key]).strip()
            if not raw:
                continue
            try:
                parsed = load_nested_yaml(raw)
            except Exception as e:
                raise ValueError(f"{key} YAML 無法解析：{e}") from e
            if parsed is not None:
                entry[key] = parsed

        for key in SCRIPT_KEYS:
            raw = self._get_text(self._script_texts[key])
            if raw.strip():
                entry[key] = raw if raw.endswith("\n") else raw + "\n"

        return entry

    def refresh_drop_lookup(self) -> None:
        self.drop_list.delete(0, "end")
        mob_db = self.get_mob_db()
        if not mob_db:
            self.drop_list.insert("end", "（尚未載入 mob_db）")
            return
        try:
            item_id = int(self._scalar_vars["Id"].get().strip() or "0")
        except ValueError:
            item_id = 0
        aegis = self._scalar_vars["AegisName"].get().strip()
        if not item_id and not aegis:
            self.drop_list.insert("end", "（請先選取道具）")
            return
        rows = find_mobs_dropping_item(mob_db.records, item_id=item_id, aegis=aegis)
        if not rows:
            self.drop_list.insert("end", "（目前載入的 mob_db 中沒有怪物掉此道具）")
            return
        for mob_id, name, kind, rate, item_ref in rows:
            pct = rate / 100.0
            self.drop_list.insert(
                "end",
                f"{mob_id} | {name} | {kind} | Rate={rate}（{pct:.2f}%） | Item={item_ref}",
            )

    def new_blank(self) -> None:
        self._is_new = True
        self._current_id = None
        self._clear_form()
        self.source_var.set("來源：新增空白（將寫入 import）｜記得補 iteminfo／圖／自創.md")
        self.btn_delete.configure(state="disabled")
        messagebox.showinfo(
            "新增道具提醒",
            "此工具只寫入 db/import/item_db.yml。\n"
            "客戶端說明（iteminfo_sak.lub）、圖示、自創.md 請自行補齊。\n"
            "測服生效請自行 @reloaditemdb。",
            parent=self,
        )

    def save_as_new(self) -> None:
        if self._current_id is None and not self._is_new:
            messagebox.showinfo("提示", "請先選一個現有道具再另存。", parent=self)
            return
        win = tk.Toplevel(self)
        win.title("另存新 Id")
        win.transient(self.winfo_toplevel())
        win.grab_set()
        ttk.Label(win, text="新道具 Id：").pack(padx=12, pady=(12, 4))
        var = tk.StringVar()
        ttk.Entry(win, textvariable=var, width=16).pack(padx=12)
        result: dict[str, int | None] = {"v": None}

        def ok() -> None:
            try:
                result["v"] = int(var.get().strip())
            except ValueError:
                messagebox.showerror("錯誤", "Id 請填整數。", parent=win)
                return
            win.destroy()

        bf = ttk.Frame(win)
        bf.pack(pady=10)
        ttk.Button(bf, text="確定", command=ok).pack(side="left", padx=6)
        ttk.Button(bf, text="取消", command=win.destroy).pack(side="left", padx=6)
        win.wait_window()
        new_id = result["v"]
        if new_id is None:
            return
        self._scalar_vars["Id"].set(str(new_id))
        self._is_new = True
        self._current_id = None
        self.source_var.set(f"來源：另存新 Id={new_id}（將寫入 import）｜記得補 iteminfo／圖／自創.md")
        self.btn_delete.configure(state="disabled")
        messagebox.showinfo(
            "另存提醒",
            f"表單 Id 已改為 {new_id}。按「儲存到 import」才會寫檔。\n"
            "請記得自行補 iteminfo_sak.lub、圖示、自創.md，並 @reloaditemdb。",
            parent=self,
        )

    def save_item(self) -> None:
        db = self.get_item_edit_db()
        if not db:
            return
        try:
            entry = self._collect_form()
        except ValueError as e:
            messagebox.showerror("表單錯誤", str(e), parent=self)
            return
        if "Id" not in entry:
            messagebox.showerror("錯誤", "請填 Id。", parent=self)
            return
        if self._is_new and ("AegisName" not in entry or "Name" not in entry):
            messagebox.showerror("錯誤", "新增道具必須填 AegisName 與 Name。", parent=self)
            return
        item_id = int(entry["Id"])
        idx = db.get_index(item_id)
        if self._is_new and idx is not None:
            if not messagebox.askyesno(
                "Id 已存在",
                f"Id {item_id} 已存在（{idx.source_label}）。\n"
                "仍要以「寫入 import」覆寫／合併嗎？",
                parent=self,
            ):
                return
        elif not self._is_new and idx and idx.in_prere and not idx.import_files:
            if not messagebox.askyesno(
                "將建立 import 覆寫",
                f"Id {item_id} 目前只在 pre-re。\n"
                "儲存會在 db/import/item_db.yml 新增覆寫條目（不會改 pre-re 大檔）。\n"
                "繼續？",
                parent=self,
            ):
                return

        try:
            path = db.save_to_import(entry)
            self._is_new = False
            self._current_id = item_id
            self.refresh_list()
            if item_id in self._list_ids:
                i = self._list_ids.index(item_id)
                self.item_list.selection_clear(0, "end")
                self.item_list.selection_set(i)
                self.item_list.see(i)
            self.select_item(item_id)
            self.set_status(f"已儲存道具 Id={item_id} → import")
            show_changed_files(self.winfo_toplevel(), [path], title="道具已儲存｜完整路徑")
            messagebox.showinfo(
                "儲存完成",
                f"已寫入：\n{path}\n\n"
                "請自行在測服執行 @reloaditemdb 才會生效。\n"
                "未同步 iteminfo_sak.lub／圖示。",
                parent=self,
            )
        except Exception as e:
            messagebox.showerror("儲存失敗", str(e), parent=self)

    def delete_import(self) -> None:
        db = self.get_item_edit_db()
        if not db or self._current_id is None:
            return
        rec = db.get(self._current_id)
        if not rec or not rec.can_delete_import:
            messagebox.showwarning("無法刪除", "僅有 pre-re、沒有 import 覆寫。", parent=self)
            return
        msg = (
            f"確定從 import 刪除 Id={self._current_id}？\n"
            f"（{'將恢復為 pre-re' if rec.in_prere else '將完全移除'}）\n\n"
            + "\n".join(rec.import_files)
        )
        if not messagebox.askyesno("二次確認刪除", msg, parent=self):
            return
        try:
            changed = db.delete_from_import(self._current_id)
            self.refresh_list()
            self._clear_form()
            self._is_new = False
            self._current_id = None
            self.btn_delete.configure(state="disabled")
            self.set_status("已刪除道具 import 覆寫")
            show_changed_files(self.winfo_toplevel(), changed, title="刪除完成｜完整路徑")
        except Exception as e:
            messagebox.showerror("刪除失敗", str(e), parent=self)
