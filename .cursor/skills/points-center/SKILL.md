---
name: points-center
description: >-
  本服積分中心（三種帳號積分查詢／兌換、隱藏 pointshop、線上計時）。Use when 積分、積分中心、
  線上積分、副本積分、遊戲積分、#ONLINE_POINT、#DUNGEON_POINT、#GAME_POINT、
  @opoint、@dpoint、@gpoint、pointshop, or editing 線上積分/副本積分/遊戲積分/積分專員 NPC.
---

# 積分中心

## 權威文件

先讀根目錄 [`積分系統.md`](../../../積分系統.md)。經濟規則以該檔為準。

## 入口（2026-11-28 整併後）

| 項目 | 值 |
|------|-----|
| 可見 NPC | prontera **164,165**「積分中心」 |
| 主檔 | `npc/custom/線上積分.txt`（選單進三種商店） |
| 隱藏 pointshop | `副本積分.txt`／`遊戲積分.txt`（仍須載入） |
| GM／舊道具轉換 | `積分專員.txt`（`PointOfficerSys`；可見「積分專員」已移除） |
| 計時 | 同檔內隱藏 `OnlinePointSys` |

原四隻可見 NPC 已整併；**勿**再於 164,169／164,161／164,157 加回商店外殼。

## 帳號變數

| 變數 | 用途 |
|------|------|
| `#ONLINE_POINT` | 線上積分（Lv85／轉生門檻，約每 10 分 +1） |
| `#DUNGEON_POINT` | 副本積分（攻城掠地、部分自由副本等） |
| `#GAME_POINT` | 遊戲積分（轉蛋 39084 等；舊 39083 登入轉入） |

## 熱載

- 測服：對改動的檔逐一 `@reloadnpcfile npc/custom/<檔>.txt`（或 `@reloadscript`）
- 正式：須主人下令；主控台逐檔 `@reloadnpcfile`；**禁止**全域 `@reloadscript`
- 改商店商品常需 `@reloaditemdb`（若動到 item／cash）

## 改腳本注意

- Big5 NPC：走 skill `npc-script-edit`（禁 StrReplace／Write）
- 高頻路徑（線上計時）少 SQL；變數用 `#` 帳號變數
- 改完同步 `積分系統.md`＋`record.md`
