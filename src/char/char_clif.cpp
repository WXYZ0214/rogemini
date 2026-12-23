// Copyright (c) rAthena Dev Teams - Licensed under GNU GPL
// For more information, see LICENCE in the main folder

#include <custom/defines_pre.hpp>
#include "char_clif.hpp"

#include <cctype>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <unordered_map>
#include <vector>

#include <common/malloc.hpp>
#include <common/mapindex.hpp>
#include <common/mmo.hpp>
#include <common/random.hpp>
#include <common/showmsg.hpp>
#include <common/socket.hpp>
#include <common/sql.hpp>
#include <common/strlib.hpp>
#include <common/timer.hpp>
#include <common/utilities.hpp>
#include <common/utils.hpp>

#include "char.hpp"
#include "char_logif.hpp"
#include "char_mapif.hpp"
#include "inter.hpp"
#include "packets.hpp"

using namespace rathena;

std::vector<struct s_point_str> accessible_maps{
	s_point_str{ MAP_PRONTERA, 273, 354 },
	s_point_str{ MAP_GEFFEN, 120, 100 },
	s_point_str{ MAP_MORROC, 160, 94 },
	s_point_str{ MAP_ALBERTA, 116, 57 },
	s_point_str{ MAP_PAYON, 87, 117 },
	s_point_str{ MAP_IZLUDE, 94, 103 }
};

#if PACKETVER_SUPPORTS_PINCODE
bool pincode_allowed( char* pincode );
#endif

//------------------------------------------------
//附加系統
//------------------------------------------------
// reason 失敗原因
// 0: 成功
// 1: 失敗
void chclif_moveCharSlotReply( int fd, struct char_session_data* sd, unsigned short index, short reason ){
	WFIFOHEAD(fd,8);
	WFIFOW(fd,0) = HEADER_HC_ACK_CHANGE_CHARACTER_SLOT;
	WFIFOW(fd,2) = 8;
	WFIFOW(fd,4) = reason;
	WFIFOW(fd,6) = sd->char_moves[index];
	WFIFOSET(fd,8);
}

/*
 * 客戶端請求移動角色欄位
 */
int chclif_parse_moveCharSlot( int fd, struct char_session_data* sd){
	FIFOSD_CHECK(8);

	uint16 from, to;

	from = RFIFOW(fd,2);
	to = RFIFOW(fd,4);
	//Cnt = RFIFOW(fd,6); //剩餘可變更次數 (客戶端.. 我們不信任它)
	RFIFOSKIP(fd,8);

	// Bounds check
	if( from >= MAX_CHARS ){
		chclif_moveCharSlotReply( fd, sd, from, 1 );
		return 1;
	}

	// 是否變更過於頻繁或功能被停用?
	if( (charserv_config.charmove_config.char_move_enabled)==0
	|| ( (charserv_config.charmove_config.char_moves_unlimited)==0 && sd->char_moves[from] <= 0 ) ){
		chclif_moveCharSlotReply( fd, sd, from, 1 );
		return 1;
	}

	// 選擇的欄位上根本沒有角色?
	if( sd->found_char[from] <= 0 ){
		chclif_moveCharSlotReply( fd, sd, from, 1 );
		return 1;
	}

	// Bounds check
	if( to >= MAX_CHARS ){
		chclif_moveCharSlotReply( fd, sd, from, 1 );
		return 1;
	}

	// Check maximum allowed char slot for this account
	if( to >= sd->char_slots ){
		chclif_moveCharSlotReply( fd, sd, from, 1 );
		return 1;
	}

	if( sd->found_char[to] > 0 ){
		// 想移動到已被使用的位置
		if( charserv_config.charmove_config.char_movetoused ){ // TODO: 檢查目標角色是否正在刪除程序中
			// 管理員很友善, 採用三角交換
			if( SQL_ERROR == Sql_QueryStr(sql_handle, "START TRANSACTION")
				|| SQL_ERROR == Sql_Query(sql_handle, "UPDATE `%s` SET `char_num`='%d' WHERE `char_id` = '%d'",schema_config.char_db, to, sd->found_char[from] )
				|| SQL_ERROR == Sql_Query(sql_handle, "UPDATE `%s` SET `char_num`='%d' WHERE `char_id` = '%d'", schema_config.char_db, from, sd->found_char[to] )
				|| SQL_ERROR == Sql_QueryStr(sql_handle, "COMMIT")
				){
				chclif_moveCharSlotReply( fd, sd, from, 1 );
				Sql_ShowDebug(sql_handle);
				Sql_QueryStr(sql_handle,"ROLLBACK");
				return 1;
			}
		}else{
			// 管理員不允許這麼做
			chclif_moveCharSlotReply( fd, sd, from, 1 );
			return 1;
		}
	}else if( SQL_ERROR == Sql_Query(sql_handle, "UPDATE `%s` SET `char_num`='%d' WHERE `char_id`='%d'", schema_config.char_db, to, sd->found_char[from] ) ){
		Sql_ShowDebug(sql_handle);
		chclif_moveCharSlotReply( fd, sd, from, 1 );
		return 1;
	}

	if( (charserv_config.charmove_config.char_moves_unlimited)==0 ){
		sd->char_moves[from]--;
		Sql_Query(sql_handle, "UPDATE `%s` SET `moves`='%d' WHERE `char_id`='%d'", schema_config.char_db, sd->char_moves[from], sd->found_char[from] );
	}

	// 成功移動角色 - 通知客戶端
	chclif_moveCharSlotReply( fd, sd, from, 0 );
	chclif_mmo_char_send(fd, sd);
	return 1;
}

#if PACKETVER_SUPPORTS_PINCODE
/* pincode_sendstate 將 PIN 碼狀態傳送給客戶端
 * S 08b9 <seed>.L <aid>.L <state>.W (HC_SECOND_PASSWD_LOGIN)
 * state 狀態 :
 *   0 = 停用 / PIN 碼正確
 *   1 = 詢問 PIN 碼 - 客戶端送出 0x8b8
 *   2 = 建立新 PIN 碼 - 客戶端送出 0x8ba
 *   3 = 必須變更 PIN 碼 - 客戶端 0x8be
 *   4 = 建立新 PIN 碼 - 客戶端送出 0x8ba
 *   5 = 客戶端顯示 msgstr(1896)
 *   6 = 客戶端顯示 msgstr(1897) 無法使用您的 KSSN 號碼
 *   7 = 角色選擇視窗顯示按鈕 - 客戶端送出 0x8c5
 *   8 = PIN 碼不正確
*/
void chclif_pincode_sendstate( int fd, struct char_session_data* sd, enum pincode_state state ){
	WFIFOHEAD(fd, 12);
	WFIFOW(fd, 0) = 0x8b9;
	WFIFOL(fd, 2) = sd->pincode_seed = rnd() % 0xFFFF;
	WFIFOL(fd, 6) = sd->account_id;
	WFIFOW(fd,10) = state;
	WFIFOSET(fd,12);
}

/*
 * 客戶端剛從登入伺服器進入角色伺服器, 送出 PIN 碼確認請求
 */
int chclif_parse_reqpincode_window(int fd, struct char_session_data* sd){
	FIFOSD_CHECK(6);

	if( charserv_config.pincode_config.pincode_enabled && RFIFOL(fd,2) == sd->account_id ){
		if( strlen( sd->pincode ) <= 0 ){
			chclif_pincode_sendstate( fd, sd, PINCODE_NEW );
		}else{
			chclif_pincode_sendstate( fd, sd, PINCODE_ASK );
		}
	}
	RFIFOSKIP(fd,6);
	return 1;
}

/*
 * 客戶端已回應 PIN 碼詢問, 檢查回應是否有效
 */
int chclif_parse_pincode_check( int fd, struct char_session_data* sd ){
	FIFOSD_CHECK(10);

	char pin[PINCODE_LENGTH+1];

	if( charserv_config.pincode_config.pincode_enabled==0 || RFIFOL(fd,2) != sd->account_id ){
		set_eof( fd );
		return 1;
	}

	memset(pin,0,PINCODE_LENGTH+1);
	strncpy((char*)pin, RFIFOCP(fd, 6), PINCODE_LENGTH);
	RFIFOSKIP(fd,10);

	if( !char_pincode_decrypt( sd->pincode_seed, pin ) ){
		set_eof( fd );
		return 1;
	}

	if( char_pincode_compare( fd, sd, pin ) ){
		chclif_pincode_sendstate( fd, sd, PINCODE_PASSED );
	}
	return 1;
}

/*
 * 輔助函式: 檢查新 PIN 碼是否包含非法字元或組合
 */
