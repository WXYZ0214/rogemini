# 匯入目錄

## 匯入目錄的用途是什麼？

`import/` 目錄提供了一種方式, 讓您可以在不需要修改主要 `/conf/` 和 `/db/` 檔案的情況下變更您的設定。

只要將您的自訂項目放入這兩個位置的 `import/` 目錄中, 您的核心檔案在更新伺服器時就不需要解決任何衝突。您儲存您的變更, 其餘的則隨 rAthena 一起更新。

## 這是如何運作的？

將「import」想像成「覆蓋」。只需將您變更過的設定或您要「覆蓋」的設定放入匯入檔案中。

例如, 在設定伺服器時, 總是有一些使用者想要變更的設定, 以便讓 rAthena 符合他們的需求。以下範例將向您展示如何正確使用 `/db/import/` 目錄。（關於 `/conf/import/` 的範例, 請參閱 [/conf/readme.md](/conf/readme.md)）

### 成就
---
我們想要新增自訂成就, 可以透過 NPC 腳本給予玩家, 另一個則可以給予 GM。

#### /db/import/achievement_db.yml

```yml
    - Id: 280000
      Group: None
      Name: Emperio
      Reward:
        TitleId: 1035
      Score: 50
    - Id: 280001
      Group: None
      Name: Staff
      Reward:
        TitleId: 1036
      Score: 50
```


### 副本
---
我們想要新增自訂的房屋副本。

#### /db/import/instance_db.yml

```yml
    - Id: 35
      Name: Home
      IdleTimeOut: 900
      Enter:
        Map: 1@home
        X: 24
        Y: 6
      AdditionalMaps:
        - Map: 2@home
        - Map: 3@home
```


### 魔物外觀
---
我們想要讓波利看起來像巴風特。

#### /db/import/mob_avail.yml

```yml
    - Mob: PORING
      Sprite: BAPHOMET
```


### 自訂地圖
---
我們想要新增自訂地圖。為此, 我們需要將地圖名稱加入 `import/map_index.txt`, 然後加入 `import/map_cache.dat` 檔案, 讓地圖伺服器載入。

#### /db/import/map_index.txt

```
    1@home	1250
    2@home
    3@home
    ev_has
    shops
    prt_pvp
```


### 道具交易限制
---
我們想要確保特定道具無法被交易、出售、丟棄、放入倉庫等。

#### /db/import/item_db.yml

```yml
    - Id: 34000 # Old Green Box
      Trade:
        NoDrop: true
        NoTrade: true
        TradePartner: true
        NoSell: true
        NoCart: true
        NoStorage: true
        NoGuildStorage: true
        NoMail: true
        NoAuction: true
    - Id: 34001 # House Keys
      Trade:
        NoDrop: true
        NoTrade: true
        TradePartner: true
        NoSell: true
        NoCart: true
        NoStorage: true
        NoGuildStorage: true
        NoMail: true
        NoAuction: true
    - Id: 34002 # Reputation Journal
      Trade:
        NoDrop: true
        NoTrade: true
        TradePartner: true
        NoSell: true
        NoCart: true
        NoStorage: true
        NoGuildStorage: true
        NoMail: true
        NoAuction: true
```


### 自訂任務
---
我們想要在 quest_db 中新增自訂任務。

#### /db/import/quest_db.yml

```yml
    - Id: 89001
      Title: "Reputation Quest"
    - Id: 89002
      Title: "Reputation Quest"
```



我們無法過度強調這個系統對每個人的幫助有多大。如果使用者善用 `import/` 系統, 大多數的 git 衝突都會直接消失。
