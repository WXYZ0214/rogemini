---
trigger: glob
glob: "**/iteminfo_sak.lub,**/titletable.lub,**/SkillTreeView.lub,**/skilltreeview.lua,**/PrivateAirplane*.lub,**/*.lub"
description: 客戶端 Big5/EUC-KR／CP950 混合檔安全編輯（iteminfo、titletable、SkillTreeView）
source: .cursor/rules/client-encoding.mdc
---

# 客戶端編碼（自由仙境）

## 編碼現實

- `iteminfo_sak.lub` / `titletable.lub` / **`SkillTreeView.lub`**／**`skilltreeview.lua`**：顯示中文＝**CP950／Big5**；iteminfo 另混 EUC-KR resource name bytes
- **禁止** Python `decode('big5')` / `encode('big5')` 整檔改寫（會毀 resource name）
- **禁止** UTF-8 編輯器／`Set-Content -Encoding utf8` 直接存含中文的上述檔
- **必須** PowerShell `ISO-8859-1`（Latin1）1:1 讀寫 bytes
- 修改前備份 `.bak` / 日期後綴

## SkillTreeView 血淚

- UTF-8 誤存 → 技能欄左側分頁「穠機職？」類 mojibake
- 好檔可對照 `D:\rogrf\data\luafiles514\lua files\skillinfoz\`
- 掛自創技後務必重開 freero 驗分頁中文

## iteminfo 搜尋

搜尋描述欄位用 `, identifiedDescriptionName`，避免誤中 `unidentifiedDescriptionName`

## 詳細步驟

見 skill `client-encoding` 與 `新增道具.md`「修改 iteminfo_sak.lub 的安全方式」

## 載入優先

磁碟 `自由仙境\System\` / `data\` > GRF；改完需重啟客戶端（稱號／SkillTreeView 尤需）