bool pincode_allowed( char* pincode ){
	int i;
	char c, n, compare[PINCODE_LENGTH+1];

	memset( compare, 0, PINCODE_LENGTH+1);

	// 基本檢查, 防止機器人送出錯誤資料
	for( i = 0; i < PINCODE_LENGTH; i++ ){
		c = pincode[i];

		if( c < '0' || c > '9' ){
			return false;
		}
	}

	// 是否禁止全部使用相同字元?
	if( !charserv_config.pincode_config.pincode_allow_repeated ){
		c = pincode[0];

		// 檢查第一個字元是否等同於其餘輸入
		for( i = 0; i < PINCODE_LENGTH; i++ ){
			compare[i] = c;
		}

		if( strncmp( pincode, compare, PINCODE_LENGTH + 1 ) == 0 ){
			return false;
		}
	}

	// 是否禁止使用連續數字組合?
	if( !charserv_config.pincode_config.pincode_allow_sequential ){
		c = pincode[0];

		// 檢查是否為遞增序列
		for( i = 0; i < PINCODE_LENGTH; i++ ){
			n = c + i;

			if( n > '9' ){
				compare[i] = '0' + ( n - '9' ) - 1;
			}else{
				compare[i] = n;
			}
		}

		if( strncmp( pincode, compare, PINCODE_LENGTH + 1 ) == 0 ){
			return false;
		}

		// 檢查是否為遞減序列
		for( i = 0; i < PINCODE_LENGTH; i++ ){
			n = c - i;

			if( n < '0' ){
				compare[i] = '9' - ( '0' - n ) + 1;
			}else{
				compare[i] = n;
			}
		}

		if( strncmp( pincode, compare, PINCODE_LENGTH + 1 ) == 0 ){
			return false;
		}
	}

	return true;
}

/*
 * 客戶端請求變更 PIN 碼
 */
int chclif_parse_pincode_change( int fd, struct char_session_data* sd ){
	FIFOSD_CHECK(14);

	if( charserv_config.pincode_config.pincode_enabled==0 || RFIFOL(fd,2) != sd->account_id ){
		set_eof( fd );
		return 1;
	}
	else {
		char oldpin[PINCODE_LENGTH+1];
		char newpin[PINCODE_LENGTH+1];
		
		memset(oldpin,0,PINCODE_LENGTH+1);
		memset(newpin,0,PINCODE_LENGTH+1);
		strncpy(oldpin, RFIFOCP(fd,6), PINCODE_LENGTH);
		strncpy(newpin, RFIFOCP(fd,10), PINCODE_LENGTH);
		RFIFOSKIP(fd,14);
		
		if( !char_pincode_decrypt( sd->pincode_seed, oldpin ) || !char_pincode_decrypt( sd->pincode_seed, newpin ) ){
			set_eof( fd );
			return 1;
		}

		if( !char_pincode_compare( fd, sd, oldpin ) )
			return 1;

		if( pincode_allowed(newpin) ){
			chlogif_pincode_notifyLoginPinUpdate( sd->account_id, newpin );
			strncpy(sd->pincode, newpin, sizeof(newpin));
			ShowInfo("Pincode changed for AID: %d\n", sd->account_id);
		
			chclif_pincode_sendstate( fd, sd, PINCODE_PASSED );
		}else{
			chclif_pincode_sendstate( fd, sd, PINCODE_ILLEGAL );
		}
	}
	return 1;
}

/*
 * 啟用 PIN 系統並設定首次 PIN 碼
 */
int chclif_parse_pincode_setnew( int fd, struct char_session_data* sd ){
	FIFOSD_CHECK(10);

	if( charserv_config.pincode_config.pincode_enabled==0 || RFIFOL(fd,2) != sd->account_id ){
		set_eof( fd );
		return 1;
	}
	else if( strnlen( sd->pincode, PINCODE_LENGTH ) > 0 ){
		set_eof( fd );
		return 1;
	}
	else {
		char newpin[PINCODE_LENGTH+1];
		memset(newpin,0,PINCODE_LENGTH+1);
		strncpy( newpin, RFIFOCP(fd,6), PINCODE_LENGTH );
		RFIFOSKIP(fd,10);

		if( !char_pincode_decrypt( sd->pincode_seed, newpin ) ){
			set_eof( fd );
			return 1;
		}

		if( pincode_allowed(newpin) ){
			chlogif_pincode_notifyLoginPinUpdate( sd->account_id, newpin );
			strncpy( sd->pincode, newpin, sizeof( newpin ) );

			chclif_pincode_sendstate( fd, sd, PINCODE_PASSED );	
		}else{
			chclif_pincode_sendstate( fd, sd, PINCODE_ILLEGAL );
		}
	}
	return 1;
}
#endif

//----------------------------------------
// 告訴客戶端共有幾頁, kRO 送出 17 (Yommy)
//----------------------------------------
void chclif_charlist_notify( int fd, struct char_session_data* sd ){
// 2015 年 10 月之後的 RE 客戶端需要此封包
#if defined(PACKETVER_RE) && PACKETVER >= 20151001 && PACKETVER < 20180103
	WFIFOHEAD(fd, 10);
	WFIFOW(fd, 0) = 0x9a0;
	// 要請求的頁數 / 一次全部送出, 直到 mmo_chars_fromsql 能夠分批處理
#ifdef CUSTOM_AP_FIELD
	// 2025+ 客戶端使用單一滾動列表, 不需要分頁
	WFIFOL(fd, 2) = 1;
#else
	WFIFOL(fd, 2) = (sd->char_slots>3)?sd->char_slots/3:1; //int TotalCnt (要載入的頁數)
#endif
	WFIFOL(fd, 6) = sd->char_slots;
	WFIFOSET(fd,10);
#else
	WFIFOHEAD(fd, 6);
	WFIFOW(fd, 0) = 0x9a0;
	// 要請求的頁數 / 一次全部送出, 直到 mmo_chars_fromsql 能夠分批處理
#ifdef CUSTOM_AP_FIELD
	// 2025+ 客戶端使用單一滾動列表, 不需要分頁
	WFIFOL(fd, 2) = 1;
#else
	WFIFOL(fd, 2) = (sd->char_slots>3)?sd->char_slots/3:1; //int TotalCnt (要載入的頁數)
#endif
	WFIFOSET(fd,6);
#endif
}

//----------------------------------------
// 將角色資料傳送給玩家的函式
//----------------------------------------
int chclif_mmo_send006b(int fd, struct char_session_data* sd){
	int j, offset;

#if PACKETVER >= 20100413
	offset = 3;
#else
	offset = 0;
#endif

	if (charserv_config.save_log)
		ShowInfo("Loading Char Data (" CL_BOLD "%d" CL_RESET ")\n",sd->account_id);

	j = 24 + offset; // 位移量
	WFIFOHEAD(fd,j + MAX_CHARS*MAX_CHAR_BUF);
	WFIFOW(fd,0) = 0x6b;
#if PACKETVER >= 20100413
		WFIFOB(fd,4) = MAX_CHARS; // 最大欄位數
		WFIFOB(fd,5) = MIN_CHARS; // 可用欄位數 (PremiumStartSlot)
		WFIFOB(fd,6) = MIN_CHARS+sd->chars_vip; // VIP 欄位數 (超過 sd->char_slots 但仍在 MAX_CHARS 內的現存角色會顯示紅色「Premium Service」)
#endif
	memset(WFIFOP(fd,4 + offset), 0, 20); // 未知位元組
#if PACKETVER_RE_NUM >= 20211103
	// 2025+ 客戶端: 0x006b 只送 header (27 bytes), 角色資料由 0x0b72 送出
	WFIFOW(fd,2) = j;
	WFIFOSET(fd,j);
#else
	j+=char_mmo_chars_fromsql(sd, WFIFOP(fd,j), nullptr, false);
	WFIFOW(fd,2) = j; // 封包長度
	WFIFOSET(fd,j);
#endif

	return 0;
}

//----------------------------------------
// 通知客戶端角色選擇視窗資料 [Ind]
//----------------------------------------
void chclif_mmo_send082d(int fd, struct char_session_data* sd) {
	if (charserv_config.save_log)
		ShowInfo("Loading Char Data (" CL_BOLD "%d" CL_RESET ")\n",sd->account_id);
	WFIFOHEAD(fd,29);
	WFIFOW(fd,0) = 0x82d;
	WFIFOW(fd,2) = 29;
	WFIFOB(fd,4) = MIN_CHARS; // 一般欄位
	WFIFOB(fd,5) = sd->chars_vip; // VIP 欄位
	WFIFOB(fd,6) = sd->chars_billing; // 計費欄位
	WFIFOB(fd,7) = sd->char_slots; // 可建立欄位
	WFIFOB(fd,8) = MAX_CHARS; // 有效欄位
	memset(WFIFOP(fd,9), 0, 20); // 未使用位元組
	WFIFOSET(fd,29);
}

void chclif_mmo_send099d(int fd, struct char_session_data *sd) {
	uint8 count = 0;

	WFIFOHEAD(fd,4 + (MAX_CHARS*MAX_CHAR_BUF));
	WFIFOW(fd,0) = HEADER_HC_ACK_CHARINFO_PER_PAGE;
	WFIFOW(fd,2) = char_mmo_chars_fromsql(sd, WFIFOP(fd,4), &count, true) + 4;
	WFIFOSET(fd,WFIFOW(fd,2));

	// 這是 Gravity 想出的特殊設計
	// 客戶端只有在 count != 3 時才會觸發結束化程式碼
	if( count == 3 ){
		WFIFOHEAD(fd,4);
		WFIFOW(fd,0) = HEADER_HC_ACK_CHARINFO_PER_PAGE;
		WFIFOW(fd,2) = 4;
		WFIFOSET(fd,4);
	}
}


