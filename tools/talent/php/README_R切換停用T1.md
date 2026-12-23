# 正式切 R 當天：停用天賦網頁 T1 技能格（801–803）

> **現況（2026-12-03）**：`C:\xampp\htdocs\talent\` 仍為正式 Pre-R 共用，**不要**現在覆蓋。  
> 測服遊戲端 NPC 已關技能格；網頁 API 仍開 `slot_pick`／`slot_up`／可學 801–803。

## 正式切 R 當天再做

1. 備份現行：
   - `C:\xampp\htdocs\talent\api.php`
   - `C:\xampp\htdocs\talent\lib.php`
2. 用本目錄停用版覆蓋：
   - `api.php.disable_t1_slots` → `htdocs\talent\api.php`
   - `lib.php.disable_t1_slots` → `htdocs\talent\lib.php`
3. 驗證：`slot_pick`／`slot_up`／點亮 801–803 → 回 `SLOTOFF`；`state`／一般節點 `learn`／`reset` 仍可用。
4. 與遊戲端 T1 補償／轉職清格同一維護窗執行。

## 停用內容摘要

| 檔 | 行為 |
|---|---|
| `api.php.disable_t1_slots` | `slot_pick`／`slot_up` 直接回 `SLOTOFF`（不再進函式） |
| `lib.php.disable_t1_slots` | `talent_learn` 擋節點 **801／802／803**；`talent_slot_pick`／`talent_slot_up` 開頭回 `SLOTOFF`（雙保險） |

**不要**改現行 `tools/talent/php/api.php`／`lib.php`（與 htdocs 同源，改了會讓人誤以為已上線）。
