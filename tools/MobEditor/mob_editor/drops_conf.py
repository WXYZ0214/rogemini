# -*- coding: utf-8 -*-
"""讀取 conf/battle/drops.conf 掉落倍率（100＝1 倍）。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


def _parse_conf_values(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("//") or s.startswith("#"):
            continue
        if "//" in s:
            s = s.split("//", 1)[0].strip()
        if ":" not in s:
            continue
        key, val = s.split(":", 1)
        out[key.strip()] = val.strip()
    return out


def _read_conf_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = path.read_bytes().decode("utf-8", errors="replace")
    return _parse_conf_values(text)


@dataclass
class DropRateSettings:
    """對應 rAthena battle_config 掉落倍率。

    公式（線性，item_logarithmic_drops: no 時）：
      調整後 Rate = clamp(資料庫 Rate × 倍率 / 100, min, max)
      基礎％     = 資料庫 Rate / 100          （因 Rate 10000＝100%）
      預估實際％ = 調整後 Rate / 100

    倍率尺度：conf 的 item_rate_*＝100 代表 1 倍（不是 max1000）。
    min／max 是「絕對 Rate」上下限（本服常見 1～10000），不是倍率。
    """

    rates: dict[str, int] = field(default_factory=dict)
    mins: dict[str, int] = field(default_factory=dict)
    maxs: dict[str, int] = field(default_factory=dict)
    logarithmic: bool = False
    source_files: list[str] = field(default_factory=list)

    # UI 可覆寫的「目前套用倍率」（預設讀 item_rate_common）
    ui_rate_override: int | None = None

    def get_rate(self, key: str, default: int = 100) -> int:
        return int(self.rates.get(key, default))

    def get_min(self, key: str, default: int = 1) -> int:
        return int(self.mins.get(key, default))

    def get_max(self, key: str, default: int = 10000) -> int:
        return int(self.maxs.get(key, default))

    def default_ui_rate(self) -> int:
        return self.get_rate("item_rate_common", 100)

    def pick_keys_for_item(
        self,
        *,
        item_type: str,
        mvp_section: bool,
        mob_is_mvp: bool,
        mob_is_boss: bool,
        is_treasure: bool,
    ) -> tuple[str, str, str]:
        """回傳 (rate_key, min_key, max_key)。"""
        if mvp_section:
            return "item_rate_mvp", "item_drop_mvp_min", "item_drop_mvp_max"
        if is_treasure:
            return "item_rate_treasure", "item_drop_treasure_min", "item_drop_treasure_max"

        t = (item_type or "Etc").strip()
        if t == "Healing":
            kind = "heal"
        elif t in ("Usable", "Cash", "Delayconsume", "DelayConsume"):
            kind = "use"
        elif t in ("Weapon", "Armor", "PetArmor"):
            kind = "equip"
        elif t == "Card":
            kind = "card"
        else:
            kind = "common"

        if mob_is_mvp:
            suffix = "_mvp"
        elif mob_is_boss:
            suffix = "_boss"
        else:
            suffix = ""
        rate_key = f"item_rate_{kind}{suffix}"
        min_key = f"item_drop_{kind}_min"
        max_key = f"item_drop_{kind}_max"
        return rate_key, min_key, max_key

    def estimate(
        self,
        db_rate: int,
        *,
        item_type: str = "Etc",
        mvp_section: bool = False,
        mob_is_mvp: bool = False,
        mob_is_boss: bool = False,
        is_treasure: bool = False,
        force_rate_adjust: int | None = None,
    ) -> dict[str, float | int | str]:
        rate_key, min_key, max_key = self.pick_keys_for_item(
            item_type=item_type,
            mvp_section=mvp_section,
            mob_is_mvp=mob_is_mvp,
            mob_is_boss=mob_is_boss,
            is_treasure=is_treasure,
        )
        if force_rate_adjust is not None:
            rate_adjust = force_rate_adjust
        elif self.ui_rate_override is not None:
            rate_adjust = self.ui_rate_override
        else:
            rate_adjust = self.get_rate(rate_key, 100)
        rate_min = self.get_min(min_key, 1)
        rate_max = self.get_max(max_key, 10000)

        baserate = max(0, int(db_rate))
        if self.logarithmic and rate_adjust > 0 and rate_adjust != 100 and baserate > 0:
            import math

            # Droprate(x,y) = x * (5 - log10(x)) ^ (ln(y/100) / ln(5))
            adj = baserate * ((5.0 - math.log10(baserate)) ** (math.log(rate_adjust / 100.0) / math.log(5.0))) + 0.5
            formula = "對數：Rate×(5−log10(Rate))^(ln(倍率/100)/ln(5))"
        else:
            adj = baserate * rate_adjust / 100.0
            formula = "線性：資料庫Rate × 倍率/100，再夾在 min～max"

        adj_i = int(max(rate_min, min(rate_max, adj)))
        base_pct = baserate / 100.0
        actual_pct = adj_i / 100.0
        return {
            "db_rate": baserate,
            "base_pct": base_pct,
            "rate_adjust": rate_adjust,
            "rate_min": rate_min,
            "rate_max": rate_max,
            "actual_rate": adj_i,
            "actual_pct": actual_pct,
            "rate_key": rate_key,
            "formula": formula,
        }


def load_drop_rate_settings(server_root: Path) -> DropRateSettings:
    """合併 conf/battle/drops.conf 與 conf/import/*.conf 覆寫。"""
    settings = DropRateSettings()
    files = [
        server_root / "conf" / "battle" / "drops.conf",
        server_root / "conf" / "import" / "battle_conf.txt",
        server_root / "conf" / "import" / "battle.conf",
    ]
    # import 目錄其他可能含 item_rate 的檔
    imp = server_root / "conf" / "import"
    if imp.is_dir():
        for p in sorted(imp.glob("*")):
            if p.suffix.lower() in (".conf", ".txt") and p not in files:
                files.append(p)

    merged: dict[str, str] = {}
    for path in files:
        vals = _read_conf_file(path)
        if not vals:
            continue
        # 只收掉落相關鍵
        hit = {k: v for k, v in vals.items() if k.startswith("item_rate_") or k.startswith("item_drop_") or k == "item_logarithmic_drops"}
        if hit:
            merged.update(hit)
            settings.source_files.append(str(path.resolve()))

    for k, v in merged.items():
        if k == "item_logarithmic_drops":
            settings.logarithmic = v.lower() in ("yes", "true", "1", "on")
            continue
        try:
            num = int(re.sub(r"[^0-9\-]", "", v) or "0")
        except ValueError:
            continue
        if k.startswith("item_rate_"):
            settings.rates[k] = num
        elif k.endswith("_min"):
            settings.mins[k] = num
        elif k.endswith("_max"):
            settings.maxs[k] = num

    return settings