/*
 * 依照客戶端版本選擇要送出哪一種角色清單格式的函式
 */
void chclif_mmo_char_send(int fd, struct char_session_data* sd){
#if PACKETVER >= 20130000
	chclif_mmo_send082d(fd, sd);
	chclif_mmo_send006b(fd, sd);
	chclif_charlist_notify(fd, sd);
#else
	chclif_mmo_send006b(fd,sd);
	//@FIXME kRO 封包擷取中沒有顯示 6b 的傳送
#endif

#if PACKETVER >= 20060819
 	chclif_block_character(fd,sd);
#endif
}

/*
 * 傳送認證結果給客戶端
 * <result>.B ()
 * result 結果 :
 *  1 : 伺服器關閉
 *  2 : 已有人使用此帳號登入
 *  8 : 已在線上
 */
void chclif_send_auth_result(int fd,char result){
	WFIFOHEAD(fd,3);
	WFIFOW(fd,0) = 0x81;
	WFIFOB(fd,2) = result;
	WFIFOSET(fd,3);
}

/// @param result 結果
/// 0 (0x718): 發生未知錯誤
/// 1: 無 / 成功
/// 3 (0x719): 發生資料庫錯誤
/// 4 (0x71a): 刪除角色前必須先退出公會
/// 5 (0x71b): 刪除角色前必須先退出隊伍
/// Any (0x718): 發生未知錯誤
/// HC: <0828>.W <char id>.L <Msg:0-5>.L <deleteDate>.L
void chclif_char_delete2_ack(int fd, uint32 char_id, uint32 result, time_t delete_date) {
	WFIFOHEAD(fd,14);
	WFIFOW(fd,0) = 0x828;
	WFIFOL(fd,2) = char_id;
	WFIFOL(fd,6) = result;
#if PACKETVER_CHAR_DELETEDATE
	WFIFOL(fd,10) = TOL(delete_date-time(nullptr));
#else
	WFIFOL(fd,10) = TOL(delete_date);
#endif
	WFIFOSET(fd,14);
}

/// @param result 結果
/// 0 (0x718): 發生未知錯誤
/// 1: 無 / 成功
/// 2 (0x71c): 因系統設定而無法刪除
/// 3 (0x719): 發生資料庫錯誤
/// 4 (0x71d): 尚未到可刪除時間
/// 5 (0x71e): 出生日期不符
/// 6 名字不符
/// 7 因輸入的電子郵件地址不正確而刪除角色失敗
/// Any (0x718): 發生未知錯誤
/// HC: <082a>.W <char id>.L <Msg>.L
void chclif_char_delete2_accept_ack(int fd, uint32 char_id, uint32 result) {
#if PACKETVER >= 20130000
	if(result == 1 ){
		chclif_mmo_char_send(fd, (char_session_data*)session[fd]->session_data);
	}
#endif

	WFIFOHEAD(fd,10);
	WFIFOW(fd,0) = 0x82a;
	WFIFOL(fd,2) = char_id;
	WFIFOL(fd,6) = result;
	WFIFOSET(fd,10);
}

/// @param result 結果
/// 1 (0x718): 無 / 成功 (若 char id 不在刪除程序中): 發生未知錯誤
/// 2 (0x719): 發生資料庫錯誤
/// Any (0x718): 發生未知錯誤
/// HC: <082c>.W <char id>.L <Msg:1-2>.L
void chclif_char_delete2_cancel_ack(int fd, uint32 char_id, uint32 result) {
	WFIFOHEAD(fd,10);
	WFIFOW(fd,0) = 0x82c;
	WFIFOL(fd,2) = char_id;
	WFIFOL(fd,6) = result;
	WFIFOSET(fd,10);
}

// CH: <0827>.W <char id>.L
int chclif_parse_char_delete2_req(int fd, struct char_session_data* sd) {
	FIFOSD_CHECK(6)
	{
		uint32 char_id, i, guild_id, party_id;
		char* data;
		time_t delete_date;

		char_id = RFIFOL(fd,2);
		RFIFOSKIP(fd,6);

		ARR_FIND( 0, MAX_CHARS, i, sd->found_char[i] == char_id );
		if( i == MAX_CHARS )
		{// 找不到角色
			chclif_char_delete2_ack(fd, char_id, 3, 0);
			return 1;
		}

		if( SQL_SUCCESS != Sql_Query(sql_handle, "SELECT `delete_date`,`party_id`,`guild_id` FROM `%s` WHERE `char_id`='%d'", schema_config.char_db, char_id) || SQL_SUCCESS != Sql_NextRow(sql_handle) )
		{
			Sql_ShowDebug(sql_handle);
			chclif_char_delete2_ack(fd, char_id, 3, 0);
			return 1;
		}

		Sql_GetData(sql_handle, 0, &data, nullptr); delete_date = strtoul(data, nullptr, 10);
		Sql_GetData(sql_handle, 1, &data, nullptr); party_id    = strtoul(data, nullptr, 10);
		Sql_GetData(sql_handle, 2, &data, nullptr); guild_id    = strtoul(data, nullptr, 10);

		if( delete_date ) {// 角色已排入刪除佇列
			chclif_char_delete2_ack(fd, char_id, 0, 0);
			return 1;
		}

		if (charserv_config.char_config.char_del_restriction&CHAR_DEL_RESTRICT_GUILD && guild_id) // 角色在公會中
		{
			chclif_char_delete2_ack(fd, char_id, 4, 0);
			return 1;
		}

		if (charserv_config.char_config.char_del_restriction&CHAR_DEL_RESTRICT_PARTY && party_id) // 角色在隊伍中
		{
			chclif_char_delete2_ack(fd, char_id, 5, 0);
			return 1;
		}

		// 成功
		delete_date = time(nullptr)+(charserv_config.char_config.char_del_delay);

		if( SQL_SUCCESS != Sql_Query(sql_handle, "UPDATE `%s` SET `delete_date`='%lu' WHERE `char_id`='%d'", schema_config.char_db, (unsigned long)delete_date, char_id) )
		{
			Sql_ShowDebug(sql_handle);
			chclif_char_delete2_ack(fd, char_id, 3, 0);
			return 1;
		}

		chclif_char_delete2_ack(fd, char_id, 1, delete_date);
	}
	return 1;
}

/**
 * 檢查角色刪除碼
 * @param sd
 * @param delcode 電子郵件或出生日期
 * @param flag 刪除旗標
 * @return true:成功, false:失敗
 **/
bool chclif_delchar_check(struct char_session_data *sd, char *delcode, uint8 flag) {
	// 電子郵件檢查
	if (flag&CHAR_DEL_EMAIL && (
			!stricmp(delcode, sd->email) || //電子郵件不符或
			(
				!stricmp("a@a.com", sd->email) && //是預設電子郵件且
				!strcmp("", delcode) //使用者送出空電子郵件
			))) {
			ShowInfo("" CL_RED "Char Deleted" CL_RESET " " CL_GREEN "(E-Mail)" CL_RESET ".\n");
			return true;
	}
	// 出生日期 (YYMMDD)
	if (flag&CHAR_DEL_BIRTHDATE && (
		!strcmp(sd->birthdate+2, delcode) || // +2 跳過世紀部分
		(
			!strcmp("",sd->birthdate) && // 是預設出生日期且
			!strcmp("",delcode) // 使用者送出空出生日期
		))) {
		ShowInfo("" CL_RED "Char Deleted" CL_RESET " " CL_GREEN "(Birthdate)" CL_RESET ".\n");
		return true;
	}
	return false;
}

// CH: <0829>.W <char id>.L <birth date:YYMMDD>.6B
int chclif_parse_char_delete2_accept(int fd, struct char_session_data* sd) {
	FIFOSD_CHECK(12)
	{
		char birthdate[8+1];
		uint32 char_id;
		char_id = RFIFOL(fd,2);

		ShowInfo(CL_RED "Request Char Deletion: " CL_GREEN "%d (%d)" CL_RESET "\n", sd->account_id, char_id);

		// 組成 "YY-MM-DD" 字串
		birthdate[0] = RFIFOB(fd,6);
		birthdate[1] = RFIFOB(fd,7);
		birthdate[2] = '-';
		birthdate[3] = RFIFOB(fd,8);
		birthdate[4] = RFIFOB(fd,9);
		birthdate[5] = '-';
		birthdate[6] = RFIFOB(fd,10);
		birthdate[7] = RFIFOB(fd,11);
		birthdate[8] = 0;
		RFIFOSKIP(fd,12);

		// 只檢查出生日期
		if (!chclif_delchar_check(sd, birthdate, CHAR_DEL_BIRTHDATE)) {
			chclif_char_delete2_accept_ack(fd, char_id, 5);
			return 1;
		}

		switch( char_delete(sd,char_id) ){
			// 成功
			case CHAR_DELETE_OK:
				chclif_char_delete2_accept_ack(fd, char_id, 1);
				break;
			// 資料庫錯誤
			case CHAR_DELETE_DATABASE:
			// 找不到角色
			case CHAR_DELETE_NOTFOUND:
				chclif_char_delete2_accept_ack(fd, char_id, 3);
				break;
			// 在隊伍中
			case CHAR_DELETE_PARTY:
			// 在公會中
			case CHAR_DELETE_GUILD:
			// 角色等級設定限制
			case CHAR_DELETE_BASELEVEL:
				chclif_char_delete2_accept_ack(fd, char_id, 2);
				break;
			// 未排入佇列或延遲時間尚未到
			case CHAR_DELETE_TIME:
				chclif_char_delete2_accept_ack(fd, char_id, 4);
				break;
		}
	}
	return 1;
}

