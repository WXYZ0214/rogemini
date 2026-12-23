---
trigger: always_on
description: 客戶端更新／發布須等主人明確下令；下令後桌面＋webdata 都要更
source: .cursor/rules/publish-only-on-request.mdc
---

# 發布客戶端更新（須主人下令）

- **預設只改本機**：`自由仙境`（及開發用檔）。**不要**自動跑 `發布客戶端更新.bat`／`發布客戶端更新.py`／`發布網頁說明補丁`／升 `version.txt`。
- **也不要**為了「順便」把檔複製進 `C:\xampp\htdocs\patch` 或 `webdata` 並發布，除非主人說要發布。
- 主人測試 OK 後，明確說「發布／出更新檔／讓玩家更新」時，才依 `客戶端更新.md` 做增量發布。
- 改完本機後可提醒「測試 OK 後跟我說一聲再發布」，但**不要主動發布**。

## 主人下令「發布」時（必做雙端）

**禁止只更桌面 `patch`／`rogrf` 而漏掉網頁。** 網頁玩家吃的是 `webdata`（IndexedDB），漏同步會出現「桌面已新、網頁還顯示舊防禦／舊說明」。

每次發布請依序：

1. 改動檔已在 **`自由仙境`**
2. **桌面**：複製本次變更 → `C:\xampp\htdocs\patch\` → 跑 `發布客戶端更新.py`（升桌面／rogrf version）
3. **網頁**：同一批說明／lub（尤其 `System/iteminfo_sak.lub`）再複製 → `C:\xampp\htdocs\webdata\`（相對路徑）→ 跑 `發布網頁說明補丁.py`（升 **webdata** version／MD5）
4. 寫 `record.md`（註明桌面 version ＋ webdata version）

`iteminfo_sak.lub`、稱號／簽到／說明類 lub：**兩邊都要更新**，不可假設「只發桌面網頁會跟著變」。

改 `ROWEB/roBrowserLegacy/src` **不是**「發布客戶端」：不要跑 patch／webdata bat。要給公開站玩家吃，走重打 `Online.js`＋改 `?v=`（`更新教學.md` 教學 F）。主人沒說「打單檔／給網頁玩家」就只改 `src` 本機測。
