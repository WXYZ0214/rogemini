---
name: rotp-docs
description: >-
  查 llchrisll ROTP（RO Translation Project）文件站：official_data.grf、kro_data.grf、
  官方外觀補缺、GRF／DATA.INI、itemInfo／Multi-ItemInfo、頭飾／披風／武器／技能圖、CLS、WARP diff。
  Use when official_data、kro_data、ROTP、ROenglishRE、custom_officials、缺官方精靈／texture、
  跨服外觀（jRO／iRO）、雪花套等官方裝導入、或主人要對照 ROTPDocs 工作流。
---

# ROTP 文件站（本服入口）

完整目錄地圖與 Top 實用表見根目錄 **`ROTP文件站.md`**。  
官網：https://llchrisll.github.io/ROTPDocs/  
專案：https://github.com/llchrisll/ROenglishRE  

**不要**把整站複製進對話；缺細節時讀 `ROTP文件站.md` 或開對應 URL。

## 何時用

- 查／補 **kRO 沒有的官方 spr／texture**（含 Discord 的 `official_data.grf`）
- 對照頭飾／披風／武器／技能圖／隨機屬性的**客戶端步驟**
- 評估 Multi-ItemInfo、CLS、WARP／NEMO（僅參考，不擅自改本服架構）

## 必讀優先（本服）

1. [Custom Official GRFs](https://llchrisll.github.io/ROTPDocs/misc/custom_officials/) — `official_data.grf`／`kro_data.grf`
2. [FAQ](https://llchrisll.github.io/ROTPDocs/FAQ/) — 缺圖／看不到頭飾披風
3. [Garments](https://llchrisll.github.io/ROTPDocs/guides/customs/garments/)／[Headgears](https://llchrisll.github.io/ROTPDocs/guides/customs/headgears/)
4. [Basic Setup](https://llchrisll.github.io/ROTPDocs/guides/customs/basic_custom/)／[Installation](https://llchrisll.github.io/ROTPDocs/guides/install/)
5. [Sprite Folder](https://llchrisll.github.io/ROTPDocs/misc/spritelist/) — EUC-KR／ANSI 路徑

## 本服約束（衝突時以此為準）

| 項目 | 本服 |
|------|------|
| 客戶端 | `自由仙境`／`freero.exe`，PACKETVER **20250716** |
| iteminfo | `System\iteminfo_sak.lub` **Big5+EUC-KR**；Latin1 改 bytes → skill `client-encoding` |
| 道具／圖示 | `新增道具.md`、`add-custom-item`；三套資料夾名 |
| 服飾／披風 | `costume-items`、`client-robe-crash`；可用清單 `服飾.md` |
| 自創技能 | `custom-skill` |
| 發布 | 只改本機；主人下令才 **增量** patch＋webdata（`客戶端更新.md`）；**禁止整包灌 patch** |
| DATA.INI | 勿亂插 GRF 格；overlay 合併進既有（如 `freero_ext`） |
| Discord | 可提醒主人去頻道下載 GRF；**禁止**寫入 token／帳密／私密邀請憑證 |

## 建議步驟（補官方外觀）

```
- [ ] 讀 ROTP文件站.md Top 表；開 custom_officials／FAQ
- [ ] 在本機 official_data.grf（或 Discord 新版）用 GRF Editor 搜 EUC-KR／ANSI 路徑
- [ ] 沒有 → 回報「此版 official_data 缺該資源」，勿臆造檔名硬塞
- [ ] 有 → 只抽缺檔進 自由仙境 data 或合併進既有 GRF（維持 DATA.INI 格數）
- [ ] 服務端 View／item_db 與 ClassNum／acc／robe 表對齊（見 costume-items）
- [ ] iteminfo 用 client-encoding；luac -p
- [ ] 主人下令才增量發布雙端；寫 record.md
```

## 雪花套一句

`official_data.grf`＝補 kRO 沒有的跨服資源；**有這包≠一定有雪花套**——缺檔就另找來源或等 Discord 更新包。

## 交叉 skills

- `client-encoding` — iteminfo／lub 編碼
- `costume-items`／`client-robe-crash` — 服飾／披風
- `add-custom-item`／`custom-skill` — 新增道具／技能
