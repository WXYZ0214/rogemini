---
trigger: glob
glob: "**/item_db*.yml,db/import/**,db/import-tmpl/**"
description: item_db.yml BOM 與 import/import-tmpl 雙寫規則
source: .cursor/rules/item-db.mdc
---

# item_db.yml 規則

- 實際載入：`db/import/item_db.yml`；模板：`db/import-tmpl/item_db.yml`（兩邊常需同步改）
- 開頭只能 **單一 BOM**（`EF BB BF`）或無 BOM；雙重 BOM → 自訂道具全消失
- 禁止用 PowerShell `Copy-Item` 複製 yml；改用 `ReadAllBytes` + `WriteAllBytes`
- 無限道具用 `Type: Delayconsume`；交易限制 Flags 見 `新增道具.md`
- **會直接或間接給 P點的道具**（點數券、開出點數券的箱子、兌換材料）：間接給點者須加進 `src/map/atcommand.cpp` 的 `atcommand_nocash_itemlist[]` 並經同意重編（見 `gm-no-cash.mdc`）
- 生效：測服 `@reloaditemdb`；正式見 `prod-hot-reload.mdc`
- **Costume 服飾**：現況與可用清單見 `服飾系統.md`／`服飾.md`；匯入區塊 `BEGIN/END AutoImport RE Costumes`；發放只選確定可用 ID
