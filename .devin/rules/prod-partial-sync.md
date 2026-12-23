---
trigger: always_on
description: 測服→正式服（開服）局部同步與換 exe 的固定流程：MD5 三方比對、位元組複製、備份、scripts_custom.conf 逐行手術
source: .cursor/rules/prod-partial-sync.mdc
---

# 局部同步到正式服（須主人下令才做）

## 不要用部署腳本做局部同步

`部署到開服資料夾.ps1` 會整包覆寫 exe／conf／npc／db（用 `Copy-Item`）。正式服有測服沒有的改動（`scripts_custom.conf`、玩家資料相關檔），**只同步幾個檔時禁止用它**；整包部署也要主人明確下令。

## 每個檔的流程

1. **備份**：先把正式原檔複製到 `開服\backup\<名稱>_<yyyyMMdd_HHmmss>\`（保持相對路徑）。
2. **三方比對 MD5**：正式現檔 vs 測服「改前」備份（`.bak_*`）vs 測服現檔。
   - 正式＝測服改前 → 用 `[IO.File]::ReadAllBytes` / `WriteAllBytes` 位元組覆蓋，複製後 MD5 必須＝測服。
   - 正式≠測服改前（正式有自己的改動）→ 只把本次差異合併進正式檔（三方合併），或**停下回報主人**；禁止硬蓋。
3. **驗證**：yml 用 PyYAML 解析＋單一 BOM／無 BOM；NPC 檔確認 CP950 可解、CRLF；再依 `prod-hot-reload.mdc` 熱重載。
4. 寫 `record.md`（原 MD5→新 MD5、備份位置）。

## `開服\npc\scripts_custom.conf`（刻意與測服不同）

- 正式與測服的載入清單不一樣（例：測服多 `天賦_臨時URL測試.txt`、正式停用某些檔），**禁止整檔覆蓋**。
- 只做「逐行手術」：新增／註解／取消註解特定行；改完逐行比對確認只有那幾行不同。
- 此檔是 **UTF-8**（不是 Big5）、CRLF，保留原位元組。

## 換正式 exe（`src/` 改動，主人同意編譯＋下令同步後）

18:00 例行維護：**只換 `record.md` 已標「待上線」且寫了 MD5 的新程式**；沒寫只回報「發現新版本」，等主人點頭（見 `prod-exe-pending.mdc`）。

- Windows **執行中的 exe 無法覆蓋或刪除**（只能改名）→ 先確認正式對應進程已停止（停服也須主人下令，正式關服前要先公告）。
- 只換 MD5 有變的 exe（通常只有 `map-server.exe`）；先備份原 exe 到 `開服\backup\…`，覆蓋後比對 MD5＝測服。
- 大檔可先寫 `<檔名>.new`、驗證 MD5 後再改名，避免別人讀到半個檔。
- **不要**幫主人開服；完成後提醒主人手動啟動並驗證。

## 不可碰

`開服\conf\import\*`（正式對外 IP／埠）、`開服` 內與本次無關的檔、其他工作者正在同步的檔。