// CH: <082b>.W <char id>.L
int chclif_parse_char_delete2_cancel(int fd, struct char_session_data* sd) {
	FIFOSD_CHECK(6);

	uint32 char_id, i;

	char_id = RFIFOL(fd,2);
	RFIFOSKIP(fd,6);

	ARR_FIND( 0, MAX_CHARS, i, sd->found_char[i] == char_id );
	if( i == MAX_CHARS )
	{// 找不到角色
		chclif_char_delete2_cancel_ack(fd, char_id, 2);
		return 1;
	}

	// 無需檢查角色是否已排入刪除佇列,
	// 因為客戶端在未排入時會自行顯示錯誤訊息
	// (@see char_delete2_cancel_ack)
	if( SQL_SUCCESS != Sql_Query(sql_handle, "UPDATE `%s` SET `delete_date`='0' WHERE `char_id`='%d'", schema_config.char_db, char_id) )
	{
		Sql_ShowDebug(sql_handle);
		chclif_char_delete2_cancel_ack(fd, char_id, 2);
		return 1;
	}

	chclif_char_delete2_cancel_ack(fd, char_id, 1);
	return 1;
}

/*
 * 將新的地圖伺服器註冊到角色伺服器
 * 角色伺服器最多可處理 MAX_SERVERS 個地圖伺服器
 */
int chclif_parse_maplogin(int fd){
	if (RFIFOREST(fd) < 60)
		return 0;
	else {
		int i;
		char* l_user = RFIFOCP(fd,2);
		char* l_pass = RFIFOCP(fd,26);
		l_user[23] = '\0';
		l_pass[23] = '\0';
		ARR_FIND( 0, ARRAYLENGTH(map_server), i, map_server[i].fd <= 0 );
		if( !global_core->is_running() ||
			i == ARRAYLENGTH(map_server) ||
			strcmp(l_user, charserv_config.userid) != 0 ||
			strcmp(l_pass, charserv_config.passwd) != 0 )
		{
			chmapif_connectack(fd, 3); //失敗
		} else {
			chmapif_connectack(fd, 0); //成功

			map_server[i].fd = fd;
			map_server[i].ip = ntohl(RFIFOL(fd,54));
			map_server[i].port = ntohs(RFIFOW(fd,58));
			map_server[i].users = 0;
			map_server[i].maps = {};
			session[fd]->func_parse = chmapif_parse;
			session[fd]->flag.server = 1;
			realloc_fifo(fd, FIFOSIZE_SERVERLINK, FIFOSIZE_SERVERLINK);
			chmapif_init(fd);
		}
		RFIFOSKIP(fd,60);
	}
	return 0;
}

// 0065 <account id>.L <login id1>.L <login id2>.L <???>.W <sex>.B
int chclif_parse_reqtoconnect(int fd, struct char_session_data* sd,uint32 ipl){
	if( RFIFOREST(fd) < 17 ) // 連線請求
		return 0;
	else {
		uint32 account_id = RFIFOL(fd,2);
		uint32 login_id1 = RFIFOL(fd,6);
		uint32 login_id2 = RFIFOL(fd,10);
		int sex = RFIFOB(fd,16);
		RFIFOSKIP(fd,17);

		ShowInfo("request connect - account_id:%d/login_id1:%d/login_id2:%d\n", account_id, login_id1, login_id2);

		if (sd) {
			//又收到已認證帳號的認證封包?? 捨棄它
			//TODO: 也許將此記錄為駭客嘗試?
			//TODO: 並且也許回傳一個回應?
			ShowInfo("Already registered break\n");
			return 1;
		}

		CREATE(session[fd]->session_data, struct char_session_data, 1);
		sd = (struct char_session_data*)session[fd]->session_data;
		sd->account_id = account_id;
		sd->login_id1 = login_id1;
		sd->login_id2 = login_id2;
		sd->sex = sex;
		sd->auth = false; // 尚未認證

		// 回傳 account_id
		WFIFOHEAD(fd,4);
		WFIFOL(fd,0) = account_id;
		WFIFOSET(fd,4);

		if( !global_core->is_running() ){
			chclif_reject(fd, 0); // 被伺服器拒絕
			return 1;
		}

		// 搜尋認證資料
		std::shared_ptr<struct auth_node> node = util::umap_find( char_get_authdb(), account_id);

		if( node != nullptr &&
			node->account_id == account_id &&
			node->login_id1  == login_id1 &&
			node->login_id2  == login_id2 /*&&
			node->ip         == ipl*/ )
		{// 找到認證資料 (來自地圖伺服器)
#ifdef Pandas_Extract_SSOPacket_MacAddress
			// 將 auth_db 中的 node 記錄的 mac 與 lan 位址存入 session 中
			// 因為很快這裡的 node 就要從 auth_db 中被移除
			// 注意: 此處的 fd 是指玩家客戶端的連線序號 (而不是地圖伺服器的)
			safestrncpy(session[fd]->mac_address, node->mac_address, MACADDRESS_LENGTH);
			safestrncpy(session[fd]->lan_address, node->lan_address, IP4ADDRESS_LENGTH);
#endif // Pandas_Extract_SSOPacket_MacAddress
			char_get_authdb().erase(account_id);
			char_auth_ok(fd, sd);
		}
		else
		{// 找不到認證資料 (來自登入伺服器)
			if (session_isValid(login_fd)) { // 若無登入伺服器則不送出請求
				WFIFOHEAD(login_fd,23);
				WFIFOW(login_fd,0) = 0x2712; // 要求登入伺服器認證帳號
				WFIFOL(login_fd,2) = sd->account_id;
				WFIFOL(login_fd,6) = sd->login_id1;
				WFIFOL(login_fd,10) = sd->login_id2;
				WFIFOB(login_fd,14) = sd->sex;
				WFIFOL(login_fd,15) = htonl(ipl);
				WFIFOL(login_fd,19) = fd;
				WFIFOSET(login_fd,23);
			} else { // 若無登入伺服器, 必須拒絕連線
				chclif_reject(fd, 0); // 被伺服器拒絕
			}
		}
	}
	return 1;
}

//struct PACKET_CH_CHARLIST_REQ { 0x0 short PacketType} (結構定義註解)
int chclif_parse_req_charlist(int fd, struct char_session_data* sd){
	FIFOSD_CHECK(2);
	RFIFOSKIP(fd,2);
	chclif_mmo_send099d(fd,sd);
	return 1;
}

//將玩家送往地圖伺服器
void chclif_send_map_data( int fd, std::shared_ptr<struct mmo_charstatus> cd, uint32 ipl, int map_server_index ){
#if PACKETVER >= 20170315
	int cmd = 0xAC5;
	int size = 156;
#else
	int cmd = 0x71;
	int size = 28;
#endif

	WFIFOHEAD(fd,size);
	WFIFOW(fd,0) = cmd;
	WFIFOL(fd,2) = cd->char_id;
	mapindex_getmapname_ext( cd->last_point.map, WFIFOCP( fd, 6 ) );
	uint32 subnet_map_ip = char_lan_subnetcheck(ipl); // 進階子網檢查 [LuzZza]
	WFIFOL(fd,22) = htonl((subnet_map_ip) ? subnet_map_ip : map_server[map_server_index].ip);
#ifdef Pandas_InterConfig_HideServerIpAddress
	if (pandas_inter_hide_server_ipaddress) {
		// 若希望不主動回傳伺服器的 IP 位址, 則將此處的地圖伺服器 IP 重設為 0
		WFIFOL(fd,22) = 0;
	}
#endif // Pandas_InterConfig_HideServerIpAddress
	WFIFOW(fd,26) = ntows(htons(map_server[map_server_index].port)); // [!] 此處為 LE 位元組順序 [!]
#if PACKETVER >= 20170315
	memset(WFIFOP(fd, 28), 0, 128); // 未知欄位
#endif
#ifndef Pandas_UserExperience_Debug_Hide_SubnetInfo
#ifdef DEBUG
	ShowDebug("Sending the client (%d %d.%d.%d.%d) to map-server with ip %d.%d.%d.%d and port %hu\n",
			  cd->account_id, CONVIP(ipl), CONVIP((subnet_map_ip) ? subnet_map_ip : map_server[map_server_index].ip),
			  map_server[map_server_index].port);
#endif
#endif // Pandas_UserExperience_Debug_Hide_SubnetInfo
	WFIFOSET(fd,size);
}

