---
name: graphify-usage
description: >-
  本專案 graphify 知識圖譜用法（query／path／explain、何時可跳過、bat 更新）。Use when graphify、
  知識圖譜、graph.json、Graphify更新地圖, or exploring src architecture with the graph.
---

# graphify 用法

## 何時用

探索 **架構／跨檔依賴／符號關係**（尤其 `src/`）時優先：

```text
graphify query "<問題>"
graphify path "<A>" "<B>"
graphify explain "<概念>"
```

若有 `graphify-out/wiki/index.md`，可先導航 wiki；廣域總覽再看 `graphify-out/GRAPH_REPORT.md`。

## 何時可直接 Grep／Read（勿卡住）

下列任一成立 → **跳過 graphify**，直接用 Read／Grep／Glob：

1. `graphify` **不在 PATH**（`where graphify`／`Get-Command` 失敗）
2. **沒有** `graphify-out/graph.json`
3. 已用 graphify 定向，只改／除錯已知行
4. 任務純文件／NPC 編碼／與圖譜無關

子 agent 探索程式時：有 CLI＋graph.json 才要求先 query；否則註明「無 graphify，改 Grep」。

## 更新圖譜

- **不要**對整庫跑 `graphify update .`（太大，且本機可能在跑正式服）
- 雙擊 `C:\Users\adi\Desktop\Graphify更新地圖.bat`（只更 `src`、低優先、`--code-only`）

規則全文：`.cursor/rules/graphify.mdc`。
