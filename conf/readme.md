# 匯入目錄

## 匯入目錄的用途是什麼？

`import/` 目錄提供了一種方式, 讓您可以在不需要修改主要 `/conf/` 和 `/db/` 檔案的情況下變更您的設定。

只要將您的自訂項目放入這兩個位置的 `import/` 目錄中, 您的核心檔案在更新伺服器時就不需要解決任何衝突。您儲存您的變更, 其餘的則隨 rAthena 一起更新。

## 這是如何運作的？

將「import」想像成「覆蓋」。只需將您變更過的設定或您要「覆蓋」的設定放入匯入檔案中。

例如, 在設定伺服器時, 總是有一些使用者想要變更的設定, 以便讓 rAthena 符合他們的需求。以下範例將向您展示如何正確使用 `/conf/import/` 目錄。（關於 `/db/import/` 的範例, 請參閱 [/db/readme.md](/db/readme.md)）

### 登入伺服器
---
我們想要使用 MD5 密碼並停用 `_m/f` 帳號建立方式。

#### /conf/import/login_conf.txt

	new_account: no
	use_MD5_passwords: yes


### 角色伺服器
---
我們想要將伺服器名稱變更為「Odin」。

#### /conf/import/char_conf.txt

	server_name: Odin


### 地圖伺服器
---
我們想要隱藏所有錯誤訊息並新增一些自訂地圖。

#### /conf/import/map_conf.txt

	//透過省略特定類型的訊息來使伺服器輸出更安靜:
	//16: 隱藏錯誤和 SQL 錯誤訊息。
	console_silent: 16
	map: 1@toy
	map: 1@valley
	map: shops


### 跨伺服器
---
我們想要使用 MySQL 資料表而不是 .txt 檔案。

#### /conf/import/inter_conf.txt

	use_sql_db: yes


### 日誌設定
---
我們想要記錄所有道具和所有聊天訊息。

#### /conf/import/log_conf.txt

	log_filter: 1
	// 記錄聊天（全域、密語、隊伍、公會、主頻道、氏族）（註記 3）
	// log_chat: 63 = 記錄所有內容
	log_chat: 63


### 戰鬥設定
---
我們想要變更各種機制的運作方式。任何在 `/conf/battle/` 目錄中設定的內容, 都會放入 `import/battle_conf.txt`。為了幫助您找出哪些設定來自哪裡, 通常建議將特定設定集合來源的檔案名稱加上註解。

#### /conf/import/battle_conf.txt

	// guild.conf
	guild_exp_limit: 90

	// items.conf
	vending_over_max: no
	vending_tax: 100
	weapon_produce_rate: 200
	potion_produce_rate: 200
	produce_item_name_input: 0x03

	// misc.conf
	duel_time_interval: 2
	at_mapflag: yes
	at_monsterignore: yes
	cashshop_show_points: yes
	hide_fav_sell: yes
	// 登入時是否顯示信箱狀態。
	// 預設值: 0
	// 0 = 否
	// 1 = 是
	// 2 = 是, 當有未讀郵件時
	mail_show_status: 2

	// monster.conf
	show_mob_info: 3

	// party.conf
	party_hp_mode: 1
	display_party_name: yes

	// pet.conf
	pet_rename: yes

	// player.conf
	max_aspd: 196
	max_third_aspd: 196
	max_extended_aspd: 196
	vip_disp_rate: no

	// status.conf
	debuff_on_logout: 3


我們無法過度強調這個系統對每個人的幫助有多大。如果使用者善用 `import/` 系統, 大多數的 git 衝突都會直接消失。