int chclif_parse_select_accessible_map( int fd, struct char_session_data* sd, uint32 ipl ){
#if PACKETVER >= 20100714
	struct PACKET_CH_SELECT_ACCESSIBLE_MAPNAME p;

	FIFOSD_CHECK( sizeof( p ) );

	memcpy( &p, RFIFOP( fd, 0 ), sizeof( p ) );

	RFIFOSKIP( fd, sizeof( p ) );

	if( p.slot < 0 || p.slot >= MAX_CHARS ){
		chclif_reject( fd, 0 ); // 被伺服器拒絕
		return 1;
	}

	// 選角時送出的「含原地上線」清單：只接受同一個 slot 的回覆，且只用一次
	bool selmap_with_last = false;
	uint32 selmap_char_id = sd->selmap_char_id;

	if( selmap_char_id != 0 ){
		sd->selmap_char_id = 0;

		if( !charserv_config.select_map_on_charselect || sd->selmap_slot != p.slot ){
			chclif_reject( fd, 0 ); // 被伺服器拒絕
			return 1;
		}

		selmap_with_last = true;
	}

	char* data;

	// 檢查角色是否存在且未排入刪除程序
	if( SQL_SUCCESS != Sql_Query( sql_handle, "SELECT `char_id` FROM `%s` WHERE `account_id`='%d' AND `char_num`='%d' AND `delete_date` = 0", schema_config.char_db, sd->account_id, p.slot )
		|| SQL_SUCCESS != Sql_NextRow( sql_handle )
		|| SQL_SUCCESS != Sql_GetData( sql_handle, 0, &data, nullptr ) ){
		// 找不到?? 可能是偽造封包
		Sql_ShowDebug( sql_handle );
		Sql_FreeResult( sql_handle );
		chclif_reject( fd, 0 ); // 被伺服器拒絕
		return 1;
	}

	uint32 char_id = atoi( data );
	Sql_FreeResult( sql_handle );

	if( selmap_with_last && char_id != selmap_char_id ){
		chclif_reject( fd, 0 ); // 被伺服器拒絕
		return 1;
	}

	// 防止在取回公會綁定道具時選擇角色
	if( sd->flag&1 ){
		chclif_reject( fd, 0 ); // 被伺服器拒絕
		return 1;
	}

	/* 客戶端在被封鎖時不會讓流程走到這裡, 因此為偽造封包 */
	if( sd->found_char[p.slot] == char_id && sd->unban_time[p.slot] > time(nullptr) ) {
		chclif_reject( fd, 0 ); // 被伺服器拒絕
		return 1;
	}

	/* 在載入角色資料前先將角色設為上線, 讓第三方應用程式意識到 SQL 資料不可靠 */
	char_set_char_online( -2, char_id, sd->account_id );

	struct mmo_charstatus char_dat;

	if( !char_mmo_char_fromsql( char_id, &char_dat, true ) ) {
		/* 失敗? 設回離線 */
		char_set_char_offline( char_id, sd->account_id );
		/* 載入失敗, 拒絕! */
		chclif_reject( fd, 0 ); /* 跳出此流程 */
		return 1;
	}

	// 必須切換到 DB 實例, 否則資料不會傳播 [Kevin]
	std::shared_ptr<struct mmo_charstatus> cd = util::umap_find( char_get_chardb(), char_id );

	if( charserv_config.log_char ){
		char esc_name[NAME_LENGTH*2+1];

		Sql_EscapeStringLen( sql_handle, esc_name, char_dat.name, strnlen( char_dat.name, NAME_LENGTH ) );

		if( SQL_ERROR == Sql_Query( sql_handle, "INSERT INTO `%s`(`time`, `account_id`,`char_num`,`name`) VALUES (NOW(), '%d', '%d', '%s')", schema_config.charlog_db, sd->account_id, p.slot, esc_name ) ){
			Sql_ShowDebug( sql_handle );
		}
	}

	ShowInfo( "Selected char: (Account %d: %d - %s)\n", sd->account_id, p.slot, char_dat.name );

	int32 mapserver;

	// 第 0 項＝原地上線：last_point 不變
	if( !selmap_with_last || p.mapnumber != 0 ){
		if( !selmap_with_last ){
			// 檢查玩家上次所在位置是否真的沒有對應的地圖伺服器
			mapserver = char_search_mapserver( cd->last_point.map, -1, -1 );

			// 並非不可用的地圖
			if( mapserver >= 0 ){
				chclif_reject( fd, 0 ); // 被伺服器拒絕
				return 1;
			}
		}

		int map_index = p.mapnumber - ( selmap_with_last ? 1 : 0 );

		if( map_index < 0 || static_cast<size_t>( map_index ) >= accessible_maps.size() ){
			chclif_reject( fd, 0 ); // 被伺服器拒絕
			return 1;
		}

		s_point_str& accessible_map = accessible_maps[map_index];

		safestrncpy( cd->last_point.map, accessible_map.map, sizeof( cd->last_point.map ) );
		cd->last_point.x = accessible_map.x;
		cd->last_point.y = accessible_map.y;

		// 改去城市就不再嘗試回到副本
		if( selmap_with_last ){
			cd->last_point_instanceid = 0;
		}
	}

	mapserver = char_search_mapserver( cd->last_point.map, -1, -1 );

	// 找不到可用地圖的地圖伺服器
	if( mapserver < 0 ){
		chclif_reject( fd, 0 ); // 被伺服器拒絕
		return 1;
	}

	int map_fd;

	// 送出 NEW 認證封包 [Kevin]
	// FIXME: 這個情況真的可能發生嗎? [ultramage]
	if( ( map_fd = map_server[mapserver].fd ) < 1 || session[map_fd] == nullptr ){
		ShowError( "parse_char: Attempting to write to invalid session %d! Map Server #%d disconnected.\n", map_fd, mapserver );
		map_server[mapserver] = {};
		map_server[mapserver].fd = -1;
		chclif_send_auth_result( fd, 1 ); // 送出伺服器關閉
		return 1;
	}

	chclif_send_map_data( fd, cd, ipl, mapserver );

	// 建立暫時的認證項目
	std::shared_ptr<struct auth_node> node = std::make_shared<struct auth_node>();

	node->account_id = sd->account_id;
	node->char_id = cd->char_id;
	node->login_id1 = sd->login_id1;
	node->login_id2 = sd->login_id2;
	node->sex = sd->sex;
	node->expiration_time = sd->expiration_time;
	node->group_id = sd->group_id;
	node->ip = ipl;

	char_get_authdb()[node->account_id] = node;

	return 1;
#else
	return 0;
#endif
}

// last_point 非 nullptr 時，清單第 0 項為角色上次位置（原地上線），其後才是 accessible_maps
void chclif_accessible_maps( int fd, struct s_point_str* last_point = nullptr ){
#if PACKETVER >= 20100714
	struct PACKET_HC_NOTIFY_ACCESSIBLE_MAPNAME* p = (struct PACKET_HC_NOTIFY_ACCESSIBLE_MAPNAME*)packet_buffer;

	p->packetType = HEADER_HC_NOTIFY_ACCESSIBLE_MAPNAME;
	p->packetLength = sizeof( *p );

	int count = 0;
	if( last_point != nullptr ){
		p->maps[count].status = ( char_search_mapserver( last_point->map, -1, -1 ) < 0 ) ? 1 : 0;
		mapindex_getmapname_ext( last_point->map, p->maps[count].map );
		p->packetLength += sizeof( p->maps[0] );
		count++;
	}
	for( s_point_str& accessible_map : accessible_maps ){
		int32 mapserver = char_search_mapserver( accessible_map.map, -1, -1 );

		if( mapserver < 0 ){
			p->maps[count].status = 1;
		}else{
			p->maps[count].status = 0;
		}
		
		mapindex_getmapname_ext( accessible_map.map, p->maps[count].map );

		p->packetLength += sizeof( p->maps[0] );
		count++;
	}

	WFIFOHEAD( fd, p->packetLength );
	memcpy( WFIFOP( fd, 0 ), p, p->packetLength );
	WFIFOSET( fd, p->packetLength );
#else
	chclif_send_auth_result( fd, 1 ); // 01 = 伺服器關閉
#endif
}

int chclif_parse_charselect(int fd, struct char_session_data* sd,uint32 ipl){
	FIFOSD_CHECK(3)
	{
		struct mmo_charstatus char_dat;
		char* data;
		uint32 char_id;
		int i, map_fd, server_id;

		int slot = RFIFOB(fd,2);
		RFIFOSKIP(fd,3);

		ARR_FIND( 0, ARRAYLENGTH(map_server), server_id, session_isValid(map_server[server_id].fd) && !map_server[server_id].maps.empty() );
		// 地圖伺服器不可用, 告訴客戶端等待 (客戶端不會關閉, 角色選擇會重新出現)
		if (server_id == ARRAYLENGTH(map_server)) {
			chclif_accessible_maps( fd );
			return 1;
		}

		// 檢查角色是否存在且未排入刪除程序
		if ( SQL_SUCCESS != Sql_Query(sql_handle, "SELECT `char_id` FROM `%s` WHERE `account_id`='%d' AND `char_num`='%d' AND `delete_date` = 0", schema_config.char_db, sd->account_id, slot)
		  || SQL_SUCCESS != Sql_NextRow(sql_handle)
		  || SQL_SUCCESS != Sql_GetData(sql_handle, 0, &data, nullptr) )
		{	//找不到?? 可能是偽造封包
			Sql_ShowDebug(sql_handle);
			Sql_FreeResult(sql_handle);
			chclif_reject(fd, 0); // 被伺服器拒絕
			return 1;
		}

		char_id = atoi(data);
		Sql_FreeResult(sql_handle);

		// 防止在取回公會綁定道具時選擇角色
		if (sd->flag&1) {
			chclif_reject(fd, 0); // 被伺服器拒絕
			return 1;
		}

		/* 客戶端在被封鎖時不會讓流程走到這裡, 因此為偽造封包 */
		if( sd->found_char[slot] == char_id && sd->unban_time[slot] > time(nullptr) ) {
			chclif_reject(fd, 0); // 被伺服器拒絕
			return 1;
		}

#ifdef Pandas_Fix_Storage_CharSelect_Dupe
		{
			std::shared_ptr<struct online_char_data> och = util::umap_find( char_get_onlinedb(), sd->account_id );

			// 舊角色還在 map-server 上（存檔尚未落地）時不要載入，避免讀到舊 inventory
			if( och != nullptr && och->server > -1 ){
				ShowNotice("選角延遲：account_id=%u 仍在 map-server %d（char_id=%d），等待存檔。請再選一次。\n",
					sd->account_id, och->server, och->char_id);
				return 1;
			}
		}
#endif // Pandas_Fix_Storage_CharSelect_Dupe

		/* 在載入角色資料前先將角色設為上線, 讓第三方應用程式意識到 SQL 資料不可靠 */
		char_set_char_online(-2,char_id,sd->account_id);
		if( !char_mmo_char_fromsql(char_id, &char_dat, true) ) { /* 失敗? 設回離線 */
			char_set_char_offline(char_id, sd->account_id);
			/* 載入失敗, 拒絕! */
			chclif_reject(fd, 0); /* 跳出此流程 */
			return 1;
		}

		// 空白角色不得進入地圖。這類角色需由 GM 先在資料庫或管理工具命名。
		// 不能只檢查 name[0]，因為異常角色可能是全空格或其他空白字元。
		bool blank_name = true;
		for( size_t name_i = 0; name_i < strnlen(char_dat.name, NAME_LENGTH); ++name_i ) {
			if( !std::isspace(static_cast<unsigned char>(char_dat.name[name_i])) ) {
				blank_name = false;
				break;
			}
		}
		if( blank_name ) {
			char_set_char_offline(char_id, sd->account_id);
			ShowNotice("拒絕空白角色登入：account_id=%u char_id=%u。請 GM 先替角色命名。\n", sd->account_id, char_id);
			chclif_reject(fd, 0);
			return 1;
		}

		//必須切換到 DB 實例, 否則資料不會傳播 [Kevin]
		std::shared_ptr<struct mmo_charstatus> cd = util::umap_find( char_get_chardb(), char_id );

		if (charserv_config.log_char) {
			char esc_name[NAME_LENGTH*2+1];

			Sql_EscapeStringLen(sql_handle, esc_name, char_dat.name, strnlen(char_dat.name, NAME_LENGTH));
			if( SQL_ERROR == Sql_Query(sql_handle, "INSERT INTO `%s`(`time`, `account_id`,`char_num`,`name`) VALUES (NOW(), '%d', '%d', '%s')",
				schema_config.charlog_db, sd->account_id, slot, esc_name) )
				Sql_ShowDebug(sql_handle);
		}
		ShowInfo("Selected char: (Account %d: %d - %s)\n", sd->account_id, slot, char_dat.name);

#if PACKETVER >= 20100714
		// 選角後一律跳出選擇上線地圖（第 0 項＝原地上線）；監獄地圖不給選
		if( charserv_config.select_map_on_charselect && strcmpi( cd->last_point.map, "sec_pri" ) != 0 ){
			sd->selmap_char_id = cd->char_id;
			sd->selmap_slot = slot;
			chclif_accessible_maps( fd, &cd->last_point );
			return 0;
		}
#endif

		// 搜尋地圖伺服器
		i = char_search_mapserver( cd->last_point.map, -1, -1 );

		// 若找不到地圖, 則檢查主要城市
		if( i < 0 ){
#if PACKETVER >= 20100714
			// 讓使用者選擇地圖
			chclif_accessible_maps( fd );

			return 0;
#else
			// 嘗試為使用者選擇一個地圖
			unsigned short j;
			//首先檢查是否真的有地圖伺服器在線上
			ARR_FIND( 0, ARRAYLENGTH(map_server), j, session_isValid(map_server[j].fd) && !map_server[j].maps.empty() );
			if (j == ARRAYLENGTH(map_server)) {
				ShowInfo("Connection Closed. No map servers available.\n");
				chclif_send_auth_result(fd,1); // 01 = 伺服器關閉
				return 1;
			}

			for( struct s_point_str& accessible_map : accessible_maps ){
				i = char_search_mapserver( accessible_map.map, -1, -1 );

				// 找到某地圖對應的地圖伺服器
				if( i >= 0 ){
					ShowWarning( "Unable to find map-server for '%s', sending to major city '%s'.\n", cd->last_point.map, accessible_map.map );
					memcpy( &cd->last_point, &accessible_map, sizeof( cd->last_point ) );
					break;
				}
			}

			if( i < 0 ){
				ShowInfo( "Connection Closed. No map server available that has a major city, and unable to find map-server for '%s'.\n", cd->last_point.map );
				chclif_send_auth_result(fd,1); // 01 = 伺服器關閉
				return 1;
			}
#endif
		}

		//送出 NEW 認證封包 [Kevin]
		//FIXME: 這個情況真的可能發生嗎? [ultramage]
		if ((map_fd = map_server[i].fd) < 1 || session[map_fd] == nullptr)
		{
			ShowError("parse_char: Attempting to write to invalid session %d! Map Server #%d disconnected.\n", map_fd, i);
			map_server[i] = {};
			map_server[i].fd = -1;
			chclif_send_auth_result(fd,1);  //送出伺服器關閉
			return 1;
		}

		chclif_send_map_data( fd, cd, ipl, i );

		// 建立暫時的認證項目
		std::shared_ptr<struct auth_node> node = std::make_shared<struct auth_node>();

		node->account_id = sd->account_id;
		node->char_id = cd->char_id;
		node->login_id1 = sd->login_id1;
		node->login_id2 = sd->login_id2;
		node->sex = sd->sex;
		node->expiration_time = sd->expiration_time;
		node->group_id = sd->group_id;
		node->ip = ipl;
#ifdef Pandas_Extract_SSOPacket_MacAddress
		// 當玩家選擇角色時會建立一個 auth_node 節點存入 auth_db 中
		// 此時將 session 中記錄的 mac 與 lan 位址複製一份到 auth_node 的記錄中
		safestrncpy(node->mac_address, session[fd]->mac_address, MACADDRESS_LENGTH);
		safestrncpy(node->lan_address, session[fd]->lan_address, IP4ADDRESS_LENGTH);
#endif // Pandas_Extract_SSOPacket_MacAddress
		char_get_authdb()[node->account_id] = node;
	}
	return 1;
}

// S 0970 <name>.24B <slot>.B <hair color>.W <hair style>.W
// S 0067 <name>.24B <str>.B <agi>.B <vit>.B <int>.B <dex>.B <luk>.B <slot>.B <hair color>.W <hair style>.W
// S 0a39 <name>.24B <slot>.B <hair color>.W <hair style>.W <starting job ID>.W <Unknown>.(W or 2 B's)??? <sex>.B
int chclif_parse_createnewchar(int fd, struct char_session_data* sd,int cmd){
	if (cmd == 0xa39) FIFOSD_CHECK(36) //>=20151001
	else if (cmd == 0x970) FIFOSD_CHECK(31) //>=20120307
	else if (cmd == 0x67) FIFOSD_CHECK(37)
	else return 0;

	int char_id;

	if( (charserv_config.char_new)==0 ) //開啟/關閉角色建立 [Kevin]
		char_id = -2;
	else {
		char name[NAME_LENGTH];
		int str, agi, vit, int_, dex, luk;
		int slot;
		int hair_color;
		int hair_style;
		short start_job;
		int sex;

#if PACKETVER >= 20151001
		// 送來的數值
		safestrncpy( name, RFIFOCP( fd, 2 ), NAME_LENGTH );
		slot = RFIFOB( fd, 26 );
		hair_color = RFIFOW( fd, 27 );
		hair_style = RFIFOW( fd, 29 );
		start_job = RFIFOW( fd, 31 );
		// 未知 RFIFOW( fd, 32 )
		sex = RFIFOB( fd, 35 );

		// 預設數值
		str = 1;
		agi = 1;
		vit = 1;
		int_ = 1;
		dex = 1;
		luk = 1;

		RFIFOSKIP( fd, 36 );
#elif PACKETVER >= 20120307
		// 送來的數值
		safestrncpy( name, RFIFOCP( fd, 2 ), NAME_LENGTH );
		slot = RFIFOB( fd, 26 );
		hair_color = RFIFOW( fd, 27 );
		hair_style = RFIFOW( fd, 29 );

		// 預設數值
		str = 1;
		agi = 1;
		vit = 1;
		int_ = 1;
		dex = 1;
		luk = 1;
		start_job = JOB_NOVICE;
		sex = sd->sex;

		RFIFOSKIP( fd, 31 );
#else
		// 送來的數值
		safestrncpy( name, RFIFOCP( fd, 2 ), NAME_LENGTH );
		str = RFIFOB( fd, 26 );
		agi = RFIFOB( fd, 27 );
		vit = RFIFOB( fd, 28 );
		int_ = RFIFOB( fd, 29 );
		dex = RFIFOB( fd, 30 );
		luk = RFIFOB( fd, 31 );
		slot = RFIFOB( fd, 32 );
		hair_color = RFIFOW( fd, 33 );
		hair_style = RFIFOW( fd, 35 );

		// 預設數值
		start_job = JOB_NOVICE;
		sex = sd->sex;

		RFIFOSKIP( fd, 37 );
#endif

		char_id = char_make_new_char( sd, name, str, agi, vit, int_, dex, luk, slot, hair_color, hair_style, start_job, sex );
	}

	if (char_id < 0) {
		// 拒絕建立角色
		WFIFOHEAD(fd,3);
		WFIFOW(fd,0) = 0x6e;
		switch (char_id) {
			// '角色名稱已存在' (-1)
			case -1: WFIFOB(fd,2) = 0x00; break;
			// '角色建立被拒' (-2)
			case -2: WFIFOB(fd,2) = 0xFF; break;
			// '您未成年' (-3)
			case -3: WFIFOB(fd,2) = 0x01; break;
			//  '您不符合開啟角色欄位的資格' (-4)
			case -4: WFIFOB(fd,2) = 0x03; break;
		/* 未使用: 0x02 = 角色名稱中禁止使用特殊符號 [Ind]*/
		}
		WFIFOSET(fd,3);
	} else {
		int len;
		// 取回資料
		struct mmo_charstatus char_dat;
		char_mmo_char_fromsql(char_id, &char_dat, false); //只需要短資料

		// 送給玩家
		WFIFOHEAD(fd,2+MAX_CHAR_BUF);
		WFIFOW(fd,0) = HEADER_HC_ACCEPT_MAKECHAR;
		len = 2 + char_mmo_char_tobuf(WFIFOP(fd,2), &char_dat);
		WFIFOSET(fd,len);

		// 將新項目加入角色清單
		sd->found_char[char_dat.slot] = char_id;
	}
	return 1;
}

/**
 * 通知客戶端其刪除請求被拒絕
 * 0x70 <ErrorCode>B HC_REFUSE_DELETECHAR
 * @param fd
 * @param ErrorCode 錯誤碼
 *	00 = 電子郵件地址不正確
 *	01 = 無效的欄位
 *	02 = 在隊伍或公會中
 */
void chclif_refuse_delchar(int fd, uint8 errCode){
	WFIFOHEAD(fd,3);
	WFIFOW(fd,0) = 0x70;
	WFIFOB(fd,2) = errCode;
	WFIFOSET(fd,3);
}

int chclif_parse_delchar(int fd,struct char_session_data* sd, int cmd){
	if (cmd == 0x68) FIFOSD_CHECK(46)
	else if (cmd == 0x1fb) FIFOSD_CHECK(56)
	else return 0;
	{
		char email[40];
		uint32 cid = RFIFOL(fd,2);

		ShowInfo(CL_RED "Request Char Deletion: " CL_GREEN "%u (%u)" CL_RESET "\n", sd->account_id, cid);
		memcpy(email, RFIFOP(fd,6), 40);
		RFIFOSKIP(fd,( cmd == 0x68) ? 46 : 56);

		if (!chclif_delchar_check(sd, email, charserv_config.char_config.char_del_option)) {
			chclif_refuse_delchar(fd,0); // 00 = 電子郵件地址不正確
			return 1;
		}

		/* 刪除角色 */
		switch( char_delete(sd,cid) ){
			case CHAR_DELETE_OK:
				break;
			case CHAR_DELETE_DATABASE:
			case CHAR_DELETE_BASELEVEL:
			case CHAR_DELETE_TIME:
				chclif_refuse_delchar(fd, 0);
				return 1;
			case CHAR_DELETE_NOTFOUND:
				chclif_refuse_delchar(fd, 1);
				return 1;
			case CHAR_DELETE_GUILD:
			case CHAR_DELETE_PARTY:
				chclif_refuse_delchar(fd, 2);
				return 1;
		}

		/* 角色刪除成功 */
		WFIFOHEAD(fd,2);
		WFIFOW(fd,0) = 0x6f;
		WFIFOSET(fd,2);
	}
	return 1;
}

// R 0187 <account ID>.l
int chclif_parse_keepalive(int fd){
	if (RFIFOREST(fd) < 6)
		return 0;
	//int aid = RFIFOL(fd,2); (註解掉的程式碼)
	RFIFOSKIP(fd,6);
	return 1;
}

// 告訴客戶端名稱是否被接受
// 028e <result>.W (HC_ACK_IS_VALID_CHARNAME)
// result 結果:
//		0 = 名稱不 OK
//		1 = 名稱 OK
void chclif_reqrename_response( int fd, struct char_session_data* sd, bool name_valid ){
	WFIFOHEAD(fd, 4);
	WFIFOW(fd, 0) = 0x28e;
	WFIFOW(fd, 2) = name_valid;
	WFIFOSET(fd, 4);
}

// 角色重新命名時檢查新名稱的請求
// 028d <account ID>.l <char ID>.l <new name>.24B (CH_REQ_IS_VALID_CHARNAME)
int chclif_parse_reqrename( int fd, struct char_session_data* sd ){
	FIFOSD_CHECK(34);

	int i, cid, aid;
	char name[NAME_LENGTH];
	char esc_name[NAME_LENGTH*2+1];

	aid = RFIFOL(fd,2);
	cid = RFIFOL(fd,6);
	safestrncpy(name, RFIFOCP(fd,10), NAME_LENGTH);
	RFIFOSKIP(fd,34);

	if( aid != sd->account_id )
		return 1;

	ARR_FIND( 0, MAX_CHARS, i, sd->found_char[i] == cid );
	if( i == MAX_CHARS )
		return 1;

	normalize_name(name,TRIM_CHARS);
	Sql_EscapeStringLen(sql_handle, esc_name, name, strnlen(name, NAME_LENGTH));
	if( !char_check_char_name(name,esc_name) ) {
		i = 1;
		safestrncpy(sd->new_name, name, NAME_LENGTH);
	}
	else
		i = 0;

	chclif_reqrename_response(fd, sd, i > 0);

	return 1;
}


TIMER_FUNC(charblock_timer){
	struct char_session_data* sd=nullptr;
	int i=0;
	ARR_FIND( 0, fd_max, i, session[i] && (sd = (struct char_session_data*)session[i]->session_data) && sd->account_id == id);

	if(sd == nullptr || sd->charblock_timer==INVALID_TIMER) //已斷線或被要求停止
		return 0;
	if (sd->charblock_timer != tid){
		sd->charblock_timer = INVALID_TIMER;
		return 0;
	}
	chclif_block_character(i,sd);
	return 0;
}

/*
 * 0x20d <PacketLength>.W <TAG_CHARACTER_BLOCK_INFO>24B (HC_BLOCK_CHARACTER)
 * <GID>L <szExpireDate>20B (TAG_CHARACTER_BLOCK_INFO)
 */
void chclif_block_character( int fd, struct char_session_data* sd){
	int i=0, j=0, len=4;
	time_t now = time(nullptr);

	WFIFOHEAD(fd, 4+MAX_CHARS*24);
	WFIFOW(fd, 0) = 0x20d;

	for(i=0; i<MAX_CHARS; i++){
		if(sd->found_char[i] == -1)
			continue;
		if(sd->unban_time[i]){
			if( sd->unban_time[i] > now ) {
				char szExpireDate[21];
				WFIFOL(fd, 4+j*24) = sd->found_char[i];
				timestamp2string(szExpireDate, 20, sd->unban_time[i], "%Y-%m-%d %H:%M:%S");
				memcpy(WFIFOP(fd,8+j*24),szExpireDate,20);
			}
			else {
				WFIFOL(fd, 4+j*24) = 0;
				sd->unban_time[i] = 0;
				if( SQL_ERROR == Sql_Query(sql_handle, "UPDATE `%s` SET `unban_time`='0' WHERE `char_id`='%d' LIMIT 1", schema_config.char_db, sd->found_char[i]) )
					Sql_ShowDebug(sql_handle);
			}
			len+=24;
			j++; //封包清單索引
		}
	}
	WFIFOW(fd, 2) = len; //封包長度
	WFIFOSET(fd,len);

	ARR_FIND(0, MAX_CHARS, i, sd->unban_time[i] > now); //sd->charslot 僅包含可建立的角色欄位
	if(i < MAX_CHARS ){
		sd->charblock_timer = add_timer(
			gettick() + 10000,	// 每 10 秒重新送出該清單
			charblock_timer, sd->account_id, 0);
	}
}

// 將重新命名請求的回應送給客戶端
// 0290 <result>.W (HC_ACK_CHANGE_CHARNAME)
// 08fd <result>.L (HC_ACK_CHANGE_CHARACTERNAME)
// result 結果:
//		0: 成功
//		1: 此角色名稱已變更過, 無法再次變更
//		2: 使用者資訊不正確
//		3: 變更此角色名稱失敗
//		4: 其他使用者正在使用此角色名稱, 請選擇其他名稱
//		5: 為了變更角色名稱, 您必須退出公會
//		6: 為了變更角色名稱, 您必須退出隊伍
//		7: 長度超過欲變更角色名稱的最大長度
//		8: 名稱包含無效字元, 角色名稱變更失敗
//		9: 名稱變更被禁止, 角色名稱變更失敗
//		10: 因未知錯誤而角色名稱變更失敗
void chclif_rename_response(int fd, struct char_session_data* sd, int16 response) {
#if PACKETVER >= 20111101
	WFIFOHEAD(fd, 6);
	WFIFOW(fd, 0) = 0x8fd;
	WFIFOL(fd, 2) = response;
	WFIFOSET(fd, 6);
#else
	WFIFOHEAD(fd, 4);
	WFIFOW(fd, 0) = 0x290;
	WFIFOW(fd, 2) = response;
	WFIFOSET(fd, 4);
#endif
}

// 變更角色名稱的請求
// 028f <char_id>.L (CH_REQ_CHANGE_CHARNAME)
// 08fc <char_id>.L <new name>.24B (CH_REQ_CHANGE_CHARACTERNAME)
int chclif_parse_ackrename(int fd, struct char_session_data* sd){
#if PACKETVER >= 20111101
	FIFOSD_CHECK(30)
	{
		int i, cid;
		char name[NAME_LENGTH], esc_name[NAME_LENGTH * 2 + 1];

		cid = RFIFOL(fd, 2);
		safestrncpy(name, RFIFOCP(fd, 6), NAME_LENGTH);
		RFIFOSKIP(fd, 30);

		ARR_FIND(0, MAX_CHARS, i, sd->found_char[i] == cid);
		if (i == MAX_CHARS)
			return 1;

		normalize_name(name, TRIM_CHARS);
		Sql_EscapeStringLen(sql_handle, esc_name, name, strnlen(name, NAME_LENGTH));

		safestrncpy(sd->new_name, name, NAME_LENGTH);

		// 開始重新命名程序
		i = char_rename_char_sql(sd, cid);

		chclif_rename_response(fd, sd, i);

		// 若重新命名成功, 需要重新送出角色清單
		if( i == 0 )
			chclif_mmo_char_send(fd, sd);

		return 1;
	}
#else
	FIFOSD_CHECK(6)
	{
		int i;
		int cid = RFIFOL(fd,2);
		RFIFOSKIP(fd,6);

		ARR_FIND( 0, MAX_CHARS, i, sd->found_char[i] == cid );
		if( i == MAX_CHARS )
			return 1;
		i = char_rename_char_sql(sd, cid);

		chclif_rename_response(fd, sd, i);
	}
	return 1;
#endif
}

int chclif_ack_captcha(int fd){
	WFIFOHEAD(fd,5);
	WFIFOW(fd,0) = 0x7e9;
	WFIFOW(fd,2) = 5;
	WFIFOB(fd,4) = 1;
	WFIFOSET(fd,5);
	return 1;
}

// R 06C <ErrorCode>B HEADER_HC_REFUSE_ENTER
void chclif_reject(int fd, uint8 errCode){
	WFIFOHEAD(fd,3);
	WFIFOW(fd,0) = 0x6c;
	WFIFOB(fd,2) = errCode;// 被伺服器拒絕
	WFIFOSET(fd,3);
}

// R 07e5 <?>.w <aid>.l
int chclif_parse_reqcaptcha(int fd){
	//FIFOSD_CHECK(8) (註解掉的程式碼)
	RFIFOSKIP(fd,8);
	chclif_ack_captcha(fd);
	return 1;
}

// R 07e7 <len>.w <aid>.l <code>.b10 <?>.b14
int chclif_parse_chkcaptcha(int fd){
	//FIFOSD_CHECK(32) (註解掉的程式碼)
	RFIFOSKIP(fd,32);
	chclif_ack_captcha(fd);
	return 1;
}

/**
 * 客戶端到角色伺服器的入口點
 * 檢查連入命令並分派到對應處理函式的函式
 * @param fd: 要解析的檔案描述子 (連到客戶端的連線)
 */
int chclif_parse(int fd) {
	struct char_session_data* sd = (struct char_session_data*)session[fd]->session_data;
	uint32 ipl = session[fd]->client_addr;

	// 若無登入伺服器, 中斷所有玩家連線
	if(login_fd < 0)
		set_eof(fd);

	if(session[fd]->flag.eof) {
		if( sd != nullptr && sd->auth ) { // 已認證的客戶端
			std::shared_ptr<struct online_char_data> data = util::umap_find( char_get_onlinedb(), sd->account_id );

			if( data != nullptr && data->fd == fd ){
				data->fd = -1;
			}

			// 若不在任何伺服器中, 設為離線 [Skotlex]
			if( data == nullptr || data->server == -1 ){
				char_set_char_offline(-1,sd->account_id);
			}
		}
		do_close(fd);
		return 0;
	}

	while( RFIFOREST(fd) >= 2 ) {
		int next = 1;
		unsigned short cmd;

		cmd = RFIFOW(fd,0);
		switch( cmd ) {
			case 0x65: next=chclif_parse_reqtoconnect(fd,sd,ipl); break;
			// 角色選擇
			case 0x66: next=chclif_parse_charselect(fd,sd,ipl); break;
			// 建立新角色
			case 0xa39:
			case 0x970:
			case 0x67: next=chclif_parse_createnewchar(fd,sd,cmd); break;
			// 刪除角色
			case 0x68: next=chclif_parse_delchar(fd,sd,cmd); break; //
			case 0x1fb: next=chclif_parse_delchar(fd,sd,cmd); break; // 2004-04-19aSakexe+ langtype 12 角色刪除封包
			// 客戶端 keep-alive 封包 (每 12 秒)
			case 0x187: next=chclif_parse_keepalive(fd); break;
			// 角色重新命名
			case 0x28d: next=chclif_parse_reqrename(fd,sd); break; //檢查欲使用的新名稱
			case 0x28f: next=chclif_parse_ackrename(fd,sd); break; //確認變更名稱
			case 0x8fc: next=chclif_parse_ackrename(fd,sd); break; //未經確認的重新命名請求
			// 驗證碼
			case 0x7e5: next=chclif_parse_reqcaptcha(fd); break; // 驗證碼請求 (未實作)
			case 0x7e7: next=chclif_parse_chkcaptcha(fd); break; // 驗證碼檢查 (未實作)
			// 刪除計時請求
			case 0x827: next=chclif_parse_char_delete2_req(fd, sd); break;
			// 刪除確認請求
			case 0x829: next=chclif_parse_char_delete2_accept(fd, sd); break;
			// 刪除取消請求
			case 0x82b: next=chclif_parse_char_delete2_cancel(fd, sd); break;
			// 以地圖伺服器身分登入
			case 0x2af8: chclif_parse_maplogin(fd); return 0; // 避免後續封包在此被處理
#if PACKETVER_SUPPORTS_PINCODE
			//PIN 碼
			case 0x8b8: next=chclif_parse_pincode_check( fd, sd ); break; // 檢查輸入的 PIN 碼
			case 0x8c5: next=chclif_parse_reqpincode_window(fd,sd); break; // 請求 PIN 碼視窗
			case 0x8be: next=chclif_parse_pincode_change( fd, sd ); break; // PIN 碼變更請求
			case 0x8ba: next=chclif_parse_pincode_setnew( fd, sd ); break; // 啟用 PIN 系統並設定首次 PIN 碼
#endif
			// 角色欄位移動請求
			case 0x8d4: next=chclif_parse_moveCharSlot(fd,sd); break;
			case 0x9a1: next=chclif_parse_req_charlist(fd,sd); break;
			case HEADER_CH_SELECT_ACCESSIBLE_MAPNAME:
				next = chclif_parse_select_accessible_map( fd, sd, ipl );
				break;
			// 收到未知封包
			default:
				ShowError("parse_char: Received unknown packet " CL_WHITE "0x%x" CL_RESET " from ip '" CL_WHITE "%s" CL_RESET "'! Disconnecting!\n", RFIFOW(fd,0), ip2str(ipl, nullptr));
				set_eof(fd);
				return 0;
		}
		if (next == 0)
			return 0; // 避免處理後續封包 (前一個可能不完整)
	}

	RFIFOFLUSH(fd);
	return 0;
}
