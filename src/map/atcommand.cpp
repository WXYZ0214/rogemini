// Copyright (c) rAthena Dev Teams - Licensed under GNU GPL
// For more information, see LICENCE in the main folder

#include "atcommand.hpp"

#include <cmath>
#include <cstdlib>
#include <set>
#include <unordered_map>

#include <common/cbasetypes.hpp>
#include <common/database.hpp>
#include <common/cli.hpp>
#include <common/malloc.hpp>
#include <common/mmo.hpp>
#include <common/nullpo.hpp>
#include <common/random.hpp>
#include <common/showmsg.hpp>
#include <common/socket.hpp>
#include <common/strlib.hpp>
#include <common/timer.hpp>
#include <common/utilities.hpp>
#include <common/utils.hpp>
#include <common/utf8.hpp>

#include "achievement.hpp"
#include "battle.hpp"
#include "buyingstore.hpp"
#include "channel.hpp"
#include "chat.hpp"
#include "chrif.hpp"
#include "clan.hpp"
#include "clif.hpp"
#include "duel.hpp"
#include "elemental.hpp"
#include "guild.hpp"
#include "homunculus.hpp"
#include "instance.hpp"
#include "intif.hpp"
#include "itemdb.hpp" // MAX_ITEMGROUP
#include "log.hpp"
#include "mail.hpp"
#include "map.hpp"
#include "mapreg.hpp"
#include "mercenary.hpp"
#include "mob.hpp"
#include "npc.hpp"
#include "party.hpp"
#include "pc.hpp"
#include "pc_groups.hpp"
#include "pet.hpp"
#include "quest.hpp"
#include "script.hpp"
#include "storage.hpp"
#include "trade.hpp"
#include "vending.hpp"

#ifdef Pandas_Database_MobItem_FixedRatio
#include "mobdrop.hpp"
#endif // Pandas_Database_MobItem_FixedRatio

#ifdef Pandas_Aura_Mechanism
#include "aura.hpp"
#endif // Pandas_Aura_Mechanism

#ifdef Pandas_Google_Breakpad
// 此全域變數定義在 crashdump.cpp 檔案中
// 表示本次崩潰是由 @crashtest 刻意引發的, 上報轉存檔案時攜帶相關標記
extern bool g_crashByTestCommand;
#endif // Pandas_Google_Breakpad

using namespace rathena;

#define ATCOMMAND_LENGTH 50
#define ACMD_FUNC(x) static int atcommand_ ## x (const int fd, map_session_data* sd, const char* command, const char* message)

typedef struct AtCommandInfo AtCommandInfo;

int atcmd_binding_count = 0;

/// Atcommand 限制使用方式
enum e_atcmd_restict {
	ATCMD_NOCONSOLE    = 0x1, /// 不能透過主控台使用 (is_atcommand 類型 2)
	ATCMD_NOSCRIPT     = 0x2, /// 不能透過腳本指令 'atcommand' 或 'useatcmd' 使用 (is_atcommand 類型 0 和 3)
	ATCMD_NOAUTOTRADE  = 0x4, /// 類似 ATCMD_NOSCRIPT，但如果玩家是自動交易者。範例：atcommand "@kick "+strcharinfo(0);
};

struct AtCommandInfo {
	char command[ATCOMMAND_LENGTH];
	AtCommandFunc func;
	char* at_groups; /// 快速 @commands "可使用" 查詢
	char* char_groups; /// 快速 @charcommands "可使用" 查詢
	uint8 restriction; /// 限制，請見 enum e_restict
};

struct s_atcommand_alias_info{
	AtCommandInfo *command;
	std::set<std::string> aliases;
	std::string help;
};


char atcommand_symbol = '@'; // 指令的第一個字元
char charcommand_symbol = '#';

static DBMap* atcommand_db = nullptr; //名稱 -> AtCommandInfo

static AtCommandInfo* get_atcommandinfo_byname( const char* name );

class AtcommandAliasDatabase : public TypesafeYamlDatabase<std::string, s_atcommand_alias_info>{
private:
	std::unordered_map<std::string, std::string> aliases;

public:
	AtcommandAliasDatabase() : TypesafeYamlDatabase( "ATCOMMAND_DB", 1 ){

	}

	void clear() override;
	const std::string getDefaultLocation() override;
	uint64 parseBodyNode( const ryml::NodeRef& node ) override;

	// 額外功能
	const char* checkAlias( const char* alias );
};

void AtcommandAliasDatabase::clear(){
	TypesafeYamlDatabase::clear();
	this->aliases.clear();
}

const std::string AtcommandAliasDatabase::getDefaultLocation(){
	return std::string(conf_path) + "/atcommands.yml";
}

uint64 AtcommandAliasDatabase::parseBodyNode( const ryml::NodeRef& node ){
	std::string command;

	if( !this->asString( node, "Command", command ) ){
		return 0;
	}

	AtCommandInfo* commandinfo = get_atcommandinfo_byname( command.c_str() );

	if( commandinfo == nullptr ){
		this->invalidWarning( node["Command"], "Command %s does not exist.\n", command.c_str() );
		return 0;
	}

	std::shared_ptr<s_atcommand_alias_info> info = this->find( command );
	bool exists = info != nullptr;

	if( !exists ){
		info = std::make_shared<s_atcommand_alias_info>();
		info->command = commandinfo;
	}

	if( this->nodeExists( node, "Help" )  ){
		std::string help;

		if( !this->asString( node, "Help", help ) ){
			return 0;
		}

		// atcommands.yml 為 UTF-8（簡體）；繁中客戶端需轉 Big5 後再送 clif
		using namespace PandasUtf8;
		if ((systemEncoding == PANDAS_ENCODING_BIG5 || systemEncoding == PANDAS_ENCODING_GBK) &&
			isValidUtf8String(help.c_str(), help.length())) {
			int flag = (systemEncoding == PANDAS_ENCODING_BIG5) ? 0x2 : 0;
			help = utf8ToAnsi(help, systemEncoding, flag);
		}

		info->help = help;
	}

	if( this->nodeExists( node, "Aliases" ) ){
		const auto& aliasesNode = node["Aliases"];

		if( !aliasesNode.is_seq() ){
			this->invalidWarning( aliasesNode, "Aliases should be a sequence.\n" );
			return 0;
		}

		for( const auto& subNode : aliasesNode ){
			std::string alias;
			subNode >> alias;

			// 中文別名：yml 為 UTF-8；繁中客戶端 (langtype 4) 送來的 @指令是 Big5，須轉碼後才能對上
			using namespace PandasUtf8;
			if ((systemEncoding == PANDAS_ENCODING_BIG5 || systemEncoding == PANDAS_ENCODING_GBK) &&
				isValidUtf8String(alias.c_str(), alias.length())) {
				int flag = (systemEncoding == PANDAS_ENCODING_BIG5) ? 0x2 : 0;
				alias = utf8ToAnsi(alias, systemEncoding, flag);
			}

			info->aliases.insert( alias );
			this->aliases[alias] = command;
		}
	}

	if( !exists ){
		this->put( command, info );
	}

	return 1;
}

const char* AtcommandAliasDatabase::checkAlias( const char* alias ){
	std::string alias_str( alias );
	std::string* command = util::umap_find( this->aliases, alias_str );

	if( command == nullptr ){
		return alias;
	}else{
		return command->c_str();
	}
}

AtcommandAliasDatabase atcommand_alias_db;

static char atcmd_output[CHAT_SIZE_MAX];
static char atcmd_player_name[NAME_LENGTH];
const char *parent_cmd;

struct atcmd_binding_data** atcmd_binding;

static AtCommandInfo* get_atcommandinfo_byname(const char *name); // @help
static void atcommand_get_suggestions(map_session_data* sd, const char *name, bool atcommand); // @help
static void warp_get_suggestions(map_session_data* sd, const char *name); // @rura, @warp, @mapmove

// @commands (基於腳本)
struct atcmd_binding_data* get_atcommandbind_byname(const char* name) {
	int i = 0;

	if( *name == atcommand_symbol || *name == charcommand_symbol )
		name++; // 為了向後相容

	ARR_FIND( 0, atcmd_binding_count, i, strcmpi(atcmd_binding[i]->command, name) == 0 );

	return ( i < atcmd_binding_count ) ? atcmd_binding[i] : nullptr;
}

/**
 * 取得與給定指令相關聯的說明字串。
 *
 * @param name 要取得說明資訊的指令名稱
 * @return 與指令相關聯的字串，或 nullptr
 */
static const char* atcommand_help_string( const char* command ){
	// 移除前綴符號以取得指令的原始名稱
	if( *command == atcommand_symbol || *command == charcommand_symbol ){
		command++;
	}

	// 將別名轉換為真實的指令名稱
	command = atcommand_alias_db.checkAlias( command );

	// 嘗試尋找第一個預設的說明指令
	std::shared_ptr<s_atcommand_alias_info> info = atcommand_alias_db.find( command );

	// 在設定檔中找不到說明屬性
	if( info == nullptr ){
		return nullptr;
	}

	// 從方法中回傳結果
	return info->help.c_str();
}


/*==========================================
 * @send (用於測試從客戶端傳送封包)
 *------------------------------------------*/
ACMD_FUNC(send)
{
	int len=0,type;
	// 將訊息類型讀取為十六進位數字 (不含 0x)
#ifndef Pandas_CodeAnalysis_Suggestion
	if(!message || !*message ||
			!((sscanf(message, "len %8x", &type)==1 && (len=1))
			|| sscanf(message, "%8x", &type)==1) )
	{
		int i;
		for (i = 900; i <= 903; ++i)
			clif_displaymessage(fd, msg_txt(sd,i));
		return -1;
	}
#else
	if (!message || !*message ||
		!(sscanf(message, "len %8x", &type) == 1 || sscanf(message, "%8x", &type) == 1))
	{
		int i;
		for (i = 900; i <= 903; ++i)
			clif_displaymessage(fd, msg_txt(sd, i));
		return -1;
	}

	// 由於 rAthena 預設的寫法在一個 if 語句裡面使用了 = 賦值符號
	// 這樣的行為會被 LGTM 判定為有潛在錯誤風險, 為了修正此警告, 我們將 len 的賦值單獨拆開
	if (sscanf(message, "len %8x", &type) == 1)
		len = 1;
#endif // Pandas_CodeAnalysis_Suggestion

#define PARSE_ERROR(error,p) \
	{\
		clif_displaymessage(fd, (error));\
		sprintf(atcmd_output, ">%s", (p));\
		clif_displaymessage(fd, atcmd_output);\
	}
//定義 PARSE_ERROR

#define CHECK_EOS(p) \
	if(*(p) == 0){\
		clif_displaymessage(fd, "Unexpected end of string");\
		return -1;\
	}
//定義 CHECK_EOS

#define SKIP_VALUE(p) \
	{\
		while(*(p) && !ISSPACE(*(p))) ++(p); /* 非空白 */\
		while(*(p) && ISSPACE(*(p)))  ++(p); /* 空白 */\
	}
//定義 SKIP_VALUE

#define GET_VALUE(p,num) \
	{\
		if(sscanf((p), "x%16lx", &(num)) < 1 && sscanf((p), "%20ld ", &(num)) < 1){\
			PARSE_ERROR("Invalid number in:",(p));\
			return -1;\
		}\
	}
//定義 GET_VALUE
	if (type > 0 && type < MAX_PACKET_DB) {
		int off,end;
		long num;
		if(len)
		{// 顯示封包長度
			sprintf(atcmd_output, msg_txt(sd,904), type, packet_db[type].len); // 封包 0x%x 長度: %d
			clif_displaymessage(fd, atcmd_output);
			return 0;
		}

		len=packet_db[type].len;
		off=2;
		if(len == 0)
		{// 未知封包 - 錯誤
			sprintf(atcmd_output, msg_txt(sd,905), type); // 未知封包: 0x%x
			clif_displaymessage(fd, atcmd_output);
			return -1;
		} else if(len == -1)
		{// 動態封包
			len=SHRT_MAX-4; // 最大長度
			off=4;
		}
		WFIFOHEAD(fd, len);
		WFIFOW(fd,0)=TOW(type);

		// 解析封包內容
		SKIP_VALUE(message);
		while(*message != 0 && off < len){
			if(ISDIGIT(*message) || *message == '-' || *message == '+')
			{// 預設 (位元組)
				GET_VALUE(message,num);
				WFIFOB(fd,off)=TOB(num);
				++off;
			} else if(TOUPPER(*message) == 'B')
			{// 位元組
				++message;
				GET_VALUE(message,num);
				WFIFOB(fd,off)=TOB(num);
				++off;
			} else if(TOUPPER(*message) == 'W')
			{// 字組 (2 位元組)
				++message;
				GET_VALUE(message,num);
				WFIFOW(fd,off)=TOW(num);
				off+=2;
			} else if(TOUPPER(*message) == 'L')
			{// 長字組 (4 位元組)
				++message;
				GET_VALUE(message,num);
				WFIFOL(fd,off)=TOL(num);
				off+=4;
			} else if(TOUPPER(*message) == 'S')
			{// 字串 - 跳脫字元是有效的
				// 取得字串長度 - num <= 0 表示非固定長度 (預設)
				++message;
				if(*message == '"'){
					num=0;
				} else {
					GET_VALUE(message,num);
					while(*message != '"')
					{// 尋找字串開頭
						if(*message == 0 || ISSPACE(*message)){
							PARSE_ERROR(msg_txt(sd,906),message); // 不是字串:
							return -1;
						}
						++message;
					}
				}

				// 解析字串
				++message;
				CHECK_EOS(message);
				end=(num<=0? 0: min(off+((int)num),len));
				for(; *message != '"' && (off < end || end == 0); ++off){
					if(*message == '\\'){
						++message;
						CHECK_EOS(message);
						switch(*message){
							case 'a': num=0x07; break; // 響鈴
							case 'b': num=0x08; break; // 退格
							case 't': num=0x09; break; // 水平定位
							case 'n': num=0x0A; break; // 換行
							case 'v': num=0x0B; break; // 垂直定位
							case 'f': num=0x0C; break; // 換頁
							case 'r': num=0x0D; break; // 歸位
							case 'e': num=0x1B; break; // 跳脫
							default:  num=*message; break;
							case 'x': // 十六進位
							{
								++message;
								CHECK_EOS(message);
								if(!ISXDIGIT(*message)){
									PARSE_ERROR(msg_txt(sd,907),message); // 不是十六進位數字:
									return -1;
								}
								num=(ISDIGIT(*message)?*message-'0':TOLOWER(*message)-'a'+10);
								if(ISXDIGIT(*message)){
									++message;
									CHECK_EOS(message);
									num<<=8;
									num+=(ISDIGIT(*message)?*message-'0':TOLOWER(*message)-'a'+10);
								}
								WFIFOB(fd,off)=TOB(num);
								++message;
								CHECK_EOS(message);
								continue;
							}
							case '0':
							case '1':
							case '2':
							case '3':
							case '4':
							case '5':
							case '6':
							case '7': // 八進位
							{
								num=*message-'0'; // 第 1 個八進位數字
								++message;
								CHECK_EOS(message);
								if(ISDIGIT(*message) && *message < '8'){
									num<<=3;
									num+=*message-'0'; // 第 2 個八進位數字
									++message;
									CHECK_EOS(message);
									if(ISDIGIT(*message) && *message < '8'){
										num<<=3;
										num+=*message-'0'; // 第 3 個八進位數字
										++message;
										CHECK_EOS(message);
									}
								}
								WFIFOB(fd,off)=TOB(num);
								continue;
							}
						}
					} else
						num=*message;
					WFIFOB(fd,off)=TOB(num);
					++message;
					CHECK_EOS(message);
				}//for
				while(*message != '"')
				{// 忽略多餘的字元
					++message;
					CHECK_EOS(message);
				}

				// 結束字串
				if(off < end)
				{// 用 0 填滿剩餘部分
					memset(WFIFOP(fd,off),0,end-off);
					off=end;
				}
			} else
			{// 未知
				PARSE_ERROR(msg_txt(sd,908),message); // 未知的數值類型:
				return -1;
			}
			SKIP_VALUE(message);
		}

		if(packet_db[type].len == -1)
		{// 傳送動態封包
			WFIFOW(fd,2)=TOW(off);
			WFIFOSET(fd,off);
		} else
		{// 傳送靜態封包
			if(off < len)
				memset(WFIFOP(fd,off),0,len-off);
			WFIFOSET(fd,len);
		}
	} else {
		clif_displaymessage(fd, msg_txt(sd,259)); // 無效的封包
		return -1;
	}
	sprintf (atcmd_output, msg_txt(sd,258), type, type); // 已傳送封包 0x%x (%d)
	clif_displaymessage(fd, atcmd_output);
	return 0;
#undef PARSE_ERROR
#undef CHECK_EOS
#undef SKIP_VALUE
#undef GET_VALUE
}

/**
 * 取得給定字串的地圖名稱建議。
 * 這會先檢查是否有地圖名稱包含給定字串，如果找到任何地圖，
 *   將印出最多 MAX_SUGGESTIONS 個結果。
 * 否則，將透過萊文斯坦距離計算建議，
 *   並印出最多 5 個最接近的匹配結果。
 *
 * @author Euphy
 */
static void warp_get_suggestions(map_session_data* sd, const char *name) {
	// 建議的最小長度為 2 個字元
	if( strlen( name ) < 2 ){
		return;
	}

	std::vector<const char*> suggestions;

	suggestions.reserve( MAX_SUGGESTIONS );

	// 檢查包含字串的地圖
	for (int i = 0; i < map_num; i++) {
		struct map_data *mapdata = map_getmapdata(i);

		// 避免建議副本地圖名稱
		if( mapdata->instance_id != 0 ){
			continue;
		}

		if( strstr( mapdata->name, name ) != nullptr ){
			suggestions.push_back( mapdata->name );

			if( suggestions.size() == MAX_SUGGESTIONS ){
				break;
			}
		}
	}

	// 如果沒有找到地圖，透過編輯距離搜尋
	if( suggestions.empty() ){
		// 萊文斯坦距離 > 4 表示不佳
		const int LEVENSHTEIN_MAX = 4;

		std::unordered_map<int, std::vector<const char*>> maps;

		for (int i = 0; i < map_num; i++) {
			struct map_data *mapdata = map_getmapdata(i);

			// 避免建議副本地圖名稱
			if(mapdata->instance_id != 0 ){
				continue;
			}

			// 計算兩個字串的萊文斯坦距離
			int distance = levenshtein(mapdata->name, name);

			// 檢查是否超過定義的最大距離
			if( distance > LEVENSHTEIN_MAX ){
				continue;
			}

			std::vector<const char*>& vector = maps[distance];

			// 不要加入超過所需數量的項目
			if( vector.size() == MAX_SUGGESTIONS ){
				continue;
			}

			vector.push_back(mapdata->name);
		}

		for( int distance = 0; distance <= LEVENSHTEIN_MAX; distance++ ){
			std::vector<const char*>& vector = maps[distance];

			for( const char* found_map : vector ){
				suggestions.push_back( found_map );

				if( suggestions.size() == MAX_SUGGESTIONS ){
					break;
				}
			}

			if( suggestions.size() == MAX_SUGGESTIONS ){
				break;
			}
		}
	}

	// 如果無法提出任何建議，則不輸出任何內容
	if( suggestions.empty() ){
		return;
	}

	char buffer[CHAT_SIZE_MAX];

	// 建構建議字串
	strcpy(buffer, msg_txt(sd, 205)); // 或許您是指:
	strcat(buffer, "\n");

	for( const char* suggestion : suggestions ){
		strcat(buffer, suggestion);
		strcat(buffer, " ");
	}

	clif_displaymessage(sd->fd, buffer);
}

/*==========================================
 * @rura, @warp, @mapmove
 *------------------------------------------*/
ACMD_FUNC(mapmove)
{
	char map_name[MAP_NAME_LENGTH_EXT];
	unsigned short mapindex;
	short x = 0, y = 0;
	int16 m = -1;

	nullpo_retr(-1, sd);

	memset(map_name, '\0', sizeof(map_name));

	if (!message || !*message ||
		(sscanf(message, "%15s %6hd %6hd", map_name, &x, &y) < 3 &&
		 sscanf(message, "%15[^,],%6hd,%6hd", map_name, &x, &y) < 1)) {
			clif_displaymessage(fd, msg_txt(sd,909)); // 請輸入地圖名稱 (用法: @warp/@rura/@mapmove <地圖名稱> <x> <y>)。
			return -1;
	}

	mapindex = mapindex_name2idx(map_name, nullptr);
	if (mapindex)
		m = map_mapindex2mapid(mapindex);

	if (m < 0) { // m < 0 表示在不同的伺服器！[Kevin]
		clif_displaymessage(fd, msg_txt(sd,1)); // 找不到地圖。

		if (battle_config.warp_suggestions_enabled)
			warp_get_suggestions(sd, map_name);

		return -1;
	}

	if ((x || y) && map_getcell(m, x, y, CELL_CHKNOPASS))
	{	//這是為了防止 pc_setpos 呼叫時印出錯誤訊息。
		clif_displaymessage(fd, msg_txt(sd,2)); // 無效的座標，使用隨機目標格子。
		if (!map_search_freecell(nullptr, m, &x, &y, 10, 10, 1))
			x = y = 0; //無效的格子，使用隨機位置。
	}
	if ((map_getmapflag(m, MF_NOWARPTO) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE)) || !pc_job_can_entermap((enum e_job)sd->status.class_, m, pc_get_group_level(sd))) {
		clif_displaymessage(fd, msg_txt(sd,247)); // 您無權傳送至此地圖。
		return -1;
	}
	if (sd->bl.m >= 0 && map_getmapflag(sd->bl.m, MF_NOWARP) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE)) {
		clif_displaymessage(fd, msg_txt(sd,248)); // 您無權從目前所在地圖傳送。
		return -1;
	}
	if (pc_setpos(sd, mapindex, x, y, CLR_TELEPORT) != SETPOS_OK) {
		clif_displaymessage(fd, msg_txt(sd,1)); // 找不到地圖。
		return -1;
	}

	clif_displaymessage(fd, msg_txt(sd,0)); // 已傳送。
	return 0;
}

/*==========================================
 * 顯示角色所在位置。由 Silent 修正版本。[Skotlex]
 *------------------------------------------*/
ACMD_FUNC(where)
{
	map_session_data* pl_sd;

	nullpo_retr(-1, sd);
	memset(atcmd_player_name, '\0', sizeof atcmd_player_name);

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,910)); // 請輸入角色名稱 (用法: @where <角色名稱>)。
		return -1;
	}

	pl_sd = map_nick2sd(atcmd_player_name,true);
	if (pl_sd == nullptr ||
	    strncmp(pl_sd->status.name, atcmd_player_name, NAME_LENGTH) != 0 ||
	    (pc_has_permission(pl_sd, PC_PERM_HIDE_SESSION) && pc_get_group_level(pl_sd) > pc_get_group_level(sd) && !pc_has_permission(sd, PC_PERM_WHO_DISPLAY_AID))
	) {
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}

	snprintf(atcmd_output, sizeof atcmd_output, "%s %s %d %d", pl_sd->status.name, mapindex_id2name(pl_sd->mapindex), pl_sd->bl.x, pl_sd->bl.y);
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(jumpto)
{
	map_session_data* pl_sd = nullptr;;

	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,911)); // 請輸入角色名稱 (用法: @jumpto/@warpto/@goto <角色名稱/ID>)。
		return -1;
	}

	if((pl_sd=map_nick2sd(atcmd_player_name,true)) == nullptr && (pl_sd=map_charid2sd(atoi(atcmd_player_name))) == nullptr)
	{
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}

	if (pl_sd->bl.m >= 0 && map_getmapflag(pl_sd->bl.m, MF_NOWARPTO) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE))
	{
		clif_displaymessage(fd, msg_txt(sd,247));	// 您無權傳送至此地圖。
		return -1;
	}

	if (sd->bl.m >= 0 && map_getmapflag(sd->bl.m, MF_NOWARP) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE))
	{
		clif_displaymessage(fd, msg_txt(sd,248));	// 您無權從目前所在地圖傳送。
		return -1;
	}

	if( pc_isdead(sd) )
	{
		clif_displaymessage(fd, msg_txt(sd,664)); // 您在死亡狀態下無法使用此指令。
		return -1;
	}

#ifdef Pandas_AutoFarming_System
	// 同圖 jumpto 不會觸發「地圖變更停掛機」，否則會看起來像亂飛
	if (sd->pandas.autofarm)
		pc_autofarm_stop(sd, AF_MSG_REASON_GM_JUMPTO);
	if (sd->pandas.autoassist)
		pc_autoassist_stop(sd);
#endif // Pandas_AutoFarming_System

	pc_setpos(sd, pl_sd->mapindex, pl_sd->bl.x, pl_sd->bl.y, CLR_TELEPORT);
	sprintf(atcmd_output, msg_txt(sd,4), pl_sd->status.name); // 已跳至 %s
 	clif_displaymessage(fd, atcmd_output);

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(jump)
{
	short x = 0, y = 0;

	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	sscanf(message, "%6hd %6hd", &x, &y);

	if (map_getmapflag(sd->bl.m, MF_NOTELEPORT) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE)) {
		clif_displaymessage(fd, msg_txt(sd,248));	// 您無權從目前所在地圖傳送。
		return -1;
	}

	if( pc_isdead(sd) )
	{
		clif_displaymessage(fd, msg_txt(sd,664)); // 您在死亡狀態下無法使用此指令。
		return -1;
	}

	if ((x || y) && map_getcell(sd->bl.m, x, y, CELL_CHKNOPASS))
	{	//這是為了防止 pc_setpos 呼叫時印出錯誤訊息。
		clif_displaymessage(fd, msg_txt(sd,2)); // 無效的座標，使用隨機目標格子。
		if (!map_search_freecell(nullptr, sd->bl.m, &x, &y, 10, 10, 1))
			x = y = 0; //無效的格子，使用隨機位置。
	}

	pc_setpos(sd, sd->mapindex, x, y, CLR_TELEPORT);
	sprintf(atcmd_output, msg_txt(sd,5), sd->bl.x, sd->bl.y); // 已跳至 %d %d
	clif_displaymessage(fd, atcmd_output);
	return 0;
}

/*==========================================
 * 顯示線上角色列表及
 * 各種資訊。
 *------------------------------------------*/
ACMD_FUNC(who) {
	map_session_data* pl_sd = nullptr;;
	struct s_mapiterator *iter = nullptr;	
	char player_name[NAME_LENGTH] = "";
	int count = 0;
	int level = 0;
	StringBuf buf;
	/**
	 * 1 = @who  : Player name, [Title], [Party name], [Guild name]
	 * 2 = @who2 : Player name, [Title], BLvl, JLvl, Job
	 * 3 = @who3 : [CID/AID] Player name [Title], Map, X, Y
	 */
	int display_type = 1;
	int map_id = -1;

	nullpo_retr(-1, sd);

	if (strstr(command, "map") != nullptr) {
		char map_name[MAP_NAME_LENGTH_EXT] = "";
		if (sscanf(message, "%15s %23s", map_name, player_name) < 1 || (map_id = map_mapname2mapid(map_name)) < 0)
			map_id = sd->bl.m;
	} else {
		sscanf(message, "%23s", player_name);
	}

	if (strstr(command, "2") != nullptr)
		display_type = 2;
	else if (strstr(command, "3") != nullptr)
		display_type = 3;

	level = pc_get_group_level(sd);
	StringBuf_Init(&buf);

	iter = mapit_getallusers();
	for (pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter))	{
		if (!((pc_has_permission(pl_sd, PC_PERM_HIDE_SESSION) || pc_isinvisible(pl_sd)) && pc_get_group_level(pl_sd) > level)) { // 你只能查看同等級或更低等級的玩家
			if (stristr(pl_sd->status.name, player_name) == nullptr // 不區分大小寫搜尋
				|| (map_id >= 0 && pl_sd->bl.m != map_id))
				continue;
			switch (display_type) {
				case 2: {
					StringBuf_Printf(&buf, msg_txt(sd,343), pl_sd->status.name); // "Name: %s "
					if (pc_get_group_id(pl_sd) > 0) // 玩家頭銜，如果存在
						StringBuf_Printf(&buf, msg_txt(sd,344),pl_sd->group->name.c_str()); // "(%s) "
					StringBuf_Printf(&buf, msg_txt(sd,347), pl_sd->status.base_level, pl_sd->status.job_level,
						job_name(pl_sd->status.class_)); // "| Lv:%d/%d | Job: %s"
					break;
				}
				case 3: {
					if (pc_has_permission(sd, PC_PERM_WHO_DISPLAY_AID))
						StringBuf_Printf(&buf, msg_txt(sd,912), pl_sd->status.char_id, pl_sd->status.account_id);	// "(CID:%d/AID:%d) "
					StringBuf_Printf(&buf, msg_txt(sd,343), pl_sd->status.name); // "Name: %s "
					if (pc_get_group_id(pl_sd) > 0) // 玩家頭銜，如果存在
						StringBuf_Printf(&buf, msg_txt(sd,344), pl_sd->group->name.c_str()); // "(%s) "
					StringBuf_Printf(&buf, msg_txt(sd,348), mapindex_id2name(pl_sd->mapindex), pl_sd->bl.x, pl_sd->bl.y); // "| Location: %s %d %d"
					break;
				}
				default: {
					struct party_data *p = party_search(pl_sd->status.party_id);
					auto &g = pl_sd->guild;

					StringBuf_Printf(&buf, msg_txt(sd,343), pl_sd->status.name); // "Name: %s "
					if (pc_get_group_id(pl_sd) > 0) // 玩家頭銜，如果存在
						StringBuf_Printf(&buf, msg_txt(sd,344), pl_sd->group->name.c_str()); // "(%s) "
					if (p != nullptr)
						StringBuf_Printf(&buf, msg_txt(sd,345), p->party.name); // " | Party: '%s'"
					if (g != nullptr)
						StringBuf_Printf(&buf, msg_txt(sd,346), g->guild.name); // " | Guild: '%s'"
					break;
				}
			}
			clif_displaymessage(fd, StringBuf_Value(&buf));
			StringBuf_Clear(&buf);
			count++;
		}
	}
	mapit_free(iter);

	if (map_id < 0) {
		if (count == 0)
			StringBuf_Printf(&buf, msg_txt(sd,28)); // 找不到玩家。
		else if (count == 1)
			StringBuf_Printf(&buf, msg_txt(sd,29)); // 1 player found.
		else
			StringBuf_Printf(&buf, msg_txt(sd,30), count); // %d players found.
	} else {
		struct map_data *mapdata = map_getmapdata(map_id);

		if (count == 0)
			StringBuf_Printf(&buf, msg_txt(sd,54), mapdata->name); // No player found in map '%s'.
		else if (count == 1)
			StringBuf_Printf(&buf, msg_txt(sd,55), mapdata->name); // 1 player found in map '%s'.
		else
			StringBuf_Printf(&buf, msg_txt(sd,56), count, mapdata->name); // %d players found in map '%s'.
	}
	clif_displaymessage(fd, StringBuf_Value(&buf));
	StringBuf_Destroy(&buf);
	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(whogm)
{
	map_session_data* pl_sd;
	struct s_mapiterator* iter;
	int j, count;
	int level;
	char match_text[CHAT_SIZE_MAX];
	char player_name[NAME_LENGTH];
	struct party_data *p;

	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));
	memset(match_text, '\0', sizeof(match_text));
	memset(player_name, '\0', sizeof(player_name));

	if (sscanf(message, "%255[^\n]", match_text) < 1)
		strcpy(match_text, "");
	for (j = 0; match_text[j]; j++)
		match_text[j] = TOLOWER(match_text[j]);

	count = 0;
	level = pc_get_group_level(sd);

	iter = mapit_getallusers();
	for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) )
	{
		int pl_level = pc_get_group_level(pl_sd);
		if (!pl_level)
			continue;

		if (match_text[0])
		{
			memcpy(player_name, pl_sd->status.name, NAME_LENGTH);
			for (j = 0; player_name[j]; j++)
				player_name[j] = TOLOWER(player_name[j]);
			// 不區分大小寫搜尋
			if (strstr(player_name, match_text) == nullptr)
				continue;
		}
		if (pl_level > level) {
			if (pc_isinvisible(pl_sd))
				continue;
			sprintf(atcmd_output, msg_txt(sd,913), pl_sd->status.name); // Name: %s (GM)
			clif_displaymessage(fd, atcmd_output);
			count++;
			continue;
		}

		sprintf(atcmd_output, msg_txt(sd,914), // Name: %s (GM:%d) | Location: %s %d %d
			pl_sd->status.name, pl_level,
			mapindex_id2name(pl_sd->mapindex), pl_sd->bl.x, pl_sd->bl.y);
		clif_displaymessage(fd, atcmd_output);

		sprintf(atcmd_output, msg_txt(sd,915), // BLvl: %d | Job: %s (Lvl: %d)
			pl_sd->status.base_level,
			job_name(pl_sd->status.class_), pl_sd->status.job_level);
		clif_displaymessage(fd, atcmd_output);

		p = party_search(pl_sd->status.party_id);
		auto &g = pl_sd->guild;

		sprintf(atcmd_output,msg_txt(sd,916),	// Party: '%s' | Guild: '%s'
			p?p->party.name:msg_txt(sd,917), g?g->guild.name:msg_txt(sd,917));	// None.

		clif_displaymessage(fd, atcmd_output);
		count++;
	}
	mapit_free(iter);

	if (count == 0)
		clif_displaymessage(fd, msg_txt(sd,150)); // No GM found.
	else if (count == 1)
		clif_displaymessage(fd, msg_txt(sd,151)); // 1 GM found.
	else {
		sprintf(atcmd_output, msg_txt(sd,152), count); // %d GMs found.
		clif_displaymessage(fd, atcmd_output);
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(save)
{
	nullpo_retr(-1, sd);

	if( map_getmapdata(sd->bl.m)->instance_id ) {
		clif_displaymessage(fd, msg_txt(sd,383)); // You cannot create a savepoint in an instance.
		return 1;
	}

	pc_setsavepoint(sd, sd->mapindex, sd->bl.x, sd->bl.y);
	if (sd->status.pet_id > 0 && sd->pd)
		intif_save_petdata(sd->status.account_id, &sd->pd->pet);

	chrif_save(sd, CSAVE_NORMAL);

	clif_displaymessage(fd, msg_txt(sd,6)); // Your save point has been changed.

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(load){
	nullpo_retr(-1, sd);

	uint16 mapindex = mapindex_name2id( sd->status.save_point.map );

	int16 m = map_mapindex2mapid( mapindex );

	if (m >= 0 && map_getmapflag(m, MF_NOWARPTO) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE)) {
		clif_displaymessage(fd, msg_txt(sd,249));	// You are not authorized to warp to your save map.
		return -1;
	}
	if (sd->bl.m >= 0 && map_getmapflag(sd->bl.m, MF_NOWARP) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE)) {
		clif_displaymessage(fd, msg_txt(sd,248));	// 您無權從目前所在地圖傳送。
		return -1;
	}

	pc_setpos( sd, mapindex, sd->status.save_point.x, sd->status.save_point.y, CLR_OUTSIGHT );
	clif_displaymessage(fd, msg_txt(sd,7)); // Warping to save point..

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(speed)
{
	short speed;

	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%6hd", &speed) < 1) {
		sprintf(atcmd_output, msg_txt(sd,918), MIN_WALK_SPEED, MAX_WALK_SPEED); // Please enter a speed value (usage: @speed <%d-%d>).
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	sd->state.permanent_speed = 0; // 設回預設速度時移除鎖定。

	if (speed < 0)
		sd->base_status.speed = DEFAULT_WALK_SPEED;
	else
		sd->base_status.speed = cap_value(speed, MIN_WALK_SPEED, MAX_WALK_SPEED);

	if (sd->base_status.speed != DEFAULT_WALK_SPEED) {
		sd->state.permanent_speed = 1; // 設為非預設速度時設定鎖定。
		clif_displaymessage(fd, msg_txt(sd,8)); // Speed changed.
	} else
		clif_displaymessage(fd, msg_txt(sd,389)); // Speed returned to normal.

	status_calc_bl(&sd->bl, { SCB_SPEED });

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(storage)
{
	nullpo_retr(-1, sd);

	if (sd->npc_id || sd->state.vending || sd->state.buyingstore || sd->state.trading || sd->state.storage_flag)
		return -1;

	if (storage_storageopen(sd) == 1)
	{	//已經開啟。
		clif_displaymessage(fd, msg_txt(sd,250)); // You have already opened your storage. Close it first.
		return -1;
	}

	clif_displaymessage(fd, msg_txt(sd,919)); // Storage opened.

	return 0;
}


/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(guildstorage)
{
	nullpo_retr(-1, sd);

	if (sd->npc_id || sd->state.vending || sd->state.buyingstore || sd->state.trading)
		return -1;

	switch (storage_guild_storageopen(sd)) {
		case GSTORAGE_OPEN:
			clif_displaymessage(fd, msg_txt(sd, 920)); // Guild storage opened.
			break;
		case GSTORAGE_STORAGE_ALREADY_OPEN:
			clif_displaymessage(fd, msg_txt(sd, 250)); // You have already opened your storage. Close it first.
			return -1;
		case GSTORAGE_ALREADY_OPEN:
			clif_displaymessage(fd, msg_txt(sd, 251)); // You have already opened your guild storage. Close it first.
			return -1;
		case GSTORAGE_NO_GUILD:
			clif_displaymessage(fd, msg_txt(sd, 252)); // You are not in a guild.
			return -1;
		case GSTORAGE_NO_STORAGE:
			clif_displaymessage(fd, msg_txt(sd, 786)); // The guild does not have a guild storage.
			return -1;
		case GSTORAGE_NO_PERMISSION:
			clif_displaymessage(fd, msg_txt(sd, 787)); // You do not have permission to use the guild storage.
			return -1;
	}
	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(option)
{
	int param1 = 0, param2 = 0, param3 = 0;
	nullpo_retr(-1, sd);

	if (!message || !*message || sscanf(message, "%11d %11d %11d", &param1, &param2, &param3) < 1 || param1 < 0 || param2 < 0 || param3 < 0)
	{// 無法匹配參數，因此通知使用者可用選項
		const char* text;

		// 嘗試尋找此指令的設定資訊
		text = atcommand_help_string( command );

		// 通知使用者需要輸入一個選項
		clif_displaymessage(fd, msg_txt(sd,921)); // Please enter at least one option.

		if( text )
		{// 傳送與此指令相關聯的說明文字
			clif_displaymessage( fd, text );
		}

		return -1;
	}

	sd->sc.opt1 = param1;
	sd->sc.opt2 = param2;
	pc_setoption(sd, param3);

	clif_displaymessage(fd, msg_txt(sd,9)); // Options changed.

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(hide)
{
	nullpo_retr(-1, sd);
	if (pc_isinvisible(sd)) {
		sd->sc.option &= ~OPTION_INVISIBLE;
		if (sd->disguise)
			status_set_viewdata(&sd->bl, sd->disguise);
		else
			status_set_viewdata(&sd->bl, sd->status.class_);
		clif_displaymessage(fd, msg_txt(sd,10)); // Invisible: Off

		// 增加地圖上的 PVP 玩家數量
		map_getmapdata(sd->bl.m)->users_pvp++;

		if( !battle_config.pk_mode && map_getmapflag(sd->bl.m, MF_PVP) && !map_getmapflag(sd->bl.m, MF_PVP_NOCALCRANK) )
		{// 註冊玩家以進行排名計算
			sd->pvp_timer = add_timer( gettick() + 200, pc_calc_pvprank_timer, sd->bl.id, 0 );
		}
		//錯誤回報:2266
		map_foreachinmovearea(clif_insight, &sd->bl, AREA_SIZE, sd->bl.x, sd->bl.y, BL_ALL, &sd->bl);
	} else {
		sd->sc.option |= OPTION_INVISIBLE;
		sd->vd.class_ = JT_INVISIBLE;
		clif_displaymessage(fd, msg_txt(sd,11)); // Invisible: On

		// 減少地圖上的 PVP 玩家數量
		map_getmapdata(sd->bl.m)->users_pvp--;

		if( map_getmapflag(sd->bl.m, MF_PVP) && !map_getmapflag(sd->bl.m, MF_PVP_NOCALCRANK) && sd->pvp_timer != INVALID_TIMER )
		{// 取消玩家的排名註冊
			delete_timer( sd->pvp_timer, pc_calc_pvprank_timer );
			sd->pvp_timer = INVALID_TIMER;
		}
	}
	clif_changeoption(&sd->bl);

	return 0;
}

/*==========================================
 * 變更角色的職業
 *------------------------------------------*/
ACMD_FUNC(jobchange)
{
	int job = 0, upper = 0;
	const char* text;
	nullpo_retr(-1, sd);

    if (!message || !*message || sscanf(message, "%11d %11d", &job, &upper) < 1) {
		int i;
		bool found = false;

		upper = 0;

		// 一般職業
		for( i = JOB_NOVICE; i < JOB_MAX_BASIC && !found; i++ ) {
			if (strncmpi(message, job_name(i), 16) == 0) {
				job = i;
				found = true;
			}
		}

		// 進階職業、寶寶職業、三轉和四轉
		for( i = JOB_NOVICE_HIGH; i < JOB_MAX && !found; i++ ) {
			if (strncmpi(message, job_name(i), 16) == 0) {
				job = i;
				found = true;
			}
		}

		if (!found) {
			text = atcommand_help_string(command);
			if (text)
				clif_displaymessage(fd, text);
			return -1;
		}
	}

	if (job == JOB_KNIGHT2 || job == JOB_CRUSADER2 || job == JOB_WEDDING || job == JOB_XMAS || job == JOB_SUMMER || job == JOB_HANBOK || job == JOB_OKTOBERFEST
		|| job == JOB_LORD_KNIGHT2 || job == JOB_PALADIN2 || job == JOB_BABY_KNIGHT2 || job == JOB_BABY_CRUSADER2 || job == JOB_STAR_GLADIATOR2
		|| (job >= JOB_RUNE_KNIGHT2 && job <= JOB_MECHANIC_T2) || (job >= JOB_BABY_RUNE_KNIGHT2 && job <= JOB_BABY_MECHANIC2) || job == JOB_BABY_STAR_GLADIATOR2
		|| job == JOB_STAR_EMPEROR2 || job == JOB_BABY_STAR_EMPEROR2 || job == JOB_SUMMER2
		|| (job >= JOB_WINDHAWK2 && job <= JOB_IMPERIAL_GUARD2) || job == JOB_SKY_EMPEROR2)
	{ // 禁止直接轉換為虛擬職業
		clif_displaymessage(fd, msg_txt(sd,923)); //"You can not change to this job by command."
		return 0;
	}

	if (pcdb_checkid(job))
	{
		if (pc_jobchange(sd, job, upper))
			clif_displaymessage(fd, msg_txt(sd,12)); // Your job has been changed.
		else {
			clif_displaymessage(fd, msg_txt(sd,155)); // You are unable to change your job.
			return -1;
		}
	} else {
		text = atcommand_help_string(command);
		if (text)
			clif_displaymessage(fd, text);
		return -1;
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(kill)
{
	nullpo_retr(-1, sd);
	status_kill(&sd->bl);
	clif_displaymessage(sd->fd, msg_txt(sd,13)); // A pity! You've died.
	if (fd != sd->fd)
		clif_displaymessage(fd, msg_txt(sd,14)); // Character killed.
	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(alive)
{
	nullpo_retr(-1, sd);
	if (!status_revive(&sd->bl, 100, 100))
	{
		clif_displaymessage(fd, msg_txt(sd,667)); // You're not dead.
		return -1;
	}
	clif_skill_nodamage(&sd->bl,&sd->bl,ALL_RESURRECTION,4,1);
	clif_displaymessage(fd, msg_txt(sd,16)); // You've been revived! It's a miracle!
	return 0;
}

/*==========================================
 * +kamic [LuzZza]
 *------------------------------------------*/
ACMD_FUNC(kami)
{
	unsigned long color=0;
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if(*(command + 5) != 'c' && *(command + 5) != 'C') {
		if (!message || !*message) {
			clif_displaymessage(fd, msg_txt(sd,980)); // Please enter a message (usage: @kami <message>).
			return -1;
		}

		sscanf(message, "%255[^\n]", atcmd_output);
		if (strstr(command, "l") != nullptr)
			clif_broadcast(&sd->bl, atcmd_output, strlen(atcmd_output) + 1, BC_DEFAULT, ALL_SAMEMAP);
		else
			intif_broadcast(atcmd_output, strlen(atcmd_output) + 1, (*(command + 5) == 'b' || *(command + 5) == 'B') ? BC_BLUE : BC_DEFAULT);
	} else {
		if(!message || !*message || (sscanf(message, "%20lx %199[^\n]", &color, atcmd_output) < 2)) {
			clif_displaymessage(fd, msg_txt(sd,981)); // Please enter color and message (usage: @kamic <color> <message>).
			return -1;
		}

		if(color > 0xFFFFFF) {
			clif_displaymessage(fd, msg_txt(sd,982)); // Invalid color.
			return -1;
		}
		intif_broadcast2(atcmd_output, strlen(atcmd_output) + 1, color, 0x190, 12, 0, 0);
	}
	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(heal)
{
	int hp = 0, sp = 0; // [Valaris] 感謝 fov
	nullpo_retr(-1, sd);

	sscanf(message, "%11d %11d", &hp, &sp);

	// 一些溢位檢查
	if( hp == INT_MIN ) hp++;
	if( sp == INT_MIN ) sp++;

	if ( hp == 0 && sp == 0 ) {
		if (!status_percent_heal(&sd->bl, 100, 100))
			clif_displaymessage(fd, msg_txt(sd,157)); // HP and SP have already been recovered.
		else
			clif_displaymessage(fd, msg_txt(sd,17)); // HP, SP recovered.
		return 0;
	}

	if ( hp > 0 && sp >= 0 ) {
		if(!status_heal(&sd->bl, hp, sp, 0))
			clif_displaymessage(fd, msg_txt(sd,157)); // HP and SP are already with the good value.
		else
			clif_displaymessage(fd, msg_txt(sd,17)); // HP, SP recovered.
		return 0;
	}

	if ( hp < 0 && sp <= 0 ) {
		status_damage(nullptr, &sd->bl, -hp, -sp, 0, 0, 0);
		clif_damage(&sd->bl,&sd->bl, gettick(), 0, 0, -hp, 0, DMG_ENDURE, 0, false);
		clif_displaymessage(fd, msg_txt(sd,156)); // HP or/and SP modified.
		return 0;
	}

	//正負號相反。
	if ( hp ) {
		if (hp > 0)
			status_heal(&sd->bl, hp, 0, 0);
		else {
			status_damage(nullptr, &sd->bl, -hp, 0, 0, 0, 0);
			clif_damage(&sd->bl,&sd->bl, gettick(), 0, 0, -hp, 0, DMG_ENDURE, 0, false);
		}
	}

	if ( sp ) {
		if (sp > 0)
			status_heal(&sd->bl, 0, sp, 0);
		else
			status_damage(nullptr, &sd->bl, 0, -sp, 0, 0, 0);
	}

	clif_displaymessage(fd, msg_txt(sd,156)); // HP or/and SP modified.
	return 0;
}

/*==========================================
* 恢復 AP 並允許精確調整。[Rytech]
*------------------------------------------*/
ACMD_FUNC(healap)
{
	int ap = 0;
	nullpo_retr(-1, sd);

	sscanf(message, "%11d", &ap);

	// 溢位檢查。
	if (ap == INT_MIN) ap++;

	if (ap == 0) {
		if (!status_percent_heal(&sd->bl, 0, 0, 100))
			clif_displaymessage(fd, msg_txt(sd, 823));// AP have already been recovered.
		else
			clif_displaymessage(fd, msg_txt(sd, 821));// AP recovered.
		return 0;
	}else if (ap > 0) {
		if (!status_heal(&sd->bl, 0, 0, ap, 0))
			clif_displaymessage(fd, msg_txt(sd, 823));// AP have already been recovered.
		else
			clif_displaymessage(fd, msg_txt(sd, 821));// AP recovered.
		return 0;
	}else{
		status_damage(nullptr, &sd->bl, 0, 0, -ap, 0, 0, 0);
		clif_displaymessage(fd, msg_txt(sd, 822));// AP modified.
		return 0;
	}
}

/*==========================================
 * [自由仙境] GM 指令不可產生商城點數／P點道具 (2026-10-10)
 * 所有群組 (含 all_commands) 一律擋, 腳本正常發點不受影響
 *------------------------------------------*/
static const t_itemid atcommand_nocash_itemlist[] = {
	39116, // 線上積分轉蛋 (5% P點 +1)
	39131, // 月圓中秋限定禮盒 (開出商城點數)
	39168, 39169, 39170, 39171, // 商城點數券 1/10/100/1000 點
	39255, // 新人獎勵箱 (F_NewbieBox: P點 +150)
	39250, // 推廣寶石 (promo_gem_barter: 6 個換商城點數券 100 點)
	39123, 39124, 39125, 39126, 39127, 39128, // 中秋集字「中秋節快樂月」(兌換月圓中秋限定禮盒)
	39129, // 中秋團圓禮盒 (開出「月」)
};

static bool atcommand_is_nocash_item(t_itemid nameid) {
	if (nameid == 0)
		return false;
	for (t_itemid id : atcommand_nocash_itemlist) {
		if (id == nameid)
			return true;
	}
#ifdef Pandas_Struct_Item_Data_Script_Plaintext
	std::shared_ptr<item_data> idata = item_db.find(nameid);
	if (idata != nullptr) {
		const char* scripts[] = {
			idata->pandas.script_plaintext.script.c_str(),
			idata->pandas.script_plaintext.equip_script.c_str(),
			idata->pandas.script_plaintext.unequip_script.c_str(),
		};
		for (const char* s : scripts) {
			if (stristr(s, "cashpoints") || stristr(s, "kafrapoints") || stristr(s, "F_NewbieBox"))
				return true;
		}
	}
#endif // Pandas_Struct_Item_Data_Script_Plaintext
	return false;
}

/// 被擋時回傳 true 並通知 GM
static bool atcommand_block_nocash_item(const int fd, map_session_data* sd, t_itemid nameid, const char* command) {
	if (!atcommand_is_nocash_item(nameid))
		return false;
	clif_displaymessage(fd, "此道具會產生商城點數（P點），GM 指令禁止建立。");
	ShowWarning("atcommand: blocked cash-point item %u via '%s' on char '%s' (AID %d).\n", nameid, command, sd ? sd->status.name : "?", sd ? sd->status.account_id : 0);
	return true;
}

/// 卡槽: 非鍛造／製作／寵物蛋時檢查 4 格
static bool atcommand_block_nocash_cards(const int fd, map_session_data* sd, const int* cards, const char* command) {
	if (itemdb_isspecial(cards[0]))
		return false;
	for (int i = 0; i < MAX_SLOTS; i++) {
		if (cards[i] > 0 && atcommand_block_nocash_item(fd, sd, cards[i], command))
			return true;
	}
	return false;
}

static bool atcommand_is_nocash_var(const char* name) {
	static const char* blocked[] = { "#CASHPOINTS", "#KAFRAPOINTS", "#NEWBIE_BOX_GOT", "#ONLINE_POINT", "ONLINE_POINT" };
	for (const char* b : blocked) {
		if (strcmpi(name, b) == 0)
			return true;
	}
	return false;
}

/*==========================================
 * @item 指令 (用法: @item <itemdid1:itemid2:itemname:..> <quantity>) (由 [Yor] 為 pet_egg 修改)
 * @itembound 指令 (用法: @itembound <name/id_of_item> <quantity> <bound_type>)
 *------------------------------------------*/
ACMD_FUNC(item)
{
	char item_name[100];
	int number = 0, bound = BOUND_NONE;
	char flag = 0;
	char *itemlist;

	nullpo_retr(-1, sd);
	memset(item_name, '\0', sizeof(item_name));

	parent_cmd = atcommand_alias_db.checkAlias(command+1);

	if (!strcmpi(parent_cmd,"itembound")) {
		if (!message || !*message || (
			sscanf(message, "\"%99[^\"]\" %11d %11d", item_name, &number, &bound) < 3 &&
			sscanf(message, "%99s %11d %11d", item_name, &number, &bound) < 3))
		{
			clif_displaymessage(fd, msg_txt(sd,295)); // Please enter an item name or ID (usage: @item <item name/ID> <quantity> <bound_type>).
			clif_displaymessage(fd, msg_txt(sd,298)); // 無效的綁定類型
			return -1;
		}
		if( bound <= BOUND_NONE || bound >= BOUND_MAX ) {
			clif_displaymessage(fd, msg_txt(sd,298)); // 無效的綁定類型
			return -1;
		}
	} else if (!message || !*message || (
		sscanf(message, "\"%99[^\"]\" %11d", item_name, &number) < 1 &&
		sscanf(message, "%99s %11d", item_name, &number) < 1
	)) {
		clif_displaymessage(fd, msg_txt(sd,983)); // Please enter an item name or ID (usage: @item <item name/ID> <quantity>).
		return -1;
	}

	std::vector<std::shared_ptr<item_data>> items;
	itemlist = strtok(item_name, ":");

	while( itemlist != nullptr ){
		std::shared_ptr<item_data> item = item_db.searchname( itemlist );

		if( item == nullptr ){
			item = item_db.find( strtoul( itemlist, nullptr, 10 ) );
		}

		if( item == nullptr ){
			clif_displaymessage(fd, msg_txt(sd,19)); // 無效的物品 ID 或名稱。
			return -1;
		}

		if( atcommand_block_nocash_item( fd, sd, item->nameid, command ) ){
			return -1;
		}

		items.push_back( item );
		itemlist = strtok(nullptr, ":"); //下一個物品行
	}

	if (number <= 0)
		number = 1;
	int get_count = number;

	// 產生列表中的物品
	for( const auto& item : items ){
		t_itemid item_id = item->nameid;

		//檢查是否可堆疊。
		if( !itemdb_isstackable2( item.get() ) ){
			get_count = 1;
		}

		for( int i = 0; i < number; i += get_count ){
			// 如果不是寵物蛋
			if (!pet_create_egg(sd, item_id)) {
				struct item item_tmp = {};

				item_tmp.nameid = item_id;
				item_tmp.identify = 1;
				item_tmp.bound = bound;
				if ((flag = pc_additem(sd, &item_tmp, get_count, LOG_TYPE_COMMAND)))
					clif_additem(sd, 0, 0, flag);
			}
		}
	}

	if (flag == 0)
		clif_displaymessage(fd, msg_txt(sd,18)); // 物品已建立。
	return 0;
}

/*==========================================
 * @itemall 指令 (用法: @itemall <物品名稱/ID> {<數量>})
 * 發送物品給所有線上玩家（含施術者）
 *------------------------------------------*/
ACMD_FUNC(itemall)
{
	char item_name[100];
	int number = 0;
	int count = 0, fail = 0;
	map_session_data* pl_sd;
	struct s_mapiterator* iter;

	nullpo_retr(-1, sd);
	memset(item_name, '\0', sizeof(item_name));

	if (!message || !*message || (
		sscanf(message, "\"%99[^\"]\" %11d", item_name, &number) < 1 &&
		sscanf(message, "%99s %11d", item_name, &number) < 1
	)) {
		clif_displaymessage(fd, "請輸入物品名稱或 ID（用法：@itemall <物品名稱/ID> {<數量>}）。");
		return -1;
	}

	if (number <= 0)
		number = 1;

	std::shared_ptr<item_data> item = item_db.searchname(item_name);
	if (item == nullptr)
		item = item_db.find(strtoul(item_name, nullptr, 10));

	if (item == nullptr) {
		clif_displaymessage(fd, msg_txt(sd,19)); // 無效的物品 ID 或名稱。
		return -1;
	}

	if (atcommand_block_nocash_item(fd, sd, item->nameid, command))
		return -1;

	t_itemid item_id = item->nameid;
	int get_count = number;

	// 不可堆疊物品每次只給 1 個
	if (!itemdb_isstackable2(item.get()))
		get_count = 1;

	iter = mapit_getallusers();
	for (pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter)) {
		char flag = 0;
		bool ok = true;

		for (int i = 0; i < number; i += get_count) {
			if (!pet_create_egg(pl_sd, item_id)) {
				struct item item_tmp = {};

				item_tmp.nameid = item_id;
				item_tmp.identify = 1;
				if ((flag = pc_additem(pl_sd, &item_tmp, get_count, LOG_TYPE_COMMAND))) {
					clif_additem(pl_sd, 0, 0, flag);
					ok = false;
					break;
				}
			}
		}

		if (ok) {
			count++;
			sprintf(atcmd_output, "收到 GM 發送的物品：%s x%d", item->name.c_str(), number);
			clif_displaymessage(pl_sd->fd, atcmd_output);
		} else {
			fail++;
		}
	}
	mapit_free(iter);

	sprintf(atcmd_output, "已發送 %s（%u）x%d 給 %d 名線上玩家。", item->name.c_str(), item_id, number, count);
	clif_displaymessage(fd, atcmd_output);
	if (fail > 0) {
		sprintf(atcmd_output, "有 %d 名玩家因背包不足等原因未能收到。", fail);
		clif_displaymessage(fd, atcmd_output);
	}

	return 0;
}

/*==========================================
 * @itemmap 指令 (用法: @itemmap <物品名稱/ID> {<數量>})
 * 發送物品給與施術者同一張地圖的線上玩家（含施術者）
 *------------------------------------------*/
ACMD_FUNC(itemmap)
{
	char item_name[100];
	int number = 0;
	int count = 0, fail = 0;
	map_session_data* pl_sd;
	struct s_mapiterator* iter;
	int16 map_id;

	nullpo_retr(-1, sd);
	memset(item_name, '\0', sizeof(item_name));

	if (!message || !*message || (
		sscanf(message, "\"%99[^\"]\" %11d", item_name, &number) < 1 &&
		sscanf(message, "%99s %11d", item_name, &number) < 1
	)) {
		clif_displaymessage(fd, "請輸入物品名稱或 ID（用法：@itemmap <物品名稱/ID> {<數量>}）。");
		return -1;
	}

	if (number <= 0)
		number = 1;

	std::shared_ptr<item_data> item = item_db.searchname(item_name);
	if (item == nullptr)
		item = item_db.find(strtoul(item_name, nullptr, 10));

	if (item == nullptr) {
		clif_displaymessage(fd, msg_txt(sd,19)); // 無效的物品 ID 或名稱。
		return -1;
	}

	if (atcommand_block_nocash_item(fd, sd, item->nameid, command))
		return -1;

	t_itemid item_id = item->nameid;
	int get_count = number;
	map_id = sd->bl.m;

	// 不可堆疊物品每次只給 1 個
	if (!itemdb_isstackable2(item.get()))
		get_count = 1;

	iter = mapit_getallusers();
	for (pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter)) {
		char flag = 0;
		bool ok = true;

		if (pl_sd->bl.m != map_id)
			continue;

		for (int i = 0; i < number; i += get_count) {
			if (!pet_create_egg(pl_sd, item_id)) {
				struct item item_tmp = {};

				item_tmp.nameid = item_id;
				item_tmp.identify = 1;
				if ((flag = pc_additem(pl_sd, &item_tmp, get_count, LOG_TYPE_COMMAND))) {
					clif_additem(pl_sd, 0, 0, flag);
					ok = false;
					break;
				}
			}
		}

		if (ok) {
			count++;
			sprintf(atcmd_output, "收到 GM 發送的物品：%s x%d", item->name.c_str(), number);
			clif_displaymessage(pl_sd->fd, atcmd_output);
		} else {
			fail++;
		}
	}
	mapit_free(iter);

	sprintf(atcmd_output, "已在地圖 %s 發送 %s（%u）x%d 給 %d 名玩家。",
		mapindex_id2name(sd->mapindex), item->name.c_str(), item_id, number, count);
	clif_displaymessage(fd, atcmd_output);
	if (fail > 0) {
		sprintf(atcmd_output, "有 %d 名玩家因背包不足等原因未能收到。", fail);
		clif_displaymessage(fd, atcmd_output);
	}

	return 0;
}

#ifdef Pandas_AutoFarming_System
#define AUTOFARM_CMD_COOLDOWN 2000 // scan／自動拾取設定冷卻（毫秒）

// 冷卻檢查：未冷卻完回傳剩餘毫秒；可用時記下本次時間並回傳 0（2026-10-18 autofarmfix）
static int atcmd_autofarm_cooldown(map_session_data *sd, const char *var, int cd_ms)
{
	t_tick now = gettick();
	int64 last = pc_readreg2(sd, var);
	if (last != 0) {
		t_tick diff = DIFF_TICK(now, (t_tick)last);
		if (diff >= 0 && diff < cd_ms)
			return (int)(cd_ms - diff);
	}
	pc_setreg2(sd, var, (int64)now);
	return 0;
}

// 與自動掛機啟動相同的 VIP 門檻（pc_autofarm_start）
static bool atcmd_autofarm_vip_ok(map_session_data *sd)
{
#ifdef VIP_ENABLE
	if (!pc_isvip(sd))
		return false;
#endif
	sd->pandas.cached_vip_level = -1;
	return pc_autofarm_get_vip_level(sd) >= 1;
}

// 快捷鍵綁定時提醒：該格不是攻擊技能則掛機不會施放
static void atcmd_autofarm_warn_fx_key(map_session_data *sd, int fd, int key)
{
	if (key < 1 || key > 9 || key - 1 >= MAX_HOTKEYS_DB)
		return;
	const struct hotkey &hk = sd->status.hotkeys[key - 1];
	if (hk.type == 1 && hk.id != 0 && !pc_autofarm_fx_skill_offensive((uint16)hk.id)) {
		char msg[160];
		sprintf(msg, "[自動掛機] 注意：F%d 目前不是攻擊技能，掛機不會施放（只允許傷害技能）。", key);
		clif_displaymessage(fd, msg);
	}
}

// 套用單一掛機設定。quiet＝true 時只在失敗時顯示訊息（mset 用）。回傳是否套用成功
static bool atcmd_autofarm_apply(map_session_data *sd, int fd, const char *key, int val, bool quiet)
{
	char out_msg[192] = {0};
	auto say = [&](const char *msg) { if (!quiet) clif_displaymessage(fd, msg); };
	auto K = [&](const char *a, const char *b) { return strcmpi(key, a) == 0 || strcmpi(key, b) == 0; };

	if (K("hp", "hp")) {
		val = cap_value(val, 0, 99);
		pc_setreg2(sd, "autofarm_hp_pct", val);
		sd->pandas.autofarm_hp_percent = val;
		sprintf(out_msg, "[自動掛機] HP 喝水閾值已設定為 %d%%", val);
		say(out_msg);
		return true;
	} else if (K("hp2_pct", "hp2")) {
		val = cap_value(val, 0, 99);
		pc_setreg2(sd, "autofarm_hp2_pct", val);
		sd->pandas.autofarm_hp2_percent = val;
		sprintf(out_msg, "[自動掛機] 緊急保命 HP 門檻已設定為 %d%%", val);
		say(out_msg);
		return true;
	} else if (K("hp2_item", "hi2")) {
		std::shared_ptr<item_data> itd = (val > 0) ? item_db.find(val) : nullptr;
		if (val < 0 || (val > 0 && !itd)) {
			sprintf(out_msg, "[自動掛機] 找不到道具 ID: %d，緊急保命補品未變更。", val);
			clif_displaymessage(fd, out_msg);
			return false;
		}
		pc_setreg2(sd, "autofarm_hp2_item", val);
		sd->pandas.autofarm_hp2_itemid = val;
		say(itd ? "[自動掛機] 緊急保命 HP 補品已更新。" : "[自動掛機] 緊急保命 HP 補品已清除。");
		return true;
	} else if (K("sp", "sp")) {
		val = cap_value(val, 0, 99);
		pc_setreg2(sd, "autofarm_sp_pct", val);
		sd->pandas.autofarm_sp_percent = val;
		sprintf(out_msg, "[自動掛機] SP 補魔閾值已設定為 %d%%", val);
		say(out_msg);
		return true;
	} else if (K("hp_item", "hi") || K("sp_item", "si")) {
		bool is_hp = K("hp_item", "hi");
		std::shared_ptr<item_data> itd = (val > 0) ? item_db.find(val) : nullptr;
		if (val < 0 || (val > 0 && !itd)) {
			sprintf(out_msg, "[自動掛機] 找不到道具 ID: %d，%s補品未變更。", val, is_hp ? "HP " : "SP ");
			clif_displaymessage(fd, out_msg);
			return false;
		}
		pc_setreg2(sd, is_hp ? "autofarm_hp_item" : "autofarm_sp_item", val);
		if (is_hp)
			sd->pandas.autofarm_hp_itemid = val;
		else
			sd->pandas.autofarm_sp_itemid = val;
		if (itd)
			sprintf(out_msg, "[自動掛機] %s補品指定為：%s (ID: %d)", is_hp ? "HP " : "SP ", itd->name.c_str(), val);
		else
			sprintf(out_msg, "[自動掛機] %s補品已清除", is_hp ? "HP " : "SP ");
		say(out_msg);
		return true;
	} else if (K("fly", "fl")) {
		val = (val <= 0) ? 0 : cap_value(val, 3, 300);
		pc_setreg2(sd, "autofarm_teleport_sec", val);
		sd->pandas.autofarm_teleport_sec = val;
		sprintf(out_msg, "[自動掛機] 無怪瞬移秒數已設定為 %d 秒", val);
		say(out_msg);
		return true;
	} else if (K("target", "tm")) {
		val = cap_value(val, 0, 3); // 0 主動優先 1 距離優先 2 無視主動 3 全部攻擊（同隨身管家）
		pc_setreg2(sd, "autofarm_target_mode", val);
		sd->pandas.autofarm_target_mode = val;
		say("[自動掛機] 目標魔物偏好已更新。");
		return true;
	} else if (K("escape_hp", "eh")) {
		val = cap_value(val, 0, 99);
		pc_setreg2(sd, "autofarm_escape_inited", 1);
		pc_setreg2(sd, "autofarm_escape_hp_pct", val);
		sd->pandas.autofarm_escape_hp_pct = val;
		sprintf(out_msg, "[自動掛機] 緊急逃跑 HP 門檻已設定為 %d%%", val);
		say(out_msg);
		return true;
	} else if (K("escape_mob", "em")) {
		val = cap_value(val, 0, 20);
		pc_setreg2(sd, "autofarm_escape_inited", 1);
		pc_setreg2(sd, "autofarm_escape_mob_cnt", val);
		sd->pandas.autofarm_escape_mob_cnt = val;
		sprintf(out_msg, "[自動掛機] 緊急逃跑被圍攻數量已設定為 %d", val);
		say(out_msg);
		return true;
	} else if (K("heal_hp", "he")) {
		val = cap_value(val, 0, 99);
		pc_setreg2(sd, "autofarm_heal_trigger_pct", val);
		sprintf(out_msg, "[自動掛機] 智能治癒術門檻已設定為 %d%%", val);
		say(out_msg);
		return true;
	} else if (K("autoloot", "al")) {
		val = cap_value(val, 0, 6);
		int new_rate = sd->state.autoloot;
		unsigned int new_type = sd->state.autoloottype;
		const char *mode_name = "關閉拾取";
		switch (val) {
		case 0: new_rate = 10000; new_type = 0; mode_name = "全部拾取 (100%，不看詞條)"; break;
		case 1: new_rate = 0; new_type = (1u << IT_CARD); mode_name = "僅卡片"; break;
		case 2: new_rate = 0; new_type = (1u << IT_WEAPON) | (1u << IT_ARMOR) | (1u << IT_CARD) | (1u << IT_SHADOWGEAR); mode_name = "裝備與卡片"; break;
		case 3: new_rate = 0; new_type = (1u << IT_CARD) | (1u << IT_SHADOWGEAR); mode_name = "四轉農裝推薦 (卡片/影子裝/詞條過濾)"; break;
		case 5: new_rate = 0; new_type = 0; mode_name = "只撿篩選 (詞條+清單)"; break;
		case 6: mode_name = "四層自訂拾取"; break;
		case 4: default: new_rate = 0; new_type = 0; mode_name = "關閉拾取"; break;
		}
		if (sd->pandas.autofarm_loot_mode == val && sd->state.autoloot == new_rate && sd->state.autoloottype == new_type) {
			sprintf(out_msg, "[自動掛機] 自動拾取模式：%s", mode_name);
			say(out_msg);
			return true; // 沒有變更：不寫 SQL、不吃冷卻
		}
		// 開啟任何拾取都要與自動掛機相同的權限；關閉不限制
		if (val != 4 && !atcmd_autofarm_vip_ok(sd)) {
			clif_displaymessage(fd, "[自動掛機] 普通玩家即可使用自動拾取設定。");
			return false;
		}
		int left = atcmd_autofarm_cooldown(sd, "@af_loot_tick", AUTOFARM_CMD_COOLDOWN);
		if (left > 0) {
			sprintf(out_msg, "[自動掛機] 拾取設定太頻繁，請 %d 秒後再試。", (left + 999) / 1000);
			clif_displaymessage(fd, out_msg);
			return false;
		}
		sd->state.autoloot = new_rate;
		sd->state.autoloottype = (unsigned short)new_type;
		sd->pandas.autofarm_loot_mode = val;
		pc_setreg2(sd, "autofarm_loot_mode", val);
		if (val == 3) {
			sd->pandas.autofarm_loot_force_card = true;
			sd->pandas.autofarm_loot_force_shadow = true;
			sd->pandas.autofarm_loot_keep_noopt = true;
			pc_setreg2(sd, "autofarm_loot_fc", 1);
			pc_setreg2(sd, "autofarm_loot_fs", 1);
			pc_setreg2(sd, "autofarm_loot_kn", 1);
		}
		sprintf(out_msg, "[自動掛機] 自動拾取模式：%s（已保留白／黑名單）", mode_name);
		say(out_msg);
		// 持久化到 autoloot_config
		if (SQL_ERROR == Sql_Query(mmysql_handle, "INSERT INTO `autoloot_config` (`char_id`, `autoloot_rate`, `autoloottype`) VALUES (%d, %d, %u) ON DUPLICATE KEY UPDATE `autoloot_rate` = %d, `autoloottype` = %u",
			sd->status.char_id, sd->state.autoloot / 100, (unsigned int)sd->state.autoloottype, sd->state.autoloot / 100, (unsigned int)sd->state.autoloottype)) {
			Sql_ShowDebug(mmysql_handle);
		}
		return true;
	} else if (K("force_card", "fc")) {
		val = (val != 0) ? 1 : 0;
		pc_setreg2(sd, "autofarm_loot_fc", val);
		pc_setreg2(sd, "autofarm_loot_v2_inited", 1);
		sd->pandas.autofarm_loot_force_card = (val != 0);
		if (val && sd->pandas.autofarm_loot_mode == 4) {
			sd->pandas.autofarm_loot_mode = 6;
			pc_setreg2(sd, "autofarm_loot_mode", 6);
		}
		sprintf(out_msg, "[自動拾取] 強制必撿卡片已%s", val ? "開啟" : "關閉");
		say(out_msg);
		return true;
	} else if (K("force_shadow", "fs")) {
		val = (val != 0) ? 1 : 0;
		pc_setreg2(sd, "autofarm_loot_fs", val);
		pc_setreg2(sd, "autofarm_loot_v2_inited", 1);
		sd->pandas.autofarm_loot_force_shadow = (val != 0);
		if (val && sd->pandas.autofarm_loot_mode == 4) {
			sd->pandas.autofarm_loot_mode = 6;
			pc_setreg2(sd, "autofarm_loot_mode", 6);
		}
		sprintf(out_msg, "[自動拾取] 強制必撿影子裝備已%s", val ? "開啟" : "關閉");
		say(out_msg);
		return true;
	} else if (K("keep_noopt", "kn")) {
		val = (val != 0) ? 1 : 0;
		pc_setreg2(sd, "autofarm_loot_kn", val);
		pc_setreg2(sd, "autofarm_loot_v2_inited", 1);
		sd->pandas.autofarm_loot_keep_noopt = (val != 0);
		sprintf(out_msg, "[自動拾取] 保留無隨機詞條固定裝備（R版／副本裝）已%s", val ? "開啟" : "關閉");
		say(out_msg);
		return true;
	} else if (K("loot_storage_manual", "lsm")) {
		val = (val != 0) ? 1 : 0;
		pc_setreg2(sd, "autofarm_loot_lsm", val);
		pc_setreg2(sd, "autofarm_loot_v2_inited", 1);
		sd->pandas.autofarm_loot_storage_manual = (val != 0) && pc_is_vip(sd);
		if (val && !pc_is_vip(sd))
			clif_displaymessage(fd, "[自動拾取] 提示：手動打怪直入倉庫需要 VIP 權限方能生效。");
		else {
			sprintf(out_msg, "[自動拾取] 手動打怪直入倉庫已%s", val ? "開啟" : "關閉");
			say(out_msg);
		}
		return true;
	} else if (K("ground_pickup", "gp")) {
		pc_setreg2(sd, "autofarm_pickup_floor", 0);
		pc_setreg2(sd, "autofarm_pickup_floor_inited", 1);
		sd->pandas.autofarm_pickup_floor = false;
		sprintf(out_msg, "[自動掛機] 地面撿取功能已停用（所有掉落物一律直入背包）");
		say(out_msg);
		return true;
	} else if (K("loot_storage", "ls")) {
		val = (val != 0) ? 1 : 0;
		pc_setreg2(sd, "autofarm_loot_storage", val);
		int vip = pc_autofarm_get_vip_level(sd);
		sd->pandas.autofarm_loot_to_storage = (val != 0) && pc_is_vip(sd);
		if (val && !pc_is_vip(sd))
			clif_displaymessage(fd, "[自動掛機] 提示：拾取入倉庫需要 VIP 權限方能生效。");
		else {
			sprintf(out_msg, "[自動掛機] 拾取直接入倉庫已%s", val ? "開啟" : "關閉");
			say(out_msg);
		}
		return true;
	} else if (K("move_mode", "mm")) {
		val = (val != 0) ? 1 : 0;
		pc_setreg2(sd, "autofarm_move_mode", val);
		sd->pandas.autofarm_move_mode = val;
		sprintf(out_msg, "[自動掛機] 掛機移動模式已切換為：%s", val ? "原地警戒" : "巡邏尋怪");
		say(out_msg);
		return true;
	} else if (K("atk_key", "ak") || K("aoe_key", "xk")) {
		bool is_aoe = K("aoe_key", "xk");
		val = cap_value(val, 0, 9);
		pc_setreg2(sd, is_aoe ? "autofarm_aoe_key" : "autofarm_atk_key", val);
		if (is_aoe)
			sd->pandas.autofarm_aoe_key = val;
		else
			sd->pandas.autofarm_atk_key = val;
		if (val == 0)
			say(is_aoe ? "[自動掛機] 範圍技能快捷鍵已關閉" : "[自動掛機] 單體攻擊技能快捷鍵已關閉 (使用普通攻擊)");
		else {
			sprintf(out_msg, "[自動掛機] %s技能已綁定快捷鍵：F%d", is_aoe ? "範圍" : "單體攻擊", val);
			say(out_msg);
			atcmd_autofarm_warn_fx_key(sd, fd, val);
		}
		return true;
	} else if (K("atk_delay", "ad") || K("aoe_delay", "xd")) {
		bool is_aoe = K("aoe_delay", "xd");
		val = cap_value(val, 0, 60);
		pc_setreg2(sd, is_aoe ? "autofarm_aoe_delay" : "autofarm_atk_delay", val);
		if (is_aoe)
			sd->pandas.autofarm_aoe_delay = val;
		else
			sd->pandas.autofarm_atk_delay = val;
		if (val == 0)
			sprintf(out_msg, "[自動掛機] %s技能施放延遲：0 秒 (冷卻結束立即施放，最短間隔 0.3 秒)", is_aoe ? "範圍" : "單體");
		else
			sprintf(out_msg, "[自動掛機] %s技能施放延遲已設定為 %d 秒", is_aoe ? "範圍" : "單體", val);
		say(out_msg);
		return true;
	} else if (K("aoe_mob", "am")) {
		val = cap_value(val, 0, 10);
		if (val == 1)
			val = 2; // 1 隻等於單體，最低 2 隻
		pc_setreg2(sd, "autofarm_aoe_mob", val);
		sd->pandas.autofarm_aoe_mob = val;
		if (val == 0)
			say("[自動掛機] 範圍技能怪物數觸發已關閉");
		else {
			sprintf(out_msg, "[自動掛機] 範圍技能觸發門檻已設定為：周圍魔物達到 %d 隻", val);
			say(out_msg);
		}
		return true;
	} else if (K("atk_key_sp", "ks") || K("aoe_key_sp", "xs")) {
		// afparity：快捷鍵技能 SP 高於多少 % 才放（0＝不檢查）
		bool is_aoe = K("aoe_key_sp", "xs");
		val = cap_value(val, 0, 99);
		pc_setreg2(sd, is_aoe ? "autofarm_aoe_key_sp" : "autofarm_atk_key_sp", val);
		if (is_aoe)
			sd->pandas.autofarm_aoe_key_sp = val;
		else
			sd->pandas.autofarm_atk_key_sp = val;
		if (val == 0)
			sprintf(out_msg, "[自動掛機] %s快捷鍵技能：不檢查 SP", is_aoe ? "範圍" : "單體");
		else
			sprintf(out_msg, "[自動掛機] %s快捷鍵技能：SP 高於 %d%% 才施放", is_aoe ? "範圍" : "單體", val);
		say(out_msg);
		return true;
	} else if (K("arrow_id", "aw")) {
		// 支援全職業合法彈藥（含四轉高階箭矢／子彈／加農砲彈／苦無／飛鏢），以 Buy 價格與 IT_AMMO 校驗防弊
		std::shared_ptr<item_data> itd = (val > 0) ? item_db.find((t_itemid)val) : nullptr;
		bool ok = (val == 0) || (itd && itd->type == IT_AMMO && itd->value_buy > 0 && itd->value_buy <= 50000);
		if (!ok) {
			sprintf(out_msg, "[自動掛機] 不支援自動補充的彈藥 ID：%d（僅限有購買價之正規彈藥）", val);
			clif_displaymessage(fd, out_msg);
			return false;
		}
		pc_setreg2(sd, "autofarm_autoarrow_id", val);
		sd->pandas.autoarrow_id = val;
		if (val == 0) {
			pc_setreg2(sd, "autofarm_autoarrow_qty", 0);
			sd->pandas.autoarrow_qty = 0;
			say("[自動掛機] 已關閉自動補彈藥。");
		} else {
			if (pc_readglobalreg(sd, add_str("autofarm_autoarrow_qty")) < 100) {
				pc_setreg2(sd, "autofarm_autoarrow_qty", 500);
				sd->pandas.autoarrow_qty = 500;
			}
			if (pc_readglobalreg(sd, add_str("autofarm_autoarrow_threshold")) < 10) {
				pc_setreg2(sd, "autofarm_autoarrow_threshold", 100);
				sd->pandas.autoarrow_threshold = 100;
			}
			sprintf(out_msg, "[自動掛機] 自動補彈藥：%s (ID %d)", itd ? itd->ename.c_str() : "", val);
			say(out_msg);
		}
		return true;
	} else if (K("arrow_threshold", "at")) {
		val = cap_value(val, 10, 1000);
		pc_setreg2(sd, "autofarm_autoarrow_threshold", val);
		sd->pandas.autoarrow_threshold = val;
		sprintf(out_msg, "[自動掛機] 彈藥低於 %d 支時自動補充", val);
		say(out_msg);
		return true;
	} else if (K("flee_mvp", "fm")) {
		val = (val != 0) ? 1 : 0;
		pc_setreg2(sd, "autofarm_flee_mvp", val);
		sd->pandas.autofarm_flee_mvp = (val != 0);
		sprintf(out_msg, "[自動掛機] 一鍵遇 MVP 自動瞬移逃離已%s", val ? "開啟" : "關閉");
		say(out_msg);
		return true;
	} else if (K("flee_mini", "fmi")) {
		val = (val != 0) ? 1 : 0;
		pc_setreg2(sd, "autofarm_flee_mini", val);
		sd->pandas.autofarm_flee_mini = (val != 0);
		sprintf(out_msg, "[自動掛機] 一鍵遇 Mini Boss 自動瞬移逃離已%s", val ? "開啟" : "關閉");
		say(out_msg);
		return true;
	} else if (K("skip_boss", "skb")) {
		val = (val != 0) ? 1 : 0;
		pc_setreg2(sd, "autofarm_skip_boss", val);
		sd->pandas.autofarm_skip_boss = (val != 0);
		sprintf(out_msg, "[自動掛機] 不主動攻擊 MVP / Mini Boss 已%s", val ? "開啟" : "關閉");
		say(out_msg);
		return true;
	} else if (K("arrow_qty", "aq")) {
		val = cap_value(val, 100, 5000);
		pc_setreg2(sd, "autofarm_autoarrow_qty", val);
		sprintf(out_msg, "[自動掛機] 每次自動補充 %d 支", val);
		say(out_msg);
		return true;
	} else if (strncmp(key, "op", 2) == 0 && key[2] >= '0' && key[2] <= '6' && key[3] == '_') {
		int p = key[2] - '0';
		char sub = tolower(key[4]);
		char reg[32];
		if (sub == 'm') {
			val = cap_value(val, 0, 5);
			snprintf(reg, sizeof(reg), "autofarm_opt_p%d_m", p);
			pc_setreg2(sd, reg, val);
			sd->pandas.autofarm_opt_parts[p].min_cnt = (uint8)val;
			return true;
		} else if (sub == 'k') {
			val = cap_value(val, 0, 65535);
			snprintf(reg, sizeof(reg), "autofarm_opt_p%d_k", p);
			pc_setreg2(sd, reg, val);
			sd->pandas.autofarm_opt_parts[p].mask = (uint16)val;
			return true;
		} else if (sub == 'v') {
			val = cap_value(val, 0, 999);
			snprintf(reg, sizeof(reg), "autofarm_opt_p%d_v", p);
			pc_setreg2(sd, reg, val);
			sd->pandas.autofarm_opt_parts[p].val = (int16)val;
			return true;
		}
	} else if (K("opt_min", "om")) {
		val = cap_value(val, 0, 5);
		pc_setreg2(sd, "autofarm_opt_min", val);
		sd->pandas.autofarm_opt_min_count = (uint8)val;
		sd->pandas.autofarm_opt_parts[0].min_cnt = (uint8)val;
		pc_setreg2(sd, "autofarm_opt_p0_m", val);
		if (val == 0)
			say("[自動掛機] 附魔條數篩選已關閉 (不限條數)");
		else {
			sprintf(out_msg, "[自動掛機] 附魔最少條數已設定為：%d 條符合分類的詞條（勾「任意詞條」＝武器上每一行詞條都算）", val);
			say(out_msg);
		}
		return true;
	} else if (K("opt_mask", "ok")) {
		val = cap_value(val, 0, 65535);
		pc_setreg2(sd, "autofarm_opt_mask", val);
		sd->pandas.autofarm_opt_mask = (uint16)val;
		sd->pandas.autofarm_opt_parts[0].mask = (uint16)val;
		pc_setreg2(sd, "autofarm_opt_p0_k", val);
		if (val == 0)
			say("[自動掛機] 附魔屬性白名單已關閉 (不限屬性)");
		else {
			sprintf(out_msg, "[自動掛機] 附魔屬性白名單已更新 (遮罩值: 0x%04X)", val);
			say(out_msg);
		}
		return true;
	} else if (K("opt_atk", "oa")) {
		val = cap_value(val, 0, 999);
		pc_setreg2(sd, "autofarm_opt_val_atk", val);
		sd->pandas.autofarm_opt_val_atk = (int16)val;
		if (val == 0)
			say("[自動掛機] 附魔物攻門檻已關閉");
		else {
			sprintf(out_msg, "[自動掛機] 附魔物攻門檻已設定為：%d", val);
			say(out_msg);
		}
		return true;
	} else if (K("opt_matk", "omk")) {
		val = cap_value(val, 0, 999);
		pc_setreg2(sd, "autofarm_opt_val_matk", val);
		sd->pandas.autofarm_opt_val_matk = (int16)val;
		if (val == 0)
			say("[自動掛機] 附魔魔攻門檻已關閉");
		else {
			sprintf(out_msg, "[自動掛機] 附魔魔攻門檻已設定為：%d", val);
			say(out_msg);
		}
		return true;
	} else if (K("opt_rate", "or")) {
		val = cap_value(val, 0, 999);
		pc_setreg2(sd, "autofarm_opt_val_rate", val);
		sd->pandas.autofarm_opt_val_rate = (int16)val;
		if (val == 0)
			say("[自動掛機] 附魔增傷門檻已關閉");
		else {
			sprintf(out_msg, "[自動掛機] 附魔增傷門檻已設定為：%d%%", val);
			say(out_msg);
		}
		return true;
	} else if (K("opt_speed", "os")) {
		val = cap_value(val, 0, 999);
		pc_setreg2(sd, "autofarm_opt_val_speed", val);
		sd->pandas.autofarm_opt_val_speed = (int16)val;
		if (val == 0)
			say("[自動掛機] 附魔速度/減詠門檻已關閉");
		else {
			sprintf(out_msg, "[自動掛機] 附魔速度/減詠門檻已設定為：%d%%", val);
			say(out_msg);
		}
		return true;
	} else if (K("opt_stat", "ost")) {
		val = cap_value(val, 0, 999);
		pc_setreg2(sd, "autofarm_opt_val_stat", val);
		sd->pandas.autofarm_opt_val_stat = (int16)val;
		if (val == 0)
			say("[自動掛機] 附魔素質門檻已關閉");
		else {
			sprintf(out_msg, "[自動掛機] 附魔素質門檻已設定為：%d", val);
			say(out_msg);
		}
		return true;
	} else if (K("auto_potion", "ap")) {
		val = (val != 0) ? 1 : 0;
		pc_setreg2(sd, "autofarm_auto_potion", val);
		sd->pandas.autopotion_enabled = (val != 0);
		pc_autoassist_sync(sd);
		sprintf(out_msg, "[自動練功] 常駐自動吃水已%s", val ? "開啟" : "關閉");
		say(out_msg);
		return true;
	} else if (K("auto_assist", "as")) {
		val = (val != 0) ? 1 : 0;
		pc_setreg2(sd, "autofarm_auto_assist", val);
		sd->pandas.autoassist_enabled = (val != 0);
		pc_autoassist_sync(sd);
		sprintf(out_msg, "[自動練功] 常駐輔助技能已%s", val ? "開啟" : "關閉");
		say(out_msg);
		return true;
	}
	sprintf(out_msg, "[自動掛機] 不明的設定項目：%.40s", key);
	clif_displaymessage(fd, out_msg);
	return false;
}

// ---------------------------------------------------------------------------
// afparity（2026-10-18）：懸浮窗用的隨身管家功能指令。全部寫同一組角色變數，
// 規則（VIP 門檻、可選技能、範圍）與隨身管家 NPC 一致；改完若掛機/自動輔助中就重載設定。
// ---------------------------------------------------------------------------
ACMD_FUNC(autoloot);
ACMD_FUNC(autolootitem);
ACMD_FUNC(autoloottype);
#define AUTOFARM_EDIT_COOLDOWN 500   // 一般設定指令：每 0.5 秒最多一次
#define AUTOFARM_HEAVY_COOLDOWN 3000 // 技能清單／魔物清單／倉庫／開隨身管家：每 3 秒最多一次

// 角色永久陣列變數（同腳本 setd "xxx[i]"）
static void atcmd_af_seta(map_session_data *sd, const char *name, int idx, int64 val)
{
	pc_setglobalreg(sd, reference_uid(add_str(name), idx), val);
}

static bool atcmd_autofarm_cd_msg(map_session_data *sd, int fd, const char *var, int cd_ms)
{
	int left = atcmd_autofarm_cooldown(sd, var, cd_ms);
	if (left > 0) {
		char msg[128];
		sprintf(msg, "[自動掛機] 操作太頻繁，請 %d 秒後再試。", (left + 999) / 1000);
		clif_displaymessage(fd, msg);
		return false;
	}
	return true;
}

static void atcmd_autofarm_after_edit(map_session_data *sd)
{
	pc_autofarm_reload_if_active(sd);
	pc_afui_send_cfg(sd);
}

// 普通玩家可使用掛機基本功能；VIP 專屬選項由 pc_is_vip() 判斷
static bool atcmd_autofarm_need_vip(map_session_data *sd, int fd, int need)
{
	sd->pandas.cached_vip_level = -1;
	int vip = pc_autofarm_get_vip_level(sd);
	const bool requires_vip = need >= 4;
	if (requires_vip ? !pc_is_vip(sd) : vip < need) {
		clif_displaymessage(fd, requires_vip
			? "[自動掛機] 此功能需要 VIP 權限。"
			: "[自動掛機] 此功能提供普通玩家使用。");
		return false;
	}
	return true;
}

// @autofarm sup <1~10> <技能ID> <等級> <SP%>（技能ID 0＝清除）
static int atcmd_autofarm_sup(map_session_data *sd, int fd, const char *message)
{
	int slot = 0, id = 0, lv = 0, sp = 0;
	if (sscanf(message, "%*s %d %d %d %d", &slot, &id, &lv, &sp) < 2 || slot < 1 || slot > 10) {
		clif_displaymessage(fd, "[自動掛機] 用法：@autofarm sup <1~10> <技能ID> <等級> <SP%>（技能ID 0＝清除）");
		return 0;
	}
	int idx = slot - 1;
	if (id != 0) {
		int learned = pc_checkskill(sd, id);
		if (id < 0 || learned <= 0) {
			clif_displaymessage(fd, "[自動掛機] 您尚未學習此技能。");
			return 0;
		}
		if (pc_autofarm_skill_category((uint16)id) != 1) {
			clif_displaymessage(fd, "[自動掛機] 這個技能不能當自動輔助技能（只能選輔助／自身技能）。");
			return 0;
		}
		for (int i = 0; i < 10; i++) {
			if (i == idx)
				continue;
			if (pc_readglobalreg(sd, reference_uid(add_str("autofarm_support_skill_id"), i)) == id) {
				clif_displaymessage(fd, "[自動掛機] 這個技能已經在其他輔助槽位。");
				return 0;
			}
		}
		lv = cap_value(lv <= 0 ? learned : lv, 1, learned);
		sp = cap_value(sp, 0, 99);
	} else {
		lv = 0;
		sp = 0;
	}
	atcmd_af_seta(sd, "autofarm_support_skill_id", idx, id);
	atcmd_af_seta(sd, "autofarm_support_skill_lv", idx, lv);
	atcmd_af_seta(sd, "autofarm_support_sp_pct", idx, sp);
	if (!pc_afui_enabled(sd))
		clif_displaymessage(fd, id ? "[自動掛機] 輔助技能已設定。" : "[自動掛機] 輔助槽位已清除。");
	atcmd_autofarm_after_edit(sd);
	return 0;
}

// @autofarm atk <1~6> <技能ID> <等級> <暫停秒> <SP%> [最低怪數 0|2~10] | swap <a:1~6> <b:1~6> | all 0
static int atcmd_autofarm_atk(map_session_data *sd, int fd, const char *message)
{
	char a1[16] = { 0 };
	int id = 0, lv = 0, delay = 0, sp = 0, mob = 0;
	int parsed = sscanf(message, "%*s %15s %d %d %d %d %d", a1, &id, &lv, &delay, &sp, &mob);
	if (parsed < 2) {
		clif_displaymessage(fd, "[自動掛機] 用法：@autofarm atk <1~6> <技能ID> <等級> <暫停秒> <SP%> [最低怪數] | swap <a> <b>");
		return 0;
	}
	auto set_slot = [&](int i, int sid, int slv, int sdl, int ssp, int smob) {
		atcmd_af_seta(sd, "autofarm_atk_skill_id", i, sid);
		atcmd_af_seta(sd, "autofarm_atk_skill_lv", i, slv);
		atcmd_af_seta(sd, "autofarm_atk_skill_delay", i, sdl);
		atcmd_af_seta(sd, "autofarm_atk_skill_sp", i, ssp);
		atcmd_af_seta(sd, "autofarm_atk_skill_mob", i, smob);
	};
	if (strcmpi(a1, "swap") == 0) {
		int sa = id, sb = lv;
		if (parsed < 3 || sa < 1 || sa > AUTOFARM_ATK_SKILL_MAX || sb < 1 || sb > AUTOFARM_ATK_SKILL_MAX || sa == sb) {
			clif_displaymessage(fd, "[自動掛機] 用法：@autofarm atk swap <1~6> <1~6>");
			return 0;
		}
		int ia = sa - 1, ib = sb - 1;
		static const char *vars[5] = {
			"autofarm_atk_skill_id", "autofarm_atk_skill_lv",
			"autofarm_atk_skill_delay", "autofarm_atk_skill_sp", "autofarm_atk_skill_mob"
		};
		for (const char *vn : vars) {
			int64 u = add_str(vn);
			int64 va = pc_readglobalreg(sd, reference_uid(u, ia));
			int64 vb = pc_readglobalreg(sd, reference_uid(u, ib));
			pc_setglobalreg(sd, reference_uid(u, ia), vb);
			pc_setglobalreg(sd, reference_uid(u, ib), va);
		}
	} else if (strcmpi(a1, "all") == 0) {
		for (int i = 0; i < AUTOFARM_ATK_SKILL_MAX; i++)
			set_slot(i, 0, 0, 0, 0, 0);
	} else {
		int slot = atoi(a1);
		if (slot < 1 || slot > AUTOFARM_ATK_SKILL_MAX) {
			clif_displaymessage(fd, "[自動掛機] 攻擊技能槽位是 1~6。");
			return 0;
		}
		if (id != 0) {
			int learned = pc_checkskill(sd, id);
			if (id < 0 || learned <= 0) {
				clif_displaymessage(fd, "[自動掛機] 您尚未學習此技能。");
				return 0;
			}
			if (pc_autofarm_skill_category((uint16)id) != 2) {
				clif_displaymessage(fd, "[自動掛機] 這個技能不能當攻擊技能。");
				return 0;
			}
			for (int i = 0; i < 10; i++) {
				if (pc_readglobalreg(sd, reference_uid(add_str("autofarm_support_skill_id"), i)) == id) {
					clif_displaymessage(fd, "[自動掛機] 這個技能已在自動輔助技能，請先移除。");
					return 0;
				}
			}
			lv = cap_value(lv <= 0 ? learned : lv, 1, learned);
			int smob = (mob >= 2) ? cap_value(mob, 2, 10) : 0;
			set_slot(slot - 1, id, lv, cap_value(delay, 0, 60), cap_value(sp, 0, 100), smob);
		} else
			set_slot(slot - 1, 0, 0, 0, 0, 0);
	}
	// 同隨身管家 autofarm_atk_sync_slot0：舊版單一攻擊技變數跟第 1 招同步
	pc_setreg2(sd, "autofarm_atk_skill", pc_readglobalreg(sd, reference_uid(add_str("autofarm_atk_skill_id"), 0)));
	pc_setreg2(sd, "autofarm_atk_skill_lv", pc_readglobalreg(sd, reference_uid(add_str("autofarm_atk_skill_lv"), 0)));
	pc_setreg2(sd, "autofarm_atk_sp_pct", pc_readglobalreg(sd, reference_uid(add_str("autofarm_atk_skill_sp"), 0)));
	pc_setreg2(sd, "autofarm_atk_sp_inited", 1);
	if (!pc_afui_enabled(sd))
		clif_displaymessage(fd, "[自動掛機] 攻擊技能已更新。");
	atcmd_autofarm_after_edit(sd);
	return 0;
}

// @autofarm item <1~10> <道具ID>（0＝清除；all 0＝全部清除）
static int atcmd_autofarm_item(map_session_data *sd, int fd, const char *message)
{
	char a1[16] = { 0 };
	int id = 0;
	if (sscanf(message, "%*s %15s %d", a1, &id) < 2) {
		clif_displaymessage(fd, "[自動掛機] 用法：@autofarm item <1~10> <道具ID>（0＝清除）");
		return 0;
	}
	if (strcmpi(a1, "all") == 0) {
		for (int i = 0; i < AUTOFARM_ASSIST_ITEM_MAX; i++)
			atcmd_af_seta(sd, "autofarm_assist_item", i, 0);
	} else {
		int slot = atoi(a1);
		if (slot < 1 || slot > AUTOFARM_ASSIST_ITEM_MAX) {
			clif_displaymessage(fd, "[自動掛機] 輔助道具槽位是 1~10。");
			return 0;
		}
		if (id < 0 || (id > 0 && !item_db.exists(id))) {
			clif_displaymessage(fd, "[自動掛機] 無效的道具 ID。");
			return 0;
		}
		if (id > 0 && pc_autofarm_is_heal_potion_pub((t_itemid)id)) {
			clif_displaymessage(fd, "[自動掛機] 這是紅藍藥，請用「補給」設定。");
			return 0;
		}
		atcmd_af_seta(sd, "autofarm_assist_item", slot - 1, id);
	}
	atcmd_autofarm_after_edit(sd);
	return 0;
}

// @autofarm list <flee|only|skip> <add|del|clear|on|off> [魔物ID]
static int atcmd_autofarm_list(map_session_data *sd, int fd, const char *message)
{
	char which[16] = { 0 }, act[16] = { 0 };
	int mob_id = 0;
	if (sscanf(message, "%*s %15s %15s %d", which, act, &mob_id) < 2) {
		clif_displaymessage(fd, "[自動掛機] 用法：@autofarm list <flee|only|skip> <add|del|clear|on|off> [魔物ID]");
		return 0;
	}
	const char *arr, *on_var;
	int need;
	if (strcmpi(which, "flee") == 0)      { arr = "autofarm_flee_mob$"; on_var = "autofarm_flee_on"; need = 0; }
	else if (strcmpi(which, "only") == 0) { arr = "autofarm_only_mob$"; on_var = "autofarm_only_on"; need = 4; }
	else if (strcmpi(which, "skip") == 0) { arr = "autofarm_skip_mob$"; on_var = "autofarm_skip_on"; need = 4; }
	else {
		clif_displaymessage(fd, "[自動掛機] 名單只有 flee（遇怪逃離）、only（只打）、skip（不打）。");
		return 0;
	}
	sd->pandas.cached_vip_level = -1;
	if (pc_autofarm_get_vip_level(sd) < need) {
		if (pc_readglobalreg(sd, add_str(on_var)))
			pc_setreg2(sd, on_var, 0); // 同隨身管家：VIP 不足自動關閉
		atcmd_autofarm_need_vip(sd, fd, need);
		atcmd_autofarm_after_edit(sd);
		return 0;
	}
	// 讀出目前名單（只保留有效數字 ID，上限 AUTOFARM_MOB_LIST_MAX = 20）
	std::vector<std::string> keep;
	int64 uid_base = add_str(arr);
	for (int i = 0; i < AUTOFARM_MOB_LIST_MAX; i++) {
		const char *v = pc_readglobalreg_str(sd, reference_uid(uid_base, i));
		if (v == nullptr || !*v)
			continue;
		int mid = atoi(v);
		char tmp[16];
		sprintf(tmp, "%d", mid);
		if (mid <= 0 || strcmp(tmp, v) != 0 || !mob_db.exists(mid))
			continue;
		if (std::find(keep.begin(), keep.end(), std::string(tmp)) == keep.end())
			keep.push_back(tmp);
	}
	bool changed_on = false;
	if (strcmpi(act, "add") == 0) {
		if (mob_id <= 0 || !mob_db.exists(mob_id)) {
			clif_displaymessage(fd, "[自動掛機] 找不到這個魔物 ID。");
			return 0;
		}
		std::string sid = std::to_string(mob_id);
		if (std::find(keep.begin(), keep.end(), sid) != keep.end()) {
			clif_displaymessage(fd, "[自動掛機] 清單中已有此怪物。");
			return 0;
		}
		if (keep.size() >= AUTOFARM_MOB_LIST_MAX) {
			clif_displaymessage(fd, "[自動掛機] 清單已滿（最多 20 筆）。");
			return 0;
		}
		keep.push_back(sid);
	} else if (strcmpi(act, "del") == 0) {
		std::string sid = std::to_string(mob_id);
		keep.erase(std::remove(keep.begin(), keep.end(), sid), keep.end());
	} else if (strcmpi(act, "clear") == 0) {
		keep.clear();
	} else if (strcmpi(act, "on") == 0) {
		if (keep.empty()) {
			clif_displaymessage(fd, "[自動掛機] 請先新增至少一筆有效怪物再開啟。");
			return 0;
		}
		pc_setreg2(sd, on_var, 1);
		changed_on = true;
	} else if (strcmpi(act, "off") == 0) {
		pc_setreg2(sd, on_var, 0);
		changed_on = true;
	} else {
		clif_displaymessage(fd, "[自動掛機] 動作只有 add、del、clear、on、off。");
		return 0;
	}
	if (!changed_on) {
		for (int i = 0; i < AUTOFARM_MOB_LIST_MAX; i++)
			pc_setglobalreg_str(sd, reference_uid(uid_base, i), i < (int)keep.size() ? keep[i].c_str() : "");
		if (keep.empty() && pc_readglobalreg(sd, add_str(on_var)))
			pc_setreg2(sd, on_var, 0); // 清單空了自動關閉（同隨身管家）
	}
	atcmd_autofarm_after_edit(sd);
	return 0;
}

// @autofarm loot <rate N|type +N/-N/reset|id +ID/-ID/reset|bl +ID/-ID/reset|preset 0~3|off>
// 同步記憶體與 SQL autoloot_config／autoloot_items（白名單 slot=0, 黑名單 slot=200）
static int atcmd_autofarm_loot(map_session_data *sd, int fd, const char *message, const char *command)
{
	char what[16] = { 0 }, arg[32] = { 0 };
	if (sscanf(message, "%*s %15s %31s", what, arg) < 1) {
		clif_displaymessage(fd, "[自動拾取] 用法：@autofarm loot rate <0~100> | type +N/-N/reset | id +ID/-ID/reset | bl +ID/-ID/reset | preset <0~3> | off");
		return 0;
	}
	int cid = sd->status.char_id;
	if (strcmpi(what, "off") == 0) {
		sd->pandas.autofarm_loot_mode = 4;
		pc_setreg2(sd, "autofarm_loot_mode", 4);
		atcommand_autoloot(fd, sd, command, "0");
		atcommand_autoloottype(fd, sd, command, "reset");
		if (SQL_ERROR == Sql_Query(mmysql_handle, "DELETE FROM `autoloot_config` WHERE `char_id` = %d", cid))
			Sql_ShowDebug(mmysql_handle);
		pc_afui_send_cfg(sd);
		return 0;
	}
	if (strcmpi(what, "preset") == 0) {
		int p = atoi(arg);
		if (p < 0 || p > 3) {
			clif_displaymessage(fd, "[自動拾取] 預設方案：0 四轉農裝推薦 / 1 副本刷材 / 2 全部拾取 / 3 關閉拾取");
			return 0;
		}
		if (p != 3 && !atcmd_autofarm_vip_ok(sd)) {
			clif_displaymessage(fd, "[自動拾取] 普通玩家即可使用自動拾取設定。");
			return 0;
		}
		pc_setreg2(sd, "autofarm_loot_v2_inited", 1);
		pc_setreg2(sd, "autofarm_loot_mode_inited", 1);
		if (p == 0) {
			sd->pandas.autofarm_loot_mode = 6;
			sd->state.autoloot = 0;
			sd->state.autoloottype = (unsigned short)((1u << IT_CARD) | (1u << IT_SHADOWGEAR));
			sd->pandas.autofarm_loot_force_card = true;
			sd->pandas.autofarm_loot_force_shadow = true;
			sd->pandas.autofarm_loot_keep_noopt = true;
			pc_setreg2(sd, "autofarm_loot_mode", 6);
			pc_setreg2(sd, "autofarm_loot_fc", 1);
			pc_setreg2(sd, "autofarm_loot_fs", 1);
			pc_setreg2(sd, "autofarm_loot_kn", 1);
			clif_displaymessage(fd, "[自動拾取] 已套用「四轉農裝推薦」（卡片/影子裝必撿、保留固定裝、詞條篩選，保留黑白名單）。");
		} else if (p == 1) {
			sd->pandas.autofarm_loot_mode = 6;
			sd->state.autoloot = 0;
			sd->state.autoloottype = (unsigned short)((1u << IT_HEALING) | (1u << IT_USABLE) | (1u << IT_ETC) | (1u << IT_CARD) | (1u << IT_DELAYCONSUME) | (1u << IT_SHADOWGEAR));
			sd->pandas.autofarm_loot_force_card = true;
			sd->pandas.autofarm_loot_force_shadow = true;
			sd->pandas.autofarm_loot_keep_noopt = true;
			pc_setreg2(sd, "autofarm_loot_mode", 6);
			pc_setreg2(sd, "autofarm_loot_fc", 1);
			pc_setreg2(sd, "autofarm_loot_fs", 1);
			pc_setreg2(sd, "autofarm_loot_kn", 1);
			clif_displaymessage(fd, "[自動拾取] 已套用「副本刷材」（藥水/消耗/碎片/雜物/卡片/影子裝，保留黑白名單）。");
		} else if (p == 2) {
			sd->pandas.autofarm_loot_mode = 0;
			sd->state.autoloot = 10000;
			sd->state.autoloottype = 0;
			sd->pandas.autofarm_loot_force_card = true;
			sd->pandas.autofarm_loot_force_shadow = true;
			sd->pandas.autofarm_loot_keep_noopt = true;
			pc_setreg2(sd, "autofarm_loot_mode", 0);
			pc_setreg2(sd, "autofarm_loot_fc", 1);
			pc_setreg2(sd, "autofarm_loot_fs", 1);
			pc_setreg2(sd, "autofarm_loot_kn", 1);
			clif_displaymessage(fd, "[自動拾取] 已套用「全部拾取」（100% 拾取、不看詞條，黑名單仍排除）。");
		} else {
			sd->pandas.autofarm_loot_mode = 4;
			sd->state.autoloot = 0;
			sd->state.autoloottype = 0;
			pc_setreg2(sd, "autofarm_loot_mode", 4);
			clif_displaymessage(fd, "[自動拾取] 已套用「關閉拾取」（黑白名單仍保留）。");
		}
		if (SQL_ERROR == Sql_Query(mmysql_handle, "INSERT INTO `autoloot_config` (`char_id`, `autoloot_rate`, `autoloottype`) VALUES (%d, %d, %u) ON DUPLICATE KEY UPDATE `autoloot_rate` = %d, `autoloottype` = %u",
			cid, sd->state.autoloot / 100, (unsigned int)sd->state.autoloottype, sd->state.autoloot / 100, (unsigned int)sd->state.autoloottype))
			Sql_ShowDebug(mmysql_handle);
		pc_afui_send_cfg(sd);
		return 0;
	}
	if (strcmpi(what, "rate") == 0) {
		int rate = atoi(arg);
		if (rate < 0 || rate > 100) {
			clif_displaymessage(fd, "[自動拾取] 拾取掉率請輸入 0~100。");
			return 0;
		}
		if (rate > 0 && !atcmd_autofarm_vip_ok(sd)) {
			clif_displaymessage(fd, "[自動拾取] 普通玩家即可使用自動拾取設定。");
			return 0;
		}
		if (rate > 0 && sd->pandas.autofarm_loot_mode == 4) {
			sd->pandas.autofarm_loot_mode = 6;
			pc_setreg2(sd, "autofarm_loot_mode", 6);
		}
		char r[16];
		sprintf(r, "%d", rate);
		atcommand_autoloot(fd, sd, command, r);
		if (SQL_ERROR == Sql_Query(mmysql_handle, "INSERT INTO `autoloot_config` (`char_id`, `autoloot_rate`, `autoloottype`) VALUES (%d, %d, %u) ON DUPLICATE KEY UPDATE `autoloot_rate` = %d",
			cid, rate, (unsigned int)sd->state.autoloottype, rate))
			Sql_ShowDebug(mmysql_handle);
	} else if (strcmpi(what, "type") == 0) {
		if (strcmpi(arg, "reset") == 0) {
			atcommand_autoloottype(fd, sd, command, "reset");
		} else {
			if (arg[0] != '+' && arg[0] != '-') {
				clif_displaymessage(fd, "[自動拾取] 用法：@autofarm loot type +N / -N / reset（N：0 恢復 2 消耗 3 其他 4 防具 5 武器 6 卡片 10 彈藥 11 延遲消耗 12 影子裝備）");
				return 0;
			}
			int t = atoi(arg + 1);
			if (t != 0 && t != 2 && t != 3 && t != 4 && t != 5 && t != 6 && t != 10 && t != 11 && t != 12) {
				clif_displaymessage(fd, "[自動拾取] 類型支援 0 恢復 2 消耗 3 其他 4 防具 5 武器 6 卡片 10 彈藥 11 延遲消耗 12 影子裝備。");
				return 0;
			}
			if (arg[0] == '+' && !atcmd_autofarm_vip_ok(sd)) {
				clif_displaymessage(fd, "[自動拾取] 普通玩家即可使用自動拾取設定。");
				return 0;
			}
			if (arg[0] == '+' && sd->pandas.autofarm_loot_mode == 4) {
				sd->pandas.autofarm_loot_mode = 6;
				pc_setreg2(sd, "autofarm_loot_mode", 6);
			}
			atcommand_autoloottype(fd, sd, command, arg);
		}
		if (SQL_ERROR == Sql_Query(mmysql_handle, "INSERT INTO `autoloot_config` (`char_id`, `autoloot_rate`, `autoloottype`) VALUES (%d, %d, %u) ON DUPLICATE KEY UPDATE `autoloottype` = %u",
			cid, sd->state.autoloot / 100, (unsigned int)sd->state.autoloottype, (unsigned int)sd->state.autoloottype))
			Sql_ShowDebug(mmysql_handle);
	} else if (strcmpi(what, "id") == 0) {
		if (strcmpi(arg, "reset") == 0) {
			atcommand_autolootitem(fd, sd, command, "reset");
			if (SQL_ERROR == Sql_Query(mmysql_handle, "DELETE FROM `autoloot_items` WHERE `char_id` = %d AND `slot` < %d", cid, AUTOLOOT_SQL_SLOT_BLACKLIST))
				Sql_ShowDebug(mmysql_handle);
		} else {
			if (arg[0] != '+' && arg[0] != '-') {
				clif_displaymessage(fd, "[自動拾取] 用法：@autofarm loot id +道具ID / -道具ID / reset");
				return 0;
			}
			int iid = atoi(arg + 1);
			if (iid <= 0 || !item_db.exists(iid)) {
				clif_displaymessage(fd, "[自動拾取] 無效的道具 ID。");
				return 0;
			}
			if (arg[0] == '+' && !atcmd_autofarm_vip_ok(sd)) {
				clif_displaymessage(fd, "[自動拾取] 普通玩家即可使用自動拾取設定。");
				return 0;
			}
			char a2[24];
			sprintf(a2, "%c%d", arg[0], iid);
			if (atcommand_autolootitem(fd, sd, command, a2) == 0) {
				if (arg[0] == '+') {
					if (sd->pandas.autofarm_loot_mode == 4) {
						sd->pandas.autofarm_loot_mode = 6;
						pc_setreg2(sd, "autofarm_loot_mode", 6);
					}
					// 若原在黑名單則自記憶體移除（SQL 同一主鍵更新 slot=0）
					bool any_bl = false;
					for (int i = 0; i < AUTOLOOT_BLACKLIST_SIZE; i++) {
						if (sd->state.autoloot_blacklist[i] == (t_itemid)iid)
							sd->state.autoloot_blacklist[i] = 0;
						if (sd->state.autoloot_blacklist[i] != 0)
							any_bl = true;
					}
					sd->state.autoloot_blacklisting = any_bl ? 1 : 0;
					if (SQL_ERROR == Sql_Query(mmysql_handle, "INSERT INTO `autoloot_items` (`char_id`, `item_id`, `slot`) VALUES (%d, %d, 0) ON DUPLICATE KEY UPDATE `slot` = 0", cid, iid))
						Sql_ShowDebug(mmysql_handle);
				} else {
					if (SQL_ERROR == Sql_Query(mmysql_handle, "DELETE FROM `autoloot_items` WHERE `char_id` = %d AND `item_id` = %d AND `slot` < %d", cid, iid, AUTOLOOT_SQL_SLOT_BLACKLIST))
						Sql_ShowDebug(mmysql_handle);
				}
			}
		}
	} else if (strcmpi(what, "bl") == 0) {
		if (strcmpi(arg, "reset") == 0) {
			memset(sd->state.autoloot_blacklist, 0, sizeof(sd->state.autoloot_blacklist));
			sd->state.autoloot_blacklisting = 0;
			if (SQL_ERROR == Sql_Query(mmysql_handle, "DELETE FROM `autoloot_items` WHERE `char_id` = %d AND `slot` >= %d", cid, AUTOLOOT_SQL_SLOT_BLACKLIST))
				Sql_ShowDebug(mmysql_handle);
			clif_displaymessage(fd, "[自動拾取] 已清空黑名單清單。");
		} else {
			if (arg[0] != '+' && arg[0] != '-') {
				clif_displaymessage(fd, "[自動拾取] 用法：@autofarm loot bl +道具ID / -道具ID / reset");
				return 0;
			}
			int iid = atoi(arg + 1);
			std::shared_ptr<item_data> itd = (iid > 0) ? item_db.find((t_itemid)iid) : nullptr;
			if (!itd) {
				clif_displaymessage(fd, "[自動拾取] 無效的道具 ID。");
				return 0;
			}
			if (arg[0] == '+') {
				int idx = -1, free_idx = -1;
				for (int i = 0; i < AUTOLOOT_BLACKLIST_SIZE; i++) {
					if (sd->state.autoloot_blacklist[i] == (t_itemid)iid) { idx = i; break; }
					if (free_idx < 0 && sd->state.autoloot_blacklist[i] == 0) free_idx = i;
				}
				if (idx >= 0) {
					clif_displaymessage(fd, "[自動拾取] 此道具已在黑名單中。");
					return 0;
				}
				if (free_idx < 0) {
					clif_displaymessage(fd, "[自動拾取] 黑名單已達上限（最多 30 個）。");
					return 0;
				}
				// 若原在白名單則先自記憶體白名單移除（避免衝突）
				bool any_wl = false;
				for (int i = 0; i < AUTOLOOTITEM_SIZE; i++) {
					if (sd->state.autolootid[i] == (t_itemid)iid)
						sd->state.autolootid[i] = 0;
					if (sd->state.autolootid[i] != 0)
						any_wl = true;
				}
				sd->state.autolooting = any_wl ? 1 : 0;
				sd->state.autoloot_blacklist[free_idx] = (t_itemid)iid;
				sd->state.autoloot_blacklisting = 1;
				if (SQL_ERROR == Sql_Query(mmysql_handle, "INSERT INTO `autoloot_items` (`char_id`, `item_id`, `slot`) VALUES (%d, %d, %d) ON DUPLICATE KEY UPDATE `slot` = %d",
					cid, iid, AUTOLOOT_SQL_SLOT_BLACKLIST, AUTOLOOT_SQL_SLOT_BLACKLIST))
					Sql_ShowDebug(mmysql_handle);
				char msg_buf[192];
				snprintf(msg_buf, sizeof(msg_buf), "[自動拾取] 已加入黑名單：%s {%d}", itd->ename.c_str(), iid);
				clif_displaymessage(fd, msg_buf);
			} else {
				int idx = -1;
				bool any_bl = false;
				for (int i = 0; i < AUTOLOOT_BLACKLIST_SIZE; i++) {
					if (sd->state.autoloot_blacklist[i] == (t_itemid)iid) {
						idx = i;
						sd->state.autoloot_blacklist[i] = 0;
					} else if (sd->state.autoloot_blacklist[i] != 0) {
						any_bl = true;
					}
				}
				sd->state.autoloot_blacklisting = any_bl ? 1 : 0;
				if (idx < 0) {
					clif_displaymessage(fd, "[自動拾取] 此道具不在黑名單中。");
					return 0;
				}
				if (SQL_ERROR == Sql_Query(mmysql_handle, "DELETE FROM `autoloot_items` WHERE `char_id` = %d AND `item_id` = %d AND `slot` >= %d", cid, iid, AUTOLOOT_SQL_SLOT_BLACKLIST))
					Sql_ShowDebug(mmysql_handle);
				char msg_buf[192];
				snprintf(msg_buf, sizeof(msg_buf), "[自動拾取] 已移出黑名單：%s {%d}", itd->ename.c_str(), iid);
				clif_displaymessage(fd, msg_buf);
			}
		}
	} else {
		clif_displaymessage(fd, "[自動拾取] 用法：@autofarm loot rate <0~100> | type +N/-N/reset | id +ID/-ID/reset | bl +ID/-ID/reset | preset <0~3> | off");
		return 0;
	}
	pc_afui_send_cfg(sd);
	return 0;
}

// @autofarm potion on|off（切換常駐自動吃水開關）
static int atcmd_autofarm_potion(map_session_data *sd, int fd, const char *message)
{
	char a1[8] = { 0 };
	sscanf(message, "%*s %7s", a1);
	bool want = (strcmpi(a1, "on") == 0) ? true : (strcmpi(a1, "off") == 0) ? false : !sd->pandas.autopotion_enabled;
	sd->pandas.autopotion_enabled = want;
	pc_setreg2(sd, "autofarm_auto_potion", want ? 1 : 0);
	pc_autoassist_sync(sd);
	if (want)
		clif_displaymessage(fd, "[自動練功] 常駐自動吃水已開啟。");
	else
		clif_displaymessage(fd, "[自動練功] 常駐自動吃水已關閉。");
	pc_afui_send_cfg(sd);
	return 0;
}

// @autofarm assist on|off（切換常駐輔助技能開關）
static int atcmd_autofarm_assist(map_session_data *sd, int fd, const char *message)
{
	char a1[8] = { 0 };
	sscanf(message, "%*s %7s", a1);
	bool want = (strcmpi(a1, "on") == 0) ? true : (strcmpi(a1, "off") == 0) ? false : !sd->pandas.autoassist_enabled;
	sd->pandas.autoassist_enabled = want;
	pc_setreg2(sd, "autofarm_auto_assist", want ? 1 : 0);
	pc_autoassist_sync(sd);
	if (want)
		clif_displaymessage(fd, "[自動練功] 常駐輔助技能已開啟。");
	else
		clif_displaymessage(fd, "[自動練功] 常駐輔助技能已關閉。");
	pc_afui_send_cfg(sd);
	return 0;
}

// @autofarm profile <save|load> <1|2|3>（零 DDL 以角色永久變數儲存／切換 3 組完整掛機方案；保留拾取黑白名單）
static int atcmd_autofarm_profile(map_session_data *sd, int fd, const char *message)
{
	char act[16] = { 0 };
	int p = 0;
	if (sscanf(message, "%*s %15s %d", act, &p) < 2 || p < 1 || p > 3) {
		clif_displaymessage(fd, "[自動掛機] 用法：@autofarm profile <save|load> <1|2|3>");
		return 0;
	}
	static const char *scalar_vars[] = {
		"autofarm_hp_pct", "autofarm_hp_item", "autofarm_hp2_pct", "autofarm_hp2_item",
		"autofarm_sp_pct", "autofarm_sp_item", "autofarm_heal_trigger_pct",
		"autofarm_teleport_sec", "autofarm_target_mode", "autofarm_move_mode",
		"autofarm_escape_hp_pct", "autofarm_escape_mob_cnt",
		"autofarm_autoarrow_id", "autofarm_autoarrow_threshold", "autofarm_autoarrow_qty",
		"autofarm_auto_potion", "autofarm_auto_assist",
		"autofarm_flee_mvp", "autofarm_flee_mini", "autofarm_skip_boss",
		"autofarm_loot_mode", "autofarm_loot_fc", "autofarm_loot_fs", "autofarm_loot_kn",
		"autofarm_loot_storage", "autofarm_loot_lsm"
	};
	char pk[64];
	if (strcmpi(act, "save") == 0) {
		for (int i = 0; i < (int)(sizeof(scalar_vars) / sizeof(scalar_vars[0])); i++) {
			snprintf(pk, sizeof(pk), "af_p%d_sc_%d", p, i);
			pc_setglobalreg(sd, add_str(pk), pc_readglobalreg(sd, add_str(scalar_vars[i])));
		}
		snprintf(pk, sizeof(pk), "af_p%d_al_r", p);
		pc_setglobalreg(sd, add_str(pk), sd->state.autoloot / 100);
		snprintf(pk, sizeof(pk), "af_p%d_al_t", p);
		pc_setglobalreg(sd, add_str(pk), (int64)sd->state.autoloottype);

		for (int i = 0; i < AUTOFARM_ATK_SKILL_MAX; i++) {
			snprintf(pk, sizeof(pk), "af_p%d_atk_id", p); pc_setglobalreg(sd, reference_uid(add_str(pk), i), pc_readglobalreg(sd, reference_uid(add_str("autofarm_atk_skill_id"), i)));
			snprintf(pk, sizeof(pk), "af_p%d_atk_lv", p); pc_setglobalreg(sd, reference_uid(add_str(pk), i), pc_readglobalreg(sd, reference_uid(add_str("autofarm_atk_skill_lv"), i)));
			snprintf(pk, sizeof(pk), "af_p%d_atk_dl", p); pc_setglobalreg(sd, reference_uid(add_str(pk), i), pc_readglobalreg(sd, reference_uid(add_str("autofarm_atk_skill_delay"), i)));
			snprintf(pk, sizeof(pk), "af_p%d_atk_sp", p); pc_setglobalreg(sd, reference_uid(add_str(pk), i), pc_readglobalreg(sd, reference_uid(add_str("autofarm_atk_skill_sp"), i)));
			snprintf(pk, sizeof(pk), "af_p%d_atk_mb", p); pc_setglobalreg(sd, reference_uid(add_str(pk), i), pc_readglobalreg(sd, reference_uid(add_str("autofarm_atk_skill_mob"), i)));
		}
		for (int i = 0; i < 10; i++) {
			snprintf(pk, sizeof(pk), "af_p%d_sup_id", p); pc_setglobalreg(sd, reference_uid(add_str(pk), i), pc_readglobalreg(sd, reference_uid(add_str("autofarm_support_skill_id"), i)));
			snprintf(pk, sizeof(pk), "af_p%d_sup_lv", p); pc_setglobalreg(sd, reference_uid(add_str(pk), i), pc_readglobalreg(sd, reference_uid(add_str("autofarm_support_skill_lv"), i)));
			snprintf(pk, sizeof(pk), "af_p%d_sup_sp", p); pc_setglobalreg(sd, reference_uid(add_str(pk), i), pc_readglobalreg(sd, reference_uid(add_str("autofarm_support_sp_pct"), i)));
		}
		for (int i = 0; i < AUTOFARM_ASSIST_ITEM_MAX; i++) {
			snprintf(pk, sizeof(pk), "af_p%d_itm", p); pc_setglobalreg(sd, reference_uid(add_str(pk), i), pc_readglobalreg(sd, reference_uid(add_str("autofarm_assist_item"), i)));
		}
		snprintf(pk, sizeof(pk), "af_p%d_saved", p);
		pc_setglobalreg(sd, add_str(pk), 1);
		pc_setglobalreg(sd, add_str("af_cur_profile"), p);
		sd->pandas.autofarm_cur_profile = (uint8)p;
		char msg_buf[128];
		snprintf(msg_buf, sizeof(msg_buf), "[自動掛機] 已儲存目前設定至「方案 %d」。", p);
		clif_displaymessage(fd, msg_buf);
	} else if (strcmpi(act, "load") == 0) {
		snprintf(pk, sizeof(pk), "af_p%d_saved", p);
		if (pc_readglobalreg(sd, add_str(pk)) == 0) {
			char msg_buf[128];
			snprintf(msg_buf, sizeof(msg_buf), "[自動掛機] 「方案 %d」尚未儲存過任何設定。", p);
			clif_displaymessage(fd, msg_buf);
			return 0;
		}
		for (int i = 0; i < (int)(sizeof(scalar_vars) / sizeof(scalar_vars[0])); i++) {
			snprintf(pk, sizeof(pk), "af_p%d_sc_%d", p, i);
			pc_setglobalreg(sd, add_str(scalar_vars[i]), pc_readglobalreg(sd, add_str(pk)));
		}
		pc_setglobalreg(sd, add_str("autofarm_loot_v2_inited"), 1);
		pc_setglobalreg(sd, add_str("autofarm_loot_mode_inited"), 1);
		snprintf(pk, sizeof(pk), "af_p%d_al_r", p);
		int al_rate = cap_value((int)pc_readglobalreg(sd, add_str(pk)), 0, 100);
		snprintf(pk, sizeof(pk), "af_p%d_al_t", p);
		unsigned int al_type = (unsigned int)pc_readglobalreg(sd, add_str(pk)) & 0xFFFFu;
		sd->state.autoloot = (unsigned short)(al_rate * 100);
		sd->state.autoloottype = (unsigned short)al_type;
		if (SQL_ERROR == Sql_Query(mmysql_handle, "INSERT INTO `autoloot_config` (`char_id`, `autoloot_rate`, `autoloottype`) VALUES (%d, %d, %u) ON DUPLICATE KEY UPDATE `autoloot_rate` = %d, `autoloottype` = %u",
			sd->status.char_id, al_rate, al_type, al_rate, al_type))
			Sql_ShowDebug(mmysql_handle);

		for (int i = 0; i < AUTOFARM_ATK_SKILL_MAX; i++) {
			snprintf(pk, sizeof(pk), "af_p%d_atk_id", p); pc_setglobalreg(sd, reference_uid(add_str("autofarm_atk_skill_id"), i), pc_readglobalreg(sd, reference_uid(add_str(pk), i)));
			snprintf(pk, sizeof(pk), "af_p%d_atk_lv", p); pc_setglobalreg(sd, reference_uid(add_str("autofarm_atk_skill_lv"), i), pc_readglobalreg(sd, reference_uid(add_str(pk), i)));
			snprintf(pk, sizeof(pk), "af_p%d_atk_dl", p); pc_setglobalreg(sd, reference_uid(add_str("autofarm_atk_skill_delay"), i), pc_readglobalreg(sd, reference_uid(add_str(pk), i)));
			snprintf(pk, sizeof(pk), "af_p%d_atk_sp", p); pc_setglobalreg(sd, reference_uid(add_str("autofarm_atk_skill_sp"), i), pc_readglobalreg(sd, reference_uid(add_str(pk), i)));
			snprintf(pk, sizeof(pk), "af_p%d_atk_mb", p); pc_setglobalreg(sd, reference_uid(add_str("autofarm_atk_skill_mob"), i), pc_readglobalreg(sd, reference_uid(add_str(pk), i)));
		}
		for (int i = 0; i < 10; i++) {
			snprintf(pk, sizeof(pk), "af_p%d_sup_id", p); pc_setglobalreg(sd, reference_uid(add_str("autofarm_support_skill_id"), i), pc_readglobalreg(sd, reference_uid(add_str(pk), i)));
			snprintf(pk, sizeof(pk), "af_p%d_sup_lv", p); pc_setglobalreg(sd, reference_uid(add_str("autofarm_support_skill_lv"), i), pc_readglobalreg(sd, reference_uid(add_str(pk), i)));
			snprintf(pk, sizeof(pk), "af_p%d_sup_sp", p); pc_setglobalreg(sd, reference_uid(add_str("autofarm_support_sp_pct"), i), pc_readglobalreg(sd, reference_uid(add_str(pk), i)));
		}
		for (int i = 0; i < AUTOFARM_ASSIST_ITEM_MAX; i++) {
			snprintf(pk, sizeof(pk), "af_p%d_itm", p); pc_setglobalreg(sd, reference_uid(add_str("autofarm_assist_item"), i), pc_readglobalreg(sd, reference_uid(add_str(pk), i)));
		}
		pc_setglobalreg(sd, add_str("af_cur_profile"), p);
		sd->pandas.autofarm_cur_profile = (uint8)p;
		pc_autofarm_load_config(sd);
		pc_autoassist_sync(sd);
		char msg_buf[128];
		snprintf(msg_buf, sizeof(msg_buf), "[自動掛機] 已切換至「方案 %d」（黑白名單維持不變）。", p);
		clif_displaymessage(fd, msg_buf);
	} else {
		clif_displaymessage(fd, "[自動掛機] 用法：@autofarm profile <save|load> <1|2|3>");
		return 0;
	}
	pc_afui_send_cfg(sd);
	return 0;
}

// @autofarm storage <0~3>（遠程倉庫僅限 VIP；0＝一般倉庫，1~3＝Stor1~3）
static int atcmd_autofarm_storage(map_session_data *sd, int fd, const char *message)
{
	int n = 0;
	sscanf(message, "%*s %d", &n);
	if (n < 0 || n > 3) {
		clif_displaymessage(fd, "[自動掛機] 用法：@autofarm storage <0~3>（0 一般倉庫，1~3 個人倉庫）");
		return 0;
	}
	if (!atcmd_autofarm_need_vip(sd, fd, 4))
		return 0;
	if (!atcmd_autofarm_cd_msg(sd, fd, "@af_open_tick", AUTOFARM_HEAVY_COOLDOWN))
		return 0;
	if (sd->npc_id || sd->state.vending || sd->state.buyingstore || sd->state.trading || sd->state.storage_flag) {
		clif_displaymessage(fd, "[自動掛機] 目前狀態不能開倉庫（交易／擺攤／NPC 對話／已開倉庫中）。");
		return 0;
	}
	if (n == 0) {
		if (storage_storageopen(sd) == 1)
			clif_displaymessage(fd, msg_txt(sd, 250));
	} else {
		if (!storage_exists((uint8)n)) {
			clif_displaymessage(fd, "[自動掛機] 這個倉庫不存在。");
			return 0;
		}
		storage_premiumStorage_load(sd, (uint8)n, STOR_MODE_GET | STOR_MODE_PUT);
	}
	return 0;
}

// @autofarm butler：打開自由仙境隨身管家（使用背包裡的 31000）
static int atcmd_autofarm_butler(map_session_data *sd, int fd)
{
	if (sd->npc_id || sd->state.vending || sd->state.buyingstore || sd->state.trading || sd->state.storage_flag) {
		clif_displaymessage(fd, "[自動掛機] 目前狀態不能開隨身管家。");
		return 0;
	}
	int idx = pc_search_inventory(sd, 31000);
	if (idx < 0) {
		clif_displaymessage(fd, "[自動掛機] 背包裡沒有自由仙境隨身管家。");
		return 0;
	}
	pc_useitem(sd, idx);
	return 0;
}
#endif // Pandas_AutoFarming_System

/*==========================================
 * @autofarm 指令 (用法: @autofarm [set <key> <val> | menu])
 *------------------------------------------*/
ACMD_FUNC(autofarm)
{
	nullpo_retr(-1, sd);

#ifndef Pandas_AutoFarming_System
	clif_displaymessage(fd, "[自動掛機] 伺服器未啟用自動掛機系統。");
	return -1;
#else
	auto do_start = [&]() -> int {
		if (sd->pandas.autofarm) {
			clif_displaymessage(fd, "[自動掛機] 自動掛機已在執行中。");
			return 0;
		}
		if (pc_autofarm_get_vip_level(sd) < 1) {
			clif_displaymessage(fd, "[自動掛機] 普通玩家即可使用自動掛機。");
			return -1;
		}
		if (pc_autofarm_map_forbidden(sd)) {
			clif_displaymessage(fd, "[自動掛機] 目前地圖禁止自動掛機。");
			return -1;
		}
		if (pc_autofarm_start(sd)) {
			pc_setreg2(sd, "autofarm_active", 1);
			pc_setreg2(sd, "@vip_farm_merc_purge", 1);
			clif_displaymessage(fd, "[自動掛機] 自動掛機已啟動！");
			int remain = pc_autofarm_remain_sec(sd);
			char time_msg[128];
			if (remain < 0) {
				sprintf(time_msg, "[自動掛機] 剩餘掛機時間：不限制");
			} else {
				int h = remain / 3600;
				int m = (remain % 3600) / 60;
				int s = remain % 60;
				sprintf(time_msg, "[自動掛機] 剩餘掛機時間：%02d:%02d:%02d", h, m, s);
			}
			clif_displaymessage(fd, time_msg);
			return 0;
		} else {
			clif_displaymessage(fd, "[自動掛機] 啟動失敗，請檢查剩餘時數是否已用完。");
			return -1;
		}
	};

	auto do_stop = [&]() -> int {
		if (!sd->pandas.autofarm) {
			clif_displaymessage(fd, "[自動掛機] 自動掛機尚未啟動。");
			return 0;
		}
		pc_autofarm_stop(sd);
		pc_setreg2(sd, "autofarm_active", 0);
		pc_setreg2(sd, "@vip_farm_merc_purge", 0);
		clif_displaymessage(fd, "[自動掛機] 自動掛機已停止。");
		return 0;
	};

	if (message && *message) {
		char subcmd[64] = {0};
		if (sscanf(message, "%63s", subcmd) == 1) {
			if (strcmpi(subcmd, "start") == 0 || strcmpi(subcmd, "on") == 0) {
				return do_start();
			} else if (strcmpi(subcmd, "stop") == 0 || strcmpi(subcmd, "off") == 0) {
				return do_stop();
			} else if (strcmpi(subcmd, "scan") == 0 || strcmpi(subcmd, "items") == 0) {
				int left = atcmd_autofarm_cooldown(sd, "@af_scan_tick", AUTOFARM_CMD_COOLDOWN);
				if (left > 0) {
					char cd_msg[128];
					sprintf(cd_msg, "[自動掛機] 讀取太頻繁，請 %d 秒後再試。", (left + 999) / 1000);
					clif_displaymessage(fd, cd_msg);
					return 0;
				}
				int count = pc_afui_scan_potions(sd); // 已啟用 UI 的玩家會把補品清單寫進狀態檔
				if (!pc_afui_enabled(sd)) {
					char scan_msg[128];
					sprintf(scan_msg, "[自動掛機] 成功掃描身上道具，找到 %d 種補品！", count);
					clif_displaymessage(fd, scan_msg);
				}
				pc_autofarm_export_status(sd);
				return 0;
			} else if (strcmpi(subcmd, "status") == 0 || strcmpi(subcmd, "time") == 0) {
				if (pc_afui_enabled(sd)) {
					pc_autofarm_export_status(sd);
				} else {
					int remain = pc_autofarm_remain_sec(sd);
					char st_msg[160];
					if (remain < 0)
						sprintf(st_msg, "[自動掛機] 狀態：%s，剩餘掛機時間：不限制", sd->pandas.autofarm ? "掛機中" : "未啟動");
					else
						sprintf(st_msg, "[自動掛機] 狀態：%s，剩餘掛機時間：%02d:%02d:%02d", sd->pandas.autofarm ? "掛機中" : "未啟動", remain / 3600, (remain % 3600) / 60, remain % 60);
					clif_displaymessage(fd, st_msg);
				}
				return 0;
			} else if (strcmpi(subcmd, "ui") == 0) {
				// FreeRO_UI 懸浮窗專用：@autofarm ui <DLL 產生的 32 位 hex token>；@autofarm ui off 關閉
				// 伺服器把這個玩家的狀態寫到 afui_data_dir/<md5(token)>.txt，DLL 用 HTTP 讀（不攔截網路）
				char arg[40] = {0};
				if (sscanf(message, "%*s %39s", arg) != 1) {
					clif_displaymessage(fd, "[自動掛機] 用法：@autofarm ui <token>（懸浮窗自動使用）／@autofarm ui off");
					return 0;
				}
				if (strcmpi(arg, "off") == 0) {
					pc_afui_enable(sd, nullptr);
					return 0;
				}
				int r = pc_afui_enable(sd, arg);
				if (r == 1) {
					clif_displaymessage(fd, "[自動掛機] 這個伺服器沒有開啟懸浮窗資料通道。");
					return 0;
				}
				if (r == 2) {
					clif_displaymessage(fd, "[自動掛機] 懸浮窗 token 格式錯誤。");
					return 0;
				}
				pc_autofarm_load_config(sd);
				pc_afui_scan_potions(sd);
				pc_afui_send_cfg(sd);
				clif_displaymessage(fd, "[自動掛機] 懸浮窗已連線。");
				return 0;
			} else if (strcmpi(subcmd, "mset") == 0) {
				// 一次套用多項設定：@autofarm mset hp=70 sp=40 hi=504 ...（DLL「保存並套用」只送有變更的項目）
				const char *p = message;
				while (*p && !ISSPACE(*p)) p++; // 跳過 "mset"
				int applied = 0, failed = 0;
				char tok[64];
				while (*p) {
					while (*p && (ISSPACE(*p) || *p == ',')) p++;
					if (!*p) break;
					int n = 0;
					while (*p && !ISSPACE(*p) && *p != ',' && n < (int)sizeof(tok) - 1)
						tok[n++] = *p++;
					tok[n] = '\0';
					while (*p && !ISSPACE(*p) && *p != ',') p++; // 過長的 token 丟掉剩餘部分
					char *eq = strchr(tok, '=');
					if (!eq || eq == tok || !eq[1]) { failed++; continue; }
					*eq = '\0';
					if (atcmd_autofarm_apply(sd, fd, tok, atoi(eq + 1), true))
						applied++;
					else
						failed++;
				}
				if (!pc_afui_enabled(sd) || failed > 0) {
					char ms_msg[128];
					if (failed > 0)
						sprintf(ms_msg, "[自動掛機] 已套用 %d 項設定，%d 項未套用。", applied, failed);
					else
						sprintf(ms_msg, "[自動掛機] 已套用 %d 項設定。", applied);
					clif_displaymessage(fd, ms_msg);
				}
				pc_afui_send_cfg(sd);
				return 0;
			} else if (strcmpi(subcmd, "set") == 0) {
				char param1[64] = {0};
				int val = 0;
				if (sscanf(message, "%*s %63s %d", param1, &val) >= 2) {
					if (atcmd_autofarm_apply(sd, fd, param1, val, false))
						pc_afui_send_cfg(sd);
				} else {
					clif_displaymessage(fd, "[自動掛機] 用法：@autofarm set <項目> <數值>");
				}
				return 0;
			}
			// afparity：懸浮窗的隨身管家功能
			if (strcmpi(subcmd, "skills") == 0 || strcmpi(subcmd, "mobs") == 0) {
				if (!pc_afui_enabled(sd)) {
					clif_displaymessage(fd, "[自動掛機] 這個指令給懸浮窗使用。");
					return 0;
				}
				if (!atcmd_autofarm_cd_msg(sd, fd, strcmpi(subcmd, "skills") == 0 ? "@af_skl_tick" : "@af_mob_tick", AUTOFARM_HEAVY_COOLDOWN))
					return 0;
				if (strcmpi(subcmd, "skills") == 0)
					pc_afui_send_skills(sd);
				else
					pc_afui_send_mobs(sd);
				return 0;
			}
			if (strcmpi(subcmd, "storage") == 0)
				return atcmd_autofarm_storage(sd, fd, message);
			if (strcmpi(subcmd, "butler") == 0) {
				if (!atcmd_autofarm_cd_msg(sd, fd, "@af_open_tick", AUTOFARM_HEAVY_COOLDOWN))
					return 0;
				return atcmd_autofarm_butler(sd, fd);
			}
			if (strcmpi(subcmd, "sup") == 0 || strcmpi(subcmd, "atk") == 0 || strcmpi(subcmd, "item") == 0 || strcmpi(subcmd, "list") == 0
				|| strcmpi(subcmd, "loot") == 0 || strcmpi(subcmd, "assist") == 0 || strcmpi(subcmd, "potion") == 0 || strcmpi(subcmd, "profile") == 0) {
				if (!atcmd_autofarm_need_vip(sd, fd, 1))
					return 0;
				if (!atcmd_autofarm_cd_msg(sd, fd, "@af_edit_tick", AUTOFARM_EDIT_COOLDOWN))
					return 0;
				if (strcmpi(subcmd, "sup") == 0)     return atcmd_autofarm_sup(sd, fd, message);
				if (strcmpi(subcmd, "atk") == 0)     return atcmd_autofarm_atk(sd, fd, message);
				if (strcmpi(subcmd, "item") == 0)    return atcmd_autofarm_item(sd, fd, message);
				if (strcmpi(subcmd, "list") == 0)    return atcmd_autofarm_list(sd, fd, message);
				if (strcmpi(subcmd, "loot") == 0)    return atcmd_autofarm_loot(sd, fd, message, command);
				if (strcmpi(subcmd, "potion") == 0)  return atcmd_autofarm_potion(sd, fd, message);
				if (strcmpi(subcmd, "profile") == 0) return atcmd_autofarm_profile(sd, fd, message);
				return atcmd_autofarm_assist(sd, fd, message);
			}
			return 0;
		}
	}

	// 只有純 @autofarm（無參數）才進行切換
	if (sd->pandas.autofarm) {
		return do_stop();
	} else {
		return do_start();
	}
#endif
}

/*==========================================
 * @rentitem 指令 (用法: @rentitem <物品ID/名稱> <秒數>)
 *------------------------------------------*/
ACMD_FUNC(rentitem)
{
	char item_name[100];
	int seconds = 0;
	char flag = 0;

	nullpo_retr(-1, sd);
	memset(item_name, '\0', sizeof(item_name));

	if (!message || !*message || (
		sscanf(message, "\"%99[^\"]\" %11d", item_name, &seconds) < 2 &&
		sscanf(message, "%99s %11d", item_name, &seconds) < 2))
	{
		clif_displaymessage(fd, msg_txt(sd,983)); // Please enter an item name or ID (usage: @item <item name/ID> <quantity>).
		return -1;
	}

	if (seconds <= 0) {
		clif_displaymessage(fd, "請輸入有效的秒數。");
		return -1;
	}

	std::shared_ptr<item_data> item = item_db.searchname(item_name);
	if (item == nullptr)
		item = item_db.find(strtoul(item_name, nullptr, 10));

	if (item == nullptr) {
		clif_displaymessage(fd, msg_txt(sd,19)); // 無效的物品 ID 或名稱。
		return -1;
	}

	if (atcommand_block_nocash_item(fd, sd, item->nameid, command))
		return -1;

	struct item item_tmp = {};
	item_tmp.nameid = item->nameid;
	item_tmp.identify = 1;
	item_tmp.expire_time = (unsigned int)(time(nullptr) + seconds);
	item_tmp.bound = BOUND_NONE;

	if ((flag = pc_additem(sd, &item_tmp, 1, LOG_TYPE_COMMAND)))
		clif_additem(sd, 0, 0, flag);
	else
		clif_displaymessage(fd, msg_txt(sd,18)); // 物品已建立。
	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(item2)
{
	char item_name[100];
	int number = 0, bound = BOUND_NONE;
	int identify = 0, refine = 0, attr = 0;
	int c1 = 0, c2 = 0, c3 = 0, c4 = 0;
	nullpo_retr(-1, sd);

	memset(item_name, '\0', sizeof(item_name));

	parent_cmd = atcommand_alias_db.checkAlias(command+1);

	if (!strcmpi(parent_cmd+1,"itembound2")) {
		if (!message || !*message || (
			sscanf(message, "\"%99[^\"]\" %11d %11d %11d %11d %11d %11d %11d %11d %11d", item_name, &number, &identify, &refine, &attr, &c1, &c2, &c3, &c4, &bound) < 10 &&
			sscanf(message, "%99s %11d %11d %11d %11d %11d %11d %11d %11d %11d", item_name, &number, &identify, &refine, &attr, &c1, &c2, &c3, &c4, &bound) < 10 ))
		{
			clif_displaymessage(fd, msg_txt(sd,296)); // Please enter all parameters (usage: @item2 <item name/ID> <quantity>
			clif_displaymessage(fd, msg_txt(sd,297)); //   <identify_flag> <refine> <attribute> <card1> <card2> <card3> <card4> <bound_type>).
			clif_displaymessage(fd, msg_txt(sd,298)); // 無效的綁定類型
			return -1;
		}
		if( bound <= BOUND_NONE || bound >= BOUND_MAX ) {
			clif_displaymessage(fd, msg_txt(sd,298)); // 無效的綁定類型
			return -1;
		}
	} else if ( !message || !*message || (
		sscanf(message, "\"%99[^\"]\" %11d %11d %11d %11d %11d %11d %11d %11d", item_name, &number, &identify, &refine, &attr, &c1, &c2, &c3, &c4) < 9 &&
		sscanf(message, "%99s %11d %11d %11d %11d %11d %11d %11d %11d", item_name, &number, &identify, &refine, &attr, &c1, &c2, &c3, &c4) < 9
		)) {
		clif_displaymessage(fd, msg_txt(sd,984)); // Please enter all parameters (usage: @item2 <item name/ID> <quantity>
		clif_displaymessage(fd, msg_txt(sd,985)); //   <identify_flag> <refine> <attribute> <card1> <card2> <card3> <card4>).
		return -1;
	}

	if (number <= 0)
		number = 1;

	std::shared_ptr<item_data> item_data = item_db.searchname( item_name );

	if( item_data == nullptr ){
		item_data = item_db.find( strtoul( item_name, nullptr, 10 ) );
	}

	if( item_data != nullptr ){
		int loop, get_count, i;
		char flag = 0;
		const int cards[MAX_SLOTS] = { c1, c2, c3, c4 };

		if( atcommand_block_nocash_item( fd, sd, item_data->nameid, command ) || atcommand_block_nocash_cards( fd, sd, cards, command ) ){
			return -1;
		}

		//檢查是否可堆疊。
		if( !itemdb_isstackable2( item_data.get() ) ){
			loop = number;
			get_count = 1;
		}else{
			loop = 1;
			get_count = number;
		}

		if( itemdb_isequip2( item_data.get() ) ){
			refine = cap_value( refine, 0, MAX_REFINE );
		}else{
			// 所有其他物品無法精煉且永遠是已鑑定狀態
			identify = 1;
			refine = attr = 0;
		}

		for (i = 0; i < loop; i++) {
			// 如果不是寵物蛋
			if (!pet_create_egg(sd, item_data->nameid)) {
				struct item item_tmp = {};

				item_tmp.nameid = item_data->nameid;
				item_tmp.identify = identify;
				item_tmp.refine = refine;
				item_tmp.attribute = attr;
				item_tmp.card[0] = c1;
				item_tmp.card[1] = c2;
				item_tmp.card[2] = c3;
				item_tmp.card[3] = c4;
				item_tmp.bound = bound;
				if ((flag = pc_additem(sd, &item_tmp, get_count, LOG_TYPE_COMMAND)))
					clif_additem(sd, 0, 0, flag);
			}
		}

		if (flag == 0)
			clif_displaymessage(fd, msg_txt(sd,18)); // 物品已建立。
	} else {
		clif_displaymessage(fd, msg_txt(sd,19)); // 無效的物品 ID 或名稱。
		return -1;
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(itemreset)
{
	int i;
	nullpo_retr(-1, sd);

	for (i = 0; i < MAX_INVENTORY; i++) {
		if (sd->inventory.u.items_inventory[i].amount && sd->inventory.u.items_inventory[i].equip == 0 && !itemdb_ishatched_egg(&sd->inventory.u.items_inventory[i])) {
			pc_delitem(sd, i, sd->inventory.u.items_inventory[i].amount, 0, 0, LOG_TYPE_COMMAND);
		}
	}
	clif_displaymessage(fd, msg_txt(sd,20)); // All of your items have been removed.

	return 0;
}

/*==========================================
 * Atcommand @lvlup
 *------------------------------------------*/
ACMD_FUNC(baselevelup)
{
	int level=0, i=0, status_point=0, trait_point=0;
	nullpo_retr(-1, sd);
	level = atoi(message);

	if (!message || !*message || !level) {
		clif_displaymessage(fd, msg_txt(sd,986)); // Please enter a level adjustment (usage: @lvup/@blevel/@baselvlup <number of levels>).
		return -1;
	}

	if (level > 0) {
		if (sd->status.base_level >= pc_maxbaselv(sd)) { // 檢查最大等級 由 Valaris
			clif_displaymessage(fd, msg_txt(sd,47)); // Base level can't go any higher.
			return -1;
		} // 結束新增
		if ((unsigned int)level > pc_maxbaselv(sd) || (unsigned int)level > pc_maxbaselv(sd) - sd->status.base_level) // 修正正數溢位
			level = pc_maxbaselv(sd) - sd->status.base_level;
		for (i = 0; i < level; i++)
		{
			status_point += statpoint_db.pc_gets_status_point(sd->status.base_level + i);
			trait_point += statpoint_db.pc_gets_trait_point(sd->status.base_level + i);
		}
		sd->status.status_point += status_point;
		sd->status.trait_point += trait_point;
		sd->status.base_level += (unsigned int)level;
		status_calc_pc(sd, SCO_FORCE);
		status_percent_heal(&sd->bl, 100, 100);
		clif_misceffect(&sd->bl, 0);
		for (uint32 j = sd->status.base_level - level; j <= sd->status.base_level; j++) {
			achievement_update_objective(sd, AG_GOAL_LEVEL, 1, j);
			achievement_update_objective(sd, AG_GOAL_STATUS, 2, j, sd->status.class_);
		}
		clif_displaymessage(fd, msg_txt(sd,21)); // Base level raised.
	} else {
		if (sd->status.base_level == 1) {
			clif_displaymessage(fd, msg_txt(sd,158)); // Base level can't go any lower.
			return -1;
		}
		level*=-1;
		if ((unsigned int)level >= sd->status.base_level)
			level = sd->status.base_level-1;
		for (i = 0; i > -level; i--)
		{
			status_point += statpoint_db.pc_gets_status_point(sd->status.base_level + i - 1);
			trait_point += statpoint_db.pc_gets_trait_point(sd->status.base_level + i - 1);
		}
		if (sd->status.status_point < status_point || sd->status.trait_point < trait_point)
			pc_resetstate(sd);
		if (sd->status.status_point < status_point)
			sd->status.status_point = 0;
		else
			sd->status.status_point -= status_point;
		if (sd->status.trait_point < trait_point)
			sd->status.trait_point = 0;
		else
			sd->status.trait_point -= trait_point;
		sd->status.base_level -= (unsigned int)level;
		clif_displaymessage(fd, msg_txt(sd,22)); // Base level lowered.
		status_calc_pc(sd, SCO_FORCE);
		level*=-1;
	}
	sd->status.base_exp = 0;
	clif_updatestatus(sd, SP_STATUSPOINT);
	clif_updatestatus(sd, SP_TRAITPOINT);
	clif_updatestatus(sd, SP_BASELEVEL);
	clif_updatestatus(sd, SP_BASEEXP);
	clif_updatestatus(sd, SP_NEXTBASEEXP);
	pc_baselevelchanged(sd);
	if(sd->status.party_id)
		party_send_levelup(sd);

	if( level > 0 && battle_config.atcommand_levelup_events )
		npc_script_event(sd,NPCE_BASELVUP);

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(joblevelup)
{
	int level=0;
	nullpo_retr(-1, sd);

	level = atoi(message);

	if (!message || !*message || !level) {
		clif_displaymessage(fd, msg_txt(sd,987)); // Please enter a level adjustment (usage: @joblvup/@jlevel/@joblvlup <number of levels>).
		return -1;
	}
	if (level > 0) {
		if (sd->status.job_level >= pc_maxjoblv(sd)) {
			clif_displaymessage(fd, msg_txt(sd,23)); // Job level can't go any higher.
			return -1;
		}
		if ((unsigned int)level > pc_maxjoblv(sd) || (unsigned int)level > pc_maxjoblv(sd) - sd->status.job_level) // 修正正數溢位
			level = pc_maxjoblv(sd) - sd->status.job_level;
		sd->status.job_level += (unsigned int)level;
		sd->status.skill_point += level;
		clif_misceffect(&sd->bl, 1);
		for (uint32 i = sd->status.job_level - level; i <= sd->status.job_level; i++)
			achievement_update_objective(sd, AG_GOAL_LEVEL, 1, i);
		clif_displaymessage(fd, msg_txt(sd,24)); // Job level raised.
	} else {
		if (sd->status.job_level == 1) {
			clif_displaymessage(fd, msg_txt(sd,159)); // Job level can't go any lower.
			return -1;
		}
		level *=-1;
		if ((unsigned int)level >= sd->status.job_level) // 修正負數溢位
			level = sd->status.job_level-1;
		sd->status.job_level -= (unsigned int)level;
		if (sd->status.skill_point < level)
			pc_resetskill(sd,0);	//重置技能，因為我們需要扣除更多點數。
		if (sd->status.skill_point < level)
			sd->status.skill_point = 0;
		else
			sd->status.skill_point -= level;
		clif_displaymessage(fd, msg_txt(sd,25)); // Job level lowered.
		level *=-1;
	}
	sd->status.job_exp = 0;
	clif_updatestatus(sd, SP_JOBLEVEL);
	clif_updatestatus(sd, SP_JOBEXP);
	clif_updatestatus(sd, SP_NEXTJOBEXP);
	clif_updatestatus(sd, SP_SKILLPOINT);
	status_calc_pc(sd, SCO_FORCE);

	if( level > 0 && battle_config.atcommand_levelup_events )
		npc_script_event(sd,NPCE_JOBLVUP);

	return 0;
}

/*==========================================
 * @help
 *------------------------------------------*/
ACMD_FUNC(help){
	const char *command_name = nullptr;

	nullpo_retr(-1, sd);

	if (!message || !*message) {
		command_name = "help"; // 如果未指定 command_name，顯示 @help 的說明。
	} else {
		if (*message == atcommand_symbol || *message == charcommand_symbol)
			++message;
		command_name = atcommand_alias_db.checkAlias(message);
	}

	if (!pc_can_use_command(sd, command_name, COMMAND_ATCOMMAND)) {
		sprintf(atcmd_output, msg_txt(sd,153), message); // "%s is Unknown Command"
		clif_displaymessage(fd, atcmd_output);
		atcommand_get_suggestions(sd, command_name, true);
		return -1;
	}

	// 嘗試尋找第一個預設的說明指令
	std::shared_ptr<s_atcommand_alias_info> info = atcommand_alias_db.find( command_name );

	const char* text = info != nullptr ? info->help.c_str() : nullptr;

	if( text == nullptr ){
		sprintf(atcmd_output, msg_txt(sd,988), atcommand_symbol, command_name); // There is no help for %c%s.
		clif_displaymessage(fd, atcmd_output);
		atcommand_get_suggestions(sd, command_name, true);
		return -1;
	}

	sprintf(atcmd_output, msg_txt(sd,989), atcommand_symbol, command_name); // Help for command %c%s:
	clif_displaymessage(fd, atcmd_output);

	{   // 顯示別名
		StringBuf buf;
		bool has_aliases = false;

		StringBuf_Init(&buf);
		StringBuf_AppendStr(&buf, msg_txt(sd,990)); // Available aliases:

		for( const std::string& alias : info->aliases ){
			StringBuf_Printf( &buf, " %s", alias.c_str() );
			has_aliases = true;
		}

		if (has_aliases)
			clif_displaymessage(fd, StringBuf_Value(&buf));
		StringBuf_Destroy(&buf);
	}

	// 顯示說明內容
	clif_displaymessage(fd, text);
	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(pvpoff)
{
	nullpo_retr(-1, sd);

	if (!map_getmapflag(sd->bl.m, MF_PVP)) {
		clif_displaymessage(fd, msg_txt(sd,160)); // PvP is already Off.
		return -1;
	}

	map_setmapflag(sd->bl.m, MF_PVP, false);

	clif_displaymessage(fd, msg_txt(sd,31)); // PvP: Off.
	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(pvpon)
{
	nullpo_retr(-1, sd);

	if (map_getmapflag(sd->bl.m, MF_PVP)) {
		clif_displaymessage(fd, msg_txt(sd,161)); // PvP is already On.
		return -1;
	}

	map_setmapflag(sd->bl.m, MF_PVP, true);

	clif_displaymessage(fd, msg_txt(sd,32)); // PvP: On.

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(gvgoff)
{
	nullpo_retr(-1, sd);

	if (!map_getmapflag(sd->bl.m, MF_GVG)) {
		clif_displaymessage(fd, msg_txt(sd,162)); // GvG is already Off.
		return -1;
	}

	map_setmapflag(sd->bl.m, MF_GVG, false);
	clif_displaymessage(fd, msg_txt(sd,33)); // GvG: Off.

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(gvgon)
{
	nullpo_retr(-1, sd);

	if (map_getmapflag(sd->bl.m, MF_GVG)) {
		clif_displaymessage(fd, msg_txt(sd,163)); // GvG is already On.
		return -1;
	}

	map_setmapflag(sd->bl.m, MF_GVG, true);
	clif_displaymessage(fd, msg_txt(sd,34)); // GvG: On.

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(model)
{
	int hair_style = 0, hair_color = 0, cloth_color = 0;
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%11d %11d %11d", &hair_style, &hair_color, &cloth_color) < 1) {
		sprintf(atcmd_output, msg_txt(sd,991), // Please enter at least one value (usage: @model <hair ID: %d-%d> <hair color: %d-%d> <clothes color: %d-%d>).
		        MIN_HAIR_STYLE, MAX_HAIR_STYLE, MIN_HAIR_COLOR, MAX_HAIR_COLOR, MIN_CLOTH_COLOR, MAX_CLOTH_COLOR);
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if (hair_style >= MIN_HAIR_STYLE && hair_style <= MAX_HAIR_STYLE &&
		hair_color >= MIN_HAIR_COLOR && hair_color <= MAX_HAIR_COLOR &&
		cloth_color >= MIN_CLOTH_COLOR && cloth_color <= MAX_CLOTH_COLOR) {
			pc_changelook(sd, LOOK_HAIR, hair_style);
			pc_changelook(sd, LOOK_HAIR_COLOR, hair_color);
			pc_changelook(sd, LOOK_CLOTHES_COLOR, cloth_color);
			clif_displaymessage(fd, msg_txt(sd,36)); // 外觀已變更。
	} else {
		clif_displaymessage(fd, msg_txt(sd,37)); // 指定了無效的數字。
		return -1;
	}

	return 0;
}

/*==========================================
 * @bodystyle [Rytech]
 *------------------------------------------*/
ACMD_FUNC(bodystyle)
{
	int body_style = 0;
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if ( (sd->class_ & JOBL_FOURTH) || !(sd->class_ & JOBL_THIRD) || (sd->class_ & MAPID_THIRDMASK) == MAPID_SUPER_NOVICE_E || (sd->class_ & MAPID_THIRDMASK) == MAPID_STAR_EMPEROR || (sd->class_ & MAPID_THIRDMASK) == MAPID_SOUL_REAPER) {
		clif_displaymessage(fd, msg_txt(sd,740));	// This job has no alternate body styles.
		return -1;
	}

	if (!message || !*message || sscanf(message, "%d", &body_style) < 1) {
		sprintf(atcmd_output, msg_txt(sd,739), MIN_BODY_STYLE, MAX_BODY_STYLE);		// Please enter a body style (usage: @bodystyle <body ID: %d-%d>).
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if (body_style >= MIN_BODY_STYLE && body_style <= MAX_BODY_STYLE) {
		pc_changelook(sd, LOOK_BODY2, body_style);
		clif_displaymessage(fd, msg_txt(sd,36)); // 外觀已變更。
	} else {
		clif_displaymessage(fd, msg_txt(sd,37)); // 指定了無效的數字。
		return -1;
	}

	return 0;
}

/*==========================================
 * @dye && @ccolor
 *------------------------------------------*/
ACMD_FUNC(dye)
{
	int cloth_color = 0;
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%11d", &cloth_color) < 1) {
		sprintf(atcmd_output, msg_txt(sd,992), MIN_CLOTH_COLOR, MAX_CLOTH_COLOR); // Please enter a clothes color (usage: @dye/@ccolor <clothes color: %d-%d>).
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if (cloth_color >= MIN_CLOTH_COLOR && cloth_color <= MAX_CLOTH_COLOR) {
		pc_changelook(sd, LOOK_CLOTHES_COLOR, cloth_color);
		clif_displaymessage(fd, msg_txt(sd,36)); // 外觀已變更。
	} else {
		clif_displaymessage(fd, msg_txt(sd,37)); // 指定了無效的數字。
		return -1;
	}

	return 0;
}

/*==========================================
 * @hairstyle && @hstyle
 *------------------------------------------*/
ACMD_FUNC(hair_style)
{
	int hair_style = 0;
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%11d", &hair_style) < 1) {
		sprintf(atcmd_output, msg_txt(sd,993), MIN_HAIR_STYLE, MAX_HAIR_STYLE); // Please enter a hair style (usage: @hairstyle/@hstyle <hair ID: %d-%d>).
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if (hair_style >= MIN_HAIR_STYLE && hair_style <= MAX_HAIR_STYLE) {
			pc_changelook(sd, LOOK_HAIR, hair_style);
			clif_displaymessage(fd, msg_txt(sd,36)); // 外觀已變更。
	} else {
		clif_displaymessage(fd, msg_txt(sd,37)); // 指定了無效的數字。
		return -1;
	}

	return 0;
}

/*==========================================
 * @haircolor && @hcolor
 *------------------------------------------*/
ACMD_FUNC(hair_color)
{
	int hair_color = 0;
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%11d", &hair_color) < 1) {
		sprintf(atcmd_output, msg_txt(sd,994), MIN_HAIR_COLOR, MAX_HAIR_COLOR); // Please enter a hair color (usage: @haircolor/@hcolor <hair color: %d-%d>).
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if (hair_color >= MIN_HAIR_COLOR && hair_color <= MAX_HAIR_COLOR) {
			pc_changelook(sd, LOOK_HAIR_COLOR, hair_color);
			clif_displaymessage(fd, msg_txt(sd,36)); // 外觀已變更。
	} else {
		clif_displaymessage(fd, msg_txt(sd,37)); // 指定了無效的數字。
		return -1;
	}

	return 0;
}

/*==========================================
 * @go [城市編號或城市名稱] - 由 Harbin 更新
 *------------------------------------------*/
ACMD_FUNC(go)
{
	int i;
	int town;
	char map_name[MAP_NAME_LENGTH];

	const struct {
		char map[MAP_NAME_LENGTH];
		int x, y;
	} data[] = {
		{ MAP_PRONTERA,    156, 191 }, //  0=普隆德拉
		{ MAP_MORROC,      156,  93 }, //  1=夢羅克
		{ MAP_GEFFEN,      119,  59 }, //  2=吉芬
		{ MAP_PAYON,       162, 233 }, //  3=斐揚
		{ MAP_ALBERTA,     192, 147 }, //  4=艾爾貝塔
#ifdef RENEWAL
		{ MAP_IZLUDE,      128, 146 }, //  5=伊斯魯德 ( Renewal )
#else
		{ MAP_IZLUDE,      128, 114 }, //  5=伊斯魯德
#endif
		{ MAP_ALDEBARAN,   140, 131 }, //  6=艾爾帕蘭
		{ MAP_LUTIE,       147, 134 }, //  7=魯提
		{ MAP_COMODO,      209, 143 }, //  8=克魔島
		{ MAP_YUNO,        157,  51 }, //  9=裘諾
		{ MAP_AMATSU,      198,  84 }, // 10=天津
		{ MAP_GONRYUN,     160, 120 }, // 11=崑崙
		{ MAP_UMBALA,       89, 157 }, // 12=烏姆巴拉
		{ MAP_NIFLHEIM,     21, 153 }, // 13=尼芙菲姆
		{ MAP_LOUYANG,     217,  40 }, // 14=洛陽
#ifdef RENEWAL
		{ MAP_NOVICE,       18, 26  }, // 15=訓練場 ( Renewal )
#else
		{ MAP_NOVICE,       53, 111 }, // 15=訓練場
#endif
		{ MAP_JAIL,         23,  61 }, // 16=監獄
		{ MAP_JAWAII,      249, 127 }, // 17=夏威夷
		{ MAP_AYOTHAYA,    151, 117 }, // 18=阿尤塔雅
		{ MAP_EINBROCH,     64, 200 }, // 19=艾恩布洛克
		{ MAP_LIGHTHALZEN, 158,  92 }, // 20=里希塔樂
		{ MAP_EINBECH,      70,  95 }, // 21=艾恩貝赫
		{ MAP_HUGEL,        96, 145 }, // 22=休憩斐
		{ MAP_RACHEL,      130, 110 }, // 23=拉赫
		{ MAP_VEINS,       216, 123 }, // 24=維恩斯
		{ MAP_MOSCOVIA,    223, 184 }, // 25=莫斯科維亞
		{ MAP_MIDCAMP,     180, 240 }, // 26=米德加爾特營地
		{ MAP_MANUK,       282, 138 }, // 27=馬努克
		{ MAP_SPLENDIDE,   201, 147 }, // 28=斯普蘭迪
		{ MAP_BRASILIS,    182, 239 }, // 29=巴西里斯
		{ MAP_DICASTES,    198, 187 }, // 30=埃爾迪卡斯特斯
		{ MAP_MORA,         44, 151 }, // 31=摩拉
		{ MAP_DEWATA,      200, 180 }, // 32=德瓦塔
		{ MAP_MALANGDO,    140, 114 }, // 33=馬朗多島
		{ MAP_MALAYA,      242, 211 }, // 34=馬拉雅港
		{ MAP_ECLAGE,      110,  39 }, // 35=埃克拉吉
		{ MAP_LASAGNA,     193, 182 }, // 36=拉薩尼亞
	};

	nullpo_retr(-1, sd);

	if( map_getmapflag(sd->bl.m, MF_NOGO) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE) ) {
		clif_displaymessage(sd->fd,msg_txt(sd,995)); // You cannot use @go on this map.
		return 0;
	}

	memset(map_name, '\0', sizeof(map_name));
	memset(atcmd_output, '\0', sizeof(atcmd_output));

	// 取得編號
	town = atoi(message);

	if (!message || !*message || sscanf(message, "%11s", map_name) < 1 || town < 0 || town >= ARRAYLENGTH(data))
	{// 沒有匹配的值，因此傳送位置列表
		const char* text;

		// 嘗試尋找文字說明字串
		text = atcommand_help_string( command );

		clif_displaymessage(fd, msg_txt(sd,38)); // Invalid location number, or name.

		if( text )
		{// 傳送文字到客戶端
			clif_displaymessage( fd, text );
		}

		return -1;
	}

	// 取得可能的城市名稱
	map_name[MAP_NAME_LENGTH-1] = '\0';
	for (i = 0; map_name[i]; i++)
		map_name[i] = TOLOWER(map_name[i]);
	// 嘗試識別地圖名稱
	if (strncmp(map_name, "prontera", 3) == 0) {
		town = 0;
	} else if (strncmp(map_name, "morocc", 4) == 0 ||
	           strncmp(map_name, "morroc", 4) == 0) {
		town = 1;
	} else if (strncmp(map_name, "geffen", 3) == 0) {
		town = 2;
	} else if (strncmp(map_name, "payon", 3) == 0) {
		town = 3;
	} else if (strncmp(map_name, "alberta", 3) == 0) {
		town = 4;
	} else if (strncmp(map_name, "izlude", 3) == 0) {
		town = 5;
	} else if (strncmp(map_name, "aldebaran", 3) == 0) {
		town = 6;
	} else if (strncmp(map_name, "lutie", 3) == 0 ||
	           strcmp(map_name,  "christmas") == 0 ||
	           strncmp(map_name, "xmas", 3) == 0 ||
	           strncmp(map_name, "x-mas", 3) == 0) {
		town = 7;
	} else if (strncmp(map_name, "comodo", 3) == 0) {
		town = 8;
	} else if (strncmp(map_name, "juno", 3) == 0 ||
	           strncmp(map_name, "yuno", 3) == 0) {
		town = 9;
	} else if (strncmp(map_name, "amatsu", 3) == 0) {
		town = 10;
	} else if (strncmp(map_name, "kunlun", 3) == 0 ||
	           strncmp(map_name, "gonryun", 3) == 0) {
		town = 11;
	} else if (strncmp(map_name, "umbala", 3) == 0) {
		town = 12;
	} else if (strncmp(map_name, "niflheim", 3) == 0) {
		town = 13;
	} else if (strncmp(map_name, "louyang", 3) == 0) {
		town = 14;
	} else if (strncmp(map_name, "new_1-1", 3) == 0 ||
	           strncmp(map_name, "startpoint", 3) == 0 ||
	           strncmp(map_name, "beginning", 3) == 0) {
		town = 15;
	} else if (strncmp(map_name, "sec_pri", 3) == 0 ||
	           strncmp(map_name, "prison", 3) == 0 ||
	           strncmp(map_name, "jail", 3) == 0) {
		town = 16;
	} else if (strncmp(map_name, "jawaii", 3) == 0) {
		town = 17;
	} else if (strncmp(map_name, "ayothaya", 3) == 0) {
		town = 18;
	} else if (strncmp(map_name, "einbroch", 5) == 0) {
		town = 19;
	} else if (strncmp(map_name, "lighthalzen", 3) == 0) {
		town = 20;
	} else if (strncmp(map_name, "einbech", 5) == 0) {
		town = 21;
	} else if (strncmp(map_name, "hugel", 3) == 0) {
		town = 22;
	} else if (strncmp(map_name, "rachel", 3) == 0) {
		town = 23;
	} else if (strncmp(map_name, "veins", 3) == 0) {
		town = 24;
	} else if (strncmp(map_name, "moscovia", 3) == 0) {
		town = 25;
	} else if (strncmp(map_name, "mid_camp", 3) == 0) {
		town = 26;
	} else if (strncmp(map_name, "manuk", 3) == 0) {
		town = 27;
	} else if (strncmp(map_name, "splendide", 3) == 0) {
		town = 28;
	} else if (strncmp(map_name, "brasilis", 3) == 0) {
		town = 29;
	} else if (strncmp(map_name, "dicastes01", 3) == 0) {
		town = 30;
	} else if (strcmp(map_name,  "mora") == 0) {
		town = 31;
	} else if (strncmp(map_name, "dewata", 3) == 0) {
		town = 32;
	} else if (strncmp(map_name, "malangdo", 5) == 0) {
		town = 33;
	} else if (strncmp(map_name, "malaya", 5) == 0) {
		town = 34;
	} else if (strncmp(map_name, "eclage", 3) == 0) {
		town = 35;
	} else if (strncmp(map_name, "lasagna", 2) == 0) {
		town = 36;
	}

	if (town >= 0 && town < ARRAYLENGTH(data))
	{
		int16 m = map_mapname2mapid(data[town].map);
		if (m >= 0 && map_getmapflag(m, MF_NOWARPTO) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE)) {
			clif_displaymessage(fd, msg_txt(sd,247)); // 您無權傳送至此地圖。
			return -1;
		}
		if (sd->bl.m >= 0 && map_getmapflag(sd->bl.m, MF_NOWARP) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE)) {
			clif_displaymessage(fd, msg_txt(sd,248)); // 您無權從目前所在地圖傳送。
			return -1;
		}
		if (pc_setpos(sd, mapindex_name2id(data[town].map), data[town].x, data[town].y, CLR_TELEPORT) == SETPOS_OK) {
			clif_displaymessage(fd, msg_txt(sd,0)); // 已傳送。
		} else {
			clif_displaymessage(fd, msg_txt(sd,1)); // 找不到地圖。
			return -1;
		}
	} else { // 如果到達這裡，表示在讀取名稱時 town 變數有錯誤
		clif_displaymessage(fd, msg_txt(sd,38)); // Invalid location number or name.
		return -1;
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(monster)
{
	char name[NAME_LENGTH];
	char monster[NAME_LENGTH];
	char eventname[EVENT_NAME_LENGTH] = "";
	int mob_id;
	int number = 0;
	int count;
	int i, range;
	short mx, my;
	unsigned int size;
	nullpo_retr(-1, sd);

	memset(name, '\0', sizeof(name));
	memset(monster, '\0', sizeof(monster));
	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message) {
			clif_displaymessage(fd, msg_txt(sd,80)); // Give the display name or monster name/id please.
			return -1;
	}
	if (sscanf(message, "\"%23[^\"]\" %23s %11d", name, monster, &number) > 1 ||
		sscanf(message, "%23s \"%23[^\"]\" %11d", monster, name, &number) > 1) {
		//所有資料可以保持原樣。
	} else if ((count=sscanf(message, "%23s %11d %23s", monster, &number, name)) > 1) {
		//這裡，可能沒有給予名稱，我們正在使用 monster 來代替。
		if (count < 3) //空白的魔物名稱。
			name[0] = '\0';
	} else if (sscanf(message, "%23s %23s %11d", name, monster, &number) > 1) {
		//所有資料可以保持原樣。
	} else if (sscanf(message, "%23s", monster) > 0) {
		//如前所述，名稱可能已經填入了。
		name[0] = '\0';
	} else {
		clif_displaymessage(fd, msg_txt(sd,80)); // Give a display name and monster name/id please.
		return -1;
	}

	if ((mob_id = mobdb_searchname(monster)) == 0) // 先檢查名稱 (以避免可能以數字開頭的名稱)
		mob_id = mobdb_checkid(atoi(monster));

	if (mob_id == 0) {
		clif_displaymessage(fd, msg_txt(sd,40)); // Invalid monster ID or name.
		return -1;
	}

	if (mob_id == MOBID_EMPERIUM) {
		clif_displaymessage(fd, msg_txt(sd,83)); // Monster 'Emperium' cannot be spawned.
		return -1;
	}

	if (number <= 0)
		number = 1;

	if( !name[0] )
		strcpy(name, "--ja--");

	// 如果 atcommand_spawn_quantity_limit 指令的值大於等於 1 且魔物數量大於該指令的值
	if (battle_config.atc_spawn_quantity_limit && number > battle_config.atc_spawn_quantity_limit)
		number = battle_config.atc_spawn_quantity_limit;

	parent_cmd = atcommand_alias_db.checkAlias(command+1);

	if (strcmp(parent_cmd, "monstersmall") == 0)
		size = SZ_MEDIUM; // 這真是太棒了 [mkbu95]
	else if (strcmp(parent_cmd, "monsterbig") == 0)
		size = SZ_BIG;
	else
		size = SZ_SMALL;

	if (battle_config.etc_log)
		ShowInfo("%s monster='%s' name='%s' id=%d count=%d (%d,%d)\n", command, monster, name, mob_id, number, sd->bl.x, sd->bl.y);

	count = 0;
	range = (int)sqrt((float)number) +2; // 計算一個奇數 (周圍 +4 區域)
	for (i = 0; i < number; i++) {
		int k;
		map_search_freecell(&sd->bl, 0, &mx,  &my, range, range, 0);
		k = mob_once_spawn(sd, sd->bl.m, mx, my, name, mob_id, 1, eventname, size, AI_NONE);
		if(k) {
			//mapreg_setreg(reference_uid(add_str("$@mobid"), i),k); //保留已建立的 mobid 在陣列中，如有需要請取消註解
			count ++;
		}
	}

	if (count != 0)
		if (number == count)
			clif_displaymessage(fd, msg_txt(sd,39)); // All monster summoned!
		else {
			sprintf(atcmd_output, msg_txt(sd,240), count); // %d monster(s) summoned!
			clif_displaymessage(fd, atcmd_output);
		}
	else {
		clif_displaymessage(fd, msg_txt(sd,40)); // Invalid monster ID or name.
		return -1;
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
static int atkillmonster_sub(struct block_list *bl, va_list ap)
{
	struct mob_data *md;
	int flag;

	nullpo_ret(md=(struct mob_data *)bl);
	flag = va_arg(ap, int);

	if (md->guardian_data)
		return 0; //不要碰攻城戰魔物！

	if (flag)
		status_zap(bl,md->status.hp, 0);
	else
		status_kill(bl);
	return 1;
}

ACMD_FUNC(killmonster)
{
	int map_id, drop_flag;
	char map_name[MAP_NAME_LENGTH_EXT];
	nullpo_retr(-1, sd);

	memset(map_name, '\0', sizeof(map_name));

	if (!message || !*message || sscanf(message, "%15s", map_name) < 1)
		map_id = sd->bl.m;
	else {
		if ((map_id = map_mapname2mapid(map_name)) < 0)
			map_id = sd->bl.m;
	}

	parent_cmd = atcommand_alias_db.checkAlias(command+1);

	drop_flag = strcmpi(parent_cmd, "killmonster2");

	map_foreachinmap(atkillmonster_sub, map_id, BL_MOB, -drop_flag);

	clif_displaymessage(fd, msg_txt(sd,165)); // All monsters killed!

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(refine)
{
	int j, position = 0, refine = 0, current_position, final_refine;
	int count;
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%11d %11d", &position, &refine) < 2) {
		clif_displaymessage(fd, msg_txt(sd,996)); // Please enter a position and an amount (usage: @refine <equip position> <+/- amount>).
		sprintf(atcmd_output, msg_txt(sd,997), EQP_HEAD_LOW); // %d: 頭部下段
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,998), EQP_HAND_R); // %d: 右手
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,999), EQP_GARMENT); // %d: 披肩
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1000), EQP_ACC_L); // %d: 左側飾品
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1001), EQP_ARMOR); // %d: 身體盔甲
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1002), EQP_HAND_L); // %d: 左手
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1003), EQP_SHOES); // %d: 鞋子
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1004), EQP_ACC_R); // %d: 右側飾品
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1005), EQP_HEAD_TOP); // %d: 頭上頭飾
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1006), EQP_HEAD_MID); // %d: 頭中頭飾
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1521), EQP_SHADOW_ARMOR); // %d: 影子盔甲
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1522), EQP_SHADOW_WEAPON); // %d: 影子武器
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1523), EQP_SHADOW_SHIELD); // %d: 影子盾牌
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1524), EQP_SHADOW_SHOES); // %d: 影子鞋子
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1525), EQP_SHADOW_ACC_R); // %d: 影子右側飾品
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1526), EQP_SHADOW_ACC_L); // %d: 影子左側飾品
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	refine = cap_value(refine, -MAX_REFINE, MAX_REFINE);

	count = 0;
	for (j = 0; j < EQI_MAX; j++) {
		int i;
		if ((i = sd->equip_index[j]) < 0)
			continue;
		if(j == EQI_AMMO)
			continue;
		if (pc_is_same_equip_index((enum equip_index)j, sd->equip_index, i))
			continue;

		if(position && !(sd->inventory.u.items_inventory[i].equip & position))
			continue;

		final_refine = cap_value(sd->inventory.u.items_inventory[i].refine + refine, 0, MAX_REFINE);
		if (sd->inventory.u.items_inventory[i].refine != final_refine) {
			sd->inventory.u.items_inventory[i].refine = final_refine;
			current_position = sd->inventory.u.items_inventory[i].equip;
			pc_unequipitem(sd, i, 3);
			clif_refine(fd, 0, i, sd->inventory.u.items_inventory[i].refine);
			clif_delitem(sd, i, 1, 3);
			clif_additem(sd, i, 1, 0);
			pc_equipitem(sd, i, current_position);
			clif_misceffect(&sd->bl, 3);
			if( sd->inventory_data[i]->type == IT_WEAPON ){
				achievement_update_objective(sd, AG_ENCHANT_SUCCESS, 2, sd->inventory_data[i]->weapon_level, sd->inventory.u.items_inventory[i].refine);
			}
			count++;
		}
	}

	if (count == 0)
		clif_displaymessage(fd, msg_txt(sd,166)); // 沒有物品被精煉。
	else if (count == 1)
		clif_displaymessage(fd, msg_txt(sd,167)); // 1 個物品已被精煉。
	else {
		sprintf(atcmd_output, msg_txt(sd,168), count); // %d 個物品已被精煉。
		clif_displaymessage(fd, atcmd_output);
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(grade)
{
	int j, position = 0, grade = 0, current_position, final_grade;
	int count;
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%11d %11d", &position, &grade) < 2) {
		clif_displaymessage(fd, msg_txt(sd,1519)); // 請輸入位置和數量（用法：@grade <裝備位置> <+/- 數量>）。
		sprintf(atcmd_output, msg_txt(sd,997), EQP_HEAD_LOW); // %d: 頭下頭飾
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,998), EQP_HAND_R); // %d: 右手
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,999), EQP_GARMENT); // %d: 披風
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1000), EQP_ACC_L); // %d: 左側飾品
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1001), EQP_ARMOR); // %d: 身體盔甲
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1002), EQP_HAND_L); // %d: 左手
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1003), EQP_SHOES); // %d: 鞋子
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1004), EQP_ACC_R); // %d: 右側飾品
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1005), EQP_HEAD_TOP); // %d: 頭上頭飾
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1006), EQP_HEAD_MID); // %d: 頭中頭飾
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	grade = cap_value(grade, -MAX_ENCHANTGRADE, MAX_ENCHANTGRADE);

	count = 0;
	for (j = 0; j < EQI_MAX; j++) {
		int i;
		if ((i = sd->equip_index[j]) < 0)
			continue;
		if(j == EQI_AMMO)
			continue;
		if (pc_is_same_equip_index((enum equip_index)j, sd->equip_index, i))
			continue;

		if(position && !(sd->inventory.u.items_inventory[i].equip & position))
			continue;

		final_grade = cap_value(sd->inventory.u.items_inventory[i].enchantgrade + grade, 0, MAX_ENCHANTGRADE);
		if (sd->inventory.u.items_inventory[i].enchantgrade != final_grade) {
			sd->inventory.u.items_inventory[i].enchantgrade = final_grade;
			current_position = sd->inventory.u.items_inventory[i].equip;
			pc_unequipitem(sd, i, 3);
			clif_delitem(sd, i, 1, 3);
			clif_additem(sd, i, 1, 0);
			pc_equipitem(sd, i, current_position);
			clif_misceffect(&sd->bl, 3);
			count++;
		}
	}

	sprintf(atcmd_output, msg_txt(sd,1520), count); // %d 個物品已被分級。
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(produce)
{
	char item_name[100];
	t_itemid item_id;
	int attribute = 0, star = 0;
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));
	memset(item_name, '\0', sizeof(item_name));

	if (!message || !*message || (
		sscanf(message, "\"%99[^\"]\" %11d %11d", item_name, &attribute, &star) < 1 &&
		sscanf(message, "%99s %11d %11d", item_name, &attribute, &star) < 1
	)) {
		clif_displaymessage(fd, msg_txt(sd,1007)); // 請輸入至少一個物品名稱/ID（用法：@produce <裝備名稱/ID> <屬性> <非常等級數>）。
		return -1;
	}

	std::shared_ptr<item_data> item_data = item_db.searchname( item_name );

	if( item_data == nullptr ){
		item_data = item_db.find( strtoul( item_name, nullptr, 10 ) );
	}

	if( item_data == nullptr ){
		clif_displaymessage(fd, msg_txt(sd,170)); //此物品不是裝備。
		return -1;
	}

	item_id = item_data->nameid;

	if( atcommand_block_nocash_item( fd, sd, item_id, command ) ){
		return -1;
	}

	if( itemdb_isequip2( item_data.get() ) ){
		char flag = 0;
		if (attribute < MIN_ATTRIBUTE || attribute > MAX_ATTRIBUTE)
			attribute = ATTRIBUTE_NORMAL;
		if (star < MIN_STAR || star > MAX_STAR)
			star = 0;

		struct item tmp_item = {};

		tmp_item.nameid = item_id;
		tmp_item.amount = 1;
		tmp_item.identify = 1;
		tmp_item.card[0] = CARD0_FORGE;
		tmp_item.card[1] = item_data->type==IT_WEAPON?
			((star*5) << 8) + attribute:0;
		tmp_item.card[2] = GetWord(sd->status.char_id, 0);
		tmp_item.card[3] = GetWord(sd->status.char_id, 1);
		clif_produceeffect(sd, 0, item_id);
		clif_misceffect(&sd->bl, 3);

		if ((flag = pc_additem(sd, &tmp_item, 1, LOG_TYPE_COMMAND)))
			clif_additem(sd, 0, 0, flag);
	} else {
		sprintf(atcmd_output, msg_txt(sd,169), item_id, item_data->name.c_str()); // 物品（%u：'%s'）不可裝備。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(memo)
{
	int position = 0;
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if( !message || !*message || sscanf(message, "%11d", &position) < 1 )
	{
		int i;
		clif_displaymessage(sd->fd,  msg_txt(sd,668)); // 您目前的記憶位置為：
		for( i = 0; i < MAX_MEMOPOINTS; i++ )
		{
			if( strcmp( "", sd->status.memo_point[i].map ) != 0 )
				sprintf( atcmd_output, "%d - %s (%d,%d)", i, sd->status.memo_point[i].map, sd->status.memo_point[i].x, sd->status.memo_point[i].y );
			else
				sprintf(atcmd_output, msg_txt(sd,171), i); // %d - 空的
			clif_displaymessage(sd->fd, atcmd_output);
 		}
		return 0;
 	}

	if( position < 0 || position >= MAX_MEMOPOINTS )
	{
		sprintf(atcmd_output, msg_txt(sd,1008), 0, MAX_MEMOPOINTS-1); // 請輸入有效位置（用法：@memo <記憶位置:%d-%d>）。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	return !pc_memo( sd, position );
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(gat)
{
	int y;
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	for (y = 2; y >= -2; y--) {
		sprintf(atcmd_output, "%s (x= %d, y= %d) %02X %02X %02X %02X %02X",
			map_getmapdata(sd->bl.m)->name,   sd->bl.x - 2, sd->bl.y + y,
 			map_getcell(sd->bl.m, sd->bl.x - 2, sd->bl.y + y, CELL_GETTYPE),
 			map_getcell(sd->bl.m, sd->bl.x - 1, sd->bl.y + y, CELL_GETTYPE),
 			map_getcell(sd->bl.m, sd->bl.x,     sd->bl.y + y, CELL_GETTYPE),
 			map_getcell(sd->bl.m, sd->bl.x + 1, sd->bl.y + y, CELL_GETTYPE),
 			map_getcell(sd->bl.m, sd->bl.x + 2, sd->bl.y + y, CELL_GETTYPE));

		clif_displaymessage(fd, atcmd_output);
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(displaystatus)
{
	int i, type, flag, tick, val1 = 0, val2 = 0, val3 = 0;
	nullpo_retr(-1, sd);

	if (!message || !*message || (i = sscanf(message, "%11d %11d %11d %11d %11d %11d", &type, &flag, &tick, &val1, &val2, &val3)) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1009)); // 請輸入狀態類型/旗標（用法：@displaystatus <狀態類型> <旗標> <tick> {<val1> {<val2> {<val3>}}}）。
		return -1;
	}
	if (i < 2) flag = 1;
	if (i < 3) tick = 0;

	clif_status_change(&sd->bl, type, flag, tick, val1, val2, val3);

	return 0;
}

/*==========================================
 * @stpoint（由 [Yor] 重寫）
 *------------------------------------------*/
ACMD_FUNC(statuspoint)
{
	int point;
	unsigned int new_status_point;

	if (!message || !*message || (point = atoi(message)) == 0) {
		clif_displaymessage(fd, msg_txt(sd,1010)); // 請輸入數字（用法：@stpoint <點數>）。
		return -1;
	}

	if(point < 0)
	{
		if(sd->status.status_point < (unsigned int)(-point))
		{
			new_status_point = 0;
		}
		else
		{
			new_status_point = sd->status.status_point + point;
		}
	}
	else if(UINT_MAX - sd->status.status_point < (unsigned int)point)
	{
		new_status_point = UINT_MAX;
	}
	else
	{
		new_status_point = sd->status.status_point + point;
	}

	if (new_status_point != sd->status.status_point) {
		sd->status.status_point = new_status_point;
		clif_updatestatus(sd, SP_STATUSPOINT);
		clif_displaymessage(fd, msg_txt(sd,174)); // 狀態點數已改變。
	} else {
		if (point < 0)
			clif_displaymessage(fd, msg_txt(sd,41)); // 無法減少數值。
		else
			clif_displaymessage(fd, msg_txt(sd,149)); // 無法增加數值。
		return -1;
	}

	return 0;
}

/*==========================================
* @trpoint
*------------------------------------------*/
ACMD_FUNC(traitpoint)
{
	int point;
	unsigned int new_trait_point;

	if (!message || !*message || (point = atoi(message)) == 0) {
		clif_displaymessage(fd, msg_txt(sd, 820)); // 請輸入數字（用法：@trpoint <點數>）。
		return -1;
	}

	if (point < 0)
	{
		if (sd->status.trait_point < (unsigned int)(-point))
		{
			new_trait_point = 0;
		}
		else
		{
			new_trait_point = sd->status.trait_point + point;
		}
	}
	else if (UINT_MAX - sd->status.trait_point < (unsigned int)point)
	{
		new_trait_point = UINT_MAX;
	}
	else
	{
		new_trait_point = sd->status.trait_point + point;
	}

	if (new_trait_point != sd->status.trait_point) {
		sd->status.trait_point = new_trait_point;
		clif_updatestatus(sd, SP_TRAITPOINT);
		clif_displaymessage(fd, msg_txt(sd, 174)); // 狀態點數已改變。
	}
	else {
		if (point < 0)
			clif_displaymessage(fd, msg_txt(sd, 41)); // 無法減少數值。
		else
			clif_displaymessage(fd, msg_txt(sd, 149)); // 無法增加數值。
		return -1;
	}

	return 0;
}

/*==========================================
 * @skpoint（由 [Yor] 重寫）
 *------------------------------------------*/
ACMD_FUNC(skillpoint)
{
	int point;
	unsigned int new_skill_point;
	nullpo_retr(-1, sd);

	if (!message || !*message || (point = atoi(message)) == 0) {
		clif_displaymessage(fd, msg_txt(sd,1011)); // 請輸入數字（用法：@skpoint <點數>）。
		return -1;
	}

	if(point < 0)
	{
		if(sd->status.skill_point < (unsigned int)(-point))
		{
			new_skill_point = 0;
		}
		else
		{
			new_skill_point = sd->status.skill_point + point;
		}
	}
	else if(UINT_MAX - sd->status.skill_point < (unsigned int)point)
	{
		new_skill_point = UINT_MAX;
	}
	else
	{
		new_skill_point = sd->status.skill_point + point;
	}

	if (new_skill_point != sd->status.skill_point) {
		sd->status.skill_point = new_skill_point;
		clif_updatestatus(sd, SP_SKILLPOINT);
		clif_displaymessage(fd, msg_txt(sd,175)); // 技能點數已改變。
	} else {
		if (point < 0)
			clif_displaymessage(fd, msg_txt(sd,41)); // 無法減少數值。
		else
			clif_displaymessage(fd, msg_txt(sd,149)); // 無法增加數值。
		return -1;
	}

	return 0;
}

/*==========================================
 * @zeny
 *------------------------------------------*/
ACMD_FUNC(zeny)
{
	int zeny=0, ret=-1;
	nullpo_retr(-1, sd);

	if (!message || !*message || (zeny = atoi(message)) == 0) {
		clif_displaymessage(fd, msg_txt(sd,1012)); // 請輸入金額（用法：@zeny <金額>）。
		return -1;
	}

	if(zeny > 0){
	    if((ret=pc_getzeny(sd,zeny,LOG_TYPE_COMMAND)) == 1)
		clif_displaymessage(fd, msg_txt(sd,149)); // 無法增加數值。
	}
	else {
	    if( sd->status.zeny < -zeny ) zeny = -sd->status.zeny;
	    if((ret=pc_payzeny(sd,-zeny,LOG_TYPE_COMMAND)) == 1)
		clif_displaymessage(fd, msg_txt(sd,41)); // 無法減少數值。
	}
	if(!ret) clif_displaymessage(fd, msg_txt(sd,176)); //ret=0 表示指令成功
	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(param)
{
	nullpo_retr(-1, sd);

	uint8 stat;
	int value = 0;
	pec_ushort new_value, status, max_status;

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%11d", &value) < 1 || value == 0) {
		clif_displaymessage(fd, msg_txt(sd,1013)); // 請輸入有效數值（用法：@str/@agi/@vit/@int/@dex/@luk <+/-調整值>）。
		return -1;
	}

	ARR_FIND( 0, ARRAYLENGTH(parameter_names), stat, strcmpi(command + 1, parameter_names[stat]) == 0 );

	if( stat == ARRAYLENGTH(parameter_names)) { // 正常情況下不可能...
		clif_displaymessage(fd, msg_txt(sd,1013)); // 請輸入有效數值（用法：@str/@agi/@vit/@int/@dex/@luk <+/-調整值>）。
		return -1;
	}

	if( stat < PARAM_POW ){
		status = pc_getstat( sd, SP_STR + stat - PARAM_STR );
	}else{
		if( !( sd->class_ & JOBL_FOURTH ) ){
			clif_displaymessage(fd, msg_txt(sd, 797)); // 此指令不適用於非四轉職業。
			return -1;
		}

		status = pc_getstat( sd, SP_POW + stat - PARAM_POW );
	}

	if( pc_has_permission( sd, PC_PERM_BYPASS_MAX_STAT ) ){
		max_status = PEC_SHRT_MAX;
	}else{
		max_status = pc_maxparameter( sd, static_cast<e_params>( stat ) );
	}

	if( value > 0  && status + value >= max_status ){
		new_value = max_status;
	}else if( value < 0 && abs( value ) >= status ){
		if( stat < PARAM_POW ){
			new_value = 1;
		}else{
			new_value = 0;
		}
	}else{
		new_value = status + value;
	}

	if( new_value != status ){
		if (stat < PARAM_POW) {
			pc_setstat( sd, SP_STR + stat - PARAM_STR, new_value );
			clif_updatestatus(sd, SP_STR + stat);
			clif_updatestatus(sd, SP_USTR + stat);
		} else {
			pc_setstat( sd, SP_POW + stat - PARAM_POW, new_value );
			clif_updatestatus(sd, SP_POW + stat - PARAM_POW);
			clif_updatestatus(sd, SP_UPOW + stat - PARAM_POW);
		}
		status_calc_pc(sd, SCO_FORCE);
		clif_displaymessage(fd, msg_txt(sd,42)); // 屬性已改變。

		achievement_update_objective(sd, AG_GOAL_STATUS, 0);
	} else {
		if (value < 0)
			clif_displaymessage(fd, msg_txt(sd,41)); // 無法減少數值。
		else
			clif_displaymessage(fd, msg_txt(sd,149)); // 無法增加數值。
		return -1;
	}

	return 0;
}

/*==========================================
 * 全屬性 by fritz（由 [Yor] 重寫）
 *------------------------------------------*/
ACMD_FUNC(stat_all)
{
	nullpo_retr(-1, sd);

	int value = 0;
	uint8 count, i;
	pec_ushort status[PARAM_MAX] = {}, max_status[PARAM_MAX] = {};

	for (i = PARAM_STR; i < PARAM_POW; i++)
		status[i] = pc_getstat(sd, SP_STR + i);

	if (!message || !*message || sscanf(message, "%11d", &value) < 1 || value == 0) {
		for (i = PARAM_STR; i < PARAM_POW; i++)
			max_status[i] = pc_maxparameter(sd, static_cast<e_params>(i));
		value = PEC_SHRT_MAX;
	} else {
		if (pc_has_permission(sd, PC_PERM_BYPASS_MAX_STAT)) {
			for (i = PARAM_STR; i < PARAM_POW; i++)
				max_status[i] = PEC_SHRT_MAX;
		} else {
			for (i = PARAM_STR; i < PARAM_POW; i++)
				max_status[i] = pc_maxparameter(sd, static_cast<e_params>(i));
		}
	}
	
	count = 0;
	for (i = PARAM_STR; i < PARAM_POW; i++) {
		pec_ushort new_value;

		if (value > 0 && status[i] + value >= max_status[i])
			new_value = max_status[i];
		else if (value < 0 && abs(value) >= status[i])
			new_value = 1;
		else
			new_value = status[i] + value;

		if (new_value != status[i]) {
			pc_setstat( sd, SP_STR + i, new_value );
			clif_updatestatus(sd, SP_STR + i);
			clif_updatestatus(sd, SP_USTR + i);
			count++;
		}
	}

	if (count > 0) { // 如果至少有 1 個屬性被修改
		status_calc_pc(sd, SCO_FORCE);
		clif_displaymessage(fd, msg_txt(sd,84)); // 所有屬性已改變！

		achievement_update_objective(sd, AG_GOAL_STATUS, 0);
	} else {
		if (value < 0)
			clif_displaymessage(fd, msg_txt(sd,177)); // 您無法再減少該屬性。
		else
			clif_displaymessage(fd, msg_txt(sd,178)); // 您無法再增加該屬性。
		return -1;
	}

	return 0;
}

/*==========================================
 * 特質
 *------------------------------------------*/
ACMD_FUNC(trait_all) {
	nullpo_retr(-1, sd);

#ifndef RENEWAL
	sprintf(atcmd_output, msg_txt(sd, 154), command); // %s 失敗。
	clif_displaymessage(fd, atcmd_output);
	return -1;
#endif

	if( !( sd->class_ & JOBL_FOURTH ) ){
		clif_displaymessage(fd, msg_txt(sd, 797)); // 此指令不適用於非四轉職業。
		return -1;
	}

	int value = 0;
	uint8 i;
	pec_ushort status[PARAM_MAX] = {}, max_status[PARAM_MAX] = {};

	for (i = PARAM_POW; i < PARAM_MAX; i++)
		status[i] = pc_getstat(sd, SP_POW + i - PARAM_POW);

	if (!message || !*message || sscanf(message, "%11d", &value) < 1 || value == 0) {
		for (i = PARAM_POW; i < PARAM_MAX; i++)
			max_status[i] = pc_maxparameter(sd, static_cast<e_params>(i));
		value = PEC_SHRT_MAX;
	} else {
		if (pc_has_permission(sd, PC_PERM_BYPASS_MAX_STAT)) {
			for (i = PARAM_POW; i < PARAM_MAX; i++)
				max_status[i] = PEC_SHRT_MAX;
		} else {
			for (i = PARAM_POW; i < PARAM_MAX; i++)
				max_status[i] = pc_maxparameter(sd, static_cast<e_params>(i));
		}
	}

	uint8 count = 0;

	for (i = PARAM_POW; i < PARAM_MAX; i++) {
		pec_ushort new_value;

		if (value > 0 && status[i] + value >= max_status[i])
			new_value = max_status[i];
		else if (value < 0 && abs(value) >= status[i])
			new_value = 0;
		else
			new_value = status[i] + value;

		if (new_value != status[i]) {
			pc_setstat( sd, SP_POW + i - PARAM_POW, new_value );
			clif_updatestatus(sd, SP_POW + i - PARAM_POW);
			clif_updatestatus(sd, SP_UPOW + i - PARAM_POW);
			count++;
		}
	}

	if (count > 0) { // 如果至少有 1 個屬性被修改
		status_calc_pc(sd, SCO_FORCE);
		clif_displaymessage(fd, msg_txt(sd, 84)); // 所有屬性已改變！

		achievement_update_objective(sd, AG_GOAL_STATUS, 0);
	} else {
		if (value < 0)
			clif_displaymessage(fd, msg_txt(sd, 177)); // 您無法再減少該屬性。
		else
			clif_displaymessage(fd, msg_txt(sd, 178)); // 您無法再增加該屬性。
		return -1;
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(guildlevelup) {
	int level = 0;
	short added_level;
	nullpo_retr(-1, sd);

	if (!message || !*message || sscanf(message, "%11d", &level) < 1 || level == 0) {
		clif_displaymessage(fd, msg_txt(sd,1014)); // 請輸入有效等級（用法：@guildlvup/@guildlvlup <等級數>）。
		return -1;
	}

	auto &guild_info = sd->guild;

	if (sd->status.guild_id <= 0 || guild_info == nullptr) {
		clif_displaymessage(fd, msg_txt(sd,43)); // 您不在公會中。
		return -1;
	}
	//if (strcmp(sd->status.name, guild_info->master) != 0) {
	//	clif_displaymessage(fd, msg_txt(sd,44)); // 您不是公會會長。
	//	return -1;
	//}

	added_level = (short)level;
	if (level > 0 && (level > MAX_GUILDLEVEL || added_level > ((short)MAX_GUILDLEVEL - guild_info->guild.guild_lv))) // 修正正數溢位
		added_level = (short)MAX_GUILDLEVEL - guild_info->guild.guild_lv;
	else if (level < 0 && (level < -MAX_GUILDLEVEL || added_level < (1 - guild_info->guild.guild_lv))) // 修正負數溢位
		added_level = 1 - guild_info->guild.guild_lv;

	if (added_level != 0) {
		intif_guild_change_basicinfo(guild_info->guild.guild_id, GBI_GUILDLV, &added_level, sizeof(added_level));
		clif_displaymessage(fd, msg_txt(sd,179)); // 公會等級已改變。
	} else {
		clif_displaymessage(fd, msg_txt(sd,45)); // 公會等級變更失敗。
		return -1;
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(makeegg) {
	int id;

	nullpo_retr(-1, sd);

	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1015)); // 請輸入怪物/寵物蛋名稱/ID（用法：@makeegg <寵物>）。
		return -1;
	}


	// 用於怪物名稱
	if ((id = mobdb_searchname(message)) != 0)
		;
	else
		id = atoi(message);

	std::shared_ptr<s_pet_db> pet = pet_db.find(id);

	if( pet == nullptr ){
		t_itemid nameid;

		// 用於寵物蛋名稱
		std::shared_ptr<item_data> item_data = item_db.searchname( message );
		
		if( item_data != nullptr ){
			nameid = item_data->nameid;
		}else{
			nameid = strtoul( message, nullptr, 10 );
		}

		pet = pet_db_search( nameid, PET_EGG );
	}

	int res(-1);
	if (pet != nullptr) {
		std::shared_ptr<s_mob_db> mdb = mob_db.find(pet->class_);
		if(mdb){
			sd->catch_target_class = pet->class_;
			if(intif_create_pet(sd->status.account_id, sd->status.char_id, pet->class_, mdb->lv, pet->EggID, 0, pet->intimate, 100, 0, 1, mdb->jname.c_str())){
				res = 0;
			} else {
				res = -2; //角色伺服器離線
			}
		}
	} 
	
	switch(res){
		case -1:
			clif_displaymessage(fd, msg_txt(sd,180)); // 怪物/寵物蛋名稱/ID 不存在。
			break;
		case -2:
			clif_displaymessage(fd, msg_txt(sd,407)); //角色伺服器連線中斷
			break;
	}

	return res;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(hatch) {
	nullpo_retr(-1, sd);
	if (sd->status.pet_id <= 0)
		clif_sendegg(sd);
	else {
		clif_displaymessage(fd, msg_txt(sd,181)); // 您已經有寵物了。
		return -1;
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(petfriendly) {
	int friendly;
	struct pet_data *pd;
	nullpo_retr(-1, sd);

	if (!message || !*message || (friendly = atoi(message)) < 0) {
		clif_displaymessage(fd, msg_txt(sd,1016)); // 請輸入有效數值（用法：@petfriendly <0-1000>）。
		return -1;
	}

	pd = sd->pd;
	if (!pd) {
		clif_displaymessage(fd, msg_txt(sd,184)); // 抱歉，您沒有寵物。
		return -1;
	}

	if (friendly < 0 || friendly > 1000)
	{
		clif_displaymessage(fd, msg_txt(sd,37)); // 指定了無效的數字。
		return -1;
	}

	if (friendly == pd->pet.intimate) {
		clif_displaymessage(fd, msg_txt(sd,183)); // 寵物親密度已達最大值。
		return -1;
	}

	pet_set_intimate(pd, friendly);
	clif_send_petstatus(sd);
	clif_displaymessage(fd, msg_txt(sd,182)); // 寵物親密度已改變。
	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(pethungry)
{
	int hungry;
	struct pet_data *pd;
	nullpo_retr(-1, sd);

	if (!message || !*message || (hungry = atoi(message)) < 0) {
		clif_displaymessage(fd, msg_txt(sd,1017)); // 請輸入有效數字（用法：@pethungry <0-100>）。
		return -1;
	}

	pd = sd->pd;
	if (!sd->status.pet_id || !pd) {
		clif_displaymessage(fd, msg_txt(sd,184)); // 抱歉，您沒有寵物。
		return -1;
	}
	if (hungry < 0 || hungry > 100) {
		clif_displaymessage(fd, msg_txt(sd,37)); // 指定了無效的數字。
		return -1;
	}
	if (hungry == pd->pet.hungry) {
		clif_displaymessage(fd, msg_txt(sd,186)); // 寵物飢餓度已達最大值。
		return -1;
	}

	pd->pet.hungry = hungry;
	clif_send_petstatus(sd);
	clif_displaymessage(fd, msg_txt(sd,185)); // 寵物飢餓度已改變。

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(petrename)
{
	struct pet_data *pd;
	nullpo_retr(-1, sd);
	if (!sd->status.pet_id || !sd->pd) {
		clif_displaymessage(fd, msg_txt(sd,184)); // 抱歉，您沒有寵物。
		return -1;
	}
	pd = sd->pd;
	if (!pd->pet.rename_flag) {
		clif_displaymessage(fd, msg_txt(sd,188)); // 您已經可以重新命名寵物了。
		return -1;
	}

	pd->pet.rename_flag = 0;
	intif_save_petdata(sd->status.account_id, &pd->pet);
	clif_send_petstatus(sd);
	clif_displaymessage(fd, msg_txt(sd,187)); // 您現在可以重新命名寵物了。

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(recall) {
	map_session_data* pl_sd = nullptr;;

	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1018)); // 請輸入玩家名稱（用法：@recall <角色名稱/ID>）。
		return -1;
	}

	if((pl_sd=map_nick2sd(atcmd_player_name,true)) == nullptr && (pl_sd=map_charid2sd(atoi(atcmd_player_name))) == nullptr)
	{
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}

	if ( pc_get_group_level(sd) < pc_get_group_level(pl_sd) )
	{
		clif_displaymessage(fd, msg_txt(sd,81)); // 您的 GM 等級不授權您對指定玩家執行此操作。
		return -1;
	}

	if (sd->bl.m >= 0 && map_getmapflag(sd->bl.m, MF_NOWARPTO) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE)) {
		clif_displaymessage(fd, msg_txt(sd,1019)); // 您無權將他人傳送到此地圖。
		return -1;
	}
	if (pl_sd->bl.m >= 0 && map_getmapflag(pl_sd->bl.m, MF_NOWARP) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE)) {
		clif_displaymessage(fd, msg_txt(sd,1020)); // 您無權從該玩家的地圖傳送該玩家。
		return -1;
	}
	if (pl_sd->bl.m == sd->bl.m && pl_sd->bl.x == sd->bl.x && pl_sd->bl.y == sd->bl.y) {
		return -1;
	}
	if( pc_setpos(pl_sd, sd->mapindex, sd->bl.x, sd->bl.y, CLR_RESPAWN) == SETPOS_AUTOTRADE ){
		clif_displaymessage(fd, msg_txt(sd,1025)); // 該玩家目前正在自動交易，無法被召回。
		return -1;
	}

	sprintf(atcmd_output, msg_txt(sd,46), pl_sd->status.name); // %s 已被召回！
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

/*==========================================
 * charblock 指令（用法：charblock <玩家名稱>）
 * 此指令對玩家執行永久封鎖
 *------------------------------------------*/
ACMD_FUNC(char_block)
{
	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		sprintf(atcmd_output, msg_txt(sd, 1021), command); // 請輸入玩家名稱（用法：%s <角色名稱>）。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	chrif_req_login_operation(sd->status.account_id, atcmd_player_name, CHRIF_OP_LOGIN_BLOCK, 0, 0, 0);
	sprintf(atcmd_output, msg_txt(sd,88), "login"); // 正在發送請求到 %s 伺服器...
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

/*==========================================
 * accountban 指令（用法：ban <%time> <玩家名稱>）
 * charban 指令（用法：charban <%time> <玩家名稱>）
 * %time 請參見 common/timer.cpp::solve_time()
 *------------------------------------------*/
ACMD_FUNC(char_ban)
{
	char *modif_p, output[CHAT_SIZE_MAX];
	int32 timediff = 0; //不要將此設為 uint，因為我們可能需要減少封鎖時間
	enum chrif_req_op bantype;

	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));
	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	parent_cmd = atcommand_alias_db.checkAlias(command+1);

	if (strcmpi(parent_cmd,"charban") == 0)
		bantype = CHRIF_OP_BAN;
	else if (strcmpi(parent_cmd,"ban") == 0)
		bantype = CHRIF_OP_LOGIN_BAN;
	else
		return -1;

	if (!message || !*message || sscanf(message, "%255s %23[^\n]", atcmd_output, atcmd_player_name) < 2) {
		sprintf(output, msg_txt(sd,1022), command); // 請輸入封鎖時間和玩家名稱（用法：%s <時間> <角色名稱>）。
		clif_displaymessage(fd, output);
		return -1;
	}

	atcmd_output[sizeof(atcmd_output)-1] = '\0';

	modif_p = atcmd_output;
	timediff = (int32)solve_time(modif_p); //捨棄秒數

	if (timediff == 0) { //允許負數？
		safesnprintf(output, sizeof(output), msg_txt(sd,85), command, timediff); // %s 指令的時間無效（time=%d）
		clif_displaymessage(fd, output);
		clif_displaymessage(fd, msg_txt(sd,702)); // 時間參數格式為 +/-<值> 來調整。y/a = 年，m = 月，d/j = 日，h = 時，n/mn = 分，s = 秒。
		return -1;
	}
	
	if( timediff < 0 && (
		   (bantype == CHRIF_OP_LOGIN_BAN && !pc_can_use_command(sd, "unban", COMMAND_ATCOMMAND))
		|| (bantype == CHRIF_OP_BAN && !pc_can_use_command(sd, "charunban", COMMAND_ATCOMMAND))
		))
	{
		clif_displaymessage(fd,msg_txt(sd,1023)); // 您不允許更改封鎖時間。
		return -1;
	}

	if (bantype == CHRIF_OP_BAN)
		chrif_req_charban(sd->status.account_id, atcmd_player_name,timediff);
	else
		chrif_req_login_operation(sd->status.account_id, atcmd_player_name, bantype, timediff, 0, 0);

	safesnprintf(output, sizeof(output), msg_txt(sd,88), bantype == CHRIF_OP_BAN ? "char" : "login"); // 正在發送請求到 %s 伺服器...
	clif_displaymessage(fd, output);

	return 0;
}

/*==========================================
 * charunblock 指令（用法：charunblock <玩家名稱>）
 *------------------------------------------*/
ACMD_FUNC(char_unblock)
{
	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		sprintf(atcmd_output, msg_txt(sd, 1021), command); // 請輸入玩家名稱（用法：%s <角色名稱>）。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	// 透過角色伺服器發送答案到登入伺服器
	chrif_req_login_operation(sd->status.account_id, atcmd_player_name, CHRIF_OP_LOGIN_UNBLOCK, 0, 0, 0);
	sprintf(atcmd_output, msg_txt(sd,88), "login"); // 正在發送請求到 %s 伺服器...
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

/*==========================================
 * 帳號解封指令（用法：unban <玩家名稱>）
 * 角色解封指令（用法：charunban <玩家名稱>）
 *------------------------------------------*/
ACMD_FUNC(char_unban){
	enum chrif_req_op unbantype;
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));
	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	parent_cmd = atcommand_alias_db.checkAlias(command+1);

	if (strcmpi(parent_cmd,"charunban") == 0)
		unbantype = CHRIF_OP_UNBAN;
	else if (strcmpi(parent_cmd,"unban") == 0)
		unbantype = CHRIF_OP_LOGIN_UNBAN;
	else
		return -1;

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		sprintf(atcmd_output, msg_txt(sd,435), command); // 請輸入玩家名稱（用法：%s <角色名稱>）。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if (unbantype == CHRIF_OP_UNBAN)
		chrif_req_charunban(sd->status.account_id,atcmd_player_name);
	else
		chrif_req_login_operation(sd->status.account_id, atcmd_player_name, unbantype, 0, 0, 0);

	sprintf(atcmd_output, msg_txt(sd,88), unbantype == CHRIF_OP_UNBAN ? "char":"login"); // 正在發送請求到 %s 伺服器...
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(night)
{
	nullpo_retr(-1, sd);

	if (night_flag != 1) {
		map_night_timer(night_timer_tid, 0, 0, 1);
	} else {
		clif_displaymessage(fd, msg_txt(sd,89)); // 夜晚模式已啟用。
		return -1;
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(day)
{
	nullpo_retr(-1, sd);

	if (night_flag != 0) {
		map_day_timer(day_timer_tid, 0, 0, 1);
	} else {
		clif_displaymessage(fd, msg_txt(sd,90)); // 白天模式已啟用。
		return -1;
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(doom)
{
	map_session_data* pl_sd;
	struct s_mapiterator* iter;

	nullpo_retr(-1, sd);

	iter = mapit_getallusers();
	for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) )
	{
		if (pl_sd->fd != fd && pc_get_group_level(sd) >= pc_get_group_level(pl_sd))
		{
			status_kill(&pl_sd->bl);
			clif_specialeffect(&pl_sd->bl,EF_GRANDCROSS2,AREA);
			clif_displaymessage(pl_sd->fd, msg_txt(sd,61)); // 神聖使者已下達審判。
		}
	}
	mapit_free(iter);

	clif_displaymessage(fd, msg_txt(sd,62)); // 審判已執行。

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(doommap)
{
	map_session_data* pl_sd;
	struct s_mapiterator* iter;

	nullpo_retr(-1, sd);

	iter = mapit_getallusers();
	for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) )
	{
		if (pl_sd->fd != fd && sd->bl.m == pl_sd->bl.m && pc_get_group_level(sd) >= pc_get_group_level(pl_sd))
		{
			status_kill(&pl_sd->bl);
			clif_specialeffect(&pl_sd->bl,EF_GRANDCROSS2,AREA);
			clif_displaymessage(pl_sd->fd, msg_txt(sd,61)); // 神聖使者已下達審判。
		}
	}
	mapit_free(iter);

	clif_displaymessage(fd, msg_txt(sd,62)); // 審判已執行。

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
static void atcommand_raise_sub(map_session_data* sd) {

	status_revive(&sd->bl, 100, 100);

	clif_skill_nodamage(&sd->bl,&sd->bl,ALL_RESURRECTION,4,1);
	clif_displaymessage(sd->fd, msg_txt(sd,63)); // 已展現慈悲。
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(raise)
{
	map_session_data* pl_sd;
	struct s_mapiterator* iter;

	nullpo_retr(-1, sd);

	iter = mapit_getallusers();
	for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) )
		if( pc_isdead(pl_sd) )
			atcommand_raise_sub(pl_sd);
	mapit_free(iter);

	clif_displaymessage(fd, msg_txt(sd,64)); // 慈悲已賜予。

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(raisemap)
{
	map_session_data* pl_sd;
	struct s_mapiterator* iter;

	nullpo_retr(-1, sd);

	iter = mapit_getallusers();
	for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) )
		if (sd->bl.m == pl_sd->bl.m && pc_isdead(pl_sd) )
			atcommand_raise_sub(pl_sd);
	mapit_free(iter);

	clif_displaymessage(fd, msg_txt(sd,64)); // 慈悲已賜予。

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(kick)
{
	map_session_data *pl_sd;
	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1026)); // 請輸入玩家名稱（用法：@kick <角色名稱/ID>）。
		return -1;
	}

	if((pl_sd=map_nick2sd(atcmd_player_name,false)) == nullptr && (pl_sd=map_charid2sd(atoi(atcmd_player_name))) == nullptr)
	{
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}

	if ( pc_get_group_level(sd) < pc_get_group_level(pl_sd) )
	{
		clif_displaymessage(fd, msg_txt(sd,81)); // 您的 GM 等級不授權您對該玩家執行此操作。
		return -1;
	}

	clif_GM_kick(sd, pl_sd);

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(kickall)
{
	map_session_data* pl_sd;
	struct s_mapiterator* iter;
	nullpo_retr(-1, sd);

	iter = mapit_getallusers();
	for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) )
	{
		if (pc_get_group_level(sd) >= pc_get_group_level(pl_sd)) { // 您只能踢出等級相同或更低的 GM
			if (sd->status.account_id != pl_sd->status.account_id)
				clif_GM_kick(nullptr, pl_sd);
		}
	}
	mapit_free(iter);

	clif_displaymessage(fd, msg_txt(sd,195)); // 所有玩家已被踢出！

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(allskill)
{
	nullpo_retr(-1, sd);
	pc_allskillup(sd); // 所有技能
	sd->status.skill_point = 0; // 0 技能點數
	clif_updatestatus(sd, SP_SKILLPOINT); // 更新
	clif_displaymessage(fd, msg_txt(sd,76)); // 所有技能已加入您的技能樹。

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(questskill)
{
	uint16 skill_id;
	nullpo_retr(-1, sd);

	if (!message || !*message || (skill_id = atoi(message)) <= 0)
	{// 同時發送適用於此指令的技能列表
		const char* text;

		// 嘗試找到對應此指令的文字
		text = atcommand_help_string( command );

		// 如往常一樣發送錯誤訊息
		clif_displaymessage(fd, msg_txt(sd,1027)); // 請輸入任務技能編號。

		if( text )
		{// 發送與此指令相關的技能 ID 列表
			clif_displaymessage( fd, text );
		}

		return -1;
	}
	if (skill_id >= MAX_SKILL_ID) {
		clif_displaymessage(fd, msg_txt(sd,198)); // 此技能編號不存在。
		return -1;
	}
	if (!skill_get_inf2(skill_id, INF2_ISQUEST)) {
		clif_displaymessage(fd, msg_txt(sd,197)); // 此技能編號不存在或不是任務技能。
		return -1;
	}
	if (pc_checkskill(sd, skill_id) > 0) {
		clif_displaymessage(fd, msg_txt(sd,196)); // 您已經擁有此任務技能。
		return -1;
	}

	pc_skill(sd, skill_id, 1, ADDSKILL_PERMANENT);
	clif_displaymessage(fd, msg_txt(sd,70)); // 您已學會該技能。

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(lostskill)
{
	uint16 skill_id = 0, sk_idx = 0;
	nullpo_retr(-1, sd);

	if (!message || !*message || (skill_id = atoi(message)) <= 0)
	{// 同時發送適用於此指令的技能列表
		const char* text;

		// 嘗試找到對應此指令的文字
		text = atcommand_help_string( command );

		// 如往常一樣發送錯誤訊息
		clif_displaymessage(fd, msg_txt(sd,1027)); // 請輸入任務技能編號。

		if( text )
		{// 發送與此指令相關的技能 ID 列表
			clif_displaymessage( fd, text );
		}

		return -1;
	}
	if (!(sk_idx = skill_get_index(skill_id))) {
		clif_displaymessage(fd, msg_txt(sd,198)); // 此技能編號不存在。
		return -1;
	}
	if (!skill_get_inf2(skill_id, INF2_ISQUEST)) {
		clif_displaymessage(fd, msg_txt(sd,197)); // 此技能編號不存在或不是任務技能。
		return -1;
	}
	if (pc_checkskill(sd, skill_id) == 0) {
		clif_displaymessage(fd, msg_txt(sd,201)); // 您沒有此任務技能。
		return -1;
	}

	sd->status.skill[sk_idx].lv = 0;
	sd->status.skill[sk_idx].flag = SKILL_FLAG_PERMANENT;
	clif_deleteskill(sd,skill_id);
	clif_displaymessage(fd, msg_txt(sd,71)); // 您已遺忘該技能。

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(spiritball)
{
	uint32 max_spiritballs;
	int number;
	nullpo_retr(-1, sd);

	max_spiritballs = zmin(ARRAYLENGTH(sd->spirit_timer), 0x7FFF);

	if( !message || !*message || (number = atoi(message)) < 0 || number > max_spiritballs )
	{
		char msg[CHAT_SIZE_MAX];
		safesnprintf(msg, sizeof(msg), msg_txt(sd,1028), max_spiritballs); // 請輸入隊伍名稱（用法：@party <隊伍名稱>）。
		clif_displaymessage(fd, msg);
		return -1;
	}

	if( sd->spiritball > 0 )
		pc_delspiritball(sd, sd->spiritball, 1);
	sd->spiritball = number;
	clif_spiritball(&sd->bl);
	// 無訊息，玩家可自行查看差異

	return 0;
}

ACMD_FUNC(soulball)
{
	int number;
	nullpo_retr(-1, sd);

	if (!message || !*message || (number = atoi(message)) < 0 || number > MAX_SOUL_BALL) {
		char msg[CHAT_SIZE_MAX];

		safesnprintf(msg, sizeof(msg), "Usage: @soulball <number: 0-%d>", MAX_SOUL_BALL);
		clif_displaymessage(fd, msg);
		return -1;
	}

	if (sd->soulball > 0)
		pc_delsoulball(sd, sd->soulball, true);
	sd->soulball = number;
	clif_soulball(sd);

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(party)
{
	char party[NAME_LENGTH];
	nullpo_retr(-1, sd);

	memset(party, '\0', sizeof(party));

	if (!message || !*message || sscanf(message, "%23[^\n]", party) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1029)); // 請輸入隊伍名稱（用法：@party <隊伍名稱>）。
		return -1;
	}

	party_create(sd, party, 0, 0);

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(guild)
{
	char guild[NAME_LENGTH];
	int prev;
	nullpo_retr(-1, sd);

	memset(guild, '\0', sizeof(guild));

	if (sd->clan) {
		clif_displaymessage(fd, msg_txt(sd, 1498)); // 您無法建立公會，因為您已在氏族中。
		return -1;
	}

	if (!message || !*message || sscanf(message, "%23[^\n]", guild) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1030)); // 請輸入公會名稱（用法：@guild <公會名稱>）。
		return -1;
	}

	prev = battle_config.guild_emperium_check;
	battle_config.guild_emperium_check = 0;
	guild_create(sd, guild);
	battle_config.guild_emperium_check = prev;

	return 0;
}

/*==========================================
 * @guildinvite <角色名> — 強制走伺服器邀請（繞過客戶端右鍵／/guildinvite）
 *------------------------------------------*/
ACMD_FUNC(guildinvite)
{
	map_session_data *tsd;
	char name[NAME_LENGTH];

	nullpo_retr(-1, sd);
	memset(name, 0, sizeof(name));

	if( sd->status.guild_id <= 0 || sd->guild == nullptr ){
		clif_displaymessage(fd, "你不在公會中。");
		return -1;
	}

	if( !message || !*message || sscanf(message, "%23[^\n]", name) < 1 ){
		clif_displaymessage(fd, "用法：@guildinvite <角色名>");
		return -1;
	}

	tsd = map_nick2sd(name, false);
	if( tsd == nullptr ){
		char buf[128];
		safesnprintf(buf, sizeof(buf), "找不到在線角色：%s", name);
		clif_displaymessage(fd, buf);
		ShowInfo("guildinvite: nick not found [%s] from cid=%d\n", name, sd->status.char_id);
		return -1;
	}

	ShowInfo("guildinvite: cid=%d -> tsd cid=%d aid=%d guild_id=%d\n",
		sd->status.char_id, tsd->status.char_id, tsd->status.account_id, tsd->status.guild_id);

	if( tsd->status.guild_id > 0 ){
		clif_displaymessage(fd, "對方已有公會。");
		return -1;
	}

	{
		int pos = guild_getposition(*sd);
		auto &g = sd->guild;
		if( pos < 0 || !( g->guild.position[pos].mode & GUILD_PERM_INVITE ) ){
			char buf[128];
			safesnprintf(buf, sizeof(buf), "你的職位沒有邀請權（position=%d mode=%d）。", pos,
				( pos >= 0 ) ? g->guild.position[pos].mode : -1);
			clif_displaymessage(fd, buf);
			return -1;
		}
	}

	guild_invite(sd, tsd);
	clif_displaymessage(fd, "已送出公會邀請（若對方沒彈窗請回報）。");
	return 0;
}

ACMD_FUNC(breakguild)
{
	nullpo_retr(-1, sd);

	if (sd->status.guild_id) { // 檢查玩家是否有公會
		if (sd->guild) { // 檢查是否找到公會
			if (sd->state.gmaster_flag) { // 檢查玩家是否為公會會長
				int ret = 0;
				ret = guild_break(sd, sd->guild->guild.name); // 解散公會
				if (ret) { // 檢查是否有任何問題
					return 0; // 公會已解散
				} else {
					return -1; // 發生錯誤
				}
			} else { // 非公會會長
				clif_displaymessage(fd, msg_txt(sd,1181)); // 您需要是公會會長才能使用此指令。
				return -1;
			}
		} else { // 未找到公會。怎麼可能？
			clif_displaymessage(fd, msg_txt(sd,252)); // 您不在公會中。
			return -1;
		}
	} else { // 玩家沒有公會
		clif_displaymessage(fd, msg_txt(sd,252)); // 您不在公會中。
		return -1;
	}
}

/**
 * 開始 WoE:FE
 */
ACMD_FUNC(agitstart)
{
	nullpo_retr(-1, sd);

	if( guild_agit_start() ){
		clif_displaymessage(fd, msg_txt(sd,72)); // 攻城戰已啟動。
		return 0;
	}else{
		clif_displaymessage(fd, msg_txt(sd,73)); // 攻城戰正在進行中。
		return -1;
	}
}

/**
 * 開始 WoE:SE
 */
ACMD_FUNC(agitstart2)
{
	nullpo_retr(-1, sd);

	if( guild_agit2_start() ){
		clif_displaymessage(fd, msg_txt(sd,403)); // "攻城戰 SE 已啟動。"
		return 0;
	}else{
		clif_displaymessage(fd, msg_txt(sd,404)); // "攻城戰 SE 正在進行中。"
		return -1;
	}
}

/**
 * 開始 WoE:TE
 */
ACMD_FUNC(agitstart3)
{
	nullpo_retr(-1, sd);

	if( guild_agit3_start() ){
		clif_displaymessage(fd, msg_txt(sd,749)); // "攻城戰 TE 已啟動。"
		return 0;
	}else{
		clif_displaymessage(fd, msg_txt(sd,750)); // "攻城戰 TE 正在進行中。"
		return -1;
	}
}

/**
 * 結束 WoE:FE
 */
ACMD_FUNC(agitend)
{
	nullpo_retr(-1, sd);

	if( guild_agit_end() ){
		clif_displaymessage(fd, msg_txt(sd,74)); // 攻城戰已結束。
		return 0;
	}else{
		clif_displaymessage(fd, msg_txt(sd,75)); // 攻城戰目前未在進行中。
		return -1;
	}
}

/**
 * 結束 WoE:SE
 */
ACMD_FUNC(agitend2)
{
	nullpo_retr(-1, sd);

	if( guild_agit2_end() ){
		clif_displaymessage(fd, msg_txt(sd,405)); // "攻城戰 SE 已結束。"
		return 0;
	}else{
		clif_displaymessage(fd, msg_txt(sd,406)); // "攻城戰 SE 目前未在進行中。"
		return -1;
	}
}

/**
 * 結束 WoE:TE
 */
ACMD_FUNC(agitend3)
{
	nullpo_retr(-1, sd);

	if( guild_agit3_end() ){
		clif_displaymessage(fd, msg_txt(sd,751));// 攻城戰 TE 已結束。
		return 0;
	}else{
		clif_displaymessage(fd, msg_txt(sd,752));// 攻城戰 TE 目前未在進行中。
		return -1;
	}
}

/*==========================================
 * @mapexit - 關閉地圖伺服器
 *------------------------------------------*/
ACMD_FUNC(mapexit)
{
	nullpo_retr(-1, sd);

	global_core->signal_shutdown();

	return 0;
}

/*==========================================
 * idsearch <部分名稱>: 由 [Yor] 重寫
 *------------------------------------------*/
ACMD_FUNC(idsearch)
{
	nullpo_retr(-1, sd);

	char item_name[100];

	memset(item_name, '\0', sizeof(item_name));

	if (!message || !*message || sscanf(message, "%99s", item_name) < 0) {
		clif_displaymessage(fd, msg_txt(sd,1031)); // 請輸入物品名稱的一部分（用法：@idsearch <物品名稱的一部分>）。
		return -1;
	}

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	sprintf(atcmd_output, msg_txt(sd,77), item_name); // '%s' 的查詢結果（名稱: ID）：
	clif_displaymessage(fd, atcmd_output);

	std::map<t_itemid, std::shared_ptr<item_data>> item_array = {};
	uint16 match = itemdb_searchname_array(item_array, MAX_SEARCH, item_name);

	if (match == MAX_SEARCH) {
		sprintf(atcmd_output, msg_txt(sd,269), MAX_SEARCH); // 顯示前 %d 個符合結果
		clif_displaymessage(fd, atcmd_output);
	}
	for(const auto &result : item_array) {
		std::shared_ptr<item_data> id = result.second;

		sprintf(atcmd_output, msg_txt(sd,78), item_db.create_item_link( id ).c_str(), id->nameid); // %s: %u
		clif_displaymessage(fd, atcmd_output);
	}
	sprintf(atcmd_output, msg_txt(sd,79), match); // 以上共 %d 筆結果。
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

/*==========================================
 * 召回所有線上角色到您的位置
 *------------------------------------------*/
ACMD_FUNC(recallall)
{
	map_session_data* pl_sd;
	struct s_mapiterator* iter;
	int count;
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (sd->bl.m >= 0 && map_getmapflag(sd->bl.m, MF_NOWARPTO) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE)) {
		clif_displaymessage(fd, msg_txt(sd,1032)); // 您無權將他人傳送到您目前所在的地圖。
		return -1;
	}

	count = 0;
	iter = mapit_getallusers();
	for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) )
	{
		if (sd->status.account_id != pl_sd->status.account_id && pc_get_group_level(sd) >= pc_get_group_level(pl_sd))
		{
			if (pl_sd->bl.m == sd->bl.m && pl_sd->bl.x == sd->bl.x && pl_sd->bl.y == sd->bl.y)
				continue; // 不要浪費時間將角色傳送到相同位置。
			if (pl_sd->bl.m >= 0 && map_getmapflag(pl_sd->bl.m, MF_NOWARP) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE))
				count++;
			else {
#ifdef Pandas_Support_Transfer_Autotrade_Player
				pc_mark_multitransfer(pl_sd);
#endif // Pandas_Support_Transfer_Autotrade_Player
				if( pc_setpos(pl_sd, sd->mapindex, sd->bl.x, sd->bl.y, CLR_RESPAWN) == SETPOS_AUTOTRADE ){
					count++;
				}
			}
		}
	}
	mapit_free(iter);

	clif_displaymessage(fd, msg_txt(sd,92)); // 所有角色已召回！
	if (count) {
		sprintf(atcmd_output, msg_txt(sd,1033), count); // 因為您無權從某些地圖傳送，%d 名玩家未被召回。
		clif_displaymessage(fd, atcmd_output);
	}

	return 0;
}

/*==========================================
 * 召回公會的線上角色到您的位置
 *------------------------------------------*/
ACMD_FUNC(guildrecall)
{
	map_session_data* pl_sd;
	struct s_mapiterator* iter;
	int count;
	char guild_name[NAME_LENGTH];
	nullpo_retr(-1, sd);

	memset(guild_name, '\0', sizeof(guild_name));
	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%23[^\n]", guild_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1034)); // 請輸入公會名稱/ID（用法：@guildrecall <公會名稱/ID>）。
		return -1;
	}

	if (sd->bl.m >= 0 && map_getmapflag(sd->bl.m, MF_NOWARPTO) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE)) {
		clif_displaymessage(fd, msg_txt(sd,1032)); // 您無權將他人傳送到您目前所在的地圖。
		return -1;
	}

	auto g = guild_searchnameid(guild_name);
	if (!g) {
		clif_displaymessage(fd, msg_txt(sd,94)); // 名稱/ID 不正確，或公會中沒有人在線上。
		return -1;
	}

	count = 0;

	iter = mapit_getallusers();
	for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) )
	{
		if (sd->status.account_id != pl_sd->status.account_id && pl_sd->status.guild_id == g->guild.guild_id)
		{
			if (pc_get_group_level(pl_sd) > pc_get_group_level(sd) || (pl_sd->bl.m == sd->bl.m && pl_sd->bl.x == sd->bl.x && pl_sd->bl.y == sd->bl.y))
				continue; // 跳過等級比您高的 GM...             或已在該格子的角色
			if (pl_sd->bl.m >= 0 && map_getmapflag(pl_sd->bl.m, MF_NOWARP) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE))
				count++;
			else{
#ifdef Pandas_Support_Transfer_Autotrade_Player
				pc_mark_multitransfer(pl_sd);
#endif // Pandas_Support_Transfer_Autotrade_Player
				if( pc_setpos(pl_sd, sd->mapindex, sd->bl.x, sd->bl.y, CLR_RESPAWN) == SETPOS_AUTOTRADE ){
					count++;
				}
			}
		}
	}
	mapit_free(iter);

	sprintf(atcmd_output, msg_txt(sd,93), g->guild.name); // %s 公會的所有線上角色已召回至您的位置。
	clif_displaymessage(fd, atcmd_output);
	if (count) {
		sprintf(atcmd_output, msg_txt(sd,1033), count); // 因為您無權從某些地圖傳送，%d 名玩家未被召回。
		clif_displaymessage(fd, atcmd_output);
	}

	return 0;
}

/*==========================================
 * 召回隊伍的線上角色到您的位置
 *------------------------------------------*/
ACMD_FUNC(partyrecall)
{
	map_session_data* pl_sd;
	struct s_mapiterator* iter;
	char party_name[NAME_LENGTH];
	struct party_data *p;
	int count;
	nullpo_retr(-1, sd);

	memset(party_name, '\0', sizeof(party_name));
	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%23[^\n]", party_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1035)); // 請輸入隊伍名稱/ID（用法：@partyrecall <隊伍名稱/ID>）。
		return -1;
	}

	if (sd->bl.m >= 0 && map_getmapflag(sd->bl.m, MF_NOWARPTO) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE)) {
		clif_displaymessage(fd, msg_txt(sd,1032)); // 您無權將他人傳送到您目前所在的地圖。
		return -1;
	}

	if ((p = party_searchname(party_name)) == nullptr && // 先以名稱搜尋，以避免名稱以數字開頭時的錯誤
	    (p = party_search(atoi(message))) == nullptr)
	{
		clif_displaymessage(fd, msg_txt(sd,96)); // 名稱或 ID 不正確，或隊伍中沒有人在線上。
		return -1;
	}

	count = 0;

	iter = mapit_getallusers();
	for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) )
	{
		if (sd->status.account_id != pl_sd->status.account_id && pl_sd->status.party_id == p->party.party_id)
		{
			if (pc_get_group_level(pl_sd) > pc_get_group_level(sd) || (pl_sd->bl.m == sd->bl.m && pl_sd->bl.x == sd->bl.x && pl_sd->bl.y == sd->bl.y))
				continue; // 跳過等級比您高的 GM...             或已在該格子的角色
			if (pl_sd->bl.m >= 0 && map_getmapflag(pl_sd->bl.m, MF_NOWARP) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE))
				count++;
			else{
#ifdef Pandas_Support_Transfer_Autotrade_Player
				pc_mark_multitransfer(pl_sd);
#endif // Pandas_Support_Transfer_Autotrade_Player
				if( pc_setpos(pl_sd, sd->mapindex, sd->bl.x, sd->bl.y, CLR_RESPAWN) == SETPOS_AUTOTRADE ){
					count++;
				}
			}
		}
	}
	mapit_free(iter);

	sprintf(atcmd_output, msg_txt(sd,95), p->party.name); // %s 隊伍的所有線上角色已召回至您的位置。
	clif_displaymessage(fd, atcmd_output);
	if (count) {
		sprintf(atcmd_output, msg_txt(sd,1033), count); // 因為您無權從某些地圖傳送，%d 名玩家未被召回。
		clif_displaymessage(fd, atcmd_output);
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
#ifdef Pandas_FuncLogic_ATCOMMAND_RELOAD
//************************************
// Method:      atcommand_status_recalc_pc
// Description: 重新計算全服玩家的能力值屬性
//              用於 @reload 系列指令後的全服玩家能力值刷新使用
// Returns:     void
// Author:      Sola丶小克(CairoLee)  2020/02/28 12:08
//************************************
static void atcommand_status_recalc_pc() {
	struct s_mapiterator* iter = nullptr;
	map_session_data* sd = nullptr;

	iter = mapit_geteachpc();
	for (sd = (map_session_data*)mapit_first(iter); mapit_exists(iter); sd = (map_session_data*)mapit_next(iter)) {
		status_calc_pc(sd, SCO_FORCE);
	}
	mapit_free(iter);
}
#endif // Pandas_FuncLogic_ATCOMMAND_RELOAD

void atcommand_doload();
ACMD_FUNC(reload) {
	nullpo_retr(-1, sd);

	if ((strlen(command) < 8 ) && (!message || !*message)) {
		const char* text;

		text = atcommand_help_string( command );
		if(text)
			clif_displaymessage( fd, text );
		return -1;
	}

	if (strstr(command, "itemdb") || strncmp(message, "itemdb", 4) == 0) {
		itemdb_reload();
		clif_displaymessage(fd, msg_txt(sd,97)); // 物品資料庫已重新載入。
	} else if (strstr(command, "mobdb") || strncmp(message, "mobdb", 3) == 0) {
		mob_reload();
		pet_db.reload();
		hom_reload();
		mercenary_db.reload();
		elemental_db.reload();
		clif_displaymessage(fd, msg_txt(sd,98)); // 怪物資料庫已重新載入。
	} else if (strstr(command, "skilldb") || strncmp(message, "skilldb", 4) == 0) {
		skill_reload();
		homunculus_db.reload();
		clif_displaymessage(fd, msg_txt(sd,99)); // 技能資料庫已重新載入。
	} else if (strstr(command, "atcommand") || strncmp(message, "atcommand", 4) == 0) {
		atcommand_doload();
		pc_groups_reload();
		clif_displaymessage(fd, msg_txt(sd,254)); // GM 指令設定已重新載入。
	} else if (strstr(command, "battleconf") || strncmp(message, "battleconf", 3) == 0) {
		struct Battle_Config prev_config;
		memcpy(&prev_config, &battle_config, sizeof(prev_config));

		battle_config_read(BATTLE_CONF_FILENAME);

		if( prev_config.item_rate_mvp          != battle_config.item_rate_mvp
		||  prev_config.item_rate_common       != battle_config.item_rate_common
		||  prev_config.item_rate_common_boss  != battle_config.item_rate_common_boss
		||  prev_config.item_rate_common_mvp   != battle_config.item_rate_common_mvp
		||  prev_config.item_rate_card         != battle_config.item_rate_card
		||  prev_config.item_rate_card_boss    != battle_config.item_rate_card_boss
		||  prev_config.item_rate_card_mvp     != battle_config.item_rate_card_mvp
		||  prev_config.item_rate_equip        != battle_config.item_rate_equip
		||  prev_config.item_rate_equip_boss   != battle_config.item_rate_equip_boss
		||  prev_config.item_rate_equip_mvp    != battle_config.item_rate_equip_mvp
		||  prev_config.item_rate_heal         != battle_config.item_rate_heal
		||  prev_config.item_rate_heal_boss    != battle_config.item_rate_heal_boss
		||  prev_config.item_rate_heal_mvp     != battle_config.item_rate_heal_mvp
		||  prev_config.item_rate_use          != battle_config.item_rate_use
		||  prev_config.item_rate_use_boss     != battle_config.item_rate_use_boss
		||  prev_config.item_rate_use_mvp      != battle_config.item_rate_use_mvp
		||  prev_config.item_rate_treasure     != battle_config.item_rate_treasure
		||  prev_config.item_rate_adddrop      != battle_config.item_rate_adddrop
		||  prev_config.logarithmic_drops      != battle_config.logarithmic_drops
		||  prev_config.item_drop_common_min   != battle_config.item_drop_common_min
		||  prev_config.item_drop_common_max   != battle_config.item_drop_common_max
		||  prev_config.item_drop_card_min     != battle_config.item_drop_card_min
		||  prev_config.item_drop_card_max     != battle_config.item_drop_card_max
		||  prev_config.item_drop_equip_min    != battle_config.item_drop_equip_min
		||  prev_config.item_drop_equip_max    != battle_config.item_drop_equip_max
		||  prev_config.item_drop_mvp_min      != battle_config.item_drop_mvp_min
		||  prev_config.item_drop_mvp_max      != battle_config.item_drop_mvp_max
		||  prev_config.item_drop_heal_min     != battle_config.item_drop_heal_min
		||  prev_config.item_drop_heal_max     != battle_config.item_drop_heal_max
		||  prev_config.item_drop_use_min      != battle_config.item_drop_use_min
		||  prev_config.item_drop_use_max      != battle_config.item_drop_use_max
		||  prev_config.item_drop_treasure_min != battle_config.item_drop_treasure_min
		||  prev_config.item_drop_treasure_max != battle_config.item_drop_treasure_max
		||  prev_config.base_exp_rate          != battle_config.base_exp_rate
		||  prev_config.job_exp_rate           != battle_config.job_exp_rate
		)
		{	// Exp or Drop rates changed.
			mob_reload(); //Needed as well so rate changes take effect.
		}

#ifdef Pandas_FuncLogic_ATCOMMAND_RELOAD
		// 當執行完成 @reloadbattleconf 之後, 重新計算全服玩家的能力值屬性
		atcommand_status_recalc_pc();
#endif // Pandas_FuncLogic_ATCOMMAND_RELOAD

		clif_displaymessage(fd, msg_txt(sd,255)); // Battle configuration has been reloaded.
	} else if (strstr(command, "statusdb") || strncmp(message, "statusdb", 3) == 0) {
		status_readdb( true );
		clif_displaymessage(fd, msg_txt(sd,256)); // Status database has been reloaded.
	} else if (strstr(command, "pcdb") || strncmp(message, "pcdb", 2) == 0) {
		pc_readdb();
		clif_displaymessage(fd, msg_txt(sd,257)); // Player database has been reloaded.
	} else if (strstr(command, "motd") || strncmp(message, "motd", 4) == 0) {
		pc_read_motd();
		clif_displaymessage(fd, msg_txt(sd,268)); // Reloaded the Message of the Day.
	} else if (strstr(command, "script") || strncmp(message, "script", 3) == 0) {
		struct s_mapiterator* iter;
		map_session_data* pl_sd;
		//atcommand_broadcast( fd, sd, "@broadcast", "Server is reloading scripts..." );
		//atcommand_broadcast( fd, sd, "@broadcast", "You will feel a bit of lag at this point !" );

		iter = mapit_getallusers();
		for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) ){
			pc_close_npc(pl_sd,1);
			clif_cutin(pl_sd, "", 255);
			pl_sd->state.block_action &= ~(PCBLOCK_ALL ^ PCBLOCK_IMMUNE);
			bg_queue_leave(pl_sd);
		}
		mapit_free(iter);

		for (auto &bg : bg_queues) {
				for (auto &bg_sd : bg->teama_members)
					bg_team_leave(bg_sd, false, false); // Kick Team A from battlegrounds
				for (auto &bg_sd : bg->teamb_members)
					bg_team_leave(bg_sd, false, false); // Kick Team B from battlegrounds
				bg_queue_clear(bg, true);
		}

		flush_fifos();

#ifdef Pandas_BattleRecord
		struct block_list* bl = nullptr;
		iter = mapit_geteachiddb();
		for (bl = (struct block_list*)mapit_first(iter); mapit_exists(iter); bl = (struct block_list*)mapit_next(iter)) {
			if (bl->type == BL_NPC || bl->type == BL_MOB) {
				batrec_free(bl);
			}
		}
		mapit_free(iter);
#endif // Pandas_BattleRecord

		map_reloadnpc(true); // 重新載入設定檔以搜尋 NPC
		script_reload();
		npc_reload();

		clif_displaymessage(fd, msg_txt(sd,100)); // Scripts have been reloaded.
	} else if (strstr(command, "msgconf") || strncmp(message, "msgconf", 3) == 0) {
		map_msg_reload();
		clif_displaymessage(fd, msg_txt(sd,463)); // Message configuration has been reloaded.
	} else if (strstr(command, "questdb") || strncmp(message, "questdb", 3) == 0) {
		if (quest_db.reload())
			clif_displaymessage(fd, msg_txt(sd,1377)); // Quest database has been reloaded.
	} else if (strstr(command, "instancedb") || strncmp(message, "instancedb", 4) == 0) {
		if (instance_db.reload())
			clif_displaymessage(fd, msg_txt(sd,516)); // Instance database has been reloaded.
	} else if (strstr(command, "achievementdb") || strncmp(message, "achievementdb", 4) == 0) {
		achievement_db_reload();
		clif_displaymessage(fd, msg_txt(sd,771)); // Achievement database has been reloaded.
	} else if (strstr(command, "attendancedb") || strncmp(message, "attendancedb", 4) == 0) {
		attendance_db.reload();
		clif_displaymessage(fd, msg_txt(sd, 795)); // Attendance database has been reloaded.
	}else if( strstr( command, "barterdb" ) || strncmp( message, "barterdb", 4 ) == 0 ){
		barter_db.reload();
		clif_displaymessage(fd, msg_txt(sd, 830)); // Barter database has been reloaded.
	}
#ifdef Pandas_Aura_Mechanism
	else if (strstr(command, "auradb") || strncmp(message, "auradb", 4) == 0) {
		aura_reload();

		struct block_list* bl = nullptr;
		struct s_mapiterator* iter = mapit_geteachiddb();
		for (bl = (struct block_list*)mapit_first(iter); mapit_exists(iter); bl = (struct block_list*)mapit_next(iter)) {
			aura_effects_refill(bl);
			aura_refresh_client(bl);
		}
		mapit_free(iter);
		
		clif_displaymessage(fd, msg_txt_cn(sd, 106)); // Aura database has been reloaded.
	}
#endif // Pandas_Aura_Mechanism
#ifdef Pandas_AtCommand_ReloadLaphineDB
	else if (strstr(command, "laphinedb") || strncmp(message, "laphinedb", 4) == 0) {
		laphine_synthesis_db.reload();
		laphine_upgrade_db.reload();
		clif_displaymessage(fd, msg_txt_cn(sd, 142)); // Laphine database has been reloaded.
	}
#endif // Pandas_AtCommand_ReloadLaphineDB

	return 0;
}
/*==========================================
 * @partysharelvl <share_range> [Akinari]
 * Updates char server party share level range in runtime
 * Temporary - Permanent update in inter_athena.conf
 *------------------------------------------*/
ACMD_FUNC(partysharelvl) {
	unsigned int share_lvl;

	nullpo_retr(-1, sd);

	if(!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1322)); // Please enter an amount.
		return -1;
	} else {
		share_lvl = min(abs(atoi(message)),MAX_LEVEL);
        }

	if(intif_party_sharelvlupdate(share_lvl)) //Successfully updated
		clif_displaymessage(fd, msg_txt(sd,1478)); // Party share level range has been changed successfully.
	else //Char server offline
		clif_displaymessage(fd, msg_txt(sd,1479)); // Failed to update configuration. Character server is offline.

	return 0;
}

/*==========================================
 * @mapinfo [0-3] <map name> by MC_Cameri
 * => Shows information about the map [map name]
 * 0 = no additional information
 * 1 = Show users in that map and their location
 * 2 = Shows NPCs in that map
 * 3 = Shows the chats in that map
 *------------------------------------------*/
ACMD_FUNC(mapinfo) {
	map_session_data* pl_sd;
	struct s_mapiterator* iter;
	struct chat_data *cd = nullptr;
	char direction[12];
	int i, m_id, chat_num = 0, list = 0, vend_num = 0;
	unsigned short m_index;
	char mapname[MAP_NAME_LENGTH];

	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));
	memset(mapname, '\0', sizeof(mapname));
	memset(direction, '\0', sizeof(direction));

	sscanf(message, "%11d %11[^\n]", &list, mapname);

	if (list < 0 || list > 3) {
		clif_displaymessage(fd, msg_txt(sd,1038)); // Please enter at least one valid list number (usage: @mapinfo <0-3> <map>).
		return -1;
	}

	if (mapname[0] == '\0') {
		safestrncpy(mapname, mapindex_id2name(sd->mapindex), MAP_NAME_LENGTH);
		m_id =  map_mapindex2mapid(sd->mapindex);
	} else {
		m_id = map_mapname2mapid(mapname);
	}

	if (m_id < 0) {
		clif_displaymessage(fd, msg_txt(sd,1)); // 找不到地圖。
		return -1;
	}
	m_index = mapindex_name2id(mapname); //This one shouldn't fail since the previous seek did not.

	clif_displaymessage(fd, msg_txt(sd,1039)); // ------ Map Info ------

	// 計算聊天室數量 (用於初始訊息)
	chat_num = 0;
	iter = mapit_getallusers();
	for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) ) {
		if( pl_sd->mapindex == m_index ) {
			if( pl_sd->state.vending )
				vend_num++;
			else if( (cd = (struct chat_data*)map_id2bl(pl_sd->chatID)) != nullptr && cd->usersd[0] == pl_sd )
				chat_num++;
		}
	}
	mapit_free(iter);

	struct map_data *mapdata = map_getmapdata(m_id);

	sprintf(atcmd_output, msg_txt(sd,1040), mapname, mapdata->users, mapdata->npc_num, chat_num, vend_num); // Map: %s | Players: %d | NPCs: %d | Chats: %d | Vendings: %d
	clif_displaymessage(fd, atcmd_output);
	clif_displaymessage(fd, msg_txt(sd,1041)); // ------ Map Flags ------
	if (map_getmapflag(m_id, MF_TOWN))
		clif_displaymessage(fd, msg_txt(sd,1042)); // Town Map
	if (map_getmapflag(m_id, MF_RESTRICTED)){
		sprintf(atcmd_output, " Restricted (zone %d)",mapdata->zone);
		clif_displaymessage(fd, atcmd_output);
	}

	if (battle_config.autotrade_mapflag == map_getmapflag(m_id, MF_AUTOTRADE))
		clif_displaymessage(fd, msg_txt(sd,1043)); // Autotrade Enabled
	else
		clif_displaymessage(fd, msg_txt(sd,1044)); // Autotrade Disabled

	if (map_getmapflag(m_id, MF_BATTLEGROUND)){
		sprintf(atcmd_output, msg_txt(sd,1045),map_getmapflag(m_id, MF_BATTLEGROUND)); // Battlegrounds ON (type %d)
		clif_displaymessage(fd, atcmd_output);
	}

	/* Skill damage adjustment info [Cydh] */
	if (mapdata->getMapFlag(MF_SKILL_DAMAGE)) {
		clif_displaymessage(fd,msg_txt(sd,1052)); // Skill Damage Adjustments:
		sprintf(atcmd_output, msg_txt(sd, 1053), // > [Map] %d%%, %d%%, %d%%, %d%% | Caster:%d
			mapdata->damage_adjust.rate[SKILLDMG_PC],
			mapdata->damage_adjust.rate[SKILLDMG_MOB],
			mapdata->damage_adjust.rate[SKILLDMG_BOSS],
			mapdata->damage_adjust.rate[SKILLDMG_OTHER],
			mapdata->damage_adjust.caster);
		clif_displaymessage(fd, atcmd_output);
		if (!mapdata->skill_damage.empty()) {
			clif_displaymessage(fd, msg_txt(sd, 1054)); // > [Map Skill] Name : Player, Monster, Boss Monster, Other | Caster
			for (auto skilldmg : mapdata->skill_damage) {
				sprintf(atcmd_output,"     %s : %d%%, %d%%, %d%%, %d%% | %d",
					skill_get_name(skilldmg.first),
					skilldmg.second.rate[SKILLDMG_PC],
					skilldmg.second.rate[SKILLDMG_MOB],
					skilldmg.second.rate[SKILLDMG_BOSS],
					skilldmg.second.rate[SKILLDMG_OTHER],
					skilldmg.second.caster);
				clif_displaymessage(fd,atcmd_output);
			}
		}
	}

	if (map_getmapflag(m_id, MF_SKILL_DURATION)) {
		clif_displaymessage(fd, msg_txt(sd, 1055)); // Skill Duration Adjustments:
		for (const auto &it : mapdata->skill_duration) {
			sprintf(atcmd_output, " > %s : %d%%", skill_get_name(it.first), it.second);
			clif_displaymessage(fd, atcmd_output);
		}
	}

	strcpy(atcmd_output,msg_txt(sd,1046)); // PvP Flags:
	if (map_getmapflag(m_id, MF_PVP))
		strcat(atcmd_output, " Pvp ON |");
	if (map_getmapflag(m_id, MF_PVP_NOGUILD))
		strcat(atcmd_output, " NoGuild |");
	if (map_getmapflag(m_id, MF_PVP_NOPARTY))
		strcat(atcmd_output, " NoParty |");
	if (map_getmapflag(m_id, MF_PVP_NIGHTMAREDROP))
		strcat(atcmd_output, " NightmareDrop |");
	if (map_getmapflag(m_id, MF_PVP_NOCALCRANK))
		strcat(atcmd_output, " NoCalcRank |");
	clif_displaymessage(fd, atcmd_output);

	strcpy(atcmd_output,msg_txt(sd,1047)); // GvG Flags:
	if (map_getmapflag(m_id, MF_GVG))
		strcat(atcmd_output, " GvG ON |");
	if (map_getmapflag(m_id, MF_GVG_DUNGEON))
		strcat(atcmd_output, " GvG Dungeon |");
	if (map_getmapflag(m_id, MF_GVG_CASTLE))
		strcat(atcmd_output, " GvG Castle |");
	if (map_getmapflag(m_id, MF_GVG_TE))
		strcat(atcmd_output, " GvG TE |");
	if (map_getmapflag(m_id, MF_GVG_TE_CASTLE))
		strcat(atcmd_output, " GvG TE Castle |");
	if (map_getmapflag(m_id, MF_GVG_NOPARTY))
		strcat(atcmd_output, " NoParty |");
	clif_displaymessage(fd, atcmd_output);

	strcpy(atcmd_output,msg_txt(sd,1048)); // Teleport Flags:
	if (map_getmapflag(m_id, MF_NOTELEPORT))
		strcat(atcmd_output, " NoTeleport |");
	if (map_getmapflag(m_id, MF_MONSTER_NOTELEPORT))
		strcat(atcmd_output, " Monster NoTeleport |");
	if (map_getmapflag(m_id, MF_NOWARP))
		strcat(atcmd_output, " NoWarp |");
	if (map_getmapflag(m_id, MF_NOWARPTO))
		strcat(atcmd_output, " NoWarpTo |");
	if (map_getmapflag(m_id, MF_NORETURN))
		strcat(atcmd_output, " NoReturn |");
	if (map_getmapflag(m_id, MF_NOGO))
		strcat(atcmd_output, " NoGo |"); //
	if (map_getmapflag(m_id, MF_NOMEMO))
		strcat(atcmd_output, "  NoMemo |");
	if (map_getmapflag(m_id, MF_PRIVATEAIRSHIP_SOURCE))
		strcat(atcmd_output, " PrivateAirship_Source |");
	if (map_getmapflag(m_id, MF_PRIVATEAIRSHIP_DESTINATION))
		strcat(atcmd_output, " PrivateAirship_Destination |");
	clif_displaymessage(fd, atcmd_output);

	sprintf(atcmd_output, msg_txt(sd,1065),  // No Exp Penalty: %s | No Zeny Penalty: %s
		(map_getmapflag(m_id, MF_NOEXPPENALTY)) ? msg_txt(sd,1066) : msg_txt(sd,1067), (map_getmapflag(m_id, MF_NOZENYPENALTY)) ? msg_txt(sd,1066) : msg_txt(sd,1067)); // On / Off
	clif_displaymessage(fd, atcmd_output);

	if (map_getmapflag(m_id, MF_NOSAVE)) {
		if (!mapdata->save.map)
			clif_displaymessage(fd, msg_txt(sd,1068)); // No Save (Return to last Save Point)
		else if (mapdata->save.x == -1 || mapdata->save.y == -1 ) {
			sprintf(atcmd_output, msg_txt(sd,1069), mapindex_id2name(mapdata->save.map)); // No Save, Save Point: %s,Random
			clif_displaymessage(fd, atcmd_output);
		}
		else {
			sprintf(atcmd_output, msg_txt(sd,1070), // No Save, Save Point: %s,%d,%d
				mapindex_id2name(mapdata->save.map),mapdata->save.x,mapdata->save.y);
			clif_displaymessage(fd, atcmd_output);
		}
	}

	strcpy(atcmd_output,msg_txt(sd,1049)); // Weather Flags:
	if (map_getmapflag(m_id, MF_SNOW))
		strcat(atcmd_output, " Snow |");
	if (map_getmapflag(m_id, MF_FOG))
		strcat(atcmd_output, " Fog |");
	if (map_getmapflag(m_id, MF_SAKURA))
		strcat(atcmd_output, " Sakura |");
	if (map_getmapflag(m_id, MF_CLOUDS))
		strcat(atcmd_output, " Clouds |");
	if (map_getmapflag(m_id, MF_CLOUDS2))
		strcat(atcmd_output, "  Clouds2 |");
	if (map_getmapflag(m_id, MF_FIREWORKS))
		strcat(atcmd_output, " Fireworks |");
	if (map_getmapflag(m_id, MF_LEAVES))
		strcat(atcmd_output, "  Leaves |");
	if (map_getmapflag(m_id, MF_NIGHTENABLED))
		strcat(atcmd_output, "  Displays Night |");
	clif_displaymessage(fd, atcmd_output);

#ifdef Pandas_Mapflags
	std::string atcmd_output_str(msg_txt_cn(sd, 100)); // 熊貓地圖標記:
	for (const auto& it : mapflag_config) {
		int args_count = it.second.args.size();

		if (map_getmapflag(m_id, it.first)) {
			if (args_count == 0) {
				std::string temp_str = atcmd_output_str + " " + it.second.name + " |";

				// 如果 temp_str 的長度加上現在 atcmd_output 的長度不超過 CHAT_SIZE_MAX - 1,
				// 那麼就可以直接使用 temp_str 的內容
				if (temp_str.size() < CHAT_SIZE_MAX - 1) {
					atcmd_output_str = temp_str;
				}
				else {
					// 先將 atcmd_output_str 放到 atcmd_output 中
					strncpy(atcmd_output, atcmd_output_str.c_str(), sizeof(atcmd_output) - 1);
					atcmd_output[sizeof(atcmd_output) - 1] = '\0';

					// 呼叫 clif_displaymessage 進行一次資料傳送
					clif_displaymessage(fd, atcmd_output);

					// 清空 atcmd_output_str 緩衝區中的內容
					atcmd_output_str.clear();

					// 然後再嘗試進行拼接工作
					atcmd_output_str = std::string(it.second.name) + " |";
				}
			}
			else {
				std::string args_mes;
				// 使用索引走訪 it.second.args
				for (int i = 0; i < args_count; i++) {
					const char* unit = it.second.args[i].unit;
					if (unit == nullptr) {
						unit = "";
					}
					args_mes += std::to_string(map_getmapflag_param(m_id, it.first, i + 1)) + unit;
					// 如果不是最後一個參數, 那麼在其末尾追加分隔符號
					if (i != args_count - 1) {
						args_mes += ", ";
					}
				}

				std::string temp_str = atcmd_output_str + " " + it.second.name + ": " + args_mes + " |";

				// 如果 temp_str 的長度加上現在 atcmd_output 的長度不超過 CHAT_SIZE_MAX - 1,
				// 那麼就可以直接使用 temp_str 的內容
				if (temp_str.size() < CHAT_SIZE_MAX - 1) {
					atcmd_output_str = temp_str;
				}
				else {
					// 先將 atcmd_output_str 放到 atcmd_output 中
					strncpy(atcmd_output, atcmd_output_str.c_str(), sizeof(atcmd_output) - 1);
					atcmd_output[sizeof(atcmd_output) - 1] = '\0';

					// 呼叫 clif_displaymessage 進行一次資料傳送
					clif_displaymessage(fd, atcmd_output);

					// 清空 atcmd_output_str 緩衝區中的內容
					atcmd_output_str.clear();

					// 然後再嘗試進行拼接工作
					atcmd_output_str = std::string(it.second.name) + ": " + args_mes + " |";
				}
			}
		}
	}
	strncpy(atcmd_output, atcmd_output_str.c_str(), sizeof(atcmd_output) - 1);
	atcmd_output[sizeof(atcmd_output) - 1] = '\0';
	clif_displaymessage(fd, atcmd_output);
#endif // Pandas_Mapflags

	strcpy(atcmd_output,msg_txt(sd,1050)); // Other Flags:
	if (map_getmapflag(m_id, MF_NOBRANCH))
		strcat(atcmd_output, " NoBranch |");
	if (map_getmapflag(m_id, MF_NOTRADE))
		strcat(atcmd_output, " NoTrade |");
	if (map_getmapflag(m_id, MF_NOVENDING))
		strcat(atcmd_output, " NoVending |");
	if (map_getmapflag(m_id, MF_NOBUYINGSTORE))
		strcat(atcmd_output, " NoBuyingstore |");
	if (map_getmapflag(m_id, MF_NODROP))
		strcat(atcmd_output, " NoDrop |");
	if (map_getmapflag(m_id, MF_NOSKILL))
		strcat(atcmd_output, " NoSkill |");
	if (map_getmapflag(m_id, MF_NOICEWALL))
		strcat(atcmd_output, " NoIcewall |");
	if (map_getmapflag(m_id, MF_ALLOWKS))
		strcat(atcmd_output, " AllowKS |");
	if (map_getmapflag(m_id, MF_RESET))
		strcat(atcmd_output, " Reset |");
	if (map_getmapflag(m_id, MF_HIDEMOBHPBAR))
		strcat(atcmd_output, " HideMobHPBar |");
	if (map_getmapflag(m_id, MF_NOCOMMAND))
		strcat(atcmd_output, " NoCommand |");
	if (map_getmapflag(m_id, MF_NOBASEEXP))
		strcat(atcmd_output, " NoBaseEXP |");
	if (map_getmapflag(m_id, MF_NOJOBEXP))
		strcat(atcmd_output, " NoJobEXP |");
	if (map_getmapflag(m_id, MF_NOMOBLOOT))
		strcat(atcmd_output, " NoMobLoot |");
	if (map_getmapflag(m_id, MF_NOMVPLOOT))
		strcat(atcmd_output, " NoMVPLoot |");
	if (map_getmapflag(m_id, MF_NORENEWALEXPPENALTY))
		strcat(atcmd_output, " NoRenewalExpPenalty |");
	if (map_getmapflag(m_id, MF_NORENEWALDROPPENALTY))
		strcat(atcmd_output, " NoRenewalDropPenalty |");
	if (map_getmapflag(m_id, MF_PARTYLOCK))
		strcat(atcmd_output, " PartyLock |");
	if (map_getmapflag(m_id, MF_GUILDLOCK))
		strcat(atcmd_output, " GuildLock |");
	if (map_getmapflag(m_id, MF_LOADEVENT))
		strcat(atcmd_output, " Loadevent |");
	if (map_getmapflag(m_id, MF_NODYNAMICNPC))
		strcat(atcmd_output, " NoDynamicNPC |");
	if (map_getmapflag(m_id, MF_NOMAPCHANNELAUTOJOIN))
		strcat(atcmd_output, " NoMapChannelAutoJoin |");
	if (map_getmapflag(m_id, MF_NOUSECART))
		strcat(atcmd_output, " NoUsecart |");
	if (map_getmapflag(m_id, MF_NOITEMCONSUMPTION))
		strcat(atcmd_output, " NoItemConsumption |");
	if (map_getmapflag(m_id, MF_NOSUNMOONSTARMIRACLE))
		strcat(atcmd_output, " NoSunMoonStarMiracle |");
	if (map_getmapflag(m_id, MF_FORCEMINEFFECT))
		strcat(atcmd_output, " ForceMinEffect |");
	if (map_getmapflag(m_id, MF_NOLOCKON))
		strcat(atcmd_output, " NoLockOn |");
	if (map_getmapflag(m_id, MF_NOTOMB))
		strcat(atcmd_output, " NoTomb |");
	if (map_getmapflag(m_id, MF_NOCOSTUME))
		strcat(atcmd_output, " NoCostume |");
	if (map_getmapflag(m_id, MF_NOBANK))
		strcat(atcmd_output, " NoBank |");
	if (map_getmapflag(m_id, MF_NOCASHSHOP))
		strcat(atcmd_output, " NoCashShop |");
	if (map_getmapflag(m_id, MF_NORODEX))
		strcat(atcmd_output, " NoRODex |");
	if (map_getmapflag(m_id, MF_NOPETCAPTURE))
		strcat(atcmd_output, " NoPetCapture |");
	clif_displaymessage(fd, atcmd_output);

	switch (list) {
	case 0:
		// 不做任何事。這是列表 0，沒有額外顯示。
		break;
	case 1:
		clif_displaymessage(fd, msg_txt(sd,480)); // ----- 地圖中的玩家 -----
		iter = mapit_getallusers();
		for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) )
		{
			if (pl_sd->mapindex == m_index) {
				sprintf(atcmd_output, msg_txt(sd,481), // 玩家 '%s' (連線 #%d) | 位置: %d,%d
				        pl_sd->status.name, pl_sd->fd, pl_sd->bl.x, pl_sd->bl.y);
				clif_displaymessage(fd, atcmd_output);
			}
		}
		mapit_free(iter);
		break;
	case 2:
		clif_displaymessage(fd, msg_txt(sd,482)); // ----- 地圖中的 NPC -----
		for (i = 0; i < mapdata->npc_num;)
		{
			struct npc_data *nd = mapdata->npc[i];
			switch(nd->ud.dir) {
			case DIR_NORTH:		strcpy(direction, msg_txt(sd,491)); break; // 北
			case DIR_NORTHWEST:	strcpy(direction, msg_txt(sd,492)); break; // 西北
			case DIR_WEST:		strcpy(direction, msg_txt(sd,493)); break; // 西
			case DIR_SOUTHWEST:	strcpy(direction, msg_txt(sd,494)); break; // 西南
			case DIR_SOUTH:		strcpy(direction, msg_txt(sd,495)); break; // 南
			case DIR_SOUTHEAST:	strcpy(direction, msg_txt(sd,496)); break; // 東南
			case DIR_EAST:		strcpy(direction, msg_txt(sd,497)); break; // 東
			case DIR_NORTHEAST:	strcpy(direction, msg_txt(sd,498)); break; // 東北
			default:			strcpy(direction, msg_txt(sd,499)); break; // 未知
			}
			if(strcmp(nd->name,nd->exname) == 0)
				sprintf(atcmd_output, msg_txt(sd,490), // NPC %d: %s | 方向: %s | 外觀: %d | 位置: %d %d
				    ++i, nd->name, direction, nd->class_, nd->bl.x, nd->bl.y);
			else
				sprintf(atcmd_output, msg_txt(sd,489), // NPC %d: %s::%s | 方向: %s | 外觀: %d | 位置: %d %d
				++i, nd->name, nd->exname, direction, nd->class_, nd->bl.x, nd->bl.y);
			clif_displaymessage(fd, atcmd_output);
		}
		break;
	case 3:
		clif_displaymessage(fd, msg_txt(sd,483)); // ----- 地圖中的聊天室 -----
		iter = mapit_getallusers();
		for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) )
		{
			if ((cd = (struct chat_data*)map_id2bl(pl_sd->chatID)) != nullptr &&
			    pl_sd->mapindex == m_index &&
			    cd->usersd[0] == pl_sd)
			{
				sprintf(atcmd_output, msg_txt(sd,484), // 聊天室: %s | 玩家: %s | 位置: %d %d
					cd->title, pl_sd->status.name, cd->bl.x, cd->bl.y);
				clif_displaymessage(fd, atcmd_output);
				sprintf(atcmd_output, msg_txt(sd,485), //    使用者: %d/%d | 密碼: %s | 公開: %s
					cd->users, cd->limit, cd->pass, (cd->pub) ? msg_txt(sd,486) : msg_txt(sd,487)); // 是 / 否
				clif_displaymessage(fd, atcmd_output);
			}
		}
		mapit_free(iter);
		break;
	default: // 正常情況下不可能到達這裡
		clif_displaymessage(fd, msg_txt(sd,488)); // 請輸入至少一個有效的列表編號 (用法: @mapinfo <0-3> <map>)。
		return -1;
		break;
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(mount_peco)
{
	nullpo_retr(-1, sd);

	if (sd->disguise) {
		clif_displaymessage(fd, msg_txt(sd,212)); // 偽裝中無法騎乘。
		return -1;
	}

	if( (sd->class_&MAPID_THIRDMASK) == MAPID_RUNE_KNIGHT && pc_checkskill(sd,RK_DRAGONTRAINING) > 0 ) {
		if( !(sd->sc.option&OPTION_DRAGON) ) {
			unsigned int option = OPTION_DRAGON1;
			if( message[0] ) {
				int color = atoi(message);
				option = ( color == 2 ? OPTION_DRAGON2 :
				           color == 3 ? OPTION_DRAGON3 :
				           color == 4 ? OPTION_DRAGON4 :
				           color == 5 ? OPTION_DRAGON5 :
				                        OPTION_DRAGON1 );
			}
			clif_displaymessage(sd->fd,msg_txt(sd,1119)); // 你已騎上你的龍。
			pc_setoption(sd, sd->sc.option|option);
		} else {
			clif_displaymessage(sd->fd,msg_txt(sd,1120)); // 你已釋放你的龍。
			pc_setoption(sd, sd->sc.option&~OPTION_DRAGON);
		}
		return 0;
	}
	if( (sd->class_&MAPID_THIRDMASK) == MAPID_RANGER && pc_checkskill(sd,RA_WUGRIDER) > 0 && (!pc_isfalcon(sd) || (pc_checkskill(sd, WH_HAWK_M) || battle_config.warg_can_falcon)) ) {
		if( !pc_isridingwug(sd) ) {
			clif_displaymessage(sd->fd,msg_txt(sd,1121)); // 你已騎上你的狼。
			pc_setoption(sd, sd->sc.option|OPTION_WUGRIDER);
		} else {
			clif_displaymessage(sd->fd,msg_txt(sd,1122)); // 你已釋放你的狼。
			pc_setoption(sd, sd->sc.option&~OPTION_WUGRIDER);
		}
		return 0;
	}
	if( (sd->class_&MAPID_THIRDMASK) == MAPID_MECHANIC ) {
		if( !pc_ismadogear(sd) ) {
			e_mado_type type = MADO_ROBOT;

			if (message[0]) {
				int tmp = strtol(message, nullptr, 10);

				switch (tmp) {
					case MADO_ROBOT:
					case MADO_SUIT:
						type = static_cast<e_mado_type>(tmp);
						break;
					default:
						type = MADO_ROBOT;
						break;
				}
			}

			clif_displaymessage(sd->fd,msg_txt(sd,1123)); // 你已騎上你的機甲。
			pc_setmadogear(sd, true, type);
		} else {
			clif_displaymessage(sd->fd,msg_txt(sd,1124)); // 你已釋放你的機甲。
			pc_setmadogear(sd, false);
		}
		return 0;
	}
	if (!pc_isriding(sd)) { // 如果實際上沒有騎乘大嘴鳥

		if (!pc_checkskill(sd, KN_RIDING)) {
			clif_displaymessage(fd, msg_txt(sd,213)); // 你目前的職業無法騎乘大嘴鳥。
			return -1;
		}

		pc_setoption(sd, sd->sc.option | OPTION_RIDING);
		clif_displaymessage(fd, msg_txt(sd,102)); // 你已騎上大嘴鳥。
	} else {//下馬
		pc_setoption(sd, sd->sc.option & ~OPTION_RIDING);
		clif_displaymessage(fd, msg_txt(sd,214)); // 你已釋放你的大嘴鳥。
	}

	return 0;
}

/*==========================================
 *間諜指令 by Syrus22
 *------------------------------------------*/
ACMD_FUNC(guildspy)
{
	char guild_name[NAME_LENGTH];
	nullpo_retr(-1, sd);

	memset(guild_name, '\0', sizeof(guild_name));
	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!enable_spy)
	{
		clif_displaymessage(fd, msg_txt(sd,1125)); // 地圖伺服器已停用間諜指令支援。
		return -1;
	}
	if (!message || !*message || sscanf(message, "%23[^\n]", guild_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1126)); // 請輸入公會名稱/ID (用法: @guildspy <公會名稱/ID>)。
		return -1;
	}

	auto g = guild_searchnameid(guild_name);
	if (!g) {
		clif_displaymessage(fd, msg_txt(sd,94)); // 名稱/ID 不正確，或該公會沒有人在線上。
		return -1;
	}

	if (sd->guildspy == g->guild.guild_id) {
		sd->guildspy = 0;
		sprintf(atcmd_output, msg_txt(sd,103), g->guild.name); // 不再監聽 %s 公會。
		clif_displaymessage(fd, atcmd_output);
	} else {
		sd->guildspy = g->guild.guild_id;
		sprintf(atcmd_output, msg_txt(sd,104), g->guild.name); // 正在監聽 %s 公會。
		clif_displaymessage(fd, atcmd_output);
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(partyspy)
{
	char party_name[NAME_LENGTH];
	struct party_data *p;
	nullpo_retr(-1, sd);

	memset(party_name, '\0', sizeof(party_name));
	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!enable_spy)
	{
		clif_displaymessage(fd, msg_txt(sd,1125)); // 地圖伺服器已停用間諜指令支援。
		return -1;
	}

	if (!message || !*message || sscanf(message, "%23[^\n]", party_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1127)); // 請輸入隊伍名稱/ID (用法: @partyspy <隊伍名稱/ID>)。
		return -1;
	}

	if ((p = party_searchname(party_name)) != nullptr || // 先搜尋名稱以避免名稱以數字開頭時的錯誤
	    (p = party_search(atoi(message))) != nullptr) {
		if (sd->partyspy == p->party.party_id) {
			sd->partyspy = 0;
			sprintf(atcmd_output, msg_txt(sd,105), p->party.name); // 不再監聽 %s 隊伍。
			clif_displaymessage(fd, atcmd_output);
		} else {
			sd->partyspy = p->party.party_id;
			sprintf(atcmd_output, msg_txt(sd,106), p->party.name); // 正在監聽 %s 隊伍。
			clif_displaymessage(fd, atcmd_output);
		}
	} else {
		clif_displaymessage(fd, msg_txt(sd,96)); // 名稱/ID 不正確，或該隊伍沒有人在線上。
		return -1;
	}

	return 0;
}

ACMD_FUNC(clanspy){
	char clan_name[NAME_LENGTH];
	struct clan* c;
	nullpo_retr(-1, sd);

	memset(clan_name, '\0', sizeof(clan_name));
	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if( !enable_spy ){
		clif_displaymessage(fd, msg_txt(sd, 1125)); // 地圖伺服器已停用間諜指令支援。
		return -1;
	}

	if( !message || !*message || sscanf( message, "%23[^\n]", clan_name ) < 1 ){
		clif_displaymessage(fd, msg_txt(sd, 1499)); // 請輸入家族名稱/ID (用法: @clanspy <家族名稱/ID>)。
		return -1;
	}

	if ((c = clan_searchname(clan_name)) != nullptr || // 先搜尋名稱以避免名稱以數字開頭時的錯誤
		(c = clan_search(atoi(message))) != nullptr) {
		if (sd->clanspy == c->id) {
			sd->clanspy = 0;
			sprintf(atcmd_output, msg_txt(sd, 1500), c->name); // 不再監聽 %s 家族。
			clif_displaymessage(fd, atcmd_output);
		}
		else {
			sd->clanspy = c->id;
			sprintf(atcmd_output, msg_txt(sd, 1501), c->name); // 正在監聽 %s 家族。
			clif_displaymessage(fd, atcmd_output);
		}
	}
	else {
		clif_displaymessage(fd, msg_txt(sd, 1502)); // 家族名稱/ID 不正確。
		return -1;
	}

	return 0;
}

/*==========================================
 * @repairall [Valaris]
 *------------------------------------------*/
ACMD_FUNC(repairall)
{
	int count, i;
	nullpo_retr(-1, sd);

	count = 0;
	for (i = 0; i < MAX_INVENTORY; i++) {
		if (sd->inventory.u.items_inventory[i].nameid && sd->inventory.u.items_inventory[i].attribute == 1 && !itemdb_ishatched_egg(&sd->inventory.u.items_inventory[i])) {
			sd->inventory.u.items_inventory[i].attribute = 0;
			clif_produceeffect(sd, 0, sd->inventory.u.items_inventory[i].nameid);
			count++;
		}
	}

	if (count > 0) {
		clif_misceffect(&sd->bl, 3);
		clif_equiplist(sd);
		clif_displaymessage(fd, msg_txt(sd,107)); // 所有物品已修復。
	} else {
		clif_displaymessage(fd, msg_txt(sd,108)); // 沒有物品需要修復。
		return -1;
	}

	return 0;
}

/*==========================================
 * @nuke [Valaris]
 *------------------------------------------*/
ACMD_FUNC(nuke)
{
	map_session_data *pl_sd;
	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1128)); // 請輸入玩家名稱 (用法: @nuke <角色名稱>)。
		return -1;
	}

	if ((pl_sd = map_nick2sd(atcmd_player_name,false)) != nullptr) {
		if (pc_get_group_level(sd) >= pc_get_group_level(pl_sd)) { // 只能殺死同等或更低 GM 等級的玩家
			skill_castend_nodamage_id(&pl_sd->bl, &pl_sd->bl, NPC_SELFDESTRUCTION, 99, gettick(), 0);
			clif_displaymessage(fd, msg_txt(sd,109)); // 玩家已被核爆！
		} else {
			clif_displaymessage(fd, msg_txt(sd,81)); // 你的 GM 等級不足以對此玩家執行此操作。
			return -1;
		}
	} else {
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}

	return 0;
}

/*==========================================
 * @tonpc
 *------------------------------------------*/
ACMD_FUNC(tonpc)
{
	char npcname[NPC_NAME_LENGTH];
	struct npc_data *nd;

	nullpo_retr(-1, sd);

	memset(npcname, 0, sizeof(npcname));

	if (!message || !*message || sscanf(message, "%49[^\n]", npcname) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1129)); // 請輸入 NPC 名稱 (用法: @tonpc <NPC名稱>)。
		return -1;
	}

	if ((nd = npc_name2id(npcname)) != nullptr) {
		if (pc_setpos(sd, map_id2index(nd->bl.m), nd->bl.x, nd->bl.y, CLR_TELEPORT) == SETPOS_OK)
			clif_displaymessage(fd, msg_txt(sd,0)); // 已傳送。
		else
			return -1;
	} else {
		clif_displaymessage(fd, msg_txt(sd,111)); // 此 NPC 不存在。
		return -1;
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(shownpc)
{
	char NPCname[NPC_NAME_LENGTH];
	nullpo_retr(-1, sd);

	memset(NPCname, '\0', sizeof(NPCname));

	if (!message || !*message || sscanf(message, "%49[^\n]", NPCname) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1130)); // 請輸入 NPC 名稱 (用法: @enablenpc <NPC名稱>)。
		return -1;
	}

	npc_data* nd = npc_name2id(NPCname);

	if (nd) {
		npc_enable(*nd, NPCVIEW_ENABLE);
		clif_displaymessage(fd, msg_txt(sd,110)); // NPC 已啟用。
	} else {
		clif_displaymessage(fd, msg_txt(sd,111)); // 此 NPC 不存在。
		return -1;
	}

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(hidenpc)
{
	char NPCname[NPC_NAME_LENGTH];
	nullpo_retr(-1, sd);

	memset(NPCname, '\0', sizeof(NPCname));

	if (!message || !*message || sscanf(message, "%49[^\n]", NPCname) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1131)); // 請輸入 NPC 名稱 (用法: @hidenpc <NPC名稱>)。
		return -1;
	}

	npc_data* nd = npc_name2id(NPCname);

	if (!nd) {
		clif_displaymessage(fd, msg_txt(sd,111)); // 此 NPC 不存在。
		return -1;
	}

	npc_enable(*nd, NPCVIEW_DISABLE);
	clif_displaymessage(fd, msg_txt(sd,112)); // NPC 已停用。
	return 0;
}

ACMD_FUNC(loadnpc)
{
	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1132)); // 請輸入腳本檔案名稱 (用法: @loadnpc <檔案名稱>)。
		return -1;
	}
	
	if (!npc_addsrcfile(message, true)) {
		clif_displaymessage(fd, msg_txt(sd,261)); // 腳本無法載入。
		return -1;
	}

	npc_read_event_script();

	ShowStatus( "NPC file '" CL_WHITE "%s" CL_RESET "' was loaded.\n", message );
	npc_event_doall_path( script_config.init_event_name, message );

	clif_displaymessage(fd, msg_txt(sd,262)); // 腳本已載入。
	return 0;
}

ACMD_FUNC(unloadnpc)
{
	struct npc_data *nd;
	char NPCname[NPC_NAME_LENGTH];
	nullpo_retr(-1, sd);

	memset(NPCname, '\0', sizeof(NPCname));

	if (!message || !*message || sscanf(message, "%49[^\n]", NPCname) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1133)); // 請輸入 NPC 名稱 (用法: @unloadnpc <NPC名稱>)。
		return -1;
	}

	if ((nd = npc_name2id(NPCname)) == nullptr) {
		clif_displaymessage(fd, msg_txt(sd,111)); // 此 NPC 不存在。
		return -1;
	}

	npc_unload_duplicates(nd);
	npc_unload(nd,true);
#ifndef Pandas_Speedup_Unloadnpc_Without_Refactoring_ScriptEvent
	npc_read_event_script();
#endif // Pandas_Speedup_Unloadnpc_Without_Refactoring_ScriptEvent
	clif_displaymessage(fd, msg_txt(sd,112)); // NPC 已停用。
	return 0;
}

ACMD_FUNC(reloadnpcfile) {
	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,733)); // 請輸入 NPC 檔案名稱 (用法: @reloadnpcfile <檔案名稱>)。
		return -1;
	}

	if (npc_unloadfile(message))
		clif_displaymessage(fd, msg_txt(sd,1386)); // 檔案已卸載。請注意地圖標記和直接生成的怪物不會被移除。

	if (!npc_addsrcfile(message, true)) {
		clif_displaymessage(fd, msg_txt(sd,261)); // 腳本無法載入。
		return -1;
	}

	npc_read_event_script();

	ShowStatus( "NPC file '" CL_WHITE "%s" CL_RESET "' was reloaded.\n", message );
	npc_event_doall_path( script_config.init_event_name, message );

	clif_displaymessage(fd, msg_txt(sd,262)); // 腳本已載入。
	return 0;
}

/*==========================================
 * 時間指令的文字時間格式 (by [Yor])
 *------------------------------------------*/
char* txt_time(t_tick duration_)
{
	int days, hours, minutes, seconds;
	char temp[CHAT_SIZE_MAX];
	static char temp1[CHAT_SIZE_MAX];

	memset(temp, '\0', sizeof(temp));
	memset(temp1, '\0', sizeof(temp1));

	// 將其限制上限
	int duration = (int)duration_;

	days = duration / (60 * 60 * 24);
	duration = duration - (60 * 60 * 24 * days);
	hours = duration / (60 * 60);
	duration = duration - (60 * 60 * hours);
	minutes = duration / 60;
	seconds = duration - (60 * minutes);

	if (days == 1)
		sprintf(temp, msg_txt(nullptr,219), days); // %d 天
	else if (days > 1)
		sprintf(temp, msg_txt(nullptr,220), days); // %d 天
	if (hours == 1)
		sprintf(temp1, msg_txt(nullptr,221), temp, hours); // %s %d 小時
	else if (hours > 1)
		sprintf(temp1, msg_txt(nullptr,222), temp, hours); // %s %d 小時
	if (minutes < 2)
		sprintf(temp, msg_txt(nullptr,223), temp1, minutes); // %s %d 分鐘
	else
		sprintf(temp, msg_txt(nullptr,224), temp1, minutes); // %s %d 分鐘
	if (seconds == 1)
		sprintf(temp1, msg_txt(nullptr,225), temp, seconds); // %s 又 %d 秒
	else if (seconds > 1)
		sprintf(temp1, msg_txt(nullptr,226), temp, seconds); // %s 又 %d 秒

	return temp1;
}

/*==========================================
 * @time/@date/@serverdate/@servertime: 顯示伺服器的日期/時間 (by [Yor]
 * GM 修改的計算管理 (@day/@night GM 指令) 已完成
 *------------------------------------------*/
ACMD_FUNC(servertime)
{
	const struct TimerData * timer_data;
	time_t time_server;  // 用於秒數的變數 (與 time() 函式搭配使用)
	struct tm *datetime; // 用於時間結構的變數 ->tm_mday, ->tm_sec, ...
	char temp[CHAT_SIZE_MAX];
	nullpo_retr(-1, sd);

	memset(temp, '\0', sizeof(temp));

	time(&time_server);  // 取得自 1970/1/1 以來的秒數
	datetime = localtime(&time_server); // 將秒數轉換為結構
	// 類似 sprintf，但僅用於日期/時間 (Sunday, November 02 2003 15:12:52)
	strftime(temp, sizeof(temp)-1, msg_txt(sd,230), datetime); // 伺服器時間 (正常時間): %A, %B %d %Y %X.
	clif_displaymessage(fd, temp);

	if (battle_config.night_duration == 0 && battle_config.day_duration == 0) {
		if (night_flag == 0)
			clif_displaymessage(fd, msg_txt(sd,231)); // 遊戲時間：遊戲處於永久白天。
		else
			clif_displaymessage(fd, msg_txt(sd,232)); // 遊戲時間：遊戲處於永久夜晚。
	} else if (battle_config.night_duration == 0)
		if (night_flag == 1) { // 從夜晚開始
			if ((timer_data = get_timer(day_timer_tid)) != nullptr) {
				sprintf(temp, msg_txt(sd,233), txt_time(DIFF_TICK(timer_data->tick,gettick())/1000)); // 遊戲時間：遊戲處於夜晚 %s。
				clif_displaymessage(fd, temp);
				clif_displaymessage(fd, msg_txt(sd,234)); // 遊戲時間：之後，遊戲將處於永久白天。
			} else
				clif_displaymessage(fd, msg_txt(sd,232)); // 遊戲時間：遊戲處於永久夜晚。
		} else
			clif_displaymessage(fd, msg_txt(sd,231)); // 遊戲時間：遊戲處於永久白天。
	else if (battle_config.day_duration == 0)
		if (night_flag == 0) { // 從白天開始
			if ((timer_data = get_timer(night_timer_tid)) != nullptr) {
				sprintf(temp, msg_txt(sd,235), txt_time(DIFF_TICK(timer_data->tick,gettick())/1000)); // 遊戲時間：遊戲處於白天 %s。
				clif_displaymessage(fd, temp);
				clif_displaymessage(fd, msg_txt(sd,236)); // 遊戲時間：之後，遊戲將處於永久夜晚。
			} else
				clif_displaymessage(fd, msg_txt(sd,231)); // 遊戲時間：遊戲處於永久白天。
		} else
			clif_displaymessage(fd, msg_txt(sd,232)); // 遊戲時間：遊戲處於永久夜晚。
	else {
		const struct TimerData * timer_data2;
		if (night_flag == 0) {
			if ((timer_data = get_timer(night_timer_tid)) != nullptr && (timer_data2 = get_timer(day_timer_tid)) != nullptr) {
				sprintf(temp, msg_txt(sd,235), txt_time(DIFF_TICK(timer_data->tick,gettick())/1000)); // 遊戲時間：遊戲處於白天 %s。
				clif_displaymessage(fd, temp);
				if (DIFF_TICK(timer_data->tick, timer_data2->tick) > 0)
					sprintf(temp, msg_txt(sd,237), txt_time(DIFF_TICK(timer_data->interval,DIFF_TICK(timer_data->tick,timer_data2->tick)) / 1000)); // 遊戲時間：之後，遊戲將處於夜晚 %s。
				else
					sprintf(temp, msg_txt(sd,237), txt_time(DIFF_TICK(timer_data2->tick,timer_data->tick)/1000)); // 遊戲時間：之後，遊戲將處於夜晚 %s。
				clif_displaymessage(fd, temp);
				sprintf(temp, msg_txt(sd,238), txt_time(timer_data->interval / 1000)); // 遊戲時間：一個日夜循環的正常持續時間為 %s。
				clif_displaymessage(fd, temp);
			} else
				clif_displaymessage(fd, msg_txt(sd, 231)); // 遊戲時間：遊戲處於永久白天。
		} else {
			if ((timer_data = get_timer(day_timer_tid)) != nullptr && (timer_data2 = get_timer(night_timer_tid)) != nullptr) {
				sprintf(temp, msg_txt(sd,233), txt_time(DIFF_TICK(timer_data->tick,gettick()) / 1000)); // 遊戲時間：遊戲處於夜晚 %s。
				clif_displaymessage(fd, temp);
				if (DIFF_TICK(timer_data->tick,timer_data2->tick) > 0)
					sprintf(temp, msg_txt(sd,239), txt_time((timer_data->interval - DIFF_TICK(timer_data->tick, timer_data2->tick)) / 1000)); // 遊戲時間：之後，遊戲將處於白天 %s。
				else
					sprintf(temp, msg_txt(sd,239), txt_time(DIFF_TICK(timer_data2->tick, timer_data->tick) / 1000)); // 遊戲時間：之後，遊戲將處於白天 %s。
				clif_displaymessage(fd, temp);
				sprintf(temp, msg_txt(sd,238), txt_time(timer_data->interval / 1000)); // 遊戲時間：一個日夜循環的正常持續時間為 %s。
				clif_displaymessage(fd, temp);
			} else
				clif_displaymessage(fd, msg_txt(sd,232)); // 遊戲時間：遊戲處於永久夜晚。
		}
	}

	return 0;
}

/*==========================================
 * @jail <char_name> by [Yor]
 * 特殊傳送！不檢查 nowarp 和 nowarpto 旗標
 *------------------------------------------*/
ACMD_FUNC(jail)
{
	map_session_data *pl_sd;

	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1134)); // 請輸入玩家名稱 (用法: @jail <角色名稱>)。
		return -1;
	}

	if ((pl_sd = map_nick2sd(atcmd_player_name,false)) == nullptr) {
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}

	if (pc_get_group_level(sd) < pc_get_group_level(pl_sd)) { // 只能監禁同等或更低 GM 等級的玩家
		clif_displaymessage(fd, msg_txt(sd,81)); // 你的 GM 等級不足以對此玩家執行此操作。
		return -1;
	}

	if (pl_sd->sc.getSCE(SC_JAILED)) {
		clif_displaymessage(fd, msg_txt(sd,118)); // 玩家已傳送至監獄。
		return -1;
	}

	pc_jail(*pl_sd);
	clif_displaymessage(pl_sd->fd, msg_txt(sd,117)); // GM 已將你送入監獄。
	clif_displaymessage(fd, msg_txt(sd,118)); // 玩家已傳送至監獄。
	return 0;
}

/*==========================================
 * @unjail/@discharge <char_name> by [Yor]
 * 特殊傳送！不檢查 nowarp 和 nowarpto 旗標
 *------------------------------------------*/
ACMD_FUNC(unjail)
{
	map_session_data *pl_sd;

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1135)); // 請輸入玩家名稱 (用法: @unjail/@discharge <角色名稱>)。
		return -1;
	}

	if ((pl_sd = map_nick2sd(atcmd_player_name,false)) == nullptr) {
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}

	if (pc_get_group_level(sd) < pc_get_group_level(pl_sd)) { // 只能監禁同等或更低 GM 等級的玩家

		clif_displaymessage(fd, msg_txt(sd,81)); // 你的 GM 等級不足以對此玩家執行此操作。
		return -1;
	}

	if (!pl_sd->sc.getSCE(SC_JAILED)) {
		clif_displaymessage(fd, msg_txt(sd,119)); // 此玩家不在監獄中。
		return -1;
	}

	//重置監獄時間為 1 秒。
	pc_jail(*pl_sd, 0);
	clif_displaymessage(pl_sd->fd, msg_txt(sd,120)); // GM 已將你從監獄釋放。
	clif_displaymessage(fd, msg_txt(sd,121)); // 玩家已解除監禁。
	return 0;
}

ACMD_FUNC(jailfor) {
	map_session_data* pl_sd = nullptr;;
	char * modif_p;
	int jailtime = 0;

	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));
	
	if (!message || !*message || sscanf(message, "%255s %23[^\n]",atcmd_output,atcmd_player_name) < 2) {
		clif_displaymessage(fd, msg_txt(sd,400));	//用法: @jailfor <時間> <角色名稱>
		return -1;
	}

	atcmd_output[sizeof(atcmd_output)-1] = '\0';

	modif_p = atcmd_output;
	jailtime = (int)solve_time(modif_p)/60; // 轉換為分鐘

	if (jailtime == 0) {
		clif_displaymessage(fd, msg_txt(sd,1136)); // 監獄指令的時間無效。
		clif_displaymessage(fd, msg_txt(sd,702)); // 時間參數格式為 +/-<數值> 來修改。y/a = 年, m = 月, d/j = 日, h = 時, n/mn = 分, s = 秒。
		return -1;
	}

	if ((pl_sd = map_nick2sd(atcmd_player_name,false)) == nullptr) {
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}

	if (pc_get_group_level(pl_sd) > pc_get_group_level(sd)) {
		clif_displaymessage(fd, msg_txt(sd,81)); // 你的 GM 等級不足以對此玩家執行此操作。
		return -1;
	}

	// 由 Coltaro 新增
	if(pl_sd->sc.getSCE(SC_JAILED) && pl_sd->sc.getSCE(SC_JAILED)->val1 != INT_MAX) { // 更新玩家的監禁時間
		jailtime += pl_sd->sc.getSCE(SC_JAILED)->val1;
		if (jailtime <= 0) {
			jailtime = 0;
			clif_displaymessage(pl_sd->fd, msg_txt(sd,120)); // GM 已將你釋放。
			clif_displaymessage(fd, msg_txt(sd,121)); // 玩家已解除監禁
		} else {
			int year = 0, month = 0, day = 0, hour = 0, minute = 0, second = 0;
			char timestr[21];
			time_t now=time(nullptr);
			split_time(jailtime*60,&year,&month,&day,&hour,&minute,&second);
			sprintf(atcmd_output,msg_txt(sd,402),msg_txt(sd,1137),year,month,day,hour,minute); // %s 被監禁 %d 年, %d 月, %d 日, %d 時和 %d 分
			clif_displaymessage(pl_sd->fd, atcmd_output);
			sprintf(atcmd_output,msg_txt(sd,402),msg_txt(sd,1138),year,month,day,hour,minute); // 此玩家現在被監禁 %d 年, %d 月, %d 日, %d 時和 %d 分
			clif_displaymessage(fd, atcmd_output);
			timestamp2string(timestr,20,now+jailtime*60,"%Y-%m-%d %H:%M");
			sprintf(atcmd_output,"Release date is: %s",timestr);
			clif_displaymessage(pl_sd->fd, atcmd_output);
			clif_displaymessage(fd, atcmd_output);
		}
	} else if (jailtime < 0) {
		clif_displaymessage(fd, msg_txt(sd,1136)); // 監獄指令的時間無效。
		return -1;
	}

	pc_jail(*pl_sd, jailtime);

	return 0;
}

//由 Coltaro
ACMD_FUNC(jailtime){
	int year, month, day, hour, minute, second;
	char timestr[21];
	time_t now = time(nullptr);

	nullpo_retr(-1, sd);

	if (!sd->sc.getSCE(SC_JAILED)) {
		clif_displaymessage(fd, msg_txt(sd,1139)); // 你不在監獄中。
		return -1;
	}

	if (sd->sc.getSCE(SC_JAILED)->val1 == INT_MAX) {
		clif_displaymessage(fd, msg_txt(sd,1140)); // 你已被無限期監禁。
		return 0;
	}

	if (sd->sc.getSCE(SC_JAILED)->val1 <= 0) { // 不是用 @jailfor 監禁的 (可能是 @jail？或被傳送過去？或被召回？)
		clif_displaymessage(fd, msg_txt(sd,1141)); // 你已被監禁一段未知的時間。
		return -1;
	}

	// 取得剩餘監禁時間
	split_time(sd->sc.getSCE(SC_JAILED)->val1*60,&year,&month,&day,&hour,&minute,&second);
	sprintf(atcmd_output,msg_txt(sd,402),msg_txt(sd,1142),year,month,day,hour,minute); // 你將在監獄中剩餘 %d 年, %d 月, %d 日, %d 時和 %d 分
	clif_displaymessage(fd, atcmd_output);
	timestamp2string(timestr,20,now+sd->sc.getSCE(SC_JAILED)->val1*60,"%Y-%m-%d %H:%M");
	sprintf(atcmd_output,"Release date is: %s",timestr);
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

/*==========================================
 * @disguise <mob_id> by [Valaris] (simplified by [Yor])
 *------------------------------------------*/
ACMD_FUNC(disguise)
{
	int id = 0;
	nullpo_retr(-1, sd);

	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1143)); // 請輸入怪物/NPC 名稱/ID (用法: @disguise <名稱/ID>)。
		return -1;
	}

	if ((id = atoi(message)) > 0)
	{	//獲取了一個 ID
		if (!mobdb_checkid(id) && !npcdb_checkid(id))
			id = 0; //對於怪物或 NPC 來說是無效的 ID。
	}	else	{ //獲取了一個名稱
		if ((id = mobdb_searchname(message)) == 0)
		{
			struct npc_data* nd = npc_name2id(message);
			if (nd != nullptr)
				id = nd->class_;
		}
	}

	if (id == 0)
	{
		clif_displaymessage(fd, msg_txt(sd,123));	// 指定的怪物/NPC 名稱/ID 無效。
		return -1;
	}

	if(pc_isriding(sd))
	{
		clif_displaymessage(fd, msg_txt(sd,1144)); // 騎乘中無法偽裝。
		return -1;
	}

	if (sd->sc.getSCE(SC_MONSTER_TRANSFORM) || sd->sc.getSCE(SC_ACTIVE_MONSTER_TRANSFORM)) {
		clif_displaymessage(fd, msg_txt(sd,730)); // 怪物變身中無法偽裝。
		return -1;
	}

	pc_disguise(sd, id);
	clif_displaymessage(fd, msg_txt(sd,122)); // 偽裝已套用。

	return 0;
}

/*==========================================
 * DisguiseAll
 *------------------------------------------*/
ACMD_FUNC(disguiseall)
{
	int mob_id=0;
	map_session_data *pl_sd;
	struct s_mapiterator* iter;
	nullpo_retr(-1, sd);

	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1145)); // 請輸入怪物/NPC 名稱/ID (用法: @disguiseall <名稱/ID>)。
		return -1;
	}

	if ((mob_id = mobdb_searchname(message)) == 0) // 先檢查名稱 (以避免名稱以數字開頭的可能性)
		mob_id = atoi(message);

	if (!mobdb_checkid(mob_id) && !npcdb_checkid(mob_id)) { //如果是怪物或 NPC...
		clif_displaymessage(fd, msg_txt(sd,123)); // 找不到怪物/NPC 名稱/ID。
		return -1;
	}

	iter = mapit_getallusers();
	for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) )
		pc_disguise(pl_sd, mob_id);
	mapit_free(iter);

	clif_displaymessage(fd, msg_txt(sd,122)); // 偽裝已套用。
	return 0;
}

/*==========================================
 * DisguiseGuild
 *------------------------------------------*/
ACMD_FUNC(disguiseguild)
{
	int id = 0, i;
	char monster[NAME_LENGTH], guild[NAME_LENGTH];

	memset(monster, '\0', sizeof(monster));
	memset(guild, '\0', sizeof(guild));

	if( !message || !*message || sscanf(message, "%23[^,], %23[^\r\n]", monster, guild) < 2 ) {
		clif_displaymessage(fd, msg_txt(sd,1146)); // 請輸入怪物名稱/ID 和公會名稱/ID (用法: @disguiseguild <怪物名稱/ID>, <公會名稱/ID>)。
		return -1;
	}

	if( (id = atoi(monster)) > 0 ) {
		if( !mobdb_checkid(id) && !npcdb_checkid(id) )
			id = 0;
	} else {
		if( (id = mobdb_searchname(monster)) == 0 ) {
			struct npc_data* nd = npc_name2id(monster);
			if( nd != nullptr )
				id = nd->class_;
		}
	}

	if( id == 0 ) {
		clif_displaymessage(fd, msg_txt(sd,123));	// 找不到怪物/NPC 名稱/ID。
		return -1;
	}

	auto g = guild_searchnameid(guild);
	if (!g) {
		clif_displaymessage(fd, msg_txt(sd,94)); // 名稱/ID 不正確，或該公會沒有人在線上。
		return -1;
	}

	for( i = 0; i < g->guild.max_member; i++ ){
		map_session_data *pl_sd;
		if( (pl_sd = g->guild.member[i].sd) && !pc_isriding(pl_sd) )
			pc_disguise(pl_sd, id);
	}

	clif_displaymessage(fd, msg_txt(sd,122)); // 偽裝已套用。
	return 0;
}


/*==========================================
 * @undisguise by [Yor]
 *------------------------------------------*/
ACMD_FUNC(undisguise)
{
	nullpo_retr(-1, sd);
	if (sd->disguise) {
		pc_disguise(sd, 0);
		clif_displaymessage(fd, msg_txt(sd,124)); // 取消偽裝已套用。
	} else {
		clif_displaymessage(fd, msg_txt(sd,125)); // 你目前沒有偽裝。
		return -1;
	}

	return 0;
}

/*==========================================
 * UndisguiseAll
 *------------------------------------------*/
ACMD_FUNC(undisguiseall)
{
	map_session_data *pl_sd;
	struct s_mapiterator* iter;
	nullpo_retr(-1, sd);

	iter = mapit_getallusers();
	for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) )
		if( pl_sd->disguise )
			pc_disguise(pl_sd, 0);
	mapit_free(iter);

	clif_displaymessage(fd, msg_txt(sd,124)); // 取消偽裝已套用。

	return 0;
}

/*==========================================
 * UndisguiseGuild
 *------------------------------------------*/
ACMD_FUNC(undisguiseguild)
{
	char guild_name[NAME_LENGTH];
	int i;
	nullpo_retr(-1, sd);

	memset(guild_name, '\0', sizeof(guild_name));

	if(!message || !*message || sscanf(message, "%23[^\n]", guild_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1147)); // 請輸入公會名稱/ID (用法: @undisguiseguild <公會名稱/ID>)。
		return -1;
	}

	auto g = guild_searchnameid(guild_name);
	if (!g) {
		clif_displaymessage(fd, msg_txt(sd,94)); // 名稱/ID 不正確，或該公會沒有人在線上。
		return -1;
	}

	for(i = 0; i < g->guild.max_member; i++){
		map_session_data *pl_sd;
		if( (pl_sd = g->guild.member[i].sd) && pl_sd->disguise )
			pc_disguise(pl_sd, 0);
	}

	clif_displaymessage(fd, msg_txt(sd,124)); // 取消偽裝已套用。

	return 0;
}

/*==========================================
 * @exp by [Skotlex]
 *------------------------------------------*/
ACMD_FUNC(exp)
{
	char output[CHAT_SIZE_MAX];
	double nextb, nextj;
	nullpo_retr(-1, sd);
	memset(output, '\0', sizeof(output));

	nextb = (double)pc_nextbaseexp(sd);
	if (nextb)
		nextb = sd->status.base_exp*100.0/nextb;

	nextj = (double)pc_nextjobexp(sd);
	if (nextj)
		nextj = sd->status.job_exp*100.0/nextj;

	sprintf(output, msg_txt(sd,1148), sd->status.base_level, nextb, sd->status.job_level, nextj); // 基本等級: %d (%.3f%%) | 職業等級: %d (%.3f%%)
	clif_displaymessage(fd, output);
	return 0;
}


/*==========================================
 * @broadcast by [Valaris]
 *------------------------------------------*/
ACMD_FUNC(broadcast)
{
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1149)); // 請輸入訊息 (用法: @broadcast <訊息>)。
		return -1;
	}

	sprintf(atcmd_output, "%s: %s", sd->status.name, message);
	intif_broadcast(atcmd_output, strlen(atcmd_output) + 1, BC_DEFAULT);

	return 0;
}

/*==========================================
 * @localbroadcast by [Valaris]
 *------------------------------------------*/
ACMD_FUNC(localbroadcast)
{
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1150)); // 請輸入訊息 (用法: @localbroadcast <訊息>)。
		return -1;
	}

	sprintf(atcmd_output, "%s: %s", sd->status.name, message);

	clif_broadcast(&sd->bl, atcmd_output, strlen(atcmd_output) + 1, BC_DEFAULT, ALL_SAMEMAP);

	return 0;
}

/*==========================================
 * @email <actual@email> <new@email> by [Yor]
 *------------------------------------------*/
ACMD_FUNC(email)
{
	char actual_email[100];
	char new_email[100];
	nullpo_retr(-1, sd);

	memset(actual_email, '\0', sizeof(actual_email));
	memset(new_email, '\0', sizeof(new_email));

	if (!message || !*message || sscanf(message, "%99s %99s", actual_email, new_email) < 2) {
		clif_displaymessage(fd, msg_txt(sd,1151)); // 請輸入 2 個電子郵件 (用法: @email <目前@email> <新@email>)。
		return -1;
	}

	if (e_mail_check(actual_email) == 0) {
		clif_displaymessage(fd, msg_txt(sd,144)); // 目前的電子郵件無效。如果是預設電子郵件，請輸入 a@a.com。
		return -1;
	} else if (e_mail_check(new_email) == 0) {
		clif_displaymessage(fd, msg_txt(sd,145)); // 新的電子郵件無效。請輸入真實的電子郵件。
		return -1;
	} else if (strcmpi(new_email, "a@a.com") == 0) {
		clif_displaymessage(fd, msg_txt(sd,146)); // 新的電子郵件必須是真實的電子郵件。
		return -1;
	} else if (strcmpi(actual_email, new_email) == 0) {
		clif_displaymessage(fd, msg_txt(sd,147)); // 新的電子郵件必須與目前的電子郵件不同。
		return -1;
	}

	chrif_changeemail(sd->status.account_id, actual_email, new_email);
	clif_displaymessage(fd, msg_txt(sd,148)); // 資訊已透過角色伺服器傳送至登入伺服器。
	return 0;
}

/*==========================================
 *@effect
 *------------------------------------------*/
ACMD_FUNC(effect)
{
	int type = EF_NONE;
	nullpo_retr(-1, sd);

	if (!message || !*message || sscanf(message, "%11d", &type) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1152)); // 請輸入效果編號 (用法: @effect <效果編號>)。
		return -1;
	}

	if( type <= EF_NONE || type >= EF_MAX ){
		sprintf(atcmd_output, msg_txt(sd,1152),EF_NONE+1,EF_MAX-1); // 請輸入有效的效果 ID，範圍從 %d 到 %d。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	clif_specialeffect(&sd->bl, type, ALL_CLIENT);
	clif_displaymessage(fd, msg_txt(sd,229)); // 你的效果已改變。
	return 0;
}

/*==========================================
 * @killer by MouseJstr
 * 即使不在 PvP 中也能殺死玩家
 *------------------------------------------*/
ACMD_FUNC(killer)
{
	nullpo_retr(-1, sd);
	sd->state.killer = !sd->state.killer;

	if(sd->state.killer)
		clif_displaymessage(fd, msg_txt(sd,241)); // 你現在可以自由攻擊和殺死玩家。
	else {
		clif_displaymessage(fd, msg_txt(sd,292)); // 殺手狀態已重置。
		pc_stop_attack(sd);
	}
	return 0;
}

/*==========================================
 * @killable by MouseJstr
 * 允許其他人殺死你
 *------------------------------------------*/
ACMD_FUNC(killable)
{
	nullpo_retr(-1, sd);
	sd->state.killable = !sd->state.killable;

	if(sd->state.killable)
		clif_displaymessage(fd, msg_txt(sd,242)); // 你現在可以被玩家攻擊和殺死。
	else {
		clif_displaymessage(fd, msg_txt(sd,288)); // 你不再可被殺死。
		map_foreachinallrange(unit_stopattack,&sd->bl, AREA_SIZE, BL_CHAR, sd->bl.id);
	}
	return 0;
}

/*==========================================
 * @skillon by MouseJstr
 * 開啟地圖上的技能
 *------------------------------------------*/
ACMD_FUNC(skillon)
{
	nullpo_retr(-1, sd);
	map_setmapflag(sd->bl.m, MF_NOSKILL, false);
	clif_displaymessage(fd, msg_txt(sd,244)); // 此地圖上的技能已啟用。
	return 0;
}

/*==========================================
 * @skilloff by MouseJstr
 * 關閉地圖上的技能
 *------------------------------------------*/
ACMD_FUNC(skilloff)
{
	nullpo_retr(-1, sd);
	map_setmapflag(sd->bl.m, MF_NOSKILL, true);
	clif_displaymessage(fd, msg_txt(sd,243)); // 此地圖上的技能已停用。
	return 0;
}

/*==========================================
 * @npcmove by MouseJstr
 * move a npc
 *------------------------------------------*/
ACMD_FUNC(npcmove)
{
	short x = 0, y = 0;
	struct npc_data *nd = 0;
	char npc_name[NPC_NAME_LENGTH];

	nullpo_retr(-1, sd);
	memset(npc_name, '\0', sizeof npc_name);

	if (!message || !*message || sscanf(message, "%6hd %6hd %49[^\n]", &x, &y, npc_name) < 3) {
		clif_displaymessage(fd, msg_txt(sd,1153)); // Usage: @npcmove <X> <Y> <npc_name>
		return -1;
	}

	if ((nd = npc_name2id(npc_name)) == nullptr)
	{
		clif_displaymessage(fd, msg_txt(sd,111)); // This NPC doesn't exist.
		return -1;
	}

	if ( npc_movenpc( nd, x, y ) ) 
	{ //實際上移動失敗
		clif_displaymessage(fd, msg_txt(sd,1154)); // NPC is not on this map.
		return -1;	//不在地圖上。
	} else
		clif_displaymessage(fd, msg_txt(sd,1155)); // NPC moved

	return 0;
}

/*==========================================
 * @addwarp by MouseJstr
 * Create a new static warp point.
 *------------------------------------------*/
ACMD_FUNC(addwarp)
{
	char mapname[MAP_NAME_LENGTH_EXT], warpname[NPC_NAME_LENGTH];
	short x,y;
	unsigned short m;
	struct npc_data* nd;

	nullpo_retr(-1, sd);
	memset(warpname, '\0', sizeof(warpname));

	if (!message || !*message || sscanf(message, "%15s %6hd %6hd %49[^\n]", mapname, &x, &y, warpname) < 4) {
		clif_displaymessage(fd, msg_txt(sd,1156)); // Usage: @addwarp <mapname> <X> <Y> <npc name>
		return -1;
	}

	m = mapindex_name2id(mapname);
	if( m == 0 )
	{
		sprintf(atcmd_output, msg_txt(sd,1157), mapname); // Unknown map '%s'.
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	nd = npc_add_warp(warpname, sd->bl.m, sd->bl.x, sd->bl.y, 2, 2, m, x, y);
	if( nd == nullptr )
		return -1;

	sprintf(atcmd_output, msg_txt(sd,1158), nd->exname); // New warp NPC '%s' created.
	clif_displaymessage(fd, atcmd_output);
	return 0;
}

/*==========================================
 * @follow by [MouseJstr]
 * Follow a player .. staying no more then 5 spaces away
 *------------------------------------------*/
ACMD_FUNC(follow)
{
	map_session_data* pl_sd = nullptr;;
	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		if (sd->followtarget == -1)
			return -1;

		pc_stop_following (sd);
		clif_displaymessage(fd, msg_txt(sd,1159)); // Follow mode OFF.
		return 0;
	}

	if ( (pl_sd = map_nick2sd(atcmd_player_name,true)) == nullptr )
	{
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}

	if (sd->followtarget == pl_sd->bl.id) {
		pc_stop_following (sd);
		clif_displaymessage(fd, msg_txt(sd,1159)); // Follow mode OFF.
	} else {
		pc_follow(sd, pl_sd->bl.id);
		clif_displaymessage(fd, msg_txt(sd,1160)); // Follow mode ON.
	}

	return 0;
}


/*==========================================
 * @dropall by [MouseJstr] and [Xantara]
 * Drops all your possession on the ground based on item type
 *------------------------------------------*/
ACMD_FUNC(dropall)
{
	int8 type = -1;
	uint16 i, count = 0, count2 = 0;

	nullpo_retr(-1, sd);
	
	if( message[0] ) {
		type = atoi(message);
		if( type != -1 && type != IT_HEALING && type != IT_USABLE && type != IT_ETC && type != IT_WEAPON &&
			type != IT_ARMOR && type != IT_CARD && type != IT_PETEGG && type != IT_PETARMOR && type != IT_AMMO )
		{
			clif_displaymessage(fd, msg_txt(sd,1492)); // Usage: @dropall {<type>}
			clif_displaymessage(fd, msg_txt(sd,1493)); // Type List: (default) all = -1, healing = 0, usable = 2, etc = 3, armor = 4, weapon = 5, card = 6, petegg = 7, petarmor = 8, ammo = 10
			return -1;
		}
	}

	for( i = 0; i < MAX_INVENTORY; i++ ) {
		if( sd->inventory.u.items_inventory[i].amount ) {
			std::shared_ptr<item_data> id = item_db.find(sd->inventory.u.items_inventory[i].nameid);

			if( id == nullptr ) {
				ShowDebug("Non-existant item %d on dropall list (account_id: %d, char_id: %d)\n", sd->inventory.u.items_inventory[i].nameid, sd->status.account_id, sd->status.char_id);
				continue;
			}
			if( !pc_candrop(sd,&sd->inventory.u.items_inventory[i]) )
				continue;

			if( type == -1 || type == (uint8)id->type ) {
				if( sd->inventory.u.items_inventory[i].equip != 0 )
					pc_unequipitem(sd, i, 3);
				if( itemdb_ishatched_egg( &sd->inventory.u.items_inventory[i] ) ){
					pet_return_egg( sd, sd->pd );
				}
				pc_equipswitch_remove(sd, i);

				int amount = sd->inventory.u.items_inventory[i].amount;

				if(pc_dropitem(sd, i, amount))
					count += amount;
				else count2 += amount;
			}
		}
	}
	sprintf(atcmd_output, msg_txt(sd,1494), count,count2); // %d items are dropped (%d skipped)!
	clif_displaymessage(fd, atcmd_output); 
	return 0;
}

/*==========================================
 * @stockall by [Hanashi]
 * transfer items from cart to inventory
 *------------------------------------------*/
ACMD_FUNC(stockall)
{
	nullpo_retr(-1, sd);
	
	if (!pc_iscarton(sd)) {
		clif_displaymessage(fd, msg_txt(sd,1533)); // You do not have a cart.
		return -1;
	}

	int8 type = -1;
	if ( message[0] ) {
		type = atoi(message);
		switch (type) {
			case -1:
			case IT_HEALING:
			case IT_USABLE:
			case IT_ETC:
			case IT_WEAPON:
			case IT_ARMOR:
			case IT_CARD:
			case IT_PETEGG:
			case IT_PETARMOR:
			case IT_AMMO:
				break;

			default:
				clif_displaymessage(fd, msg_txt(sd, 1534)); // Usage: @stockall {<type>}
				clif_displaymessage(fd, msg_txt(sd, 1493)); // Type List: (default) all = -1, healing = 0, usable = 2, etc = 3, armor = 4, weapon = 5, card = 6, petegg = 7, petarmor = 8, ammo = 10
				return -1;
		}
	}
	uint16 count = 0, count2 = 0;
	for ( uint16 i = 0; i < MAX_CART; i++ ) {
		if ( sd->cart.u.items_cart[i].amount > 0 ) {
			std::shared_ptr<item_data> id = item_db.find(sd->cart.u.items_cart[i].nameid);
			if ( id == nullptr ) {
				ShowDebug("Non-existent item %u on stockall list (account_id: %d, char_id: %d)\n", sd->cart.u.items_cart[i].nameid, sd->status.account_id, sd->status.char_id);
				continue;
			}
			if ( type == -1 || static_cast<item_types>(type) == id->type ) {
				if (pc_getitemfromcart(sd, i, sd->cart.u.items_cart[i].amount))
					count += sd->cart.u.items_cart[i].amount;
				else
					count2 += sd->cart.u.items_cart[i].amount;
			}
		}
	}
	sprintf(atcmd_output, msg_txt(sd,1535), count,count2); // %d items are transferred (%d skipped)!
	clif_displaymessage(fd, atcmd_output); 
	return 0;
}

/*==========================================
 * @storeall by [MouseJstr]
 * Put everything into storage
 *------------------------------------------*/
ACMD_FUNC(storeall)
{
	int i;
	nullpo_retr(-1, sd);

	if (sd->state.storage_flag != 1)
	{	//Open storage.
		if( storage_storageopen(sd) == 1 ) {
			clif_displaymessage(fd, msg_txt(sd,1161)); // You currently cannot open your storage.
			return -1;
		}
	}

	for (i = 0; i < MAX_INVENTORY; i++) {
		if (sd->inventory.u.items_inventory[i].amount) {
			if(sd->inventory.u.items_inventory[i].equip != 0)
				pc_unequipitem(sd, i, 3);
			if( itemdb_ishatched_egg( &sd->inventory.u.items_inventory[i] ) ){
				pet_return_egg( sd, sd->pd );
			}
			pc_equipswitch_remove(sd, i);
			storage_storageadd(sd, &sd->storage, i, sd->inventory.u.items_inventory[i].amount);
		}
	}
	storage_storageclose(sd);

	clif_displaymessage(fd, msg_txt(sd,1162)); // All items stored.
	return 0;
}

ACMD_FUNC(clearstorage)
{
	int i, j;
	nullpo_retr(-1, sd);

	if (sd->state.storage_flag == 1) {
		clif_displaymessage(fd, msg_txt(sd,250)); // You have already opened your storage. Close it first.
		return -1;
	}
	if (sd->state.storage_flag == 3) {
		clif_displaymessage(fd, msg_txt(sd,250)); // You have already opened your storage. Close it first.
		return -1;
	}

	j = sd->storage.amount;
	for (i = 0; i < j; ++i) {
		storage_delitem(sd, &sd->storage, i, sd->storage.u.items_storage[i].amount);
	}
	sd->state.storage_flag = 1;
	storage_storageclose(sd);

	clif_displaymessage(fd, msg_txt(sd,1394)); // Your storage was cleaned.
	return 0;
}

ACMD_FUNC(cleargstorage)
{
	int i, j;
	struct s_storage *gstorage;
	nullpo_retr(-1, sd);

	if (!sd->guild) {
		clif_displaymessage(fd, msg_txt(sd,43)); // You're not in a guild.
		return -1;
	}

	if (sd->state.storage_flag == 1) {
		clif_displaymessage(fd, msg_txt(sd,250)); // You have already opened your storage. Close it first.
		return -1;
	}

	if (sd->state.storage_flag == 2) {
		clif_displaymessage(fd, msg_txt(sd,251)); // You have already opened your guild storage. Close it first.
		return -1;
	}

	if (sd->state.storage_flag == 3) {
		clif_displaymessage(fd, msg_txt(sd,250)); // You have already opened your storage. Close it first.
		return -1;
	}

	gstorage = guild2storage2(sd->status.guild_id);
	if (gstorage == nullptr) { // Doesn't have opened @gstorage yet, so we skip the deletion since *shouldn't* have any item there.
		return -1;
	}

	j = gstorage->amount;
	gstorage->lock = true; // Lock @gstorage: do not allow any item to be retrieved or stored from any guild member
	for (i = 0; i < j; ++i) {
		storage_guild_delitem(sd, gstorage, i, gstorage->u.items_guild[i].amount);
	}
	storage_guild_storageclose(sd);
	gstorage->lock = false; // Cleaning done, release lock

	clif_displaymessage(fd, msg_txt(sd,1395)); // Your guild storage was cleaned.
	return 0;
}

ACMD_FUNC(clearcart)
{
	int i;
	nullpo_retr(-1, sd);

	if (pc_iscarton(sd) == 0) {
		clif_displaymessage(fd, msg_txt(sd,1396)); // You do not have a cart to be cleaned.
		return -1;
	}

	if (sd->state.vending == 1) { //Somehow...
		return -1;
	}

	for (i = 0; i < MAX_CART; i++) {
		if (sd->cart.u.items_cart[i].nameid > 0)
			pc_cart_delitem(sd, i, sd->cart.u.items_cart[i].amount, 1, LOG_TYPE_OTHER);
	}

	clif_clearcart(fd);
	clif_updatestatus(sd,SP_CARTINFO);

	clif_displaymessage(fd, msg_txt(sd,1397)); // Your cart was cleaned.
	return 0;
}

/*==========================================
 * @skillid by [MouseJstr]
 * lookup a skill by name
 *------------------------------------------*/
#define MAX_SKILLID_PARTIAL_RESULTS 5
#define MAX_SKILLID_PARTIAL_RESULTS_LEN 74 // "skill " (6) + "%d:" (up to 5) + "%s" (up to 30) + " (%s)" (up to 33)
ACMD_FUNC(skillid) {
	int skillen, i, found = 0;
	char partials[MAX_SKILLID_PARTIAL_RESULTS][MAX_SKILLID_PARTIAL_RESULTS_LEN];

	nullpo_retr(-1, sd);

	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1163)); // Please enter a skill name to look up (usage: @skillid <skill name>).
		return -1;
	}

	skillen = strlen(message);

	for(const auto & skill : skill_db) {
		uint16 skill_id = skill.second->nameid;
		uint16 idx = skill_get_index(skill_id);
		const char *name = skill.second->name;
		const char *desc = skill.second->desc;

		if (strnicmp(name, message, skillen) == 0 || strnicmp(desc, message, skillen) == 0) {
			sprintf(atcmd_output, msg_txt(sd,1164), skill_id, desc, name); // skill %d: %s (%s)
			clif_displaymessage(fd, atcmd_output);
		} else if ( found < MAX_SKILLID_PARTIAL_RESULTS && ( stristr(name,message) || stristr(desc,message) ) ) {
			snprintf(partials[found++], MAX_SKILLID_PARTIAL_RESULTS_LEN, msg_txt(sd,1164), skill_id, desc, name); // // skill %d: %s (%s)
		}
	}

	if( found ) {
		sprintf(atcmd_output, msg_txt(sd,1398), found); // -- Displaying first %d partial matches
		clif_displaymessage(fd, atcmd_output);
	}

	for(i = 0; i < found; i++) { /* partials */
		clif_displaymessage(fd, partials[i]);
	}

	return 0;
}

/*==========================================
 * @useskill by [MouseJstr]
 * A way of using skills without having to find them in the skills menu
 *------------------------------------------*/
ACMD_FUNC(useskill)
{
	map_session_data* pl_sd = nullptr;;
	struct block_list *bl;
	uint16 skill_id;
	uint16 skill_lv;
	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if(!message || !*message || sscanf(message, "%6hu %6hu %23[^\n]", &skill_id, &skill_lv, atcmd_player_name) != 3) {
		clif_displaymessage(fd, msg_txt(sd,1165)); // Usage: @useskill <skill ID> <skill level> <char name>
		return -1;
	}

	if (!skill_id || !skill_db.find(skill_id)) {
		clif_displaymessage(fd, msg_txt(sd, 198)); // This skill number doesn't exist.
		return -1;
	}

	if (!skill_lv)
		skill_lv = 1;

	if(!strcmp(atcmd_player_name,"self"))
		pl_sd = sd; //快速關鍵字
	else if ( (pl_sd = map_nick2sd(atcmd_player_name,true)) == nullptr ){
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}

	if ( pc_get_group_level(sd) < pc_get_group_level(pl_sd) )
	{
		clif_displaymessage(fd, msg_txt(sd,81)); // Your GM level don't authorise you to do this action on this player.
		return -1;
	}

	if (SKILL_CHK_HOMUN(skill_id) && hom_is_active(sd->hd)) // (If used with @useskill, put the homunc as dest)
		bl = &sd->hd->bl;
	else
		bl = &sd->bl;

	if (skill_get_inf(skill_id)&INF_GROUND_SKILL)
		unit_skilluse_pos(bl, pl_sd->bl.x, pl_sd->bl.y, skill_id, skill_lv);
	else
		unit_skilluse_id(bl, pl_sd->bl.id, skill_id, skill_lv);

	return 0;
}

/*==========================================
 * @displayskill by [Skotlex]
 *  Debug command to locate new skill IDs. It sends the
 *  three possible skill-effect packets to the area.
 *------------------------------------------*/
ACMD_FUNC(displayskill)
{
	struct status_data * status;
	t_tick tick;
	uint16 skill_id;
	uint16 skill_lv = 1;
	uint16 type = 0;
	nullpo_retr(-1, sd);

	if (!message || !*message || sscanf(message, "%6hu %6hu %6hu", &skill_id, &skill_lv, &type) < 1)
	{
		clif_displaymessage(fd, msg_txt(sd,1166));// Usage: @displayskill <skill ID> {<skill level> <type>}
		clif_displaymessage(fd, msg_txt(sd,825));// Effect Types: 0: All, 1: Damage, 2: Splash Dmg, 3: No Damage, 4: Ground
		return -1;
	}
	status = status_get_status_data(&sd->bl);
	tick = gettick();
	if (type == 0 || type == 1)
		clif_skill_damage(&sd->bl, &sd->bl, tick, status->amotion, status->dmotion, 1, 1, skill_id, skill_lv, DMG_SINGLE);
	if (type == 0 || type == 2)
		clif_skill_damage(&sd->bl, &sd->bl, tick, status->amotion, status->dmotion, 1, 1, skill_id, skill_lv, DMG_SPLASH);
	if (type == 0 || type == 3)
		clif_skill_nodamage(&sd->bl, &sd->bl, skill_id, skill_lv, 1);
	if (type == 0 || type == 4)
		clif_skill_poseffect(&sd->bl, skill_id, skill_lv, sd->bl.x, sd->bl.y, tick);
	return 0;
}

/*==========================================
* @displayskillcast by [Rytech]
* Debug command to view casting animations for skills.
* Can target self or the ground. Ground target can be
* useful for seeing casting circle size.
*------------------------------------------*/
ACMD_FUNC(displayskillcast)
{
	uint16 skill_id;
	uint16 skill_lv = 1;
	uint16 cast_time = 5000;
	uint16 target_type = 0;
	nullpo_retr(-1, sd);

	if (!message || !*message || sscanf(message, "%6hu %6hu %6hu %6hu", &skill_id, &skill_lv, &target_type, &cast_time) < 1)
	{
		clif_displaymessage(fd, msg_txt(sd, 824));// Usage: @displayskillcast <skill ID> {<skill level> <ground target flag> <cast time>}
		return -1;
	}

	if ( target_type == 1)
		clif_skillcasting(&sd->bl, sd->bl.id, 0, sd->bl.x, sd->bl.y, skill_id, skill_lv, 0, cast_time);
	else
		clif_skillcasting(&sd->bl, sd->bl.id, sd->bl.id, 0, 0, skill_id, skill_lv, 0, cast_time);

	return 0;
}

/*==========================================
* @displayskillunit by [Rytech]
* Debug command to view unit animations for skills.
*------------------------------------------*/
ACMD_FUNC(displayskillunit)
{
	uint16 unit_id;
	uint16 range = 0;
	uint16 skill_lv = 1;

	nullpo_retr(-1, sd);

	if (!message || !*message || sscanf(message, "%6hu %6hu %6hu", &unit_id, &skill_lv, &range) < 1)
	{
		clif_displaymessage(fd, msg_txt(sd, 826));// Usage: @displayskillunit <unit ID> {<skill level> <range>}
		return -1;
	}

	clif_skill_unit_test(&sd->bl, sd->bl.x, sd->bl.y, unit_id, range, skill_lv);

	return 0;
}

/*==========================================
 * @skilltree by [MouseJstr]
 * prints the skill tree for a player required to get to a skill
 *------------------------------------------*/
ACMD_FUNC(skilltree)
{
	map_session_data* pl_sd = nullptr;;
	uint16 skill_id;
	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if(!message || !*message || sscanf(message, "%6hu %23[^\n]", &skill_id, atcmd_player_name) != 2) {
		clif_displaymessage(fd, msg_txt(sd,1167)); // Usage: @skilltree <skill ID> <char name>
		return -1;
	}

	if ( (pl_sd = map_nick2sd(atcmd_player_name,true)) == nullptr )
	{
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}

	int c = pc_mapid2jobid( pc_calc_skilltree_normalize_job( pl_sd ), pl_sd->status.sex );

	sprintf(atcmd_output, msg_txt(sd,1168), job_name(c), pc_checkskill(pl_sd, NV_BASIC)); // Player is using %s skill tree (%d basic points).
	clif_displaymessage(fd, atcmd_output);

	auto entry = skill_tree_db.get_skill_data(c, skill_id);

	if (entry == nullptr) {
		clif_displaymessage(fd, msg_txt(sd,1169)); // The player cannot use that skill.
		return 0;
	}

	bool meets = true;

	for (const auto &it : entry->need) {
		if (pc_checkskill(sd, it.first) < it.second) {
			sprintf(atcmd_output, msg_txt(sd,1170), it.second, skill_get_desc(it.first)); // Player requires level %d of skill %s.
			clif_displaymessage(fd, atcmd_output);
			meets = false;
		}
	}

	if (meets) {
		clif_displaymessage(fd, msg_txt(sd,1171)); // The player meets all the requirements for that skill.
	}

	return 0;
}

// 將帶有伴侶名字的戒指交給此角色
void getring (map_session_data* sd)
{
	char flag = 0;
	t_itemid item_id;
	struct item item_tmp;
	item_id = (sd->status.sex) ? WEDDING_RING_M : WEDDING_RING_F;

	memset(&item_tmp, 0, sizeof(item_tmp));
	item_tmp.nameid = item_id;
	item_tmp.identify = 1;
	item_tmp.card[0] = CARD0_FORGE;
	item_tmp.card[2] = GetWord(sd->status.partner_id,0);
	item_tmp.card[3] = GetWord(sd->status.partner_id,1);

	if((flag = pc_additem(sd,&item_tmp,1,LOG_TYPE_COMMAND))) {
		clif_additem(sd,0,0,flag);
		map_addflooritem(&item_tmp,1,sd->bl.m,sd->bl.x,sd->bl.y,0,0,0,4,0);
	}
}

/*==========================================
 * @marry by [MouseJstr], fixed by Lupus
 * Marry two players
 *------------------------------------------*/
ACMD_FUNC(marry)
{
	map_session_data* pl_sd = nullptr;;

	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1172)); // Usage: @marry <char name>
		return -1;
	}

	if ((pl_sd = map_nick2sd(atcmd_player_name,false)) == nullptr) {
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}

	if (pc_marriage(sd, pl_sd)) {
		clif_displaymessage(fd, msg_txt(sd,1173)); // They are married... wish them well.
		clif_wedding_effect(&pl_sd->bl); //婚禮效果與音樂 [Lupus]
		if( pl_sd->bl.m != sd->bl.m )
			clif_wedding_effect(&sd->bl);
		getring(sd); // Auto-give named rings (Aru)
		getring(pl_sd);
		return 0;
	}

	clif_displaymessage(fd, msg_txt(sd,1174)); // The two cannot wed because one is either a baby or already married.
	return -1;
}

/*==========================================
 * @divorce by [MouseJstr], fixed by [Lupus]
 * divorce two players
 *------------------------------------------*/
ACMD_FUNC(divorce)
{
	nullpo_retr(-1, sd);

	if (!pc_divorce(sd)) {
		sprintf(atcmd_output, msg_txt(sd,1175), sd->status.name); // '%s' is not married.
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	sprintf(atcmd_output, msg_txt(sd,1176), sd->status.name); // '%s' and his/her partner are now divorced.
	clif_displaymessage(fd, atcmd_output);
	return 0;
}

/*==========================================
 * @changelook by [Celest]
 *------------------------------------------*/
ACMD_FUNC(changelook)
{
	int i, j = 0, k = 0;
	int pos[8] = { LOOK_HEAD_TOP,LOOK_HEAD_MID,LOOK_HEAD_BOTTOM,LOOK_WEAPON,LOOK_SHIELD,LOOK_SHOES,LOOK_ROBE, LOOK_BODY2 };

	if((i = sscanf(message, "%11d %11d", &j, &k)) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1177)); // Usage: @changelook {<position>} <view id>
		clif_displaymessage(fd, msg_txt(sd,1178)); // Position: 1-Top 2-Middle 3-Bottom 4-Weapon 5-Shield 6-Shoes 7-Robe 8-Body
		return -1;
	} else if ( i == 2 ) {
		if (j < 1 || j > 8)
			j = 1;
		j = pos[j - 1];
	} else if( i == 1 ) {	// 位置未定義, 使用 HEAD_TOP 作為預設值
		k = j;	// 交換
		j = LOOK_HEAD_TOP;
	}

	clif_changelook(&sd->bl,j,k);

	return 0;
}

/*==========================================
 * @autotrade by durf [Lupus] [Paradox924X]
 * Turns on/off Autotrade for a specific player
 *------------------------------------------*/
ACMD_FUNC(autotrade) {
	nullpo_retr(-1, sd);

	if( map_getmapflag(sd->bl.m, MF_AUTOTRADE) != battle_config.autotrade_mapflag ) {
		clif_displaymessage(fd, msg_txt(sd,1179)); // Autotrade is not allowed on this map.
		return -1;
	}

	if( pc_isdead(sd) ) {
		clif_displaymessage(fd, msg_txt(sd,1180)); // You cannot autotrade when dead.
		return -1;
	}

	if( !sd->state.vending && !sd->state.buyingstore ) { //檢查玩家是否正在擺攤或收購
		clif_displaymessage(fd, msg_txt(sd,549)); // "You should have a shop open to use @autotrade."
		return -1;
	}

	sd->state.autotrade = 1;

#ifdef Pandas_Struct_Autotrade_Extend
	if (sd->vender_id)
		sd->state.autotrade |= AUTOTRADE_VENDING;
	else if (sd->buyer_id)
		sd->state.autotrade |= AUTOTRADE_BUYINGSTORE;
#endif // Pandas_Struct_Autotrade_Extend

#ifdef Pandas_Struct_Map_Session_Data_Autotrade_Configure
	// 這裡需要立刻填充相關的備份資訊, 避免在完成指令下線後,
	// 伺服器沒還重啟的情況下, 角色就被 recall 導致朝向等資料無法恢復
	sd->pandas.at_dir = sd->ud.dir;
	sd->pandas.at_head_dir = sd->head_dir;
	sd->pandas.at_sit = pc_issit(sd);
#endif // Pandas_Struct_Map_Session_Data_Autotrade_Configure

#ifdef Pandas_Player_Suspend_System
	suspend_deactive(sd, false);
#endif // Pandas_Player_Suspend_System

	if (battle_config.autotrade_monsterignore)
		sd->state.block_action |= PCBLOCK_IMMUNE;

	if( sd->state.vending ){
		vending_update(*sd);
	}else if( sd->state.buyingstore ){
		buyingstore_update(*sd);
	}

	if( battle_config.at_timeout ) {
		int timeout = atoi(message);
		status_change_start(nullptr,&sd->bl, SC_AUTOTRADE, 10000, 0, 0, 0, 0, ((timeout > 0) ? min(timeout,battle_config.at_timeout) : battle_config.at_timeout) * 60000, SCSTART_NONE);
	}

	if (battle_config.at_logout_event)
		npc_script_event(sd, NPCE_LOGOUT); //Logout Event

	channel_pcquit(sd,0xF); //離開所有頻道
	clif_authfail_fd(sd->fd, 15);

	chrif_save(sd, CSAVE_AUTOTRADE);

	return 0;
}

/*==========================================
 * @changegm by durf (changed by Lupus)
 * Changes Master of your Guild to a specified guild member
 *------------------------------------------*/
ACMD_FUNC(changegm)
{
	map_session_data *pl_sd;
	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (sd->status.guild_id == 0 || sd->guild == nullptr || strcmp(sd->guild->guild.master,sd->status.name)) {
		clif_displaymessage(fd, msg_txt(sd,1181)); // You need to be a Guild Master to use this command.
		return -1;
	}

	if( map_getmapflag(sd->bl.m, MF_GUILDLOCK) || map_getmapflag(sd->bl.m, MF_GVG_CASTLE) ) {
		clif_displaymessage(fd, msg_txt(sd,1182)); // You cannot change guild leaders on this map.
		return -1;
	}

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1183)); // Usage: @changegm <guild_member_name>
		return -1;
	}

	if((pl_sd=map_nick2sd(atcmd_player_name,false)) == nullptr || pl_sd->status.guild_id != sd->status.guild_id) {
		clif_displaymessage(fd, msg_txt(sd,1184)); // Target character must be online and be a guild member.
		return -1;
	}

	if( !battle_config.guild_leaderchange_woe && is_agit_start() ){
#if PACKETVER >= 20151001
		clif_msg(sd, GUILD_MASTER_WOE);
#else
		clif_displaymessage(fd, msg_txt(sd,1513)); // Currently in WoE hours, unable to delegate Guild leader
#endif
		return -1;
	}

	if( battle_config.guild_leaderchange_delay && DIFF_TICK(time(nullptr),sd->guild->guild.last_leader_change) < battle_config.guild_leaderchange_delay ){
#if PACKETVER >= 20151001
		clif_msg(sd, GUILD_MASTER_DELAY);
#else
		clif_displaymessage(fd, msg_txt(sd,1514)); // You have to wait for a while before delegating a new Guild leader
#endif
		return -1;
	}

	guild_gm_change(sd->status.guild_id, pl_sd->status.char_id);
	return 0;
}

/*==========================================
 * @changeleader by Skotlex
 * Changes the leader of a party.
 *------------------------------------------*/
ACMD_FUNC(changeleader)
{
	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1185)); // Usage: @changeleader <party_member_name>
		return -1;
	}

	party_changeleader(sd, map_nick2sd(atcmd_player_name,false),nullptr);
	return 0;
}

/*==========================================
 * @partyoption by Skotlex
 * Used to change the item share setting of a party.
 *------------------------------------------*/
ACMD_FUNC(partyoption)
{
	struct party_data *p;
	int mi, option;
	char w1[16], w2[16];
	nullpo_retr(-1, sd);

	if (sd->status.party_id == 0 || (p = party_search(sd->status.party_id)) == nullptr)
	{
		clif_displaymessage(fd, msg_txt(sd,282)); // You need to be a party leader to use this command.
		return -1;
	}

	ARR_FIND( 0, MAX_PARTY, mi, p->data[mi].sd == sd );
	if (mi == MAX_PARTY)
		return -1; //Shouldn't happen

	if (!p->party.member[mi].leader)
	{
		clif_displaymessage(fd, msg_txt(sd,282)); // You need to be a party leader to use this command.
		return -1;
	}

	if(!message || !*message || sscanf(message, "%15s %15s", w1, w2) < 2)
	{
		clif_displaymessage(fd, msg_txt(sd,1186)); // Usage: @partyoption <pickup share: yes/no> <item distribution: yes/no>
		return -1;
	}

	option = (config_switch(w1)?1:0)|(config_switch(w2)?2:0);

	//變更道具分配類型。
	if (option != p->party.item)
		party_changeoption(sd, p->party.exp, option);
	else
		clif_displaymessage(fd, msg_txt(sd,286)); // There's been no change in the setting.

	return 0;
}

/*==========================================
 * @autoloot by Upa-Kun
 * Turns on/off AutoLoot for a specific player
 *------------------------------------------*/
ACMD_FUNC(autoloot)
{
	int rate;
	nullpo_retr(-1, sd);
	// autoloot 指令未帶數值
	if(!message || !*message)
	{
		if (sd->state.autoloot)
			rate = 0;
		else
			rate = 10000;
	} else {
		double drate;
		drate = atof(message);
		rate = (int)(drate*100);
	}
	if (rate < 0) rate = 0;
	if (rate > 10000) rate = 10000;

	sd->state.autoloot = rate;
	if (sd->state.autoloot) {
		snprintf(atcmd_output, sizeof atcmd_output, msg_txt(sd,1187),((double)sd->state.autoloot)/100.); // Autolooting items with drop rates of %0.02f%% and below.
		clif_displaymessage(fd, atcmd_output);
	}else
		clif_displaymessage(fd, msg_txt(sd,1188)); // Autoloot is now off.

	return 0;
}

/*==========================================
 * @alootid
 *------------------------------------------*/
ACMD_FUNC(autolootitem)
{
	std::shared_ptr<item_data> item_data;
	int i;
	int action = 3; // 1=add, 2=remove, 3=help+list (default), 4=reset

	nullpo_retr(-1, sd);

	if (message && *message) {
		if (message[0] == '+') {
			message++;
			action = 1;
		}
		else if (message[0] == '-') {
			message++;
			action = 2;
		}
		else if (!strcmp(message,"reset"))
			action = 4;
	}

	if (action < 3) // 新增或移除
	{
		item_data = item_db.find( strtoul( message, nullptr, 10 ) );

		if( item_data == nullptr ){
			item_data = item_db.searchname( message );
		}

		if( item_data == nullptr ){
			// 在資料庫中找不到符合 Id 或名稱的道具
			clif_displaymessage(fd, msg_txt(sd,1189)); // Item not found.
			return -1;
		}
	}

	switch(action) {
	case 1:
		ARR_FIND(0, AUTOLOOTITEM_SIZE, i, sd->state.autolootid[i] == item_data->nameid);
		if (i != AUTOLOOTITEM_SIZE) {
			clif_displaymessage(fd, msg_txt(sd,1190)); // You're already autolooting this item.
			return -1;
		}
		ARR_FIND(0, AUTOLOOTITEM_SIZE, i, sd->state.autolootid[i] == 0);
		if (i == AUTOLOOTITEM_SIZE) {
			clif_displaymessage(fd, msg_txt(sd,1191)); // Your autolootitem list is full. Remove some items first with @autolootid -<item name or ID>.
			return -1;
		}
		sd->state.autolootid[i] = item_data->nameid; // Autoloot Activated
		sprintf(atcmd_output, msg_txt(sd,1192), item_data->name.c_str(), item_db.create_item_link( item_data ).c_str(), item_data->nameid); // Autolooting item: '%s'/'%s' {%u}
		clif_displaymessage(fd, atcmd_output);
		sd->state.autolooting = 1;
		break;
	case 2:
		ARR_FIND(0, AUTOLOOTITEM_SIZE, i, sd->state.autolootid[i] == item_data->nameid);
		if (i == AUTOLOOTITEM_SIZE) {
			clif_displaymessage(fd, msg_txt(sd,1193)); // You're currently not autolooting this item.
			return -1;
		}
		sd->state.autolootid[i] = 0;
		sprintf(atcmd_output, msg_txt(sd,1194), item_data->name.c_str(), item_db.create_item_link( item_data ).c_str(), item_data->nameid); // Removed item: '%s'/'%s' {%u} from your autolootitem list.
		clif_displaymessage(fd, atcmd_output);
		ARR_FIND(0, AUTOLOOTITEM_SIZE, i, sd->state.autolootid[i] != 0);
		if (i == AUTOLOOTITEM_SIZE) {
			sd->state.autolooting = 0;
		}
		break;
	case 3:
		sprintf(atcmd_output, msg_txt(sd,1195), AUTOLOOTITEM_SIZE); // You can have %d items on your autolootitem list.
		clif_displaymessage(fd, atcmd_output);
		clif_displaymessage(fd, msg_txt(sd,1196)); // To add an item to the list, use "@alootid +<item name or ID>". To remove an item, use "@alootid -<item name or ID>".
		clif_displaymessage(fd, msg_txt(sd,1197)); // "@alootid reset" will clear your autolootitem list.
		ARR_FIND(0, AUTOLOOTITEM_SIZE, i, sd->state.autolootid[i] != 0);
		if (i == AUTOLOOTITEM_SIZE) {
			clif_displaymessage(fd, msg_txt(sd,1198)); // Your autolootitem list is empty.
		} else {
			clif_displaymessage(fd, msg_txt(sd,1199)); // Items on your autolootitem list:
			for(i = 0; i < AUTOLOOTITEM_SIZE; i++)
			{
				if (sd->state.autolootid[i] == 0)
					continue;
				item_data = item_db.find( sd->state.autolootid[i] );

				if( item_data == nullptr ){
					ShowDebug("Non-existant item %d on autolootitem list (account_id: %d, char_id: %d)", sd->state.autolootid[i], sd->status.account_id, sd->status.char_id);
					continue;
				}

				sprintf(atcmd_output, "'%s'/'%s' {%u}", item_data->name.c_str(), item_db.create_item_link( item_data ).c_str(), item_data->nameid);
				clif_displaymessage(fd, atcmd_output);
			}
		}
		break;
	case 4:
		memset(sd->state.autolootid, 0, sizeof(sd->state.autolootid));
		clif_displaymessage(fd, msg_txt(sd,1200)); // Your autolootitem list has been reset.
		sd->state.autolooting = 0;
		break;
	}
	return 0;
}

/*==========================================
 * @autoloottype
 * Flags:
 * 1:   IT_HEALING,  2:   IT_UNKNOWN,  4:    IT_USABLE, 8:    IT_ETC,
 * 16:  IT_ARMOR,    32:  IT_WEAPON,   64:   IT_CARD,   128:  IT_PETEGG,
 * 256: IT_PETARMOR, 512: IT_UNKNOWN2, 1024: IT_AMMO,   2048: IT_DELAYCONSUME
 * 262144: IT_CASH
 *------------------------------------------
 * Credits:
 *    chriser
 *    Aleos
 *------------------------------------------*/
ACMD_FUNC(autoloottype)
{
	uint8 action = 3; // 1=add, 2=remove, 3=help+list (default), 4=reset
	enum item_types type= IT_UNKNOWN;
	int ITEM_MAX = 7677; // bitmask sum of types 0,2,3,4,5,6,7,8,10,11,12

	nullpo_retr(-1, sd);

	if (message && *message) {
		if (message[0] == '+') {
			message++;
			action = 1;
		}
		else if (message[0] == '-') {
			message++;
			action = 2;
		}
		else if (!strcmp(message,"reset"))
			action = 4;
	}

	if (action < 3) { // 新增或移除
		if ((strncmp(message, "healing", 3) == 0) || (strcmp(message, "0") == 0))
			type = IT_HEALING;
		else if ((strncmp(message, "usable", 3) == 0) || (atoi(message) == 2))
			type = IT_USABLE;
		else if ((strncmp(message, "etc", 3) == 0) || (atoi(message) == 3))
			type = IT_ETC;
		else if ((strncmp(message, "armor", 3) == 0) || (atoi(message) == 4))
			type = IT_ARMOR;
		else if ((strncmp(message, "weapon", 3) == 0) || (atoi(message) == 5))
			type = IT_WEAPON;
		else if ((strncmp(message, "card", 3) == 0) || (atoi(message) == 6))
			type = IT_CARD;
		else if ((strncmp(message, "petegg", 4) == 0) || (atoi(message) == 7))
			type = IT_PETEGG;
		else if ((strncmp(message, "petarmor", 4) == 0) || (atoi(message) == 8))
			type = IT_PETARMOR;
		else if ((strncmp(message, "ammo", 3) == 0) || (atoi(message) == 10))
			type = IT_AMMO;
		else if ((strncmp(message, "delayconsume", 5) == 0) || (atoi(message) == 11))
			type = IT_DELAYCONSUME;
		else if ((strncmp(message, "shadowgear", 6) == 0) || (atoi(message) == 12))
			type = IT_SHADOWGEAR;
		else {
			clif_displaymessage(fd, msg_txt(sd,1480)); // Item type not found.
			return -1;
		}
	}

	switch (action) {
		case 1:
			if (sd->state.autoloottype&(1<<type)) {
				clif_displaymessage(fd, msg_txt(sd,1481)); // You're already autolooting this item type.
				return 0; // 已設定視為成功，避免腳本 atcommand 報錯
			}
			if (sd->state.autoloottype == ITEM_MAX) {
				clif_displaymessage(fd, msg_txt(sd,1482)); // Your autoloottype list has all item types. You can remove some items with @autoloottype -<type name or ID>.
				return -1;
			}
			sd->state.autoloottype |= (1<<type); // Stores the type
			sprintf(atcmd_output, msg_txt(sd,1483), itemdb_typename(type), type); // Autolooting item type: '%s' {%u}
			clif_displaymessage(fd, atcmd_output);
			break;
		case 2:
			if (!(sd->state.autoloottype&(1<<type))) {
				clif_displaymessage(fd, msg_txt(sd,1484)); // You're currently not autolooting this item type.
				return 0; // 未設定視為成功，避免腳本 atcommand 報錯
			}
			sd->state.autoloottype &= ~(1<<type);
			sprintf(atcmd_output, msg_txt(sd,1485), itemdb_typename(type), type); // Removed item type: '%s' {%u} from your autoloottype list.
			clif_displaymessage(fd, atcmd_output);
			break;
		case 3:
			clif_displaymessage(fd, msg_txt(sd,1486)); // To add an item type to the list, use "@aloottype +<type name or ID>". To remove an item type, use "@aloottype -<type name or ID>".
			clif_displaymessage(fd, msg_txt(sd,1487)); // Type List: healing = 0, usable = 2, etc = 3, armor = 4, weapon = 5, card = 6, petegg = 7, petarmor = 8, ammo = 10
			clif_displaymessage(fd, msg_txt(sd,1488)); // "@aloottype reset" will clear your autoloottype list.
			if (sd->state.autoloottype == 0)
				clif_displaymessage(fd, msg_txt(sd,1489)); // Your autoloottype list is empty.
			else {
				uint8 i = 0;
				clif_displaymessage(fd, msg_txt(sd,1490)); // Item types on your autoloottype list:
				while (i < IT_MAX) {
					if (sd->state.autoloottype&(1<<i)) {
						sprintf(atcmd_output, "  '%s' {%d}", itemdb_typename(static_cast<item_types>(i)), i);
						clif_displaymessage(fd, atcmd_output);
					}
					i++;
				}
			}
			break;
		case 4:
			sd->state.autoloottype = 0;
			clif_displaymessage(fd, msg_txt(sd,1491)); // Your autoloottype list has been reset.
			break;
	}
	return 0;
}

/*==========================================
 * It is made to rain.
 * No longer available, keeping here just in case it's back someday. [Ind]
 *------------------------------------------*/
//ACMD_FUNC(rain)
//{
//	nullpo_retr(-1, sd);
//	if (map_getmapflag(sd->bl.m, MF_RAIN)) {
//		map_setmapflag(sd->bl.m, MF_RAIN, false);
//		clif_weather(sd->bl.m);
//		clif_displaymessage(fd, msg_txt(sd,1201)); // The rain has stopped.
//	} else {
//		map_setmapflag(sd->bl.m, MF_RAIN, true);
//		clif_weather(sd->bl.m);
//		clif_displaymessage(fd, msg_txt(sd,1202)); // It has started to rain.
//	}
//	return 0;
//}

/*==========================================
 * It is made to snow.
 *------------------------------------------*/
ACMD_FUNC(snow)
{
	nullpo_retr(-1, sd);
	if (map_getmapflag(sd->bl.m, MF_SNOW)) {
		map_setmapflag(sd->bl.m, MF_SNOW, false);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1203)); // Snow has stopped falling.
	} else {
		map_setmapflag(sd->bl.m, MF_SNOW, true);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1204)); // It has started to snow.
	}

	return 0;
}

/*==========================================
 * Cherry tree snowstorm is made to fall. (Sakura)
 *------------------------------------------*/
ACMD_FUNC(sakura)
{
	nullpo_retr(-1, sd);
	if (map_getmapflag(sd->bl.m, MF_SAKURA)) {
		map_setmapflag(sd->bl.m, MF_SAKURA, false);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1205)); // Cherry tree leaves no longer fall.
	} else {
		map_setmapflag(sd->bl.m, MF_SAKURA, true);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1206)); // Cherry tree leaves have begun to fall.
	}
	return 0;
}

/*==========================================
 * Clouds appear.
 *------------------------------------------*/
ACMD_FUNC(clouds)
{
	nullpo_retr(-1, sd);
	if (map_getmapflag(sd->bl.m, MF_CLOUDS)) {
		map_setmapflag(sd->bl.m, MF_CLOUDS, false);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1207)); // The clouds has disappear.
	} else {
		map_setmapflag(sd->bl.m, MF_CLOUDS, true);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1208)); // Clouds appear.
	}

	return 0;
}

/*==========================================
 * Different type of clouds using effect 516
 *------------------------------------------*/
ACMD_FUNC(clouds2)
{
	nullpo_retr(-1, sd);
	if (map_getmapflag(sd->bl.m, MF_CLOUDS2)) {
		map_setmapflag(sd->bl.m, MF_CLOUDS2, false);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1209)); // The alternative clouds disappear.
	} else {
		map_setmapflag(sd->bl.m, MF_CLOUDS2, true);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1210)); // Alternative clouds appear.
	}

	return 0;
}

/*==========================================
 * Fog hangs over.
 *------------------------------------------*/
ACMD_FUNC(fog)
{
	nullpo_retr(-1, sd);
	if (map_getmapflag(sd->bl.m, MF_FOG)) {
		map_setmapflag(sd->bl.m, MF_FOG, false);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1211)); // The fog has gone.
	} else {
		map_setmapflag(sd->bl.m, MF_FOG, true);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1212)); // Fog hangs over.
	}
		return 0;
}

/*==========================================
 * Fallen leaves fall.
 *------------------------------------------*/
ACMD_FUNC(leaves)
{
	nullpo_retr(-1, sd);
	if (map_getmapflag(sd->bl.m, MF_LEAVES)) {
		map_setmapflag(sd->bl.m, MF_LEAVES, false);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1213)); // 落葉不再飄落。
	} else {
		map_setmapflag(sd->bl.m, MF_LEAVES, true);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1214)); // 落葉開始飄落。
	}

	return 0;
}

/*==========================================
 * 煙火出現。
 *------------------------------------------*/
ACMD_FUNC(fireworks)
{
	nullpo_retr(-1, sd);
	if (map_getmapflag(sd->bl.m, MF_FIREWORKS)) {
		map_setmapflag(sd->bl.m, MF_FIREWORKS, false);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1215)); // 煙火已結束。
	} else {
		map_setmapflag(sd->bl.m, MF_FIREWORKS, true);
		clif_weather(sd->bl.m);
		clif_displaymessage(fd, msg_txt(sd,1216)); // 煙火已發射。
	}

	return 0;
}

/*==========================================
 * 清除天氣效果 by Dexity
 *------------------------------------------*/
ACMD_FUNC(clearweather)
{
	nullpo_retr(-1, sd);

	//map_setmapflag(sd->bl.m, MF_RAIN, false); // 不再可用，保留在此以防將來恢復。 [Ind]
	map_setmapflag(sd->bl.m, MF_SNOW, false);
	map_setmapflag(sd->bl.m, MF_SAKURA, false);
	map_setmapflag(sd->bl.m, MF_CLOUDS, false);
	map_setmapflag(sd->bl.m, MF_CLOUDS2, false);
	map_setmapflag(sd->bl.m, MF_FOG, false);
	map_setmapflag(sd->bl.m, MF_FIREWORKS, false);
	map_setmapflag(sd->bl.m, MF_LEAVES, false);
	clif_weather(sd->bl.m);
	clif_displaymessage(fd, msg_txt(sd,291)); // 天氣效果將在傳送/重新整理時消除

	return 0;
}

/*===============================================================
 * 音效指令 - 為周圍所有人播放音效！ [Codemaster]
 *---------------------------------------------------------------*/
ACMD_FUNC(sound)
{
	char sound_file[100];

	memset(sound_file, '\0', sizeof(sound_file));

		if(!message || !*message || sscanf(message, "%99[^\n]", sound_file) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1217)); // 請輸入音效檔案名稱（用法: @sound <檔案名稱>）。
		return -1;
	}

	if(strstr(sound_file, ".wav") == nullptr)
		strcat(sound_file, ".wav");

	clif_soundeffect( sd->bl, sound_file, 0, AREA );

	return 0;
}

/*==========================================
 * 	魔物搜尋
 *------------------------------------------*/
ACMD_FUNC(mobsearch)
{
	nullpo_retr(-1, sd);

	char mob_name[100]={0};
	if (!message || !*message || sscanf(message, "%99[^\n]", mob_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1218)); // 請輸入魔物名稱（用法: @mobsearch <魔物名稱>）。
		return -1;
	}

	int mob_id = strtol(mob_name, nullptr, 10);

	if (mob_id == 0)
		 mob_id = mobdb_searchname(mob_name);

	std::shared_ptr<s_mob_db> mob = mob_db.find(mob_id);

	if (mob == nullptr || mobdb_checkid(mob_id) == 0) {
		snprintf(atcmd_output, sizeof atcmd_output, msg_txt(sd,1219),mob_name); // 無效的魔物 ID %s！
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	strcpy(mob_name, mob->jname.c_str());	// --日文名稱--
//	strcpy(mob_name, mob->name.c_str());	// --英文名稱--

	snprintf(atcmd_output, sizeof atcmd_output, msg_txt(sd,1220), mob_name, mapindex_id2name(sd->mapindex)); // 魔物搜尋... %s %s
	clif_displaymessage(fd, atcmd_output);

	s_mapiterator* it = mapit_geteachmob();
	int number = 0;
	for(;;)
	{
		TBL_MOB* md = (TBL_MOB*)mapit_next(it);
		if( md == nullptr )
			break;// 沒有更多魔物

		if( md->bl.m != sd->bl.m )
			continue;
		if( md->mob_id != mob_id )
			continue;

		++number;
		if( md->spawn_timer == INVALID_TIMER )
			snprintf(atcmd_output, sizeof(atcmd_output), "%2d[%3d:%3d] %s", number, md->bl.x, md->bl.y, md->name);
		else
			snprintf(atcmd_output, sizeof(atcmd_output), "%2d[%s] %s", number, "dead", md->name);
		clif_displaymessage(fd, atcmd_output);
	}
	mapit_free(it);

	return 0;
}

/*==========================================
 * @cleanmap - 清除地面上的物品
 * @cleanarea - 清除指定區域內地面上的物品
 *------------------------------------------*/
static int atcommand_cleanfloor_sub(struct block_list *bl, va_list ap)
{
	nullpo_ret(bl);
	map_clearflooritem(bl);

	return 0;
}

ACMD_FUNC(cleanmap)
{
	map_foreachinmap(atcommand_cleanfloor_sub, sd->bl.m, BL_ITEM);
	clif_displaymessage(fd, msg_txt(sd,1221)); // 所有掉落的物品已清除。
	return 0;
}

ACMD_FUNC(cleanarea)
{
	short x0 = 0, y0 = 0, x1 = 0, y1 = 0;

	if (!message || !*message || sscanf(message, "%6hd %6hd %6hd %6hd", &x0, &y0, &x1, &y1) < 1) {
		map_foreachinallarea(atcommand_cleanfloor_sub, sd->bl.m, sd->bl.x - (AREA_SIZE * 2), sd->bl.y - (AREA_SIZE * 2), sd->bl.x + (AREA_SIZE * 2), sd->bl.y + (AREA_SIZE * 2), BL_ITEM);
	}
	else if (sscanf(message, "%6hd %6hd %6hd %6hd", &x0, &y0, &x1, &y1) == 1) {
		map_foreachinallarea(atcommand_cleanfloor_sub, sd->bl.m, sd->bl.x - x0, sd->bl.y - x0, sd->bl.x + x0, sd->bl.y + x0, BL_ITEM);
	}
	else if (sscanf(message, "%6hd %6hd %6hd %6hd", &x0, &y0, &x1, &y1) == 4) {
		map_foreachinallarea(atcommand_cleanfloor_sub, sd->bl.m, x0, y0, x1, y1, BL_ITEM);
	}

	clif_displaymessage(fd, msg_txt(sd,1221)); // 所有掉落的物品已清除。
	return 0;
}

/*==========================================
 * 讓 NPC/寵物說話
 * @npctalkc [SnakeDrak]
 *------------------------------------------*/
ACMD_FUNC(npctalk)
{
	char name[NPC_NAME_LENGTH],mes[100],temp[CHAT_SIZE_MAX];
	struct npc_data *nd;
	bool ifcolor=(*(command + 8) != 'c' && *(command + 8) != 'C')?0:1;
	unsigned long color=0;

	if (sd->sc.cant.chat || (sd->state.block_action & PCBLOCK_CHAT))
		return -1; //被禁言時不能「聊天」。

	if(!ifcolor) {
		if (!message || !*message || sscanf(message, "%49[^,], %99[^\n]", name, mes) < 2) {
			clif_displaymessage(fd, msg_txt(sd,1222)); // 請輸入正確的參數（用法: @npctalk <NPC名稱>, <訊息>）。
			return -1;
		}
	}
	else {
		if (!message || !*message || sscanf(message, "%16lx %23[^,], %99[^\n]", &color, name, mes) < 3) {
			clif_displaymessage(fd, msg_txt(sd,1223)); // 請輸入正確的參數（用法: @npctalkc <顏色> <NPC名稱>, <訊息>）。
			return -1;
		}
	}

	if (!(nd = npc_name2id(name))) {
		clif_displaymessage(fd, msg_txt(sd,111)); // 此 NPC 不存在
		return -1;
	}

	strtok(name, "#"); // 如果存在多餘的名稱識別碼則丟棄
	snprintf(temp, sizeof(temp), "%s : %s", name, mes);

	if(ifcolor) clif_messagecolor(&nd->bl,color,temp,true,AREA_CHAT_WOC);
	else clif_disp_overhead(&nd->bl, temp);

	return 0;
}

ACMD_FUNC(pettalk)
{
	char mes[100],temp[CHAT_SIZE_MAX];
	struct pet_data *pd;

	nullpo_retr(-1, sd);

	if ( battle_config.min_chat_delay ) {
		if( DIFF_TICK(sd->cantalk_tick, gettick()) > 0 )
			return 0;
		sd->cantalk_tick = gettick() + battle_config.min_chat_delay;
	}

	if(!sd->status.pet_id || !(pd=sd->pd))
	{
		clif_displaymessage(fd, msg_txt(sd,184)); // 抱歉，你沒有寵物。
		return -1;
	}

	if (sd->sc.cant.chat || (sd->state.block_action & PCBLOCK_CHAT))
		return -1; //被禁言時不能「聊天」。

	if (!message || !*message || sscanf(message, "%99[^\n]", mes) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1224)); // 請輸入訊息（用法: @pettalk <訊息>）。
		return -1;
	}

	if (message[0] == '/')
	{// 寵物表情處理
		const char* emo[] = {
			"/!", "/?", "/ho", "/lv", "/swt", "/ic", "/an", "/ag", "/$", "/...",
			"/scissors", "/rock", "/paper", "/korea", "/lv2", "/thx", "/wah", "/sry", "/heh", "/swt2",
			"/hmm", "/no1", "/??", "/omg", "/O", "/X", "/hlp", "/go", "/sob", "/gg",
			"/kis", "/kis2", "/pif", "/ok", "-?-", "/indonesia", "/bzz", "/rice", "/awsm", "/meh",
			"/shy", "/pat", "/mp", "/slur", "/com", "/yawn", "/grat", "/hp", "/philippines", "/malaysia",
			"/singapore", "/brazil", "/fsh", "/spin", "/sigh", "/dum", "/crwd", "/desp", "/dice", "-dice2",
			"-dice3", "-dice4", "-dice5", "-dice6", "/india", "/love", "/russia", "-?-", "/mobile", "/mail",
			"/chinese", "/antenna1", "/antenna2", "/antenna3", "/hum", "/abs", "/oops", "/spit", "/ene", "/panic",
			"/whisp"
		};
		int i;
		ARR_FIND( 0, ARRAYLENGTH(emo), i, stricmp(message, emo[i]) == 0 );
		if( i == ET_DICE1 ) i = rnd_value<int>(ET_DICE1, ET_DICE6); // 隨機化 /dice
		if( i < ARRAYLENGTH(emo) )
		{
			if (sd->emotionlasttime + 1 >= time(nullptr)) { // 每秒不超過一次
					sd->emotionlasttime = time(nullptr);
					return 0;
			}
			sd->emotionlasttime = time(nullptr);

			clif_emotion(&pd->bl, i);
			return 0;
		}
	}

	snprintf(temp, sizeof temp ,"%s : %s", pd->pet.name, mes);
	clif_disp_overhead(&pd->bl, temp);

	return 0;
}

/// @users - 顯示每個地圖上的玩家數量（及百分比）
/// #users 則顯示在目標玩家而非自己身上
ACMD_FUNC(users)
{
	char buf[CHAT_SIZE_MAX];
	int i;
	int users[MAX_MAPINDEX];
	int users_all;
	struct s_mapiterator* iter;

	memset(users, 0, sizeof(users));
	users_all = 0;

	// 計算每個地圖上的使用者數量
	iter = mapit_getallusers();
	for(;;)
	{
		map_session_data* sd2 = (map_session_data*)mapit_next(iter);
		if( sd2 == nullptr )
			break;// 沒有更多使用者

		if( sd2->mapindex >= MAX_MAPINDEX )
			continue;// 無效的地圖索引

		if( users[sd2->mapindex] < INT_MAX ) ++users[sd2->mapindex];
		if( users_all < INT_MAX ) ++users_all;
	}
	mapit_free(iter);

	// 顯示每個地圖的結果
	for( i = 0; i < MAX_MAPINDEX; ++i )
	{
		if( users[i] == 0 )
			continue;// 空的

		safesnprintf(buf, sizeof(buf), "%s: %d (%.2f%%)", mapindex_id2name(i), users[i], (float)(100.0f*users[i]/users_all));
		clif_displaymessage(sd->fd, buf);
	}

	// 顯示總數
	safesnprintf(buf, sizeof(buf), "all: %d", users_all);
	clif_displaymessage(sd->fd, buf);

	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(reset)
{
	pc_resetstate(sd);
	pc_resetskill(sd,1);
	sprintf(atcmd_output, msg_txt(sd,208), sd->status.name); // '%s' 的技能和屬性點已重置！
	clif_displaymessage(fd, atcmd_output);
	return 0;
}

/*==========================================
 *
 *------------------------------------------*/
ACMD_FUNC(summon)
{
	char name[NAME_LENGTH];
	int mob_id = 0;
	int duration = 0;
	struct mob_data *md;
	t_tick tick=gettick();

	nullpo_retr(-1, sd);

	if (!message || !*message || sscanf(message, "%23s %11d", name, &duration) < 1)
	{
		clif_displaymessage(fd, msg_txt(sd,1225)); // 請輸入魔物名稱（用法: @summon <魔物名稱> {持續時間}）。
		return -1;
	}

	if (duration < 1)
		duration =1;
	else if (duration > 60)
		duration =60;

	if ((mob_id = atoi(name)) == 0)
		mob_id = mobdb_searchname(name);
	if(mob_id == 0 || mobdb_checkid(mob_id) == 0)
	{
		clif_displaymessage(fd, msg_txt(sd,40));	// 無效的魔物 ID 或名稱。
		return -1;
	}

	md = mob_once_spawn_sub(&sd->bl, sd->bl.m, -1, -1, "--ja--", mob_id, "", SZ_SMALL, AI_NONE);

	if(!md)
		return -1;

	md->master_id=sd->bl.id;
	md->special_state.ai=AI_ATTACK;
	md->deletetimer=add_timer(tick+(duration*60000),mob_timer_delete,md->bl.id,0);
	clif_specialeffect(&md->bl,EF_ENTRY2,AREA);
	mob_spawn(md);
	sc_start4(nullptr,&md->bl, SC_MODECHANGE, 100, 1, 0, MD_AGGRESSIVE, 0, 60000);
	clif_skill_poseffect(&sd->bl,AM_CALLHOMUN,1,md->bl.x,md->bl.y,tick);
	clif_displaymessage(fd, msg_txt(sd,39));	// 所有魔物已召喚！

	return 0;
}

/*==========================================
 * @adjgroup
 * 暫時將玩家移動到另一個群組
 * 在測試期間很有用，允許玩家在短時間內使用 GM 指令
 *------------------------------------------*/
ACMD_FUNC(adjgroup)
{
	int new_group = 0;
	nullpo_retr(-1, sd);

	if (!message || !*message || sscanf(message, "%11d", &new_group) != 1) {
		clif_displaymessage(fd, msg_txt(sd,1226)); // 用法: @adjgroup <群組ID>
		return -1;
	}

	if (!player_group_db.exists(new_group)) {
		clif_displaymessage(fd, msg_txt(sd,1227)); // 指定的群組不存在。
		return -1;
	}

	sd->group_id = new_group;
	pc_group_pc_load(sd);/* 更新快取 */
	clif_displaymessage(fd, msg_txt(sd,1228)); // 群組變更成功。
	clif_displaymessage(sd->fd, msg_txt(sd,1229)); // 你的群組已變更。
	return 0;
}

/*==========================================
 * @trade by [MouseJstr]
 * 與遠端玩家開啟交易視窗
 *------------------------------------------*/
ACMD_FUNC(trade)
{
    map_session_data* pl_sd = nullptr;;
	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1230)); // 請輸入玩家名稱（用法: @trade <角色名稱>）。
		return -1;
	}

	if ( (pl_sd = map_nick2sd(atcmd_player_name,true)) == nullptr )
	{
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到該角色。
		return -1;
	}

	trade_traderequest(sd, pl_sd);
	return 0;
}

/*==========================================
 * @setbattleflag by [MouseJstr]
 * 不需重新啟動即可設定 battle_config 旗標
 *------------------------------------------*/
ACMD_FUNC(setbattleflag)
{
	char flag[128], value[128];
	int reload = 0;
	nullpo_retr(-1, sd);

	if (!message || !*message || sscanf(message, "%127s %127s %11d", flag, value, &reload) < 2) {
        	clif_displaymessage(fd, msg_txt(sd,1231)); // 用法: @setbattleflag <旗標> <值> {<重新載入>}
        	return -1;
    	}

	if (battle_set_value(flag, value) == 0)
	{
		clif_displaymessage(fd, msg_txt(sd,1232)); // 未知的 battle_config 旗標。
		return -1;
	}

	clif_displaymessage(fd, msg_txt(sd,1233)); // 已依照要求設定 battle_config。

	if (reload)
		mob_reload();

	return 0;
}

/*==========================================
 * @unmute [Valaris]
 *------------------------------------------*/
ACMD_FUNC(unmute)
{
	map_session_data* pl_sd = nullptr;;
	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1234)); // 請輸入玩家名稱（用法: @unmute <角色名稱>）。
		return -1;
	}

	if ( (pl_sd = map_nick2sd(atcmd_player_name,false)) == nullptr )
	{
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到該角色。
		return -1;
	}

	if(!pl_sd->sc.getSCE(SC_NOCHAT)) {
		clif_displaymessage(sd->fd,msg_txt(sd,1235)); // 該玩家未被禁言。
		return -1;
	}

	pl_sd->status.manner = 0;
	status_change_end(&pl_sd->bl, SC_NOCHAT);
	clif_displaymessage(sd->fd,msg_txt(sd,1236)); // 該玩家已解除禁言。

	return 0;
}

/*==========================================
 * @uptime by MC Cameri
 *------------------------------------------*/
ACMD_FUNC(uptime)
{
	unsigned long seconds = 0, day = 24*60*60, hour = 60*60,
		minute = 60, days = 0, hours = 0, minutes = 0;
	nullpo_retr(-1, sd);

	seconds = get_uptime();
	days = seconds/day;
	seconds -= (seconds/day>0)?(seconds/day)*day:0;
	hours = seconds/hour;
	seconds -= (seconds/hour>0)?(seconds/hour)*hour:0;
	minutes = seconds/minute;
	seconds -= (seconds/minute>0)?(seconds/minute)*minute:0;

	snprintf(atcmd_output, sizeof(atcmd_output), msg_txt(sd,245), days, hours, minutes, seconds); // 伺服器運行時間: %ld 天, %ld 小時, %ld 分鐘, %ld 秒。
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

/*==========================================
 * @changesex
 * => 變更帳號性別。從男性切換為女性或反之
 *------------------------------------------*/
ACMD_FUNC(changesex)
{
	int i;

	nullpo_retr(-1, sd);

	pc_resetskill(sd,4);
	// 為避免裝備和無效性別造成問題，裝備會被卸下。
	for (i = 0; i < EQI_MAX; i++) {
		if (sd->equip_index[i] >= 0)
			pc_unequipitem(sd, sd->equip_index[i], 3);
	}

	chrif_changesex(sd, true);
	return 0;
}

/*==========================================
 * @changecharsex
 * => 變更角色性別。從男性切換為女性或反之。
 *------------------------------------------*/
ACMD_FUNC(changecharsex)
{
	int i;

	nullpo_retr(-1, sd);

	pc_resetskill(sd,4);
	// 為避免裝備和無效性別造成問題，裝備會被卸下。
	for (i = 0; i < EQI_MAX; i++) {
		if (sd->equip_index[i] >= 0)
			pc_unequipitem(sd, sd->equip_index[i], 3);
	}

	chrif_changesex(sd, false);
	return 0;
}

/*================================================
 * @mute - 在設定的時間內禁言玩家
 *------------------------------------------------*/
ACMD_FUNC(mute)
{
	map_session_data* pl_sd = nullptr;;
	int manner;
	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%11d %23[^\n]", &manner, atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1237)); // 用法: @mute <時間> <角色名稱>
		return -1;
	}

	if ( (pl_sd = map_nick2sd(atcmd_player_name,false)) == nullptr )
	{
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到該角色。
		return -1;
	}

	if ( pc_get_group_level(sd) < pc_get_group_level(pl_sd) )
	{
		clif_displaymessage(fd, msg_txt(sd,81)); // 你的 GM 等級不足以對此玩家執行此操作。
		return -1;
	}

	clif_manner_message(sd, 0);
	clif_manner_message(pl_sd, 5);

	if( pl_sd->status.manner < manner ) {
		pl_sd->status.manner -= manner;
		sc_start(nullptr,&pl_sd->bl,SC_NOCHAT,100,0,0);
	} else {
		pl_sd->status.manner = 0;
		status_change_end(&pl_sd->bl, SC_NOCHAT);
	}

	clif_GM_silence(sd, pl_sd, (manner > 0 ? 1 : 0));

	return 0;
}

/*==========================================
 * @refresh（類似 @jumpto <<你自己>>）
 *------------------------------------------*/
ACMD_FUNC(refresh)
{
	nullpo_retr(-1, sd);
	clif_refresh(sd);
	return 0;
}

ACMD_FUNC(refreshall)
{
	map_session_data* iter_sd;
	struct s_mapiterator* iter;
	nullpo_retr(-1, sd);

	iter = mapit_getallusers();
	for (iter_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); iter_sd = (TBL_PC*)mapit_next(iter))
		clif_refresh(iter_sd);
	mapit_free(iter);
	return 0;
}

/*==========================================
 * @identify
 * => GM 的放大鏡。
 *------------------------------------------*/
ACMD_FUNC(identify)
{
	int i,num;

	nullpo_retr(-1, sd);

	for(i=num=0;i<MAX_INVENTORY;i++){
		if(sd->inventory.u.items_inventory[i].nameid > 0 && sd->inventory.u.items_inventory[i].identify != 1) {
			num++;
		}
	}
	if (num > 0) {
		clif_item_identify_list(sd);
	} else {
		clif_displaymessage(fd,msg_txt(sd,1238)); // 沒有需要鑑定的物品。
	}
	return 0;
}

/*===============================================
* @identifyall
* => 鑑定背包中的所有物品 - Akinari
*-----------------------------------------------*/
ACMD_FUNC(identifyall)
{
	nullpo_retr(-1, sd);
	pc_identifyall(sd, true);
	return 0;
}

/*==========================================
 * @gmotd（全域 MOTD）
 * by davidsiaw :P
 *------------------------------------------*/
ACMD_FUNC(gmotd)
{
	FILE* fp;

	if( ( fp = fopen(motd_txt, "r") ) != nullptr )
	{
		char buf[CHAT_SIZE_MAX];
		size_t len;

		while( fgets(buf, sizeof(buf), fp) )
		{
			if( buf[0] == '/' && buf[1] == '/' )
			{
				continue;
			}

			len = strlen(buf);

			while( len && ( buf[len-1] == '\r' || buf[len-1] == '\n' ) )
			{// 去除行尾的換行字元
				len--;
			}

			if( len )
			{
				buf[len] = 0;

				intif_broadcast(buf, len+1, 0);
			}
		}
		fclose(fp);
	}
	return 0;
}

ACMD_FUNC(misceffect)
{
	int effect = 0;
	nullpo_retr(-1, sd);
	if (!message || !*message)
		return -1;
	if (sscanf(message, "%11d", &effect) < 1)
		return -1;
	clif_misceffect(&sd->bl,effect);

	return 0;
}

/*==========================================
 * 郵件系統
 *------------------------------------------*/
ACMD_FUNC(mail)
{
	nullpo_ret(sd);
	mail_openmail(sd);
	return 0;
}

/*==========================================
 * 顯示魔物資料庫資訊   v 1.0
 * 原作者 [Lupus]
 *------------------------------------------*/
ACMD_FUNC(mobinfo)
{
	unsigned char msize[SZ_ALL][7] = { "Small", "Medium", "Large" };
	unsigned char mrace[RC_ALL][11] = { "Formless", "Undead", "Beast", "Plant", "Insect", "Fish", "Demon", "Demi-Human", "Angel", "Dragon", "Player" };
	unsigned char melement[ELE_ALL][8] = { "Neutral", "Water", "Earth", "Fire", "Wind", "Poison", "Holy", "Dark", "Ghost", "Undead" };
	char atcmd_output2[CHAT_SIZE_MAX];
	uint16 mob_ids[MAX_SEARCH], count;
	uint16 i;

	memset(atcmd_output, '\0', sizeof(atcmd_output));
	memset(atcmd_output2, '\0', sizeof(atcmd_output2));

	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1239)); // 請輸入魔物名稱/ID（用法: @mobinfo <魔物名稱或ID>）。
		return -1;
	}

	// 如果魔物識別碼/名稱參數是名稱
	if ((i = mobdb_checkid(strtoul(message, nullptr, 10))))
	{
		mob_ids[0] = i;
		count = 1;
	} else
		count = mobdb_searchname_array(message, mob_ids, MAX_SEARCH);

	if (!count) {
		clif_displaymessage(fd, msg_txt(sd,40)); // 無效的魔物 ID 或名稱。
		return -1;
	}

	if (count >= MAX_SEARCH) {
		sprintf(atcmd_output, msg_txt(sd,269), MAX_SEARCH); // 顯示前 %d 個符合結果
		clif_displaymessage(fd, atcmd_output);
		count = MAX_SEARCH;
	}
	for (uint16 k = 0; k < count; k++) {
		std::shared_ptr<s_mob_db> mob = mob_db.find(mob_ids[k]);

		if (mob == nullptr)
			continue;

		t_exp base_exp = mob->base_exp;
		t_exp job_exp = mob->job_exp;

		if (pc_isvip(sd)) { // 顯示 VIP 的經驗值加成
			base_exp += (base_exp * battle_config.vip_base_exp_increase) / 100;
			job_exp += (job_exp * battle_config.vip_job_exp_increase) / 100;
		}
#ifdef RENEWAL_EXP
		if( battle_config.atcommand_mobinfo_type ) {
			int penalty = pc_level_penalty_mod( sd, PENALTY_EXP, mob );

			base_exp = base_exp * penalty / 100;
			job_exp = job_exp * penalty / 100;
		}
#endif
		// 屬性
		if( mob->get_bosstype() == BOSSTYPE_MVP )
			sprintf(atcmd_output, msg_txt(sd,1240), mob->name.c_str(), mob->jname.c_str(), mob->sprite.c_str(), mob->id); // MVP 魔物: '%s'/'%s'/'%s' (%d)
		else
			sprintf(atcmd_output, msg_txt(sd,1241), mob->name.c_str(), mob->jname.c_str(), mob->sprite.c_str(), mob->id); // 魔物: '%s'/'%s'/'%s' (%d)
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1242), mob->lv, mob->status.max_hp, base_exp, job_exp, MOB_HIT(mob), MOB_FLEE(mob)); //  等級:%d  HP:%d  基礎經驗:%llu  職業經驗:%llu  命中:%d  迴避:%d
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1243), //  DEF:%d  MDEF:%d  STR:%d  AGI:%d  VIT:%d  INT:%d  DEX:%d  LUK:%d
			mob->status.def, mob->status.mdef,mob->status.str, mob->status.agi,
			mob->status.vit, mob->status.int_, mob->status.dex, mob->status.luk);
		clif_displaymessage(fd, atcmd_output);

		sprintf(atcmd_output, msg_txt(sd,1244), //  ATK:%d~%d  範圍:%d~%d~%d  體型:%s  種族: %s  屬性: %s (等級:%d)
			mob->status.batk + mob->status.rhw.atk, mob->status.batk + mob->status.rhw.atk2, mob->status.rhw.range,
			mob->range2 , mob->range3, msize[mob->status.size],
			mrace[mob->status.race], melement[mob->status.def_ele], mob->status.ele_lv);
		clif_displaymessage(fd, atcmd_output);
#ifdef RENEWAL
		sprintf(atcmd_output, msg_txt(sd, 827), mob->status.res, mob->status.mres);//  MDEF:%d  RES:%d  MRES:%d
		clif_displaymessage(fd, atcmd_output);
#endif
		// 掉落物
		clif_displaymessage(fd, msg_txt(sd,1245)); //  掉落物:
		strcpy(atcmd_output, " ");
		unsigned int j = 0;
		int drop_modifier = 100;
#ifdef RENEWAL_DROP
		if( battle_config.atcommand_mobinfo_type ){
			drop_modifier = pc_level_penalty_mod( sd, PENALTY_DROP, mob );
		}
#endif

		for (i = 0; i < MAX_MOB_DROP_TOTAL; i++) {

			if (mob->dropitem[i].nameid == 0 || mob->dropitem[i].rate < 1)
				continue;

			std::shared_ptr<item_data> id = item_db.find(mob->dropitem[i].nameid);

			if (id == nullptr)
				continue;

			int droprate = mob_getdroprate( &sd->bl, mob, mob->dropitem[i].rate, drop_modifier );

#ifdef Pandas_Database_MobItem_FixedRatio
			// 若嚴格固定掉率, 那麼無視上面的等級懲罰、VIP掉率加成等計算
			if (mobdrop_strict_droprate(id->nameid, mob->vd.class_))
				droprate = mob->dropitem[i].rate;
#endif // Pandas_Database_MobItem_FixedRatio

			sprintf(atcmd_output2, " - %s  %02.02f%%", item_db.create_item_link( id ).c_str(), (float)droprate / 100);
			strcat(atcmd_output, atcmd_output2);
			if (++j % 3 == 0) {
				clif_displaymessage(fd, atcmd_output);
				strcpy(atcmd_output, " ");
			}
		}
		if (j == 0)
			clif_displaymessage(fd, msg_txt(sd,1246)); // 此魔物沒有掉落物。
		else if (j % 3 != 0)
			clif_displaymessage(fd, atcmd_output);
		// MVP
		if( mob->get_bosstype() == BOSSTYPE_MVP ){
			float mvppercent, mvpremain;
			sprintf(atcmd_output, msg_txt(sd,1247), mob->mexp); //  MVP 獎勵經驗值:%llu
			clif_displaymessage(fd, atcmd_output);
			strcpy(atcmd_output, msg_txt(sd,1248)); //  MVP 物品:
			mvpremain = 100.0; //官方 MVP 掉落模式中剩餘的掉落機率
			j = 0;
			for (i = 0; i < MAX_MVP_DROP_TOTAL; i++) {

				if (mob->mvpitem[i].nameid == 0)
					continue;

				std::shared_ptr<item_data> id = item_db.find(mob->mvpitem[i].nameid);

				if (id == nullptr)
					continue;

				//因為如果有 3 個 MVP 掉落物各 50%，第一個的機率為 50%，第二個為 25%，第三個為 12.5%
				mvppercent = (float)mob->mvpitem[i].rate * mvpremain / 10000.0f;
				if(battle_config.item_drop_mvp_mode == 0) {
					mvpremain -= mvppercent;
				}
				if (mvppercent > 0) {
					j++;
					if (j == 1) {
						sprintf(atcmd_output2, " %s  %02.02f%%", item_db.create_item_link( id ).c_str(), mvppercent);
					} else {
						sprintf(atcmd_output2, " - %s  %02.02f%%", item_db.create_item_link( id ).c_str(), mvppercent);
					}
					strcat(atcmd_output, atcmd_output2);
				}
			}
			if (j == 0)
				clif_displaymessage(fd, msg_txt(sd,1249)); // 此魔物沒有 MVP 獎品。
			else
				clif_displaymessage(fd, atcmd_output);
		}
	}
	return 0;
}

/*=========================================
* @showmobs by KarLaeda
* => 在小地圖上顯示魔物 15 秒
*------------------------------------------*/
ACMD_FUNC(showmobs)
{
	char mob_name[100];
	int mob_id;
	int number = 0;
	struct s_mapiterator* it;

	nullpo_retr(-1, sd);

	if(sscanf(message, "%99[^\n]", mob_name) < 0)
		return -1;

	if((mob_id = strtol(mob_name, nullptr, 10)) == 0)
		mob_id = mobdb_searchname(mob_name);

	std::shared_ptr<s_mob_db> mob = mob_db.find(mob_id);

	if (mob == nullptr || mobdb_checkid(mob_id) == 0) {
		snprintf(atcmd_output, sizeof atcmd_output, msg_txt(sd,1250),mob_name); // 無效的魔物 ID %s！
		clif_displaymessage(fd, atcmd_output);
		return 0;
	}

	if(status_has_mode(&mob->status,MD_STATUSIMMUNE) && !pc_has_permission(sd, PC_PERM_SHOW_BOSS)){	// 如果玩家群組沒有存取首領魔物的權限。
		clif_displaymessage(fd, msg_txt(sd,1251)); // 無法顯示首領魔物！
		return 0;
	}

	if(mob_id == strtol(mob_name, nullptr, 10) && !mob->jname.empty())
		strcpy(mob_name, mob->jname.c_str());    // --日文名稱--
		//strcpy(mob_name, mob->name.c_str());    // --英文名稱--

	snprintf(atcmd_output, sizeof atcmd_output, msg_txt(sd,1252), // 魔物搜尋... %s %s
		mob_name, mapindex_id2name(sd->mapindex));
	clif_displaymessage(fd, atcmd_output);

	it = mapit_geteachmob();
	for(;;)
	{
		TBL_MOB* md = (TBL_MOB*)mapit_next(it);
		if( md == nullptr )
			break;// 沒有更多魔物

		if( md->bl.m != sd->bl.m )
			continue;
		if( mob_id != -1 && md->mob_id != mob_id )
			continue;
		if( md->special_state.ai || md->master_id )
			continue; // 隱藏從屬魔物和玩家召喚的魔物
		if( md->spawn_timer != INVALID_TIMER )
			continue; // 隱藏等待重生中的魔物

		++number;
		clif_viewpoint(sd, 1, 0, md->bl.x, md->bl.y, number, 0xFFFFFF);
	}
	mapit_free(it);

	return 0;
}

/*==========================================
 * 生命體升級 [orn]
 *------------------------------------------*/
ACMD_FUNC(homlevel)
{
	TBL_HOM * hd;
	int level = 0, i = 0;

	nullpo_retr(-1, sd);

	if ( !message || !*message || ( level = atoi(message) ) < 1 ) {
		clif_displaymessage(fd, msg_txt(sd,1253)); // 請輸入等級調整值（用法: @homlevel <等級數>）。
		return -1;
	}

	if ( !hom_is_active(sd->hd) ) {
		clif_displaymessage(fd, msg_txt(sd,1254)); // 你沒有生命體。
		return -1;
	}

	hd = sd->hd;

	for (i = 1; i <= level && hd->exp_next; i++){
		hd->homunculus.exp += hd->exp_next;
		if( !hom_levelup(hd) )
			break;
	}

	status_calc_homunculus(hd, SCO_NONE);
	status_percent_heal(&hd->bl, 100, 100);
	clif_specialeffect(&hd->bl,EF_HO_UP,AREA);

	return 0;
}

/*==========================================
 * 生命體進化 H [orn]
 *------------------------------------------*/
ACMD_FUNC(homevolution)
{
	nullpo_retr(-1, sd);

	if ( !hom_is_active(sd->hd) ) {
		clif_displaymessage(fd, msg_txt(sd,1254)); // 你沒有生命體。
		return -1;
	}

	if ( !hom_evolution(sd->hd) ) {
		clif_displaymessage(fd, msg_txt(sd,1255)); // 你的生命體無法進化。
		return -1;
	}
	clif_homskillinfoblock(sd);
	return 0;
}

ACMD_FUNC(hommutate)
{
	int homun_id, m_class = 0, m_id;
	nullpo_retr(-1, sd);

	if (!hom_is_active(sd->hd)) {
		clif_displaymessage(fd, msg_txt(sd,1254)); // 你沒有生命體。
		return -1;
	}

	if (!message || !*message) {
		homun_id = rnd_value<uint16>(MER_EIRA, MER_ELEANOR);
	} else {
		homun_id = atoi(message);
	}

	m_class = hom_class2mapid(sd->hd->homunculus.class_);
	m_id	= hom_class2mapid(homun_id);

	if (m_class != -1 && m_id != -1 && m_class&HOM_EVO && m_id&HOM_S && sd->hd->homunculus.level >= 99) {
		hom_mutate(sd->hd, homun_id);
	} else {
		clif_emotion(&sd->hd->bl, ET_SWEAT);
	}
	return 0;
}

/*==========================================
 * 召喚選定的生命體 [orn]
 *------------------------------------------*/
ACMD_FUNC(makehomun)
{
	int homunid;
	nullpo_retr(-1, sd);

	if ( sd->status.hom_id ) {
		clif_displaymessage(fd, msg_txt(sd,450)); // 你已經有生命體了
		return -1;
	}

	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1256)); // 請輸入生命體 ID（用法: @makehomun <生命體 id>）。
		return -1;
	}

	homunid = atoi(message);
	if( homunid < HM_CLASS_BASE || homunid > HM_CLASS_BASE + MAX_HOMUNCULUS_CLASS - 1 )
	{
		clif_displaymessage(fd, msg_txt(sd,1257)); // 無效的生命體 ID。
		return -1;
	}

	hom_create_request(sd,homunid);
	return 0;
}

/*==========================================
 * 修改生命體親密度 [orn]
 *------------------------------------------*/
ACMD_FUNC(homfriendly)
{
	int friendly = 0;

	nullpo_retr(-1, sd);

	if ( !hom_is_active(sd->hd) ) {
		clif_displaymessage(fd, msg_txt(sd,1254)); // 你沒有生命體。
		return -1;
	}

	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1258)); // 請輸入友好度值（用法: @homfriendly <友好度值 [0-1000]>）。
		return -1;
	}

	friendly = atoi(message);
	friendly = cap_value(friendly, 0, 1000);

	sd->hd->homunculus.intimacy = friendly * 100 ;
	clif_send_homdata(sd,SP_INTIMATE,friendly);
	return 0;
}

/*==========================================
 * 修改生命體飢餓度 [orn]
 *------------------------------------------*/
ACMD_FUNC(homhungry)
{
	int hungry = 0;

	nullpo_retr(-1, sd);

	if ( !hom_is_active(sd->hd) ) {
		clif_displaymessage(fd, msg_txt(sd,1254)); // 你沒有生命體。
		return -1;
	}

	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1259)); // 請輸入飢餓度值（用法: @homhungry <飢餓度值 [0-100]>）。
		return -1;
	}

	hungry = atoi(message);
	hungry = cap_value(hungry, 0, 100);

	sd->hd->homunculus.hunger = hungry;
	clif_send_homdata(sd,SP_HUNGRY,hungry);
	return 0;
}

/*==========================================
 * 讓生命體說話 [orn]
 *------------------------------------------*/
ACMD_FUNC(homtalk)
{
	char mes[100],temp[CHAT_SIZE_MAX];

	nullpo_retr(-1, sd);

	if ( battle_config.min_chat_delay ) {
		if( DIFF_TICK(sd->cantalk_tick, gettick()) > 0 )
			return 0;
		sd->cantalk_tick = gettick() + battle_config.min_chat_delay;
	}

	if (sd->sc.cant.chat || (sd->state.block_action & PCBLOCK_CHAT))
		return -1; //被禁言時不能「聊天」。

	if ( !hom_is_active(sd->hd) ) {
		clif_displaymessage(fd, msg_txt(sd,1254)); // 你沒有生命體。
		return -1;
	}

	if (!message || !*message || sscanf(message, "%99[^\n]", mes) < 1) {
		clif_displaymessage(fd, msg_txt(sd,1260)); // 請輸入訊息（用法: @homtalk <訊息>）。
		return -1;
	}

	snprintf(temp, sizeof temp ,"%s : %s", sd->hd->homunculus.name, mes);
	clif_disp_overhead(&sd->hd->bl, temp);

	return 0;
}

/*==========================================
 * 顯示生命體屬性
 *------------------------------------------*/
ACMD_FUNC(hominfo)
{
	struct homun_data *hd;
	struct status_data *status;
	nullpo_retr(-1, sd);

	if ( !hom_is_active(sd->hd) ) {
		clif_displaymessage(fd, msg_txt(sd,1254)); // 你沒有生命體。
		return -1;
	}

	hd = sd->hd;
	status = status_get_status_data(&hd->bl);
	clif_displaymessage(fd, msg_txt(sd,1261)); // 生命體屬性：

	snprintf(atcmd_output, sizeof(atcmd_output) ,msg_txt(sd,1262), // HP: %d/%d - SP: %d/%d
		status->hp, status->max_hp, status->sp, status->max_sp);
	clif_displaymessage(fd, atcmd_output);

	snprintf(atcmd_output, sizeof(atcmd_output) ,msg_txt(sd,1263), // ATK: %d - MATK: %d~%d
		status->rhw.atk2 +status->batk, status->matk_min, status->matk_max);
	clif_displaymessage(fd, atcmd_output);

	snprintf(atcmd_output, sizeof(atcmd_output) ,msg_txt(sd,1264), // 飢餓度: %d - 親密度: %u
		hd->homunculus.hunger, hd->homunculus.intimacy/100);
	clif_displaymessage(fd, atcmd_output);

	snprintf(atcmd_output, sizeof(atcmd_output) ,
		msg_txt(sd,1265), // 屬性: Str %d / Agi %d / Vit %d / Int %d / Dex %d / Luk %d
		status->str, status->agi, status->vit,
		status->int_, status->dex, status->luk);
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

ACMD_FUNC(homstats)
{
	struct homun_data *hd;
	std::shared_ptr<s_homunculus_db> db;
	struct s_homunculus *hom;
	int lv, min, max, evo;

	nullpo_retr(-1, sd);

	if ( !hom_is_active(sd->hd) ) {
		clif_displaymessage(fd, msg_txt(sd,1254)); // 你沒有生命體。
		return -1;
	}

	hd = sd->hd;

	hom = &hd->homunculus;
	db = hd->homunculusDB;
	lv = hom->level;

	snprintf(atcmd_output, sizeof(atcmd_output) ,
		msg_txt(sd,1266), lv, db->name); // 生命體成長屬性（等級 %d %s）：
	clif_displaymessage(fd, atcmd_output);
	lv--; //因為第一次提升是在等級 2。

	evo = (hom->class_ == db->evo_class);
	min = db->base.HP +lv*db->gmin.HP +(evo?db->emin.HP:0);
	max = db->base.HP +lv*db->gmax.HP +(evo?db->emax.HP:0);;
	snprintf(atcmd_output, sizeof(atcmd_output) ,msg_txt(sd,1267), hom->max_hp, min, max); // 最大 HP: %d (%d~%d)
	clif_displaymessage(fd, atcmd_output);

	min = db->base.SP +lv*db->gmin.SP +(evo?db->emin.SP:0);
	max = db->base.SP +lv*db->gmax.SP +(evo?db->emax.SP:0);;
	snprintf(atcmd_output, sizeof(atcmd_output) ,msg_txt(sd,1268), hom->max_sp, min, max); // 最大 SP: %d (%d~%d)
	clif_displaymessage(fd, atcmd_output);

	min = db->base.str +lv*(db->gmin.str/10) +(evo?db->emin.str:0);
	max = db->base.str +lv*(db->gmax.str/10) +(evo?db->emax.str:0);;
	snprintf(atcmd_output, sizeof(atcmd_output) ,msg_txt(sd,1269), hom->str/10, min, max); // Str: %d (%d~%d)
	clif_displaymessage(fd, atcmd_output);

	min = db->base.agi +lv*(db->gmin.agi/10) +(evo?db->emin.agi:0);
	max = db->base.agi +lv*(db->gmax.agi/10) +(evo?db->emax.agi:0);;
	snprintf(atcmd_output, sizeof(atcmd_output) ,msg_txt(sd,1270), hom->agi/10, min, max); // Agi: %d (%d~%d)
	clif_displaymessage(fd, atcmd_output);

	min = db->base.vit +lv*(db->gmin.vit/10) +(evo?db->emin.vit:0);
	max = db->base.vit +lv*(db->gmax.vit/10) +(evo?db->emax.vit:0);;
	snprintf(atcmd_output, sizeof(atcmd_output) ,msg_txt(sd,1271), hom->vit/10, min, max); // Vit: %d (%d~%d)
	clif_displaymessage(fd, atcmd_output);

	min = db->base.int_ +lv*(db->gmin.int_/10) +(evo?db->emin.int_:0);
	max = db->base.int_ +lv*(db->gmax.int_/10) +(evo?db->emax.int_:0);;
	snprintf(atcmd_output, sizeof(atcmd_output) ,msg_txt(sd,1272), hom->int_/10, min, max); // Int: %d (%d~%d)
	clif_displaymessage(fd, atcmd_output);

	min = db->base.dex +lv*(db->gmin.dex/10) +(evo?db->emin.dex:0);
	max = db->base.dex +lv*(db->gmax.dex/10) +(evo?db->emax.dex:0);;
	snprintf(atcmd_output, sizeof(atcmd_output) ,msg_txt(sd,1273), hom->dex/10, min, max); // Dex: %d (%d~%d)
	clif_displaymessage(fd, atcmd_output);

	min = db->base.luk +lv*(db->gmin.luk/10) +(evo?db->emin.luk:0);
	max = db->base.luk +lv*(db->gmax.luk/10) +(evo?db->emax.luk:0);;
	snprintf(atcmd_output, sizeof(atcmd_output) ,msg_txt(sd,1274), hom->luk/10, min, max); // Luk: %d (%d~%d)
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

ACMD_FUNC(homshuffle)
{
	nullpo_retr(-1, sd);

	if(!sd->hd)
		return -1; // 無事可做

	if(!hom_shuffle(sd->hd))
		return -1;

	clif_displaymessage(sd->fd, msg_txt(sd,1275)); // 生命體屬性已變更。
	atcommand_homstats(fd, sd, command, message); //印出新的屬性
	return 0;
}

/*==========================================
 * 顯示物品資料庫資訊   v 1.0
 * 原作者 [Lupus]
 *------------------------------------------*/
ACMD_FUNC(iteminfo)
{
	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1276)); // 請輸入物品名稱/ID（用法: @ii/@iteminfo <物品名稱/ID>）。
		return -1;
	}

	std::map<t_itemid, std::shared_ptr<item_data>> item_array = {};
	uint16 count = 1;
	t_itemid itemid = strtoul(message, nullptr, 10);

	if (itemid == 0) // 輸入的是字串
		count = itemdb_searchname_array(item_array, MAX_SEARCH, message);
	else {
		if ((item_array[0] = item_db.find(itemid)) == nullptr)
			count = 0;
	}

	if (!count) {
		clif_displaymessage(fd, msg_txt(sd,19));	// 無效的物品 ID 或名稱。
		return -1;
	}

	if (count == MAX_SEARCH) {
		sprintf(atcmd_output, msg_txt(sd,269), MAX_SEARCH); // 顯示前 %d 個符合結果
		clif_displaymessage(fd, atcmd_output);
	}
	for (const auto &result : item_array) {
		std::shared_ptr<item_data> item_data = result.second;

		sprintf(atcmd_output, msg_txt(sd,1277), // 物品: '%s'/'%s' (%u) 類型: %s | 額外效果: %s
			item_data->name.c_str(), item_db.create_item_link( item_data ).c_str(),item_data->nameid,
			(item_data->type != IT_AMMO) ? itemdb_typename((enum item_types)item_data->type) : itemdb_typename_ammo((e_ammo_type)item_data->subtype),
			(item_data->script==nullptr)? msg_txt(sd,1278) : msg_txt(sd,1279) // 無 / 有腳本
		);
		clif_displaymessage(fd, atcmd_output);

		sprintf(atcmd_output, msg_txt(sd,1280), item_data->value_buy, item_data->value_sell, item_data->weight/10. ); // NPC 購買:%dz, 出售:%dz | 重量: %.1f
		clif_displaymessage(fd, atcmd_output);

		if (item_data->maxchance == -1) {
			strcpy(atcmd_output, msg_txt(sd,1281)); //  - 僅在商店中可用。
			clif_displaymessage(fd, atcmd_output);
		}
		else if (!battle_config.atcommand_mobinfo_type) {
			if (item_data->maxchance)
				sprintf(atcmd_output, msg_txt(sd,1282), (float)item_data->maxchance / 100 ); //  - 魔物最大掉落機率: %02.02f%%
			else
				strcpy(atcmd_output, msg_txt(sd,1283)); //  - 魔物不會掉落此物品。
			clif_displaymessage(fd, atcmd_output);
		}
	}
	return 0;
}

/*==========================================
 * 顯示誰掉落該物品。
 *------------------------------------------*/
ACMD_FUNC(whodrops)
{
	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1284)); // 請輸入物品名稱/ID（用法: @whodrops <物品名稱/ID>）。
		return -1;
	}

	std::map<t_itemid, std::shared_ptr<item_data>> item_array = {};
	uint16 count = 1;
	t_itemid itemid = strtoul(message, nullptr, 10);

	if (itemid == 0) // 輸入的是字串
		count = itemdb_searchname_array(item_array, MAX_SEARCH, message);
	else {
		if ((item_array[0] = item_db.find(itemid)) == nullptr)
			count = 0;
	}

	if (!count) {
		clif_displaymessage(fd, msg_txt(sd,19));	// 無效的物品 ID 或名稱。
		return -1;
	}

	if (count == MAX_SEARCH) {
		sprintf(atcmd_output, msg_txt(sd,269), MAX_SEARCH); // 顯示前 %d 個符合結果
		clif_displaymessage(fd, atcmd_output);
	}
	for (const auto &result : item_array) {
		std::shared_ptr<item_data> id = result.second;

		sprintf(atcmd_output, msg_txt(sd,1285), item_db.create_item_link( id ).c_str(), id->nameid); // 物品: '%s' (ID:%u)
		clif_displaymessage(fd, atcmd_output);

		if (id->mob[0].chance == 0) {
			strcpy(atcmd_output, msg_txt(sd,1286)); //  - 此物品不被魔物掉落。
			clif_displaymessage(fd, atcmd_output);
		} else {
			sprintf(atcmd_output, msg_txt(sd,1287), MAX_SEARCH); //  - 掉落機率最高的常見魔物（最多列出 %d 個）：
			clif_displaymessage(fd, atcmd_output);

			for (uint16 j=0; j < MAX_SEARCH && id->mob[j].chance > 0; j++)
			{
				int dropchance = id->mob[j].chance;
				std::shared_ptr<s_mob_db> mob = mob_db.find(id->mob[j].id);
				if(!mob) continue;

#ifdef RENEWAL_DROP
				if( battle_config.atcommand_mobinfo_type ) {
					dropchance = dropchance * pc_level_penalty_mod( sd, PENALTY_DROP, mob ) / 100;
					if (dropchance <= 0 && !battle_config.drop_rate0item)
						dropchance = 1;
				}
#endif
				if (pc_isvip(sd)) // 顯示 VIP 的物品掉率加成
					dropchance += (dropchance * battle_config.vip_drop_increase) / 100;

#ifdef Pandas_Database_MobItem_FixedRatio
				// 若嚴格固定掉率, 那麼無視上面的等級懲罰、VIP掉率加成等計算
				if (mobdrop_strict_droprate(id->nameid, id->mob[j].id))
					dropchance = id->mob[j].chance;
#endif // Pandas_Database_MobItem_FixedRatio

				sprintf(atcmd_output, "- %s (%d): %02.02f%%", mob->jname.c_str(), id->mob[j].id, dropchance/100.);
				clif_displaymessage(fd, atcmd_output);
			}
		}
	}
	return 0;
}

ACMD_FUNC(whereis)
{
	uint16 mob_ids[MAX_SEARCH] = {0}, count;

	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1288)); // 請輸入魔物名稱/ID（用法: @whereis <魔物名稱或ID>）。
		return -1;
	}
	
	int i_message = atoi(message);
	if (mobdb_checkid(i_message)) {
		// 給定的是 ID
		mob_ids[0] = i_message;
		count = 1;
	} else {
		// 給定的是名稱，取得所有與此名稱相關的魔物
		count = mobdb_searchname_array(message, mob_ids, MAX_SEARCH);
	}
	
	if (count <= 0) {
		clif_displaymessage(fd, msg_txt(sd,40)); // 無效的魔物 ID 或名稱。
		return -1;
	}

	if (count >= MAX_SEARCH) {
		sprintf(atcmd_output, msg_txt(sd,269), MAX_SEARCH); // 顯示前 %d 個符合結果
		clif_displaymessage(fd, atcmd_output);
		count = MAX_SEARCH;
	}

	for (int i = 0; i < count; i++) {
		uint16 mob_id = mob_ids[i];
		std::shared_ptr<s_mob_db> mob = mob_db.find(mob_id);

		if(!mob) continue;
		snprintf(atcmd_output, sizeof atcmd_output, msg_txt(sd,1289), mob->jname.c_str()); // %s 出沒於：
		clif_displaymessage(fd, atcmd_output);
		
		const std::vector<spawn_info> spawns = mob_get_spawns(mob_id);
		if (spawns.size() <= 0) {
			 // 此魔物不會正常出沒。
			clif_displaymessage(fd, msg_txt(sd,1290));
		} else {
			for(auto& spawn : spawns)
			{
				int16 mapid = map_mapindex2mapid(spawn.mapindex);
				if (mapid < 0)
					continue;
				snprintf(atcmd_output, sizeof atcmd_output, "%s (%d)", map_getmapdata(mapid)->name, spawn.qty);
				clif_displaymessage(fd, atcmd_output);
			}
		}
	}

	return 0;
}

ACMD_FUNC(version)
{
	pc_show_version(sd);
	return 0;
}

/*==========================================
 * @mutearea by MouseJstr
 *------------------------------------------*/
static int atcommand_mutearea_sub(struct block_list *bl,va_list ap)
{

	int time, id;
	map_session_data *pl_sd = (map_session_data *)bl;
	if (pl_sd == nullptr)
		return 0;

	id = va_arg(ap, int);
	time = va_arg(ap, int);

	if (id != bl->id && !pc_get_group_level(pl_sd)) {
		pl_sd->status.manner -= time;
		if (pl_sd->status.manner < 0)
			sc_start(nullptr,&pl_sd->bl,SC_NOCHAT,100,0,0);
		else
			status_change_end(&pl_sd->bl, SC_NOCHAT);
	}
	return 0;
}

ACMD_FUNC(mutearea)
{
	int time;
	nullpo_ret(sd);

	if (!message || !*message) {
		clif_displaymessage(fd, msg_txt(sd,1297)); // 請輸入分鐘數（用法: @mutearea/@stfu <分鐘數>）。
		return -1;
	}

	time = atoi(message);

	map_foreachinallarea(atcommand_mutearea_sub,sd->bl.m,
		sd->bl.x-AREA_SIZE, sd->bl.y-AREA_SIZE,
		sd->bl.x+AREA_SIZE, sd->bl.y+AREA_SIZE, BL_PC, sd->bl.id, time);

	return 0;
}


ACMD_FUNC(rates)
{
	char buf[CHAT_SIZE_MAX];

	nullpo_ret(sd);
	memset(buf, '\0', sizeof(buf));

	snprintf(buf, CHAT_SIZE_MAX, msg_txt(sd,1298), // 經驗值倍率: 基礎 %.2fx / 職業 %.2fx
		(battle_config.base_exp_rate + (pc_isvip(sd) ? (battle_config.vip_base_exp_increase * battle_config.base_exp_rate) / 100 : 0)) / 100.,
		(battle_config.job_exp_rate + (pc_isvip(sd) ? (battle_config.vip_job_exp_increase * battle_config.job_exp_rate) / 100 : 0)) / 100.);
	clif_displaymessage(fd, buf);
	snprintf(buf, CHAT_SIZE_MAX, msg_txt(sd,1299), // 一般掉落倍率: 普通 %.2fx / 恢復 %.2fx / 消耗 %.2fx / 裝備 %.2fx / 卡片 %.2fx
		(battle_config.item_rate_common + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_common) / 100 : 0)) / 100.,
		(battle_config.item_rate_heal + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_heal) / 100 : 0)) / 100.,
		(battle_config.item_rate_use + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_use) / 100 : 0)) / 100.,
		(battle_config.item_rate_equip + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_equip) / 100 : 0)) / 100.,
		(battle_config.item_rate_card + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_card) / 100 : 0)) / 100.);
	clif_displaymessage(fd, buf);
	snprintf(buf, CHAT_SIZE_MAX, msg_txt(sd,1300), // 首領掉落倍率: 普通 %.2fx / 恢復 %.2fx / 消耗 %.2fx / 裝備 %.2fx / 卡片 %.2fx
		(battle_config.item_rate_common_boss + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_common_boss) / 100 : 0)) / 100.,
		(battle_config.item_rate_heal_boss + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_heal_boss) / 100 : 0)) / 100.,
		(battle_config.item_rate_use_boss + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_use_boss) / 100 : 0)) / 100.,
		(battle_config.item_rate_equip_boss + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_equip_boss) / 100 : 0)) / 100.,
		(battle_config.item_rate_card_boss + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_card_boss) / 100 : 0)) / 100.);
	clif_displaymessage(fd, buf);
	snprintf(buf, CHAT_SIZE_MAX, msg_txt(sd,1024), // MVP 掉落倍率: 普通 %.2fx / 恢復 %.2fx / 消耗 %.2fx / 裝備 %.2fx / 卡片 %.2fx
		(battle_config.item_rate_common_mvp + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_common_mvp) / 100 : 0)) / 100.,
		(battle_config.item_rate_heal_mvp + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_heal_mvp) / 100 : 0)) / 100.,
		(battle_config.item_rate_use_mvp + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_use_mvp) / 100 : 0)) / 100.,
		(battle_config.item_rate_equip_mvp + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_equip_mvp) / 100 : 0)) / 100.,
		(battle_config.item_rate_card_mvp + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_card_mvp) / 100 : 0)) / 100.);
	clif_displaymessage(fd, buf);
	snprintf(buf, CHAT_SIZE_MAX, msg_txt(sd,1301), // 其他掉落倍率: MvP %.2fx / 卡片附加 %.2fx / 寶箱 %.2fx
		(battle_config.item_rate_mvp + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_mvp) / 100 : 0)) / 100.,
		(battle_config.item_rate_adddrop + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_adddrop) / 100 : 0)) / 100.,
		(battle_config.item_rate_treasure + (pc_isvip(sd) ? (battle_config.vip_drop_increase * battle_config.item_rate_treasure) / 100 : 0)) / 100.);
	clif_displaymessage(fd, buf);

	return 0;
}

/*==========================================
 * @me by lordalfa
 * => 在可見玩家頭頂顯示輸出字串。
 *------------------------------------------*/
ACMD_FUNC(me)
{
	char tempmes[CHAT_SIZE_MAX];
	nullpo_retr(-1, sd);

	memset(tempmes, '\0', sizeof(tempmes));
	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (sd->sc.cant.chat || (sd->state.block_action & PCBLOCK_CHAT))
		return -1; //被禁言時不能「聊天」。

	if (!message || !*message || sscanf(message, "%255[^\n]", tempmes) < 0) {
		clif_displaymessage(fd, msg_txt(sd,1302)); // 請輸入訊息（用法: @me <訊息>）。
		return -1;
	}

	sprintf(atcmd_output, msg_txt(sd,270), sd->status.name, tempmes);	// *%s %s*
	clif_disp_overhead(&sd->bl, atcmd_output);

	return 0;

}

/*==========================================
 * @size
 * => 調整你的角色精靈大小。 [Valaris]
 *------------------------------------------*/
ACMD_FUNC(size)
{
	int size = SZ_SMALL;
	nullpo_retr(-1, sd);

	size = cap_value(atoi(message),SZ_SMALL,SZ_BIG);

	if(sd->state.size) {
		sd->state.size = SZ_SMALL;
		pc_setpos(sd, sd->mapindex, sd->bl.x, sd->bl.y, CLR_TELEPORT);
	}

	sd->state.size = size;
	if( size == SZ_MEDIUM )
		clif_specialeffect(&sd->bl,EF_BABYBODY,AREA);
	else if( size == SZ_BIG )
		clif_specialeffect(&sd->bl,EF_GIANTBODY,AREA);

	clif_displaymessage(fd, msg_txt(sd,1303)); // 大小變更已套用。
	return 0;
}

ACMD_FUNC(sizeall)
{
	int size;
	map_session_data *pl_sd;
	struct s_mapiterator* iter;

	size = atoi(message);
	size = cap_value(size,SZ_SMALL,SZ_BIG);

	iter = mapit_getallusers();
	for( pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter) ) {
		if( pl_sd->state.size != size ) {
			if( pl_sd->state.size ) {
				pl_sd->state.size = SZ_SMALL;
				pc_setpos(pl_sd, pl_sd->mapindex, pl_sd->bl.x, pl_sd->bl.y, CLR_TELEPORT);
			}

			pl_sd->state.size = size;
			if( size == SZ_MEDIUM )
				clif_specialeffect(&pl_sd->bl,EF_BABYBODY,AREA);
			else if( size == SZ_BIG )
				clif_specialeffect(&pl_sd->bl,EF_GIANTBODY,AREA);
		}
	}
	mapit_free(iter);

	clif_displaymessage(fd, msg_txt(sd,1303)); // 大小變更已套用。
	return 0;
}

ACMD_FUNC(sizeguild)
{
	int size = SZ_SMALL, i;
	char guild[NAME_LENGTH];
	map_session_data *pl_sd;
	nullpo_retr(-1, sd);

	memset(guild, '\0', sizeof(guild));

	if( !message || !*message || sscanf(message, "%11d %23[^\n]", &size, guild) < 2 ) {
		clif_displaymessage(fd, msg_txt(sd,1304)); // 請輸入公會名稱/ID（用法: @sizeguild <大小> <公會名稱/ID>）。
		return -1;
	}

	auto g = guild_searchnameid(guild);
	if (!g) {
		clif_displaymessage(fd, msg_txt(sd,94)); // 名稱/ID 不正確，或該公會沒有人在線上。
		return -1;
	}

	size = cap_value(size,SZ_SMALL,SZ_BIG);

	for( i = 0; i < g->guild.max_member; i++ ) {
		if( (pl_sd = g->guild.member[i].sd) && pl_sd->state.size != size ) {
			if( pl_sd->state.size ) {
				pl_sd->state.size = SZ_SMALL;
				pc_setpos(pl_sd, pl_sd->mapindex, pl_sd->bl.x, pl_sd->bl.y, CLR_TELEPORT);
			}

			pl_sd->state.size = size;
			if( size == SZ_MEDIUM )
				clif_specialeffect(&pl_sd->bl,EF_BABYBODY,AREA);
			else if( size == SZ_BIG )
				clif_specialeffect(&pl_sd->bl,EF_GIANTBODY,AREA);
		}
	}

	clif_displaymessage(fd, msg_txt(sd,1303)); // 大小變更已套用。
	return 0;
}

/*==========================================
 * @monsterignore
 * => 讓魔物忽略你。 [Valaris]
 *------------------------------------------*/
ACMD_FUNC(monsterignore)
{
	nullpo_retr(-1, sd);

	if (sd->state.block_action & PCBLOCK_IMMUNE) {
		sd->state.block_action &= ~PCBLOCK_IMMUNE;
		clif_displaymessage(sd->fd, msg_txt(sd,1306)); // 已恢復正常狀態。
	} else {
		sd->state.block_action |= PCBLOCK_IMMUNE;
		clif_displaymessage(sd->fd, msg_txt(sd,1305)); // 你現在對攻擊免疫。
	}

	return 0;
}
/*==========================================
 * @fakename
 * => 給你的角色一個假名。 [Valaris]
 *------------------------------------------*/
ACMD_FUNC(fakename)
{
	nullpo_retr(-1, sd);

	if( !message || !*message )
	{
		if( sd->fakename[0] )
		{
			sd->fakename[0] = '\0';
			clif_name_area(&sd->bl);
			if (sd->disguise)
				clif_name_self(&sd->bl);
			clif_displaymessage(sd->fd, msg_txt(sd,1307)); // 已恢復真實名稱。
			return 0;
		}

		clif_displaymessage(sd->fd, msg_txt(sd,1308)); // 你必須輸入一個名稱。
		return -1;
	}

	if( strlen(message) < 2 )
	{
		clif_displaymessage(sd->fd, msg_txt(sd,1309)); // 假名必須至少兩個字元。
		return -1;
	}

	safestrncpy(sd->fakename, message, sizeof(sd->fakename));
	clif_name_area(&sd->bl);
	if (sd->disguise) // 需要發送另一個封包讓客戶端更新 sd 的名稱
		clif_name_self(&sd->bl);
	clif_displaymessage(sd->fd, msg_txt(sd,1310)); // 假名已啟用。

	return 0;
}

/*==========================================
 * 仙境資源
 *------------------------------------------*/
ACMD_FUNC(mapflag) {
	char flag_name[50];
	short flag = 0, i, j;
	std::string buf;

	nullpo_retr(-1, sd);

	memset(flag_name, '\0', sizeof(flag_name));

	if (!message || !*message || (sscanf(message, "%49s %6hd", flag_name, &flag) < 1)) {
		clif_displaymessage(sd->fd,msg_txt(sd,1311)); // 此地圖已啟用的地圖標記：
		clif_displaymessage(sd->fd,"----------------------------------");
		for( i = MF_MIN; i < MF_MAX; i++ ){
			pds_mapflag_args args = {};

			if( map_getmapflag_name(static_cast<e_mapflag>(i), flag_name) && map_getmapflag_sub( sd->bl.m, static_cast<e_mapflag>(i), &args ) ){
				clif_displaymessage(sd->fd, flag_name);
			}
		}

		clif_displaymessage(sd->fd," ");
		clif_displaymessage(sd->fd,msg_txt(sd,1312)); // 用法: "@mapflag monster_noteleport 1"（0=關 | 1=開）
		clif_displaymessage(sd->fd,msg_txt(sd,1313)); // 輸入 "@mapflag available" 來列出可用的地圖標記。
		return 1;
	}

	// 檢查是否請求了地圖標記列表
	if( strcasecmp(flag_name,"available") ){
		for (i = 0; flag_name[i]; i++) flag_name[i] = (char)tolower(flag_name[i]); //轉為小寫

		enum e_mapflag mapflag = map_getmapflag_by_name(flag_name);

		if( mapflag != MF_INVALID ){
			std::vector<e_mapflag> disabled_mf = { MF_NOSAVE,
												MF_PVP_NIGHTMAREDROP,
												MF_RESTRICTED,
												MF_NOCOMMAND,
												MF_BEXP,
												MF_JEXP,
												MF_BATTLEGROUND,
												MF_SKILL_DAMAGE,
												MF_SKILL_DURATION };

#ifdef Pandas_Mapflags
			// 遍歷 mapflag_config 地圖標記配置,
			// 將其中 block_atcmd 為 true 的 mapflag 加入 disabled_mf
			for (const auto& it : mapflag_config) {
				if (it.second.block_atcmd) {
					disabled_mf.insert(disabled_mf.begin(), it.first);
				}
			}
#endif // Pandas_Mapflags

			if (flag > 0 && util::vector_exists(disabled_mf, mapflag)) {
				sprintf(atcmd_output,"[ @mapflag ] %s flag cannot be enabled as it requires unique values.", flag_name);
				clif_displaymessage(sd->fd,atcmd_output);
			} else {
				map_setmapflag(sd->bl.m, mapflag, flag != 0);
				sprintf(atcmd_output,"[ @mapflag ] %s flag has been set to %s value = %hd",flag_name,flag?"On":"Off",flag);
				clif_displaymessage(sd->fd,atcmd_output);
			}
			return 0;
		}else{
			clif_displaymessage(sd->fd, msg_txt(sd, 1314)); // 無效的標記名稱或標記。
			clif_displaymessage(sd->fd, msg_txt(sd, 1313)); // 輸入 "@mapflag available" 來列出可用的地圖標記。
			return 1;
		}
	}

	clif_displaymessage(sd->fd,msg_txt(sd,1315)); // 可用的標記：
	clif_displaymessage(sd->fd,"----------------------------------");
	for( i = MF_MIN, j = 0; i < MF_MAX; i++ ){
		if( map_getmapflag_name( static_cast<e_mapflag>(i), flag_name ) ){
			buf.append(flag_name);

			if( (i + 1) < MF_MAX )
				buf.append(", ");

			j++;
		}

		if( i > MF_MIN && ( j == 6 || ( i + 1 ) == MF_MAX ) ){
			clif_displaymessage(sd->fd, buf.c_str() );
			buf.clear();
			j = 0;
		}
	}
	clif_displaymessage(sd->fd, msg_txt(sd, 1312)); // 用法: "@mapflag monster_noteleport 1"（0=關 | 1=開）

	return 0;
}

/*===================================
 * Remove some messages
 *-----------------------------------*/
ACMD_FUNC(showexp)
{
	if (sd->state.showexp) {
		sd->state.showexp = 0;
		clif_displaymessage(fd, msg_txt(sd,1316)); // Gained exp will not be shown.
		return 0;
	}

	sd->state.showexp = 1;
	clif_displaymessage(fd, msg_txt(sd,1317)); // Gained exp is now shown.
	return 0;
}

ACMD_FUNC(showzeny)
{
	if (sd->state.showzeny) {
		sd->state.showzeny = 0;
		clif_displaymessage(fd, msg_txt(sd,1318)); // Gained zeny will not be shown.
		return 0;
	}

	sd->state.showzeny = 1;
	clif_displaymessage(fd, msg_txt(sd,1319)); // Gained zeny is now shown.
	return 0;
}

ACMD_FUNC(showdelay)
{
	if (sd->state.showdelay) {
		sd->state.showdelay = 0;
		clif_displaymessage(fd, msg_txt(sd,1320)); // Skill delay failures will not be shown.
		return 0;
	}

	sd->state.showdelay = 1;
	clif_displaymessage(fd, msg_txt(sd,1321)); // Skill delay failures are now shown.
	return 0;
}

/*==========================================
 * Duel organizing functions [LuzZza]
 *
 * @duel [limit|nick] - create a duel
 * @invite <nick> - invite player
 * @accept - accept invitation
 * @reject - reject invitation
 * @leave - leave duel
 *------------------------------------------*/
ACMD_FUNC(invite)
{
	unsigned int did = sd->duel_group;
	map_session_data *target_sd = nullptr;

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));
	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		sprintf(atcmd_output, msg_txt(sd, 435), command); // Please enter a player name (usage: %s <char name>).
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if(did == 0 || !duel_exist(did) ) {
		clif_displaymessage(fd, msg_txt(sd,350)); // "Duel: @invite without @duel."
		return 0;
	}

	if( !duel_check_player_limit( duel_get_duelid(did) ) ){
		clif_displaymessage(fd, msg_txt(sd,351)); // "Duel: Limit of players is reached."
		return 0;
	}

	if((target_sd = map_nick2sd(atcmd_player_name, true)) == nullptr) {
		clif_displaymessage(fd, msg_txt(sd,352)); // "Duel: Player not found."
		return 0;
	}

	if(target_sd->duel_group > 0 || target_sd->duel_invite > 0) {
		clif_displaymessage(fd, msg_txt(sd,353)); // "Duel: Player already in duel."
		return 0;
	}

	if(battle_config.duel_only_on_same_map && target_sd->bl.m != sd->bl.m)
	{
		sprintf(atcmd_output, msg_txt(sd,364), atcmd_player_name); // Duel: You can't invite %s because he/she isn't on the same map.
		clif_displaymessage(fd, atcmd_output);
		return 0;
	}

	duel_invite(did, sd, target_sd);
	clif_displaymessage(fd, msg_txt(sd,354)); // "Duel: Invitation has been sent."
	return 0;
}

ACMD_FUNC(duel)
{
	unsigned int maxpl = 0;

	if(sd->duel_group > 0) {
		duel_showinfo(sd->duel_group, sd);
		return 0;
	}

	if(sd->duel_invite > 0) {
		clif_displaymessage(fd, msg_txt(sd,355)); // "Duel: @duel without @reject."
		return 0;
	}

	if(!duel_checktime(sd)) {
		char output[CHAT_SIZE_MAX];
		sprintf(output, msg_txt(sd,356), battle_config.duel_time_interval); // "Duel: You can take part in duel only one time per %d minutes."
		clif_displaymessage(fd, output);
		return 0;
	}

	if( message[0] ) {
		if(sscanf(message, "%11u", &maxpl) >= 1) {
			if(maxpl < 2 || maxpl > 65535) {
				clif_displaymessage(fd, msg_txt(sd,357)); // "Duel: Invalid value."
				return 0;
			}
			duel_create(sd, maxpl);
		} else {
			map_session_data *target_sd = nullptr;

			memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));
			memset(atcmd_output, '\0', sizeof(atcmd_output));

			if (sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
				sprintf(atcmd_output, msg_txt(sd, 435), command); // Please enter a player name (usage: %s <char name>).
				clif_displaymessage(fd, atcmd_output);
				return -1;
			}

			target_sd = map_nick2sd(atcmd_player_name,true);

			if(target_sd != nullptr) {
				unsigned int newduel;
				if((newduel = duel_create(sd, 2)) != -1) {
					if(target_sd->duel_group > 0 ||	target_sd->duel_invite > 0) {
						clif_displaymessage(fd, msg_txt(sd,353)); // "Duel: Player already in duel."
						return 0;
					}
					duel_invite(newduel, sd, target_sd);
					clif_displaymessage(fd, msg_txt(sd,354)); // "Duel: Invitation has been sent."
				}
			} else {
				clif_displaymessage(fd, msg_txt(sd,352)); // "Duel: Player not found."
				return 0;
			}
		}
	} else
		duel_create(sd, 0);

	return 0;
}


ACMD_FUNC(leave)
{
	if(sd->duel_group <= 0) {
		clif_displaymessage(fd, msg_txt(sd,358)); // "Duel: @leave without @duel."
		return 0;
	}

	duel_leave(sd->duel_group, sd);
	clif_displaymessage(fd, msg_txt(sd,359)); // "Duel: You left the duel."
	return 0;
}

ACMD_FUNC(accept)
{
	if(!duel_checktime(sd)) {
		char output[CHAT_SIZE_MAX];
		sprintf(output, msg_txt(sd,356), battle_config.duel_time_interval); // "Duel: You can take part in duel only one time per %d minutes."
		clif_displaymessage(fd, output);
		return 0;
	}

	if(sd->duel_invite <= 0 || !duel_exist(sd->duel_invite) ) {
		clif_displaymessage(fd, msg_txt(sd,360)); // "Duel: @accept without invititation."
		return 0;
	}

	if( !duel_check_player_limit( duel_get_duelid( sd->duel_invite ) ) )
	{
		clif_displaymessage(fd, msg_txt(sd,351)); // "Duel: Limit of players is reached."
		return 0;
	}

	duel_accept(sd->duel_invite, sd);
	clif_displaymessage(fd, msg_txt(sd,361)); // "Duel: Invitation has been accepted."
	return 0;
}

ACMD_FUNC(reject)
{
	if(sd->duel_invite <= 0) {
		clif_displaymessage(fd, msg_txt(sd,362)); // "Duel: @reject without invititation."
		return 0;
	}

	duel_reject(sd->duel_invite, sd);
	clif_displaymessage(fd, msg_txt(sd,363)); // "Duel: Invitation has been rejected."
	return 0;
}

/*===================================
 * Cash Points
 *-----------------------------------*/
ACMD_FUNC(cash)
{
	char output[128];
	int value;
	int ret=0;
	nullpo_retr(-1, sd);

	// [自由仙境] 2026-10-10 全面停用: 任何群組 (含 all_commands／#cash／#points／主控台) 都不可增減商城／Kafra 點數
	clif_displaymessage(fd, "商城點數（P點）／Kafra 點數相關 GM 指令已全面停用。");
	ShowWarning("atcommand: blocked '%s %s' on char '%s' (AID %d).\n", command, message ? message : "", sd->status.name, sd->status.account_id);
	return -1;

	// 由於沒有 cashpoint 更新封包, 我們需要像這樣強制更新
	if( sd->state.cashshop_open ){
		clif_displaymessage(fd, msg_txt(sd, 1376)); // Please close the cashshop before using this command.
		return -1;
	}

	if( !message || !*message || (value = atoi(message)) == 0 ) {
		clif_displaymessage(fd, msg_txt(sd,1322)); // Please enter an amount.
		return -1;
	}

	parent_cmd = atcommand_alias_db.checkAlias(command+1);

	if( !strcmpi(parent_cmd,"cash") )
	{
		if( value > 0 ) {
			if( (ret=pc_getcash(sd, value, 0, LOG_TYPE_COMMAND)) >= 0){
				// 若此選項被設定, 訊息已由 pc 函式送出
				if( !battle_config.cashshop_show_points ){
					sprintf(output, msg_txt(sd,505), ret, sd->cashPoints); // Gained %d cash points. Total %d points.
					clif_messagecolor(&sd->bl, color_table[COLOR_LIGHT_GREEN], output, false, SELF);
				}
			}
			else clif_displaymessage(fd, msg_txt(sd,149)); // Impossible to increase the number/value.
		} else {
			if (-value > sd->cashPoints) //透過指令, 若 cash < value, 則強制移除全部
				value = -sd->cashPoints;
			if( (ret=pc_paycash(sd, -value, 0, LOG_TYPE_COMMAND)) >= 0){
				// 若此選項被設定, 訊息已由 pc 函式送出
				if( !battle_config.cashshop_show_points ){
					sprintf(output, msg_txt(sd,410), ret, sd->cashPoints); // Removed %d cash points. Total %d points.
					clif_messagecolor(&sd->bl, color_table[COLOR_LIGHT_GREEN], output, false, SELF);
				}
			}
			else clif_displaymessage(fd, msg_txt(sd,41)); // Unable to decrease the number/value.
		}
	}
	else
	{ // @points
		if( value > 0 ) {
			if( (ret=pc_getcash(sd, 0, value, LOG_TYPE_COMMAND)) >= 0){
				sprintf(output, msg_txt(sd,506), ret, sd->kafraPoints); // Gained %d kafra points. Total %d points.
				clif_messagecolor(&sd->bl, color_table[COLOR_LIGHT_GREEN], output, false, SELF);
			}
			else clif_displaymessage(fd, msg_txt(sd,149)); // Impossible to increase the number/value.
		} else {
			if (-value > sd->kafraPoints) //By command, if cash < value, force it to remove all
				value = -sd->kafraPoints;
			if( (ret=pc_paycash(sd, 0, -value, LOG_TYPE_COMMAND)) >= 0){
				sprintf(output, msg_txt(sd,411), ret, sd->kafraPoints); // Removed %d kafra points. Total %d points.
				clif_messagecolor(&sd->bl, color_table[COLOR_LIGHT_GREEN], output, false, SELF);
			}
			else clif_displaymessage(fd, msg_txt(sd,41)); // Unable to decrease the number/value.
		}
	}

	return 0;
}

// @clone/@slaveclone/@evilclone <playername> [Valaris]
ACMD_FUNC(clone)
{
	int x=0,y=0,flag=0,master=0,i=0;
	map_session_data *pl_sd=nullptr;

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(sd->fd,msg_txt(sd,1323)); // You must enter a player name or ID.
		return 0;
	}

	if((pl_sd=map_nick2sd(atcmd_player_name,true)) == nullptr && (pl_sd=map_charid2sd(atoi(atcmd_player_name))) == nullptr) {
		clif_displaymessage(fd, msg_txt(sd,3));	// 找不到角色。
		return 0;
	}

	if(pc_get_group_level(pl_sd) > pc_get_group_level(sd)) {
		clif_displaymessage(fd, msg_txt(sd,126));	// Cannot clone a player of higher GM level than yourself.
		return 0;
	}

	parent_cmd = atcommand_alias_db.checkAlias(command+1);

	if (strcmpi(parent_cmd, "clone") == 0)
		flag = 1;
	else if (strcmpi(parent_cmd, "slaveclone") == 0) {
		flag = 2;
		if(pc_isdead(sd)){
		    clif_displaymessage(fd, msg_txt(sd,129+flag*2));
		    return 0;
		}
		master = sd->bl.id;
		if (battle_config.atc_slave_clone_limit
			&& mob_countslave(&sd->bl) >= battle_config.atc_slave_clone_limit) {
			clif_displaymessage(fd, msg_txt(sd,127));	// You've reached your slave clones limit.
			return 0;
		}
	}

	do {
		x = sd->bl.x + rnd_value(-5, 5);
		y = sd->bl.y + rnd_value(-5, 5);
	} while (map_getcell(sd->bl.m,x,y,CELL_CHKNOPASS) && i++ < 10);

	if (i >= 10) {
		x = sd->bl.x;
		y = sd->bl.y;
	}

	if((x = mob_clone_spawn(pl_sd, sd->bl.m, x, y, "", master, MD_NONE, flag?1:0, 0)) > 0) {
		clif_displaymessage(fd, msg_txt(sd,128+flag*2));	// Evil Clone spawned. Clone spawned. Slave clone spawned.
		return 0;
	}
	clif_displaymessage(fd, msg_txt(sd,129+flag*2));	// Unable to spawn evil clone. Unable to spawn clone. Unable to spawn slave clone.
	return 0;
}

/*=====================================
 * Autorejecting Invites/Deals [LuzZza]
 * Usage: @noask
 *-------------------------------------*/
ACMD_FUNC(noask)
{
	if(sd->state.noask) {
		clif_displaymessage(fd, msg_txt(sd,391)); // Autorejecting is deactivated.
		sd->state.noask = 0;
	} else {
		clif_displaymessage(fd, msg_txt(sd,390)); // Autorejecting is activated.
		sd->state.noask = 1;
	}

	return 0;
}

/*=====================================
 * Send a @request message to all GMs of lowest_gm_level.
 * Usage: @request <petition>
 *-------------------------------------*/
ACMD_FUNC(request)
{
	if (!message || !*message) {
		clif_displaymessage(sd->fd,msg_txt(sd,277));	// Usage: @request <petition/message to online GMs>.
		return -1;
	}

	sprintf(atcmd_output, msg_txt(sd,278), message);	// (@request): %s
	intif_wis_message_to_gm(sd->status.name, PC_PERM_RECEIVE_REQUESTS, atcmd_output);
	clif_messagecolor(&sd->bl, color_table[COLOR_LIGHT_GREEN], atcmd_output, false, SELF);
	clif_displaymessage(sd->fd,msg_txt(sd,279));	// @request sent.
	return 0;
}

/*==========================================
 * Feel (SG designated maps) Reset [HiddenDragon]
 *------------------------------------------*/
ACMD_FUNC(feelreset)
{
	if ((sd->class_&MAPID_UPPERMASK) != MAPID_STAR_GLADIATOR) {
		clif_displaymessage(sd->fd,msg_txt(sd,35));	// You can't use this command with this class.
		return -1;
	}

	pc_resetfeel(sd);
	clif_displaymessage(fd, msg_txt(sd,1324)); // Reset 'Feeling' maps.

	return 0;
}

/*==========================================
 * Hate (SG designated monsters) Reset
 *------------------------------------------*/
ACMD_FUNC(hatereset)
{
	if ((sd->class_&MAPID_UPPERMASK) != MAPID_STAR_GLADIATOR) {
		clif_displaymessage(sd->fd,msg_txt(sd,35));	// You can't use this command with this class.
		return -1;
	}

	pc_resethate(sd);
	clif_displaymessage(fd, msg_txt(sd,1515)); // Reset 'Hatred' monsters.

	return 0;
}

/*==========================================
 * AUCTION SYSTEM
 *------------------------------------------*/
ACMD_FUNC(auction)
{
	nullpo_ret(sd);

	if (!battle_config.feature_auction) {
		clif_messagecolor(&sd->bl, color_table[COLOR_RED], msg_txt(sd, 517), false, SELF);
		return 0;
	}

	clif_Auction_openwindow(sd);

	return 0;
}

/*==========================================
 * Kill Steal Protection
 *------------------------------------------*/
ACMD_FUNC(ksprotection)
{
	nullpo_retr(-1,sd);

	if( sd->state.noks ) {
		sd->state.noks = 0;
		clif_displaymessage(fd, msg_txt(sd,1325)); // [ K.S Protection Inactive ]
	}
	else
	{
		if( !message || !*message || !strcmpi(message, "party") )
		{ // Default is Party
			sd->state.noks = 2;
			clif_displaymessage(fd, msg_txt(sd,1326)); // [ K.S Protection Active - Option: Party ]
		}
		else if( !strcmpi(message, "self") )
		{
			sd->state.noks = 1;
			clif_displaymessage(fd, msg_txt(sd,1327)); // [ K.S Protection Active - Option: Self ]
		}
		else if( !strcmpi(message, "guild") )
		{
			sd->state.noks = 3;
			clif_displaymessage(fd, msg_txt(sd,1328)); // [ K.S Protection Active - Option: Guild ]
		}
		else
			clif_displaymessage(fd, msg_txt(sd,1329)); // Usage: @noks <self|party|guild>
	}
	return 0;
}
/*==========================================
 * Map Kill Steal Protection Setting
 *------------------------------------------*/
ACMD_FUNC(allowks)
{
	nullpo_retr(-1,sd);

	if( map_getmapflag(sd->bl.m, MF_ALLOWKS) ) {
		map_setmapflag(sd->bl.m, MF_ALLOWKS, false);
		clif_displaymessage(fd, msg_txt(sd,1330)); // [ Map K.S Protection Active ]
	} else {
		map_setmapflag(sd->bl.m, MF_ALLOWKS, true);
		clif_displaymessage(fd, msg_txt(sd,1331)); // [ Map K.S Protection Inactive ]
	}
	return 0;
}

ACMD_FUNC(resetstat)
{
	nullpo_retr(-1, sd);

	pc_resetstate(sd);
	sprintf(atcmd_output, msg_txt(sd,207), sd->status.name); // '%s' stats points reset.
	clif_displaymessage(fd, atcmd_output);
	return 0;
}

ACMD_FUNC(resetskill)
{
	nullpo_retr(-1,sd);

	pc_resetskill(sd,1);
	sprintf(atcmd_output, msg_txt(sd,206), sd->status.name); // '%s' skill points reset.
	clif_displaymessage(fd, atcmd_output);
	return 0;
}

/*==========================================
 * #storagelist: Displays the items list of a player's storage.
 * #cartlist: Displays contents of target's cart.
 * #itemlist: Displays contents of target's inventory.
 *------------------------------------------*/
ACMD_FUNC(itemlist)
{
	int i, j, count, counter;
	const char* location;
	struct item* items;
	int size;
	StringBuf buf;

	nullpo_retr(-1, sd);

	parent_cmd = atcommand_alias_db.checkAlias(command+1);

	if( strcmp(parent_cmd, "storagelist") == 0 ) {
		location = "storage";
		items = sd->storage.u.items_storage;
		size = sd->storage.max_amount;
	} else if( strcmp(parent_cmd, "cartlist") == 0 ) {
		location = "cart";
		items = sd->cart.u.items_cart;
		size = MAX_CART;
	} else if( strcmp(parent_cmd, "itemlist") == 0 ) {
		location = "inventory";
		items = sd->inventory.u.items_inventory;
		size = MAX_INVENTORY;
	} else
		return 1;

	StringBuf_Init(&buf);

	count = 0; // 已佔用的總欄位數
	counter = 0; // 找到的道具總數
	for( i = 0; i < size; ++i ) {
		struct item* it = &items[i];

		if( it->nameid == 0  )
			continue;

		std::shared_ptr<item_data> itd = item_db.find(it->nameid);

		if (itd == nullptr)
			continue;

		counter += it->amount;
		count++;

		if( count == 1 ) {
			StringBuf_Printf(&buf, msg_txt(sd,1332), location, sd->status.name); // ------ %s items list of '%s' ------
			clif_displaymessage(fd, StringBuf_Value(&buf));
			StringBuf_Clear(&buf);
		}

		StringBuf_Printf(&buf, "%d %s (%s, id: %u)", it->amount, item_db.create_item_link( *it ).c_str(), itd->name.c_str(), it->nameid);

		if( it->equip ) {
			char equipstr[CHAT_SIZE_MAX];

			strcpy(equipstr, msg_txt(sd,1333)); // | Equipped:
			if( it->equip&EQP_GARMENT )
				strcat(equipstr, msg_txt(sd,1334)); // Robe,
			if( it->equip&EQP_ACC_L )
				strcat(equipstr, msg_txt(sd,1335)); // Left Accessory,
			if( it->equip&EQP_ARMOR )
				strcat(equipstr, msg_txt(sd,1336)); // Body/Armor,
			if( (it->equip&EQP_ARMS) == EQP_HAND_R )
				strcat(equipstr, msg_txt(sd,1337)); // Right Hand,
			if( (it->equip&EQP_ARMS) == EQP_HAND_L )
				strcat(equipstr, msg_txt(sd,1338)); // Left Hand,
			if( (it->equip&EQP_ARMS) == EQP_ARMS )
				strcat(equipstr, msg_txt(sd,1339)); // Both Hands,
			if( it->equip&EQP_SHOES )
				strcat(equipstr, msg_txt(sd,1340)); // Shoes,
			if( it->equip&EQP_ACC_R )
				strcat(equipstr, msg_txt(sd,1341)); // Right Accessory,
			if( (it->equip&EQP_HELM) == EQP_HEAD_LOW )
				strcat(equipstr, msg_txt(sd,1342)); // 下頭飾,
			if( (it->equip&EQP_HELM) == EQP_HEAD_TOP )
				strcat(equipstr, msg_txt(sd,1343)); // 上頭飾,
			if( (it->equip&EQP_HELM) == (EQP_HEAD_LOW|EQP_HEAD_TOP) )
				strcat(equipstr, msg_txt(sd,1344)); // 上/下頭飾,
			if( (it->equip&EQP_HELM) == EQP_HEAD_MID )
				strcat(equipstr, msg_txt(sd,1345)); // 中頭飾,
			if( (it->equip&EQP_HELM) == (EQP_HEAD_LOW|EQP_HEAD_MID) )
				strcat(equipstr, msg_txt(sd,1346)); // 中/下頭飾,
			if( (it->equip&EQP_HELM) == EQP_HELM )
				strcat(equipstr, msg_txt(sd,1347)); // 上/中/下頭飾,
			if( (it->equip&EQP_COSTUME_HELM) == EQP_COSTUME_HEAD_LOW )
				strcat(equipstr, msg_txt(sd,518)); // 下時裝頭飾,
			if( (it->equip&EQP_COSTUME_HELM) == EQP_COSTUME_HEAD_TOP )
				strcat(equipstr, msg_txt(sd,519)); // 上時裝頭飾,
			if( (it->equip&EQP_COSTUME_HELM) == (EQP_COSTUME_HEAD_LOW|EQP_COSTUME_HEAD_TOP) )
				strcat(equipstr, msg_txt(sd,520)); // 上/下時裝頭飾,
			if( (it->equip&EQP_COSTUME_HELM) == EQP_COSTUME_HEAD_MID )
				strcat(equipstr, msg_txt(sd,521)); // 中時裝頭飾,
			if( (it->equip&EQP_COSTUME_HELM) == (EQP_COSTUME_HEAD_LOW|EQP_COSTUME_HEAD_MID) )
				strcat(equipstr, msg_txt(sd,522)); // 中/下時裝頭飾,
			if( (it->equip&EQP_COSTUME_HELM) == EQP_COSTUME_HELM )
				strcat(equipstr, msg_txt(sd,523)); // 上/中/下時裝頭飾,
			if( it->equip&EQP_COSTUME_GARMENT )
				strcat(equipstr, msg_txt(sd,524)); // 時裝披風,
			//if( it->equip&EQP_COSTUME_FLOOR )
				//strcat(equipstr, msg_txt(sd,525)); // 時裝地板,
			if( it->equip&EQP_AMMO )
				strcat(equipstr, msg_txt(sd,526)); // 彈藥,
			if( it->equip&EQP_SHADOW_ARMOR )
				strcat(equipstr, msg_txt(sd,527)); // 影子身體,
			if( (it->equip&EQP_SHADOW_ARMS) == EQP_SHADOW_WEAPON )
				strcat(equipstr, msg_txt(sd,528)); // 影子右手,
			if( (it->equip&EQP_SHADOW_ARMS) == EQP_SHADOW_SHIELD )
				strcat(equipstr, msg_txt(sd,529)); // 影子左手,
			if( (it->equip&EQP_SHADOW_ARMS) == EQP_SHADOW_ARMS )
				strcat(equipstr, msg_txt(sd,530)); // 影子雙手,
			if( it->equip&EQP_SHADOW_SHOES )
				strcat(equipstr, msg_txt(sd,531)); // 影子鞋子,
			if( it->equip&EQP_SHADOW_ACC_R )
				strcat(equipstr, msg_txt(sd,532)); // 影子右飾品,
			if( it->equip&EQP_SHADOW_ACC_L )
				strcat(equipstr, msg_txt(sd,533)); // 影子左飾品,
			// 移除末尾的 ', '
			equipstr[strlen(equipstr) - 2] = '\0';
			StringBuf_AppendStr(&buf, equipstr);
		}

		clif_displaymessage(fd, StringBuf_Value(&buf));
		StringBuf_Clear(&buf);

		if( it->card[0] == CARD0_PET ) { // 寵物蛋
			if (it->card[3]&1)
				StringBuf_Printf(&buf, msg_txt(sd,1348), (unsigned int)MakeDWord(it->card[1], it->card[2])); //  -> (寵物蛋, 寵物ID: %u, 已命名)
			else
				StringBuf_Printf(&buf, msg_txt(sd,1349), (unsigned int)MakeDWord(it->card[1], it->card[2])); //  -> (寵物蛋, 寵物ID: %u, 未命名)
		} else if(it->card[0] == CARD0_FORGE) { // 鍛造物品
			StringBuf_Printf(&buf, msg_txt(sd,1350), (unsigned int)MakeDWord(it->card[2], it->card[3]), it->card[1]>>8, it->card[1]&0x0f); //  -> (鍛造物品, 製作者ID: %u, 星星碎片 %d, 屬性 %d)
		} else if(it->card[0] == CARD0_CREATE) { // 製作物品
			StringBuf_Printf(&buf, msg_txt(sd,1351), (unsigned int)MakeDWord(it->card[2], it->card[3])); //  -> (製作物品, 製作者ID: %u)
		} else { // 普通物品
			int counter2 = 0;

			for( j = 0; j < itd->slots; ++j ) {
				if( it->card[j] == 0 )
					continue;

				std::shared_ptr<item_data> card = item_db.find(it->card[j]);

				if (card == nullptr)
					continue;

				counter2++;

				if( counter2 == 1 )
					StringBuf_AppendStr(&buf, msg_txt(sd,1352)); //  -> (卡片:

				if( counter2 != 1 )
					StringBuf_AppendStr(&buf, ", ");

				StringBuf_Printf(&buf, "#%d %s (id: %u)", counter2, item_db.create_item_link( card ).c_str(), card->nameid);
			}

			if( counter2 > 0 )
				StringBuf_AppendStr(&buf, ")");
		}

		if( StringBuf_Length(&buf) > 0 )
			clif_displaymessage(fd, StringBuf_Value(&buf));

		StringBuf_Clear(&buf);
	}

	if( count == 0 )
		StringBuf_Printf(&buf, msg_txt(sd,1353), location); // 在此玩家的 %s 中未找到物品。
	else
		StringBuf_Printf(&buf, msg_txt(sd,1354), counter, count, location); // 在 %d 個 %s 欄位中找到了 %d 個物品。

	clif_displaymessage(fd, StringBuf_Value(&buf));

	StringBuf_Destroy(&buf);

	return 0;
}

ACMD_FUNC(stats)
{
	char job_jobname[100];
	char output[CHAT_SIZE_MAX];
	int i;
	struct {
		const char* format;
		int value;
	} output_table[] = {
		{ "Base Level - %d", 0 },
		{ nullptr, 0 },
		{ "Hp - %d", 0 },
		{ "MaxHp - %d", 0 },
		{ "Sp - %d", 0 },
		{ "MaxSp - %d", 0 },
		{ "Ap - %d", 0 },
		{ "MaxAp - %d", 0 },
		{ "Str - %3d", 0 },
		{ "Agi - %3d", 0 },
		{ "Vit - %3d", 0 },
		{ "Int - %3d", 0 },
		{ "Dex - %3d", 0 },
		{ "Luk - %3d", 0 },
		{ "Pow - %3d", 0 },
		{ "Sta - %3d", 0 },
		{ "Wis - %3d", 0 },
		{ "Spl - %3d", 0 },
		{ "Con - %3d", 0 },
		{ "Crt - %3d", 0 },
		{ "Zeny - %d", 0 },
		{ "Free Status Points - %d", 0 },
		{ "Free Trait Points - %d", 0 },
		{ "Free Skill Points - %d", 0 },
		{ "JobChangeLvl (2nd) - %d", 0 },
		{ "JobChangeLvl (3rd) - %d", 0 },
		{ "JobChangeLvl (4th) - %d", 0 },
		{ nullptr, 0 }
	};

	memset(job_jobname, '\0', sizeof(job_jobname));
	memset(output, '\0', sizeof(output));

	//直接以變數進行陣列初始化並非標準 C 語言所允許的。
	output_table[0].value = sd->status.base_level;
	output_table[1].format = job_jobname;
	output_table[1].value = sd->status.job_level;
	output_table[2].value = sd->status.hp;
	output_table[3].value = sd->status.max_hp;
	output_table[4].value = sd->status.sp;
	output_table[5].value = sd->status.max_sp;
	output_table[6].value = sd->status.ap;
	output_table[7].value = sd->status.max_ap;
	output_table[8].value = sd->status.str;
	output_table[9].value = sd->status.agi;
	output_table[10].value = sd->status.vit;
	output_table[11].value = sd->status.int_;
	output_table[12].value = sd->status.dex;
	output_table[13].value = sd->status.luk;
	output_table[14].value = sd->status.pow;
	output_table[15].value = sd->status.sta;
	output_table[16].value = sd->status.wis;
	output_table[17].value = sd->status.spl;
	output_table[18].value = sd->status.con;
	output_table[19].value = sd->status.crt;
	output_table[20].value = sd->status.zeny;
	output_table[21].value = sd->status.status_point;
	output_table[22].value = sd->status.trait_point;
	output_table[23].value = sd->status.skill_point;
	output_table[24].value = sd->change_level_2nd;
	output_table[25].value = sd->change_level_3rd;
	output_table[26].value = sd->change_level_4th;

	sprintf(job_jobname, "Job - %s %s", job_name(sd->status.class_), "(level %d)");
	sprintf(output, msg_txt(sd,53), sd->status.name); // '%s' 的狀態:

	clif_displaymessage(fd, output);

	for (i = 0; output_table[i].format != nullptr; i++) {
		sprintf(output, output_table[i].format, output_table[i].value);
		clif_displaymessage(fd, output);
	}

	return 0;
}

ACMD_FUNC(delitem)
{
	char item_name[100];
	int amount = 0, idx;

	nullpo_retr(-1, sd);

	if( !message || !*message || ( sscanf(message, "\"%99[^\"]\" %11d", item_name, &amount) < 2 && sscanf(message, "%99s %11d", item_name, &amount) < 2 ) || amount < 1 )
	{
		clif_displaymessage(fd, msg_txt(sd,1355)); // 請輸入物品名稱/ID、數量和玩家名稱 (用法: #delitem <玩家> <物品名稱或ID> <數量>)。
		return -1;
	}

	std::shared_ptr<item_data> id = item_db.searchname( item_name );

	if( id == nullptr ){
		id = item_db.find( strtoul( item_name, nullptr, 10 ) );
	}

	if( id == nullptr ){
		clif_displaymessage(fd, msg_txt(sd,19)); // 無效的物品ID或名稱。
		return -1;
	}

	t_itemid nameid = id->nameid;
	int total = amount;

	// 刪除物品
	while( amount && ( idx = pc_search_inventory(sd, nameid) ) != -1 )
	{
		int delamount = ( amount < sd->inventory.u.items_inventory[idx].amount ) ? amount : sd->inventory.u.items_inventory[idx].amount;

		if( sd->inventory_data[idx]->type == IT_PETEGG && sd->inventory.u.items_inventory[idx].card[0] == CARD0_PET )
		{// 刪除寵物
			intif_delete_petdata(MakeDWord(sd->inventory.u.items_inventory[idx].card[1], sd->inventory.u.items_inventory[idx].card[2]));
		}
		pc_delitem(sd, idx, delamount, 0, 0, LOG_TYPE_COMMAND);

		amount-= delamount;
	}

	// 通知目標
	sprintf(atcmd_output, msg_txt(sd,113), total-amount); // %d 個物品被 GM 移除了。
	clif_displaymessage(sd->fd, atcmd_output);

	// 通知來源
	if( amount == total )
	{
		clif_displaymessage(fd, msg_txt(sd,116)); // 角色沒有該物品。
	}
	else if( amount )
	{
		sprintf(atcmd_output, msg_txt(sd,115), total-amount, total-amount, total); // 已移除 %d 個物品。玩家在 %d 個物品中只有 %d 個。
		clif_displaymessage(fd, atcmd_output);
	}
	else
	{
		sprintf(atcmd_output, msg_txt(sd,114), total); // 已從玩家身上移除 %d 個物品。
		clif_displaymessage(fd, atcmd_output);
	}

	return 0;
}

/*==========================================
 * 自訂字型
 *------------------------------------------*/
ACMD_FUNC(font)
{
	int font_id;
	nullpo_retr(-1,sd);

	font_id = atoi(message);
	if( font_id == 0 ) {
		if( sd->status.font ) {
			sd->status.font = 0;
			clif_displaymessage(fd, msg_txt(sd,1356)); // 已恢復為正常字型。
			clif_font(sd);
		} else {
			clif_displaymessage(fd, msg_txt(sd,1357)); // 使用 @font <1-9> 來變更您的訊息字型。
			clif_displaymessage(fd, msg_txt(sd,1358)); // 使用 0 或不帶參數以恢復為正常字型。
		}
	} else if( font_id < 0 || font_id > 9 )
		clif_displaymessage(fd, msg_txt(sd,1359)); // 無效的字型。請使用 0 到 9 之間的數值。
	else if( font_id != sd->status.font ) {
		sd->status.font = font_id;
		clif_font(sd);
		clif_displaymessage(fd, msg_txt(sd,1360)); // 字型已變更。
	} else
		clif_displaymessage(fd, msg_txt(sd,1361)); // 已經正在使用此字型。

	return 0;
}

/*==========================================
 * type: 1 = 指令 (@), 2 = 角色指令 (#)
 *------------------------------------------*/
static void atcommand_commands_sub(map_session_data* sd, const int fd, AtCommandType type)
{
	char line_buff[CHATBOX_SIZE];
	char* cur = line_buff;
	AtCommandInfo* cmd;
	DBIterator *iter = db_iterator(atcommand_db);
	int count = 0;

	memset(line_buff,' ',CHATBOX_SIZE);
	line_buff[CHATBOX_SIZE-1] = 0;

	clif_displaymessage(fd, msg_txt(sd,273)); // "可用的指令:"

	for (cmd = (AtCommandInfo*)dbi_first(iter); dbi_exists(iter); cmd = (AtCommandInfo*)dbi_next(iter)) {
		unsigned int slen = 0;

		switch( type ) {
			case COMMAND_CHARCOMMAND:
				if( cmd->char_groups[sd->group->index] == 0 )
					continue;
				break;
			case COMMAND_ATCOMMAND:
				if( cmd->at_groups[sd->group->index] == 0 )
					continue;
				break;
			default:
				continue;
		}


		slen = strlen(cmd->command);

		// 如果指令無法放入文字緩衝區則刷新它
		if (slen + cur - line_buff >= CHATBOX_SIZE) {
			clif_displaymessage(fd,line_buff);
			cur = line_buff;
			memset(line_buff,' ',CHATBOX_SIZE);
			line_buff[CHATBOX_SIZE-1] = 0;
		}

		memcpy(cur,cmd->command,slen);
		cur += slen+(10-slen%10);

		count++;
	}
	dbi_destroy(iter);
	clif_displaymessage(fd,line_buff);

	if ( atcmd_binding_count ) {
		int i, count_bind, gm_lvl = pc_get_group_level(sd);
		for( i = count_bind = 0; i < atcmd_binding_count; i++ ) {
			if ( gm_lvl >= ( (type - 1) ? atcmd_binding[i]->level2 : atcmd_binding[i]->level ) ) {
				unsigned int slen = strlen(atcmd_binding[i]->command);
				if ( count_bind == 0 ) {
					cur = line_buff;
					memset(line_buff,' ',CHATBOX_SIZE);
					line_buff[CHATBOX_SIZE-1] = 0;
					clif_displaymessage(fd, "-----------------");
					clif_displaymessage(fd, msg_txt(sd,509)); // 腳本綁定的指令:
				}
				if (slen + cur - line_buff >= CHATBOX_SIZE) {
					clif_displaymessage(fd,line_buff);
					cur = line_buff;
					memset(line_buff,' ',CHATBOX_SIZE);
					line_buff[CHATBOX_SIZE-1] = 0;
				}
				memcpy(cur,atcmd_binding[i]->command,slen);
				cur += slen+(10-slen%10);
				count_bind++;
			}
		}
		if ( count_bind )
			clif_displaymessage(fd,line_buff);// 最後一個
		count += count_bind;
		
	}

	sprintf(atcmd_output, msg_txt(sd,274), count); // "找到 %d 個指令。"
	clif_displaymessage(fd, atcmd_output);

	return;
}

/*==========================================
 * @commands 列出您可用的 @ 指令
 *------------------------------------------*/
ACMD_FUNC(commands)
{
	atcommand_commands_sub(sd, fd, COMMAND_ATCOMMAND);
	return 0;
}

/*==========================================
 * @charcommands 列出您可用的 # 指令
 *------------------------------------------*/
ACMD_FUNC(charcommands) {
	atcommand_commands_sub(sd, fd, COMMAND_CHARCOMMAND);
	return 0;
}
/* 用於新坐騎 */
ACMD_FUNC(mount2) {
	clif_displaymessage(sd->fd,msg_txt(sd,1362)); // 注意: 如果您在使用坐騎時當機, 您的 LUA 已過時。
	if (!sd->sc.getSCE(SC_ALL_RIDING)) {
		clif_displaymessage(sd->fd,msg_txt(sd,1363)); // 您已騎乘。
		sc_start(nullptr, &sd->bl, SC_ALL_RIDING, 10000, 1, INFINITE_TICK);
	} else {
		clif_displaymessage(sd->fd,msg_txt(sd,1364)); // 您已解除坐騎。
		status_change_end(&sd->bl, SC_ALL_RIDING);
	}
	return 0;
}

ACMD_FUNC(accinfo) {
	char query[NAME_LENGTH];
	char type = 0; // type = 1, 僅取得帳號名稱

	if (!message || !*message || strlen(message) > NAME_LENGTH
		|| ( sscanf(message, "%23s %c", query, &type) < 1))
	{
		clif_displaymessage(fd, msg_txt(sd,1365)); // 用法: @accinfo/@accountinfo <帳號ID/角色名稱>
		clif_displaymessage(fd, msg_txt(sd,1366)); // 您可以使用 '%' 進行部分名稱搜尋, 例如 "@accinfo %Mario%" 會列出所有名稱中包含 "Mario" 的角色。
		return -1;
	} else if (type != 0) {
		type = type-'0'; //轉為整數
		if (type != 1) {
			clif_displaymessage(fd, "accinfo : Unknow type specified\n");
			return -1;
		}
 	}

	intif_request_accinfo( sd->fd, sd->bl.id, pc_get_group_level(sd), query, type);
	return 0;
}

/**
 * @set <變數名稱{[索引]}>{ <數值>}
 *
 * 取得或設定非伺服器變數的值。
 * 如果指定了數值, 則用來設定變數的值,
 * 如果沒有指定, 則讀取變數的值。
 * 無論哪種情況, 都會讀取並顯示變數的值。
 *
 * 原始實作者: Ind
*/
ACMD_FUNC(set) {
	char reg[46], val[128], name[32];
	int toset = 0, len;
	uint32 index;
	bool is_str = false;
	int64 uid;

	if( !message || !*message || (toset = sscanf(message, "%45s %127[^\n]s", reg, val)) < 1  ) {
		clif_displaymessage(fd, msg_txt(sd,1367)); // 用法: @set <變數名稱> <數值>
		clif_displaymessage(fd, msg_txt(sd,1368)); // 用法: 例如 "@set PoringCharVar 50"
		clif_displaymessage(fd, msg_txt(sd,1369)); // 用法: 例如 "@set PoringCharVarSTR$ Super Duper String"
		clif_displaymessage(fd, msg_txt(sd,1370)); // 用法: 例如 "@set PoringCharVarSTR$" 會輸出其值, Super Duper String
		return -1;
	}

	/* 已停用的變數類型 (它們需要適當的腳本狀態才能運作, 因此允許使用會導致伺服器崩潰) */
	if( reg[0] == '.' ) {
		clif_displaymessage(fd, msg_txt(sd,1371)); // NPC 變數不能與 @set 一起使用。
		return -1;
	} else if( reg[0] == '\'' ) {
		clif_displaymessage(fd, msg_txt(sd,1372)); // 實例變數不能與 @set 一起使用。
		return -1;
	}

	// 檢查使用者是否想要設定陣列
	if( sscanf( reg, "%31[^[][%" PRIu32 "]", name, &index ) < 2 ){
		// 使用者未指定陣列括號, 因此我們將索引設為零
		index = 0;
	}

	is_str = is_string_variable(name);

	if( toset >= 2 && atcommand_is_nocash_var( name ) ){
		clif_displaymessage(fd, "此變數與商城點數（P點）相關，GM 指令禁止修改。");
		ShowWarning("atcommand: blocked '@set %s' on char '%s' (AID %d).\n", reg, sd->status.name, sd->status.account_id);
		return -1;
	}

	if( ( len = strlen(val) ) > 1 ) {
		if( val[0] == '"' && val[len-1] == '"') {
			val[len-1] = '\0'; //移除引號。
			memmove(val, val+1, len-1);
		}
	}

	// 只有在有值時才設定變數
	if( toset >= 2 ){
		if( is_str ){
			setd_sub_str( nullptr, sd, name, index, val, nullptr );
		}else{
			setd_sub_num( nullptr, sd, name, index, strtoll( val, nullptr, 10 ), nullptr );
		}
	}

	uid = reference_uid( add_str( name ), index );

	if( is_str ) {// 字串變數
		char* value;

		switch( reg[0] ) {
			case '@':
				value = pc_readregstr(sd, uid);
				break;
			case '$':
				value = mapreg_readregstr(uid);
				break;
			case '#':
				if( reg[1] == '#' )
					value = pc_readaccountreg2str(sd, uid);// 全域
				else
					value = pc_readaccountregstr(sd, uid);// 局部
				break;
			default:
				value = pc_readglobalreg_str(sd, uid);
				break;
		}

		if( value == nullptr || *value == '\0' ){// 空字串
			sprintf(atcmd_output,msg_txt(sd,1375),reg); // %s 是空的
		}else{
			sprintf(atcmd_output,msg_txt(sd,1374),reg,value); // %s 的值現在為: %s
		}
	} else {// 整數變數
		int64 value;

		switch( reg[0] ) {
			case '@':
				value = pc_readreg(sd, uid);
				break;
			case '$':
				value = mapreg_readreg(uid);
				break;
			case '#':
				if( reg[1] == '#' )
					value = pc_readaccountreg2(sd, uid);// 全域
				else
					value = pc_readaccountreg(sd, uid);// 局部
				break;
			default:
				value = pc_readglobalreg(sd, uid);
				break;
		}

		sprintf(atcmd_output,msg_txt(sd,1373),reg,value); // %s 的值現在為: %lld
	}

	clif_displaymessage(fd, atcmd_output);

	return 0;
}
ACMD_FUNC(addperm) {
	int perm_size = ARRAYLENGTH(pc_g_permission_name);
	bool add;
	int i;

	parent_cmd = atcommand_alias_db.checkAlias(command+1);

	add = (strcmpi(parent_cmd, "addperm") == 0);

	if( !message || !*message ) {
		sprintf(atcmd_output,  msg_txt(sd,1378),command); // 用法: %s <權限名稱>
		clif_displaymessage(fd, atcmd_output);
		clif_displaymessage(fd, msg_txt(sd,1379)); // -- 權限清單
		for( i = 0; i < perm_size; i++ ) {
			sprintf(atcmd_output,"- %s",pc_g_permission_name[i].name);
			clif_displaymessage(fd, atcmd_output);
		}
		return -1;
	}

	ARR_FIND(0, perm_size, i, strcmpi(pc_g_permission_name[i].name, message) == 0);

	if( i == perm_size ) {
		sprintf(atcmd_output,msg_txt(sd,1380),message); // '%s' 不是已知的權限。
		clif_displaymessage(fd, atcmd_output);
		clif_displaymessage(fd, msg_txt(sd,1379)); // -- 權限清單
		for( i = 0; i < perm_size; i++ ) {
			sprintf(atcmd_output,"- %s",pc_g_permission_name[i].name);
			clif_displaymessage(fd, atcmd_output);
		}
		return -1;
	}

	if( add && pc_has_permission( sd, pc_g_permission_name[i].permission) ){
		sprintf(atcmd_output,  msg_txt(sd,1381),sd->status.name,pc_g_permission_name[i].name); // 使用者 '%s' 已經擁有 '%s' 權限。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}else if( !add && !pc_has_permission( sd, pc_g_permission_name[i].permission ) ){
		sprintf(atcmd_output,  msg_txt(sd,1382),sd->status.name,pc_g_permission_name[i].name); // 使用者 '%s' 不擁有 '%s' 權限。
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output,msg_txt(sd,1383),sd->status.name); // -- 使用者 '%s' 的權限
		clif_displaymessage(fd, atcmd_output);
		for( i = 0; i < perm_size; i++ ) {
			if( pc_has_permission( sd, pc_g_permission_name[i].permission ) ){
				sprintf(atcmd_output,"- %s",pc_g_permission_name[i].name);
				clif_displaymessage(fd, atcmd_output);
			}
		}

		return -1;
	}

	if( add ){
		sd->permissions.set( pc_g_permission_name[i].permission );
	}else{
		sd->permissions.reset( pc_g_permission_name[i].permission );
	}


	sprintf(atcmd_output, msg_txt(sd,1384),sd->status.name); // 使用者 '%s' 的權限已成功更新。變更為暫時性的。
	clif_displaymessage(fd, atcmd_output);

	return 0;
}
ACMD_FUNC(unloadnpcfile) {

	if( !message || !*message ) {
		clif_displaymessage(fd, msg_txt(sd,1385)); // 用法: @unloadnpcfile <檔案名稱>
		return -1;
	}

	if( npc_unloadfile(message) )
		clif_displaymessage(fd, msg_txt(sd,1386)); // 檔案已卸載。請注意, 地圖標記和直接生成的魔物不會被移除。
	else {
		clif_displaymessage(fd, msg_txt(sd,1387)); // 找不到檔案。
		return -1;
	}
	return 0;
}
ACMD_FUNC(cart) {
#define MC_CART_MDFY(idx, x) \
	sd->status.skill[(idx)].id = (x)?MC_PUSHCART:0; \
	sd->status.skill[(idx)].lv = (x)?1:0; \
	sd->status.skill[(idx)].flag = (x)?SKILL_FLAG_TEMPORARY:SKILL_FLAG_PERMANENT;

	int val = atoi(message);
	bool need_skill = (pc_checkskill(sd, MC_PUSHCART) == 0);
	uint16 sk_idx = 0;

	if( !message || !*message || val < 0 || val > MAX_CARTS ) {
		sprintf(atcmd_output, msg_txt(sd,1390),command,MAX_CARTS); // 未知的手推車 (用法: %s <0-%d>)。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if( val == 0 && !pc_iscarton(sd) ) {
		clif_displaymessage(fd, msg_txt(sd,1391)); // 您沒有可移除的手推車
		return -1;
	}

	if (!(sk_idx = skill_get_index(MC_PUSHCART)))
		return -1;

	if( need_skill ) {
		MC_CART_MDFY(sk_idx,1);
	}

	if( !pc_setcart(sd, val) ) {
		if( need_skill ) {
			MC_CART_MDFY(sk_idx,0);
		}
		return -1;/* @cart 失敗 */
	}

	if( need_skill ) {
		MC_CART_MDFY(sk_idx,0);
	}

	clif_displaymessage(fd, msg_txt(sd,1392)); // 手推車已加入

	return 0;
#undef MC_CART_MDFY
}

/* 頻道系統 [Ind] */
ACMD_FUNC(join){
	char chname[CHAN_NAME_LENGTH], pass[CHAN_NAME_LENGTH];

	if( !message || !*message || sscanf(message, "%19s %19s", chname, pass) < 1 ) {
		sprintf(atcmd_output, msg_txt(sd,1399),command); // 未知頻道 (用法: %s <#頻道名稱>)。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}
	return channel_pcjoin(sd, chname, pass);
}
/*
 * 顯示 @channel 指令的可用選項
 * @command : 使用的指令名稱 (用於別名情況)
 */
static inline void atcmd_channel_help(map_session_data *sd, const char *command)
{
	int fd = sd->fd;
	bool can_delete = pc_has_permission(sd, PC_PERM_CHANNEL_ADMIN);
	bool can_create = (can_delete || channel_config.private_channel.allow);
	clif_displaymessage(fd, msg_txt(sd,1414));// ---- 可用選項:

	//選項 create
	if( can_create ) {
		sprintf(atcmd_output, msg_txt(sd,1415),command);// * %s create <#頻道名稱> <頻道密碼>
		clif_displaymessage(fd, atcmd_output);
		clif_displaymessage(fd, msg_txt(sd,1416));// -- 建立新頻道。
	}

	//選項 delete
	if(can_delete){
		sprintf(atcmd_output, msg_txt(sd,1469),command);// * %s delete <#頻道名稱>
		clif_displaymessage(fd, atcmd_output);
		clif_displaymessage(fd, msg_txt(sd,1470)); // -- 刪除指定的頻道。
	}

	//選項 list
	sprintf(atcmd_output, msg_txt(sd,1417),command);// * %s list
	clif_displaymessage(fd, atcmd_output);
	clif_displaymessage(fd, msg_txt(sd,1418));// -- 列出所有公開頻道。
	sprintf(atcmd_output, msg_txt(sd,1471),command);// * %s list mine
	clif_displaymessage(fd, atcmd_output);
	clif_displaymessage(fd, msg_txt(sd,1472));// -- 列出您已加入的所有頻道。
	if( can_create ) {
		sprintf(atcmd_output, msg_txt(sd,1419),command);// * %s list colors
		clif_displaymessage(fd, atcmd_output);
		clif_displaymessage(fd, msg_txt(sd,1420));// -- 列出自訂頻道的所有可用顏色。
	}

	//選項 setcolor
	if(can_create){
		sprintf(atcmd_output, msg_txt(sd,1421),command);// * %s setcolor <#頻道名稱> <顏色名稱>
		clif_displaymessage(fd, atcmd_output);
		clif_displaymessage(fd, msg_txt(sd,1422));// -- 變更頻道文字為指定顏色 (僅限頻道擁有者)。
	}

	//選項 join
	sprintf(atcmd_output, msg_txt(sd,1473),command);// * %s join <#頻道名稱> <頻道密碼>
	clif_displaymessage(fd, atcmd_output);
	clif_displaymessage(fd, msg_txt(sd,1474));// -- 加入指定的頻道。

	//選項 leave
	sprintf(atcmd_output, msg_txt(sd,1423),command);// * %s leave <#頻道名稱>
	clif_displaymessage(fd, atcmd_output);
	clif_displaymessage(fd, msg_txt(sd,1424));// -- 離開指定的頻道。

	//選項 bindto
	sprintf(atcmd_output, msg_txt(sd,1427),command);// * %s bindto <#頻道名稱>
	clif_displaymessage(fd, atcmd_output);
	clif_displaymessage(fd, msg_txt(sd,1428));// -- 將您的公共頻道綁定到指定頻道, 將所有公共訊息發送到該頻道。

	//選項 unbind
	sprintf(atcmd_output, msg_txt(sd,1429),command);// * %s unbind
	clif_displaymessage(fd, atcmd_output);
	clif_displaymessage(fd, msg_txt(sd,1430));// -- 解除您的公共頻道與已綁定頻道的綁定 (如果有的話)。

	//選項 ban/unban/banlist
	if( can_create ) {
		sprintf(atcmd_output, msg_txt(sd,1456),command);// * %s ban <#頻道名稱> <玩家>
		clif_displaymessage(fd, atcmd_output);
		clif_displaymessage(fd, msg_txt(sd,1457));// -- 將指定玩家從頻道中封禁。
		sprintf(atcmd_output, msg_txt(sd,1458),command);// * %s banlist <#頻道名稱>
		clif_displaymessage(fd, atcmd_output);
		clif_displaymessage(fd, msg_txt(sd,1459));// -- 列出指定頻道中所有被封禁的玩家。
		sprintf(atcmd_output, msg_txt(sd,1460),command);// * %s unban <#頻道名稱> <玩家>
		clif_displaymessage(fd, atcmd_output);
		clif_displaymessage(fd, msg_txt(sd,1461));// -- 解除指定玩家在頻道中的封禁。
		sprintf(atcmd_output, msg_txt(sd,1467),command);// * %s unbanall <#頻道名稱>
		clif_displaymessage(fd, atcmd_output);
		clif_displaymessage(fd, msg_txt(sd,1468));// -- 清除指定頻道的所有封禁。
	}

	//選項 setopt
	if(can_create){
		sprintf(atcmd_output, msg_txt(sd,1462),command);// * %s setopt <#頻道名稱> <選項> <值>
		clif_displaymessage(fd, atcmd_output);
		clif_displaymessage(fd, msg_txt(sd,1463));// -- 為指定頻道設定選項和值。
	}

	sprintf(atcmd_output, msg_txt(sd,1404),command); // %s 失敗。
	clif_displaymessage(fd, atcmd_output);
}

ACMD_FUNC(channel) {
	char key[NAME_LENGTH], sub1[CHAN_NAME_LENGTH], sub2[64];
	sub1[0] = sub2[0] = '\0';

	if( !message || !*message || sscanf(message, "%23s %19s %63[^\n]", key, sub1, sub2) < 1 ) {
		atcmd_channel_help(sd,command);
		return 0;
	}

	if( strcmpi(key,"delete") == 0 && pc_has_permission(sd, PC_PERM_CHANNEL_ADMIN) ) {
		return channel_pcdelete(sd,sub1);
	} else if ( strcmpi(key,"list") == 0 ) {
		return channel_display_list(sd,sub1);
	} else if ( strcmpi(key,"setcolor") == 0 ) {
		return channel_pccolor(sd, sub1, sub2);
	} else if ( strcmpi(key,"join") == 0 ) {
		return channel_pcjoin(sd, sub1, sub2);
	}else if ( strcmpi(key,"leave") == 0 ) {
		return channel_pcleave(sd, sub1);
	} else if ( strcmpi(key,"bindto") == 0 ) {
		return channel_pcbind(sd, sub1);
	} else if ( strcmpi(key,"unbind") == 0 ) {
		return channel_pcunbind(sd);
	} else if ( strcmpi(key,"ban") == 0 ) {
		return channel_pcban(sd,sub1,sub2,0);
	} else if ( strcmpi(key,"kick") == 0 ) {
		return channel_pckick(sd,sub1,sub2);
	} else if ( strcmpi(key,"banlist") == 0 ) {
		return channel_pcban(sd,sub1,nullptr,3);
	} else if ( strcmpi(key,"unban") == 0 ) {
		return channel_pcban(sd,sub1,sub2,1);
	} else if ( strcmpi(key,"unbanall") == 0 ) {
		return channel_pcban(sd,sub1,nullptr,2);
	} else {
		char sub3[CHAN_NAME_LENGTH], sub4[CHAN_NAME_LENGTH];
		sub3[0] = sub4[0] = '\0';
		sscanf(sub2, "%19s %19s", sub3, sub4);
		if( strcmpi(key,"create") == 0 && ( channel_config.private_channel.allow || pc_has_permission(sd, PC_PERM_CHANNEL_ADMIN) ) ) {
			if (sub4[0] != '\0') {
				clif_displaymessage(fd, msg_txt(sd, 1408)); // 頻道密碼不能包含空格。
				return -1;
			}
			return channel_pccreate(sd,sub1,sub3);
		} else if ( strcmpi(key,"setopt") == 0 ) {
			return channel_pcsetopt(sd,sub1,sub3,sub4);
		}
		atcmd_channel_help(sd,command);
	}

	return 0;
}

ACMD_FUNC(fontcolor)
{
	if( !message || !*message ) {
		channel_display_list(sd,"colors");
		return -1;
	}

	if( strcmpi(message,"Normal") == 0 ) {
		sd->fontcolor = 0;
	} else {
		unsigned char k;
		ARR_FIND(0,channel_config.colors_count,k,( strcmpi(message,channel_config.colors_name[k]) == 0 ));
		if( k == channel_config.colors_count ) {
			sprintf(atcmd_output, msg_txt(sd,1411), message);// 未知顏色 '%s'。
			clif_displaymessage(fd, atcmd_output);
			return -1;
		}
		sd->fontcolor = k;
	}
	sprintf(atcmd_output, msg_txt(sd,1454), message);// 顏色已設為 '%s'。
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

#ifndef Pandas_Message_Reorganize
// 使用 langtype 指令並不是非常完美的語言切換解決方案
// 因為他只能替代一部分的服務端回顯信息, 客戶端部分要做到完美支援多語言也非常麻煩
// 熊貓模擬器暫時將該指令移除掉, 避免使用該指令帶來一些小白玩家的疑惑
// 若您覺得該指令有用, 歡迎在 Github 中提交 Issue 進行討論 [Sola丶小克]
ACMD_FUNC(langtype)
{
	char langstr[8];
	int i=0, fail=0;

	memset(langstr, '\0', sizeof(langstr));

	if(sscanf(message, "%3s", langstr) >= 1){
		int lang=0;
		lang = msg_langstr2langtype(langstr); //將語言字串轉換為對應的 langtype
		if( msg_checklangtype(lang,false) == 1 ){ //驗證是否已啟用並設定它
			char output[100];
			pc_setaccountreg(sd, add_str(LANGTYPE_VAR), lang); //用於登入/角色伺服器
			sd->langtype = lang;
			sprintf(output,msg_txt(sd,461),msg_langtype2langstr(lang)); // 語言已設為 %s。
			clif_displaymessage(fd,output);
			return 0;
		} else if (lang != -1) { //已定義語言但驗證失敗
			clif_displaymessage(fd,msg_txt(sd,462)); // 此語言目前已被停用。
			return -1;
		}
	}

	//輸入錯誤或無輸入
	clif_displaymessage(fd,msg_txt(sd,460)); // 請輸入有效的語言 (用法: @langtype <語言>)。
	clif_displaymessage(fd,msg_txt(sd,464)); // ---- 可用語言:
	while(fail != -1){ //超出範圍
		fail = msg_checklangtype(i,false);
		if(fail == 1)
			clif_displaymessage(fd,msg_langtype2langstr(i));
		i++;
	}
	return -1;
}
#endif // Pandas_Message_Reorganize

#ifdef VIP_ENABLE
ACMD_FUNC(vip) {
	map_session_data* pl_sd = nullptr;;
	char * modif_p;
	int32 vipdifftime = 0;
	time_t now=time(nullptr);
	
	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));
	
	if (!message || !*message || sscanf(message, "%255s %23[^\n]",atcmd_output,atcmd_player_name) < 2) {
		clif_displaymessage(fd, msg_txt(sd,700));	//用法: @vip <時間> <角色名稱>
		return -1;
	}

	atcmd_output[sizeof(atcmd_output)-1] = '\0';

	modif_p = atcmd_output;
	vipdifftime = (int32)solve_time(modif_p);
	if (vipdifftime == 0) {
		clif_displaymessage(fd, msg_txt(sd,701)); // VIP 指令的時間無效。
		clif_displaymessage(fd, msg_txt(sd,702)); // 時間參數格式為 +/-<數值> 來進行增減。y/a = 年, m = 月, d/j = 日, h = 時, n/mn = 分, s = 秒。
		return -1;
	}

	if ((pl_sd = map_nick2sd(atcmd_player_name,false)) == nullptr) {
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}

	if (pc_get_group_level(pl_sd) > pc_get_group_level(sd)) {
		clif_displaymessage(fd, msg_txt(sd,81)); // 您的 GM 等級不足以對此玩家執行此操作。
		return -1;
	}
	if(pl_sd->vip.time==0) pl_sd->vip.time=now;
	pl_sd->vip.time += vipdifftime; //增加或減少 VIP 時間

	if (pl_sd->vip.time <= now) {
		clif_displaymessage(pl_sd->fd, msg_txt(pl_sd,703)); // GM 已移除您的 VIP 時間。
		clif_displaymessage(fd, msg_txt(sd,704)); // 玩家不再是 VIP。
	} else {
		int year,month,day,hour,minute,second;
		char timestr[21];
		
		split_time((int)(pl_sd->vip.time-now),&year,&month,&day,&hour,&minute,&second);
		sprintf(atcmd_output,msg_txt(pl_sd,705),year,month,day,hour,minute); // 您的 VIP 狀態有效期為 %d 年, %d 月, %d 日, %d 時 和 %d 分。
		clif_displaymessage(pl_sd->fd,atcmd_output);
		timestamp2string(timestr,20,pl_sd->vip.time,"%Y-%m-%d %H:%M");
		sprintf(atcmd_output,msg_txt(pl_sd,707),timestr); // 您的 VIP 到期時間為: %s
		clif_displaymessage(pl_sd->fd,atcmd_output);

		if (pl_sd != sd) {
			sprintf(atcmd_output,msg_txt(sd,706),pl_sd->status.name,year,month,day,hour,minute); // 玩家 '%s' 現在是 VIP, 有效期為 %d 年, %d 月, %d 日, %d 時 和 %d 分。
			clif_displaymessage(fd,atcmd_output);
			sprintf(atcmd_output,msg_txt(sd,708),timestr); // 該玩家現在的 VIP 到期時間為: %s
			clif_displaymessage(fd,atcmd_output);
		}
	}
	chrif_req_login_operation(pl_sd->status.account_id, pl_sd->status.name, CHRIF_OP_LOGIN_VIP, vipdifftime, 7, 0); 
	return 0;
}

/** 啟用/停用倍率資訊 */
ACMD_FUNC(showrate) {
	nullpo_retr(-1,sd);
	if (!sd->vip.disableshowrate) {
		safestrncpy(atcmd_output,msg_txt(sd,718),CHAT_SIZE_MAX); //個人倍率資訊現在不顯示。
		sd->vip.disableshowrate = 1;
	} else {
		safestrncpy(atcmd_output,msg_txt(sd,719),CHAT_SIZE_MAX); //個人倍率資訊將會顯示。
		sd->vip.disableshowrate = 0;
	}
	clif_displaymessage(fd,atcmd_output);
	return 0;
}
#endif

ACMD_FUNC(fullstrip) {
	int i;
	TBL_PC *tsd;
	
	nullpo_retr(-1,sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		clif_displaymessage(fd, msg_txt(sd,349)); // 請輸入玩家名稱 (用法: @fullstrip/@warpto/@goto <角色名稱/ID>)。
		return -1;
	}

	if((tsd=map_nick2sd(atcmd_player_name,false)) == nullptr && (tsd=map_id2sd(atoi(atcmd_player_name))) == nullptr){
		clif_displaymessage(fd, msg_txt(sd,3)); // 找不到角色。
		return -1;
	}
	
	for( i = 0; i < EQI_MAX; i++ ) {
		if( tsd->equip_index[ i ] >= 0 )
			pc_unequipitem( tsd , tsd->equip_index[ i ] , 2 );
	}
	return 0;
}

ACMD_FUNC(changedress){
	sc_type name2id[] = {
		SC_WEDDING,
		SC_XMAS,
		SC_SUMMER,
		SC_DRESSUP,
		SC_HANBOK,
		SC_OKTOBERFEST
	};

	for( sc_type type : name2id ) {
		if( sd->sc.getSCE(type) ) {
			status_change_end( &sd->bl, type );
			// 您應該只能擁有一個 - 所以在這裡取消
			break;
		}
	}

	return 0;
}

ACMD_FUNC(costume) {
	const char* names[] = {
		"Wedding",
		"Xmas",
		"Summer",
		"Summer2",
		"Hanbok",
		"Oktoberfest"
	};
	const int name2id[] = {
		SC_WEDDING,
		SC_XMAS,
		SC_SUMMER,
		SC_DRESSUP,
		SC_HANBOK,
		SC_OKTOBERFEST
	};
	unsigned short k = 0, len = ARRAYLENGTH(names);

	if( !message || !*message ) {
		for( k = 0; k < len; k++ ) {
			if( sd->sc.getSCE(name2id[k]) ) {
				sprintf(atcmd_output, msg_txt(sd, 727), names[k]); // '%s' 服裝已移除。
				clif_displaymessage(sd->fd, atcmd_output);
				status_change_end(&sd->bl, (sc_type)name2id[k]);
				return 0;
			}
		}

		clif_displaymessage(sd->fd, msg_txt(sd, 726)); // 可用服裝
		for( k = 0; k < len; k++ ) {
			sprintf(atcmd_output, msg_txt(sd, 725), names[k]); // -- %s
			clif_displaymessage(sd->fd, atcmd_output);
		}
		return -1;
	}

	for( k = 0; k < len; k++ ) {
		if( sd->sc.getSCE(name2id[k]) ) {
			sprintf(atcmd_output, msg_txt(sd, 724), names[k]); // 您已經穿著 '%s' 服裝, 輸入 '@costume' 來移除它。
			clif_displaymessage(sd->fd, atcmd_output);
			return -1;
		}
	}

	for( k = 0; k < len; k++ )
		if( strcmpi(message, names[k]) == 0 )
			break;

	if( k == len ) {
		sprintf(atcmd_output, msg_txt(sd, 723), message); // '%s' 是未知的服裝
		clif_displaymessage(sd->fd, atcmd_output);
		return -1;
	}

	sc_start(&sd->bl, &sd->bl, (sc_type)name2id[k], 100, name2id[k] == SC_DRESSUP ? 1 : 0, INFINITE_TICK);

	return 0;
}

/**
* 複製其他玩家的裝備
* 用法: @cloneequip <角色名稱/ID>
* http://rathena.org/board/topic/95076-new-atcommands-suggestion/
* @author [Cydh], [Antares]
*/
ACMD_FUNC(cloneequip) {
	map_session_data *pl_sd;

	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));
	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		sprintf(atcmd_output, msg_txt(sd, 735), command); // 用法: %s <角色名稱/ID>
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if (!(pl_sd = map_nick2sd(atcmd_player_name, true)) && !(pl_sd = map_charid2sd(atoi(atcmd_player_name)))) {
		clif_displaymessage(fd, msg_txt(sd, 3));
		return -1;
	}

	if (sd == pl_sd) {
		memset(atcmd_output, '\0', sizeof(atcmd_output));
		sprintf(atcmd_output, msg_txt(sd, 734), "equip"); // 無法複製自己的 %。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if (pc_get_group_level(sd) < pc_get_group_level(pl_sd)) {
		memset(atcmd_output, '\0', sizeof(atcmd_output));
		sprintf(atcmd_output, msg_txt(sd, 736), "equip"); // 無法從此玩家複製 %s。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}
	else {
		int8 i;
		for (i = 0; i < EQI_MAX; i++) {
			short idx;
			char flag = 0;
			struct item tmp_item;
			if ((idx = pl_sd->equip_index[i]) < 0)
				continue;
			if (i == EQI_AMMO)
				continue;
			if (pc_is_same_equip_index((enum equip_index) i, pl_sd->equip_index, idx))
				continue;

			tmp_item = pl_sd->inventory.u.items_inventory[idx];
			if (atcommand_is_nocash_item(tmp_item.nameid))
				continue;
			if (itemdb_isspecial(tmp_item.card[0]))
				memset(tmp_item.card, 0, sizeof(tmp_item.card));
			for (int c = 0; c < MAX_SLOTS; c++) {
				if (atcommand_is_nocash_item(tmp_item.card[c]))
					tmp_item.card[c] = 0;
			}
			tmp_item.bound = 0;
			tmp_item.expire_time = 0;
			tmp_item.unique_id = 0;
			tmp_item.favorite = 0;
			tmp_item.amount = 1;

			if ((flag = pc_additem(sd, &tmp_item, 1, LOG_TYPE_COMMAND)))
				clif_additem(sd, 0, 0, flag);
			else
				pc_equipitem(sd, sd->last_addeditem_index, itemdb_equip(tmp_item.nameid));
		}
	}
	memset(atcmd_output, '\0', sizeof(atcmd_output));
	sprintf(atcmd_output, msg_txt(sd, 738), "equip"); // 複製 '%s' 完成。
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

/**
* 使用與 ACMD_FUNC(param) 相同的方法複製其他玩家的狀態/參數, 不使用狀態點數
* 用法: @clonestat <角色名稱/ID>
* http://rathena.org/board/topic/95076-new-atcommands-suggestion/
* @author [Cydh], [Antares]
*/
ACMD_FUNC(clonestat) {
	map_session_data *pl_sd;

	nullpo_retr(-1, sd);

	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));
	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		sprintf(atcmd_output, msg_txt(sd, 735), command); // 用法: %s <角色名稱/ID>
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if (!(pl_sd = map_nick2sd(atcmd_player_name, true)) && !(pl_sd = map_charid2sd(atoi(atcmd_player_name)))) {
		clif_displaymessage(fd, msg_txt(sd, 3)); // 找不到角色。
		return -1;
	}

	if (sd == pl_sd) {
		memset(atcmd_output, '\0', sizeof(atcmd_output));
		sprintf(atcmd_output, msg_txt(sd, 734), "status"); // 無法複製自己的 %。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if (pc_get_group_level(sd) < pc_get_group_level(pl_sd)) {
		memset(atcmd_output, '\0', sizeof(atcmd_output));
		sprintf(atcmd_output, msg_txt(sd, 736), "status"); // 無法從此玩家複製 %s。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}
	else {
		uint8 i;
		pec_ushort max_status[PARAM_MAX] = {};

		pc_resetstate(sd);
		if (pc_has_permission(sd, PC_PERM_BYPASS_STAT_ONCLONE)) {
			for (i = PARAM_STR; i < PARAM_MAX; i++) {
				if (i >= PARAM_POW && !(sd->class_ & JOBL_FOURTH))
					continue;
				max_status[i] = PEC_SHRT_MAX;
			}
		} else {
			for (i = PARAM_STR; i < PARAM_MAX; i++) {
				if (i >= PARAM_POW && sd->class_ & JOBL_FOURTH)
					continue;
				max_status[i] = pc_maxparameter(sd, static_cast<e_params>(i));
			}
		}

#define clonestat_check(cmd,stat)\
		{\
			memset(atcmd_output, '\0', sizeof(atcmd_output));\
			if (pl_sd->status.cmd > max_status[(stat)]) {\
				sprintf(atcmd_output, msg_txt(sd, 737), #cmd, pl_sd->status.cmd, max_status[(stat)]);\
				clif_displaymessage(fd, atcmd_output);\
				sd->status.cmd = max_status[(stat)];\
			}\
			else\
				sd->status.cmd = pl_sd->status.cmd;\
		}

		clonestat_check(str, PARAM_STR);
		clonestat_check(agi, PARAM_AGI);
		clonestat_check(vit, PARAM_VIT);
		clonestat_check(int_, PARAM_INT);
		clonestat_check(dex, PARAM_DEX);
		clonestat_check(luk, PARAM_LUK);

		for (i = PARAM_STR; i < PARAM_POW; i++) {
			clif_updatestatus(sd, SP_STR + i);
			clif_updatestatus(sd, SP_USTR + i);
		}

		if (sd->class_ & JOBL_FOURTH) {
			clonestat_check(pow, PARAM_POW);
			clonestat_check(sta, PARAM_STA);
			clonestat_check(wis, PARAM_WIS);
			clonestat_check(spl, PARAM_SPL);
			clonestat_check(con, PARAM_CON);
			clonestat_check(crt, PARAM_CRT);

			for (i = PARAM_POW; i < PARAM_MAX; i++) {
				clif_updatestatus(sd, SP_POW + i - PARAM_POW);
				clif_updatestatus(sd, SP_UPOW + i - PARAM_POW);
			}

		}

		status_calc_pc(sd, SCO_FORCE);
	}
	memset(atcmd_output, '\0', sizeof(atcmd_output));
	sprintf(atcmd_output, msg_txt(sd, 738), "status"); // 複製 '%s' 完成。
	clif_displaymessage(fd, atcmd_output);

#undef clonestat_check
	return 0;
}

/**
 * 收養角色。
 * 用法: @adopt <角色名稱>
 * https://rathena.org/board/topic/104014-suggestion-add-adopt-or-etc/
 */
ACMD_FUNC(adopt)
{
	TBL_PC *b_sd;
	enum adopt_responses response;

	nullpo_retr(-1, sd);

	memset(atcmd_output, '\0', sizeof(atcmd_output));
	memset(atcmd_player_name, '\0', sizeof(atcmd_player_name));

	if (!message || !*message || sscanf(message, "%23[^\n]", atcmd_player_name) < 1) {
		sprintf(atcmd_output, msg_txt(sd, 435), command); // 請輸入玩家名稱 (用法: %s <角色名稱>)。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if ((b_sd = map_nick2sd(atcmd_player_name,false)) == nullptr) {
		clif_displaymessage(fd, msg_txt(sd, 3)); // 找不到角色。
		return -1;
	}

	response = pc_try_adopt(sd, map_charid2sd(sd->status.partner_id), b_sd);

	if (response == ADOPT_ALLOWED) {
		TBL_PC *p_sd = map_charid2sd(sd->status.partner_id);

		b_sd->adopt_invite = sd->status.account_id;
		clif_Adopt_request(b_sd, sd, p_sd->status.account_id);
		return 0;
	}

	if (response < ADOPT_MORE_CHILDREN) // 客戶端類型回應無顯示訊息
		clif_displaymessage(fd, msg_txt(sd, 744 + response - 1));
	return -1;
}

/**
 * 開啟限時特賣視窗。
 * 用法: @limitedsale 或在支援的客戶端使用客戶端指令 /limitedsale
 */
ACMD_FUNC(limitedsale){
	nullpo_retr(-1, sd);

	clif_sale_open(sd);

	return 0;
}

/**
 * 顯示客戶端的攝影機資訊。
 * 用法: @camerainfo 或在支援的客戶端使用客戶端指令 /viewpointvalue 或 /setcamera
 */
ACMD_FUNC(camerainfo){
	nullpo_retr(-1, sd);

	if( message == nullptr || message[0] == '\0' ){
		clif_camerainfo( sd, true );
		return 0;
	}

	float range = 0;
	float rotation = 0;
	float latitude = 0;

	if( sscanf( message, "%f %f %f", &range, &rotation, &latitude ) < 3 ){
		clif_displaymessage( fd, msg_txt( sd, 793 ) ); // 用法 @camerainfo 距離 旋轉 仰角
		return -1;
	}

	clif_camerainfo( sd, false, range, rotation, latitude );

	return 0;
}

ACMD_FUNC(resurrect) {
	nullpo_retr(-1, sd);

	if (!pc_revive_item(sd))
		return -1;

	return 0;
}

ACMD_FUNC(quest) {
	uint8 i;
	int quest_id = 0;
	nullpo_retr(-1, sd);
	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%11d", &quest_id) < 1 || quest_id == 0) {
		sprintf(atcmd_output, msg_txt(sd,1505), command); // 用法: %s <任務ID>
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}
	if (!quest_search(quest_id)) {
		sprintf(atcmd_output,  msg_txt(sd,1506), quest_id); // 在資料庫中找不到任務 %d。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	const char* type[] = { "setquest", "erasequest", "completequest", "checkquest" };
	ARR_FIND( 0, ARRAYLENGTH(type), i, strcmpi(command+1, type[i]) == 0 );

	switch(i) {
	case 0:
		if (quest_check(sd, quest_id, HAVEQUEST) >= 0) {
			sprintf(atcmd_output,  msg_txt(sd,1507), quest_id); // 角色已經有任務 %d。
			clif_displaymessage(fd, atcmd_output);
			return -1;
		}
		quest_add(sd, quest_id);
		pc_show_questinfo(sd);
		break;
	case 1:
		if (quest_check(sd, quest_id, HAVEQUEST) < 0) {
			sprintf(atcmd_output,  msg_txt(sd,1508), quest_id); // 角色沒有任務 %d。
			clif_displaymessage(fd, atcmd_output);
			return -1;
		}
		quest_delete(sd, quest_id);
		pc_show_questinfo(sd);
		break;
	case 2:
		if (quest_check(sd, quest_id, HAVEQUEST) < 0)
			quest_add(sd, quest_id);
		if (quest_check(sd, quest_id, HAVEQUEST) < 2)
			quest_update_status(sd, quest_id, Q_COMPLETE);
		pc_show_questinfo(sd);
		break;
	case 3:
		sprintf(atcmd_output, msg_txt(sd,1509), quest_id); // 任務 %d 的 checkquest 值
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1510), quest_check(sd, quest_id, HAVEQUEST));	// HAVEQUEST : %d
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1511), quest_check(sd, quest_id, HUNTING));	// HUNTING   : %d
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1512), quest_check(sd, quest_id, PLAYTIME));	// PLAYTIME  : %d
		clif_displaymessage(fd, atcmd_output);
		break;
	}
	return 0;
}

/**
 * 開啟精煉UI
 * 用法: @refineui
 */
ACMD_FUNC(refineui)
{
	nullpo_retr(-1, sd);

#if PACKETVER < 20161012
	clif_displaymessage(fd, msg_txt(sd, 773)); // 此指令需要 2016-10-12 或更新的封包版本。
	return -1;
#else
	if( !battle_config.feature_refineui ){
		clif_displaymessage(fd, msg_txt(sd, 774)); // 此指令已透過設定停用。
		return -1;
	}

	if( sd->state.refineui_open ){
		clif_displaymessage(fd, msg_txt(sd, 775)); // 您已經開啟了精煉UI。
		return -1;
	}

	clif_refineui_open(sd);
	return 0;
#endif
}

ACMD_FUNC( stylist ){
	nullpo_retr(-1, sd);

#if PACKETVER < 20151104
	clif_displaymessage( fd, msg_txt( sd, 798 ) ); // 此指令需要 2015-11-04 或更新的封包版本。
	return -1;
#else
	if( !battle_config.feature_stylist ){
		clif_displaymessage( fd, msg_txt( sd, 774 ) ); // 此指令已透過設定停用。
		return -1;
	}

	if( sd->state.stylist_open ){
		clif_displaymessage( fd, msg_txt( sd, 799 ) ); // 您已經開啟了造型師UI。
		return -1;
	}

	clif_ui_open( *sd, OUT_UI_STYLIST, 0 );
	return 0;
#endif
}

/**
 * 為玩家新增名望點數
 * 用法: @addfame <數量>
 */
ACMD_FUNC(addfame)
{
	nullpo_retr(-1, sd);

	int famepoint = 0;

	memset(atcmd_output, '\0', sizeof(atcmd_output));

	if (!message || !*message || sscanf(message, "%11d", &famepoint) < 1 || famepoint == 0) {
		sprintf(atcmd_output, msg_txt(sd, 1516), command); // 用法: %s <名望點數>。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	if (!pc_addfame(*sd, famepoint)) {
		sprintf(atcmd_output, msg_txt(sd, 1517), job_name(sd->status.class_)); // 無法為職業 '%s' 新增名望。
		clif_displaymessage(fd, atcmd_output);
		return -1;
	}

	sprintf(atcmd_output, msg_txt(sd, 1518), famepoint, sd->status.name); // 已為 '%s' 新增 %d 點。
	clif_displaymessage(fd, atcmd_output);

	return 0;
}

/**
 * 開啟附魔等級UI
 * 用法: @enchantgradeui
 */
ACMD_FUNC( enchantgradeui ){
	nullpo_retr( -1, sd );

#if !( PACKETVER_MAIN_NUM >= 20200916 || PACKETVER_RE_NUM >= 20200724 )
	sprintf( atcmd_output, msg_txt( sd, 798 ), "2020-07-24" ); // 此指令需要 %s 或更新的封包版本。
	clif_displaymessage( fd, atcmd_output );
	return -1;
#else
	clif_ui_open( *sd, OUT_UI_ENCHANTGRADE, 0 );
	return 0;
#endif
}

ACMD_FUNC( roulette ){
	nullpo_retr( -1, sd );

#if PACKETVER < 20141022
	sprintf( atcmd_output, msg_txt( sd, 798 ), "2014-10-22" ); // 此指令需要 %s 或更新的封包版本。
	clif_displaymessage( fd, atcmd_output );
	return -1;
#else
	if( !battle_config.feature_roulette ){
		clif_displaymessage( fd, msg_txt( sd, 1497 ) ); // 輪盤已停用
		return -1;
	}

	clif_roulette_open( sd );
	return 0;
#endif
}

/**
 * 替換裝備中的卡片ID
 * 用法: @setcard <裝備位置> <插槽> <卡片ID>
 */
ACMD_FUNC(setcard)
{
	nullpo_retr(-1, sd);

	int position = 0, slot, card_id;

	if (!message || !*message || sscanf(message, "%11d %11d %11d", &position, &slot, &card_id) < 3) {
		memset(atcmd_output, '\0', sizeof(atcmd_output));

		clif_displaymessage(fd, msg_txt(sd,1527)); // 請輸入位置、插槽編號和卡片ID (用法: @setcard <裝備位置> <插槽> <卡片ID>)。
		sprintf(atcmd_output, msg_txt(sd,997), EQP_HEAD_LOW); // %d: 頭部下段
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,998), EQP_HAND_R); // %d: 右手
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,999), EQP_GARMENT); // %d: 披肩
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1000), EQP_ACC_L); // %d: 左側飾品
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1001), EQP_ARMOR); // %d: 身體盔甲
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1002), EQP_HAND_L); // %d: 左手
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1003), EQP_SHOES); // %d: 鞋子
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1004), EQP_ACC_R); // %d: 右側飾品
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1005), EQP_HEAD_TOP); // %d: 頭部上段
		clif_displaymessage(fd, atcmd_output);
		sprintf(atcmd_output, msg_txt(sd,1006), EQP_HEAD_MID); // %d: 頭部中段
		return -1;
	}
	if (position < EQP_HEAD_LOW || position > EQP_HEAD_MID) {
		clif_displaymessage(fd, msg_txt(sd,1531)); // Invalid position.
		return -1;
	}
	if (slot < 0 || slot >= MAX_SLOTS) {
		clif_displaymessage(fd, msg_txt(sd,1532)); // Invalid slot number.
		return -1;
	}
	if (card_id != 0) {
		std::shared_ptr<item_data> item_data = item_db.find( card_id );

		if (item_data == nullptr) {
			clif_displaymessage(fd, msg_txt(sd,1530)); // Invalid card ID.
			return -1;
		}
		if (item_data->type != IT_CARD) {
			clif_displaymessage(fd, msg_txt(sd,1529)); // The item type must be a card or enchant.
			return -1;
		}
		if (atcommand_block_nocash_item(fd, sd, card_id, command))
			return -1;
	}

	int16 i = pc_checkequip(sd, position);

	if (i < 0) {
		clif_displaymessage(fd, msg_txt(sd,1528)); // You are not wearing any equipment in this position.
		return -1;
	}

	int current_position = sd->inventory.u.items_inventory[i].equip;

	pc_unequipitem(sd, i, 3);
	log_pick_pc( sd, LOG_TYPE_COMMAND, -1, &sd->inventory.u.items_inventory[i] );
	sd->inventory.u.items_inventory[i].card[slot] = card_id;
	log_pick_pc( sd, LOG_TYPE_COMMAND, 1, &sd->inventory.u.items_inventory[i] );
	clif_delitem(sd, i, 1, 0);
	clif_additem(sd, i, 1, 0);
	pc_equipitem(sd, i, current_position);
	return 0;
}

#include <custom/atcommand.inc>

#ifdef Pandas_AtCommand_RecallMap
/* ===========================================================
 * 指令: recallmap
 * 描述: 召喚當前(或指定)地圖的玩家來到身邊
 * 用法: @recallmap {mapname}
 * 作者: Sola丶小克
 * -----------------------------------------------------------*/
ACMD_FUNC(recallmap) {
	map_session_data* pl_sd = nullptr;
	struct s_mapiterator* iter = nullptr;
	int count = 0;
	char mapname[MAP_NAME_LENGTH_EXT] = { 0 };
	unsigned short mapindex = 0;

	nullpo_retr(-1, sd);

	// 若使用指令時沒有攜帶任何參數, 那麼認為需要召喚 GM 所在地圖的玩家
	if (message == nullptr || message[0] == '\0') {
		mapindex = sd->mapindex;
	}

	// 若攜帶了一個參數且成功被 sscanf 匹配, 那麼修改需要召喚的玩家地圖
	if (sscanf(message, "%15s[^\n]", mapname) == 1) {
		mapindex = mapindex_name2id(mapname);
		if (mapindex == 0)
		{
			sprintf(atcmd_output, msg_txt(sd, 1157), mapname); // Unknown map '%s'.
			clif_displaymessage(fd, atcmd_output);
			return -1;
		}
	}

	if (sd->bl.m >= 0 && map_getmapflag(sd->bl.m, MF_NOWARPTO) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE)) {
		clif_displaymessage(fd, msg_txt(sd, 1032)); // You are not authorized to warp someone to your current map.
		return -1;
	}

	iter = mapit_getallusers();
	for (pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter))
	{
		if (sd->status.account_id != pl_sd->status.account_id && pc_get_group_level(sd) >= pc_get_group_level(pl_sd))
		{
			if (map_getmapdata(pl_sd->bl.m)->index != mapindex)
				continue;
			if (pl_sd->bl.m == sd->bl.m && pl_sd->bl.x == sd->bl.x && pl_sd->bl.y == sd->bl.y)
				continue; // Don't waste time warping the character to the same place.
			if (pl_sd->bl.m >= 0 && map_getmapflag(pl_sd->bl.m, MF_NOWARP) && !pc_has_permission(sd, PC_PERM_WARP_ANYWHERE))
				count++;
			else {
#ifdef Pandas_Support_Transfer_Autotrade_Player
				pc_mark_multitransfer(pl_sd);
#endif // Pandas_Support_Transfer_Autotrade_Player
				if (pc_setpos(pl_sd, sd->mapindex, sd->bl.x, sd->bl.y, CLR_RESPAWN) == SETPOS_AUTOTRADE) {
					count++;
				}
			}
		}
	}
	mapit_free(iter);

	clif_displaymessage(fd, msg_txt_cn(sd, 1)); // 已召唤指定地图的全部玩家!
	if (count) {
		sprintf(atcmd_output, msg_txt(sd, 1033), count); // Because you are not authorized to warp from some maps, %d player(s) have not been recalled.
		clif_displaymessage(fd, atcmd_output);
	}

	return 0;
}
#endif // Pandas_AtCommand_RecallMap

#ifdef Pandas_AtCommand_Crashtest
/* ===========================================================
 * 指令: crashtest
 * 描述: 執行崩潰測試, 在比較嚴格的環境上故意觸發地圖伺服器崩潰
 * 用法: @crashtest
 * 作者: Sola丶小克
 * -----------------------------------------------------------*/
ACMD_FUNC(crashtest) {
	map_session_data* pl_sd = nullptr;
	struct s_mapiterator* iter = nullptr;
	int count = 0;

	iter = mapit_getallusers();
	for (pl_sd = (TBL_PC*)mapit_first(iter); mapit_exists(iter); pl_sd = (TBL_PC*)mapit_next(iter)) {
		count++;
	}
	mapit_free(iter);

	// 若當前伺服器只有一個人在線, 那麼觸發地圖伺服器崩潰
	if (count <= 1) {
		ShowWarning("Map-Server will trigger an crash for testing the crashrpt system.\n");

#ifdef Pandas_Google_Breakpad
		g_crashByTestCommand = true;
#endif // Pandas_Google_Breakpad

		int* crashint = nullptr;
		// 2015年08月17日是 rAthenaCN 第一個版本的發布日期
		// 在迭代到 v1.8.0 版本後開源, 並更名為 Pandas 熊貓模擬器並重寫相關功能
		*crashint = 20150817;
	}
	else {
		if (sd) {
			// 目前有 %d 個玩家在線上。基於安全理由, 我們不觸發崩潰。
			char mes[CHAT_SIZE_MAX] = { 0 };
			sprintf(mes, msg_txt_cn(sd, 2), count);
			clif_displaymessage(fd, mes);
		}
	}

	return 0;
}
#endif // Pandas_AtCommand_Crashtest

#ifdef Pandas_AtCommand_Title
/* ===========================================================
 * 指令: title
 * 描述: 給角色設定一個指定的稱號ID
 * 用法: @title <稱號ID>
 * 作者: Sola丶小克
 * -----------------------------------------------------------*/
ACMD_FUNC(title) {
	nullpo_retr(-1, sd);

#if PACKETVER < 20150513
	clif_displaymessage(fd, msg_txt_cn(sd, 16));		// 很抱歉, 您的用戶端版本低於 20150513, 無法使用該指令.
	return -1;
#endif

	uint32 title_id = 0;

	if (!message || !*message || sscanf(message, "%11d", &title_id) < 1) {
		clif_displaymessage(fd, msg_txt_cn(sd, 12));	// 使用方法: @title <稱號ID, 若設為 0 則取消稱號>
		clif_displaymessage(fd, msg_txt_cn(sd, 13));	// 稱號ID與稱號的對照表位於用戶端: data\luafiles514\lua files\datainfo\titletable.lub
		return -1;
	}

	title_id = max(title_id, 0);

	if (!title_id) {
		npc_change_title_event(sd, title_id, 2);
		clif_displaymessage(fd, msg_txt_cn(sd, 15));	// 稱號已取消.
	}
	else {
		npc_change_title_event(sd, title_id, 2);
		clif_displaymessage(fd, msg_txt_cn(sd, 14));	// 稱號已更換完畢.
	}

	return 0;
}
#endif // Pandas_AtCommand_Title

#ifdef Pandas_AtCommand_Suspend
/* ===========================================================
 * 指令: suspend
 * 描述: 使角色進入離線掛機模式, 維持當前的全部狀態 (朝向, 站立與否)
 * 用法: @suspend
 * 作者: Sola丶小克
 * -----------------------------------------------------------*/
ACMD_FUNC(suspend) {
	nullpo_retr(-1, sd);

	if (pc_isdead(sd)) {
		clif_displaymessage(fd, msg_txt_cn(sd, 81)); // You cannot enter suspend mode when dead.
		return -1;
	}

	if (map_flag_vs2(sd->bl.m)) {
		clif_displaymessage(fd, msg_txt_cn(sd, 82)); // You cannot enter suspend mode on this map.
		return -1;
	}

	suspend_active(sd, SUSPEND_MODE_OFFLINE);
	return 0;
}
#endif // Pandas_AtCommand_Suspend

#ifdef Pandas_AtCommand_AFK
/* ===========================================================
 * 指令: afk
 * 描述: 使角色進入離開模式, 角色將會坐到地上並自動使用 AFK 頭飾
 * 用法: @afk
 * 作者: Sola丶小克
 * -----------------------------------------------------------*/
ACMD_FUNC(afk) {
	nullpo_retr(-1, sd);

	if (pc_isdead(sd)) {
		clif_displaymessage(fd, msg_txt_cn(sd, 83)); // You cannot enter afk mode when dead.
		return -1;
	}

	if (map_flag_vs2(sd->bl.m)) {
		clif_displaymessage(fd, msg_txt_cn(sd, 84)); // You cannot enter afk mode on this map.
		return -1;
	}

	suspend_active(sd, SUSPEND_MODE_AFK);
	return 0;
}
#endif // Pandas_AtCommand_AFK

#ifdef Pandas_AtCommand_Aura
/* ===========================================================
 * 指令: aura
 * 描述: 啟用指定的光環組合
 * 用法: @aura
 * 作者: Sola丶小克
 * -----------------------------------------------------------*/
ACMD_FUNC(aura) {
	uint32 aura_id = 0;

	if (!message || !*message || sscanf(message, "%11d", &aura_id) < 1) {
		clif_displaymessage(fd, msg_txt_cn(sd, 101));	// 使用方法: @aura <光環編號, 若設為 0 則取消光環>
		clif_displaymessage(fd, msg_txt_cn(sd, 102));	// 光環編號定義在 db/aura_db.yml 的光環組合資料庫中, 更多資訊請查看資料庫頂部的註解.
		return -1;
	}

	aura_id = max(aura_id, 0);

	if (aura_id && !aura_search(aura_id)) {
		clif_displaymessage(fd, msg_txt_cn(sd, 105));	// 很抱歉, 指定的光環編號無效, 請檢查後重新輸入.
		return -1;
	}

	aura_make_effective(&sd->bl, aura_id);

	if (aura_id != 0) {
		clif_displaymessage(fd, msg_txt_cn(sd, 103));	// 已啟用指定的光環效果.
	}
	else {
		clif_displaymessage(fd, msg_txt_cn(sd, 104));	// 已關閉光環效果.
	}

	return 0;
}
#endif // Pandas_AtCommand_Aura

// PYHELP - ATCMD - INSERT POINT - <Section 2>

/**
 * Fills the reference of available commands in atcommand DBMap
 **/
#define ACMD_DEF(x) { #x, atcommand_ ## x, nullptr, nullptr, 0 }
#define ACMD_DEF2(x2, x) { x2, atcommand_ ## x, nullptr, nullptr, 0 }
// 帶限制的定義
#define ACMD_DEFR(x, r) { #x, atcommand_ ## x, nullptr, nullptr, r }
#define ACMD_DEF2R(x2, x, r) { x2, atcommand_ ## x, nullptr, nullptr, r }
void atcommand_basecommands(void) {
	/**
	 * Command reference list, place the base of your commands here
	 * TODO: List all commands that causing crash
	 **/
	AtCommandInfo atcommand_base[] = {

#ifdef Pandas_AtCommand_RecallMap
		ACMD_DEF(recallmap),			// 召喚當前(或指定)地圖的玩家來到身邊 [Sola丶小克]
		ACMD_DEF2("召喚地圖玩家", recallmap),	// @recallmap 的中文別名
#endif // Pandas_AtCommand_RecallMap
#ifdef Pandas_AtCommand_Crashtest
		ACMD_DEF(crashtest),			// 執行崩潰測試, 在比較嚴格的環境上故意觸發地圖伺服器崩潰 [Sola丶小克]
#endif // Pandas_AtCommand_Crashtest
#ifdef Pandas_AtCommand_Title
		ACMD_DEF(title),				// 給角色設定一個指定的稱號ID [Sola丶小克]
#endif // Pandas_AtCommand_Title
#ifdef Pandas_AtCommand_Suspend
		ACMD_DEF(suspend),				// 使角色進入離線掛機模式 [Sola丶小克]
#endif // Pandas_AtCommand_Suspend
#ifdef Pandas_AtCommand_AFK
		ACMD_DEF(afk),					// 使角色進入離開模式 [Sola丶小克]
#endif // Pandas_AtCommand_AFK
#ifdef Pandas_AtCommand_Aura
		ACMD_DEF(aura),					// 啟用指定的光環組合 [Sola丶小克]
#endif // Pandas_AtCommand_Aura
#ifdef Pandas_AtCommand_ReloadLaphineDB
		ACMD_DEF2("reloadlaphinedb", reload),			// 重新載入 Laphine 資料庫 [Sola丶小克]
#endif // Pandas_AtCommand_ReloadLaphineDB
		// PYHELP - ATCMD - INSERT POINT - <Section 3>

#include <custom/atcommand_def.inc>
		ACMD_DEF2R("warp", mapmove, ATCMD_NOCONSOLE),
		ACMD_DEF(where),
		ACMD_DEF(jumpto),
		ACMD_DEF2("跟隨玩家", jumpto),	// @jumpto 的中文別名
		ACMD_DEF(jump),
		ACMD_DEF(who),
		ACMD_DEF2("who2", who),
		ACMD_DEF2("who3", who),
		ACMD_DEF2("whomap", who),
		ACMD_DEF2("whomap2", who),
		ACMD_DEF2("whomap3", who),
		ACMD_DEF(whogm),
		ACMD_DEF(save),
		ACMD_DEF(load),
		ACMD_DEF2("回城", load),	// @load 的中文別名
		ACMD_DEF(speed),
		ACMD_DEF(storage),
		ACMD_DEF(guildstorage),
		ACMD_DEF(option),
		ACMD_DEF(hide), // + /hide
		ACMD_DEF2("隱身", hide),	// @hide 的中文別名
		ACMD_DEFR(jobchange, ATCMD_NOCONSOLE),
		ACMD_DEF(kill),
		ACMD_DEF(alive),
		ACMD_DEF(kami),
		ACMD_DEF2("廣播", kami),	// @kami 的中文別名
		ACMD_DEF2("kamib", kami),
		ACMD_DEF2("廣播藍", kami),	// @kamib 的中文別名
		ACMD_DEF2("kamic", kami),
		ACMD_DEF2("lkami", kami),
		ACMD_DEF(heal),
		ACMD_DEF(healap),
		ACMD_DEF(item),
		ACMD_DEF(item2),
		ACMD_DEF(itemall),
		ACMD_DEF(itemmap),
		ACMD_DEF(autofarm),
		ACMD_DEF2("自動掛機", autofarm),
		ACMD_DEF2("掛機", autofarm),
		ACMD_DEF(rentitem),
		ACMD_DEF2("itembound",item),
		ACMD_DEF2("itembound2",item2),
		ACMD_DEF(itemreset),
		ACMD_DEF(clearstorage),
		ACMD_DEF(cleargstorage),
		ACMD_DEF(clearcart),
		ACMD_DEF2R("blvl", baselevelup, ATCMD_NOCONSOLE),
		ACMD_DEF2("升級", baselevelup),	// @blvl 的中文別名
		ACMD_DEF2("jlvl", joblevelup),
		ACMD_DEF2("技能升級", joblevelup),	// @jlvl 的中文別名
		ACMD_DEF(help),
		ACMD_DEF(pvpoff),
		ACMD_DEF(pvpon),
		ACMD_DEF(gvgoff),
		ACMD_DEF(gvgon),
		ACMD_DEF(model),
		ACMD_DEFR(go, ATCMD_NOCONSOLE),
		ACMD_DEF(monster),
		ACMD_DEF2("召喚怪物", monster),	// @monster 的中文別名
		ACMD_DEF2("monstersmall", monster),
		ACMD_DEF2("召喚小怪物", monster),	// @monstersmall 的中文別名
		ACMD_DEF2("monsterbig", monster),
		ACMD_DEF2("召喚大怪物", monster),	// @monsterbig 的中文別名
		ACMD_DEF(killmonster),
		ACMD_DEF2("殺光地圖怪物", killmonster),	// @killmonster 的中文別名
		ACMD_DEF2("killmonster2", killmonster),
		ACMD_DEF(refine),
		ACMD_DEF(grade),
		ACMD_DEF(produce),
		ACMD_DEF(memo),
		ACMD_DEF(gat),
		ACMD_DEF(displaystatus),
		ACMD_DEF2("stpoint", statuspoint),
		ACMD_DEF2("trpoint", traitpoint),
		ACMD_DEF2("skpoint", skillpoint),
		ACMD_DEF(zeny),
		ACMD_DEF2("str", param),
		ACMD_DEF2("agi", param),
		ACMD_DEF2("vit", param),
		ACMD_DEF2("int", param),
		ACMD_DEF2("dex", param),
		ACMD_DEF2("luk", param),
		ACMD_DEF2("pow", param),
		ACMD_DEF2("sta", param),
		ACMD_DEF2("wis", param),
		ACMD_DEF2("spl", param),
		ACMD_DEF2("con", param),
		ACMD_DEF2("crt", param),
		ACMD_DEF2("glvl", guildlevelup),
		ACMD_DEF(makeegg),
		ACMD_DEF(hatch),
		ACMD_DEF(petfriendly),
		ACMD_DEF(pethungry),
		ACMD_DEF(petrename),
		ACMD_DEF(recall), // + /recall
		ACMD_DEF2("召喚玩家", recall),	// @recall 的中文別名
		ACMD_DEF(night),
		ACMD_DEF2("夜晚", night),	// @night 的中文別名
		ACMD_DEF(day),
		ACMD_DEF2("白天", day),	// @day 的中文別名
		ACMD_DEF(doom),
		ACMD_DEF(doommap),
		ACMD_DEF(raise),
		ACMD_DEF(raisemap),
		ACMD_DEFR(kick,ATCMD_NOAUTOTRADE), // + right click menu for GM "(name) force to quit"
		ACMD_DEF(kickall),
		ACMD_DEF(allskill),
		ACMD_DEF2("學習所有技能", allskill),	// @allskill 的中文別名
		ACMD_DEF(questskill),
		ACMD_DEF2("學習任務技能", questskill),	// @questskill 的中文別名
		ACMD_DEF(lostskill),
		ACMD_DEF(spiritball),
		ACMD_DEF(soulball),
		ACMD_DEF(party),
		ACMD_DEF(guild),
		ACMD_DEF(guildinvite),
		ACMD_DEF(breakguild),
		ACMD_DEF(agitstart),
		ACMD_DEF(agitend),
		ACMD_DEF(mapexit),
		ACMD_DEF(idsearch),
		ACMD_DEF(broadcast), // + /b and /nb
		ACMD_DEF(localbroadcast), // + /lb and /nlb
		ACMD_DEF(recallall),
		ACMD_DEF2("召喚全部玩家", recallall),	// @recallall 的中文別名
		ACMD_DEFR(reload,ATCMD_NOSCRIPT),
		ACMD_DEF2("重新加載所有設定", reload),	// @reload 的中文別名
		ACMD_DEF2("reloaditemdb", reload),
		ACMD_DEF2("重新讀取道具", reload),	// @reloaditemdb 的中文別名
		ACMD_DEF2("reloadmobdb", reload),
		ACMD_DEF2("重新讀取怪物", reload),	// @reloadmobdb 的中文別名
		ACMD_DEF2("reloadskilldb", reload),
		ACMD_DEF2R("reloadscript", reload, ATCMD_NOSCRIPT),
		ACMD_DEF2R("重新讀取npc", reload, ATCMD_NOSCRIPT),	// @reloadscript 的中文別名
		ACMD_DEF2("reloadatcommand", reload),
		ACMD_DEF2("reloadbattleconf", reload),
		ACMD_DEF2("reloadstatusdb", reload),
		ACMD_DEF2("reloadpcdb", reload),
		ACMD_DEF2("reloadmotd", reload),
		ACMD_DEF2("reloadquestdb", reload),
		ACMD_DEF2("reloadmsgconf", reload),
		ACMD_DEF2("reloadinstancedb", reload),
		ACMD_DEF2("reloadachievementdb",reload),
		ACMD_DEF2("reloadattendancedb",reload),
		ACMD_DEF2("reloadbarterdb",reload),
#ifdef Pandas_Aura_Mechanism
		ACMD_DEF2("reloadauradb",reload),
#endif // Pandas_Aura_Mechanism
		ACMD_DEF(partysharelvl),
		ACMD_DEF(mapinfo),
		ACMD_DEF(dye),
		ACMD_DEF2("hairstyle", hair_style),
		ACMD_DEF2("haircolor", hair_color),
		ACMD_DEF2("allstats", stat_all),
		ACMD_DEF2("alltraits", trait_all),
		ACMD_DEF2("block", char_block),
		ACMD_DEF2("封鎖", char_block),	// @block 的中文別名
		ACMD_DEF2("ban", char_ban),
		ACMD_DEF2("unblock", char_unblock),
		ACMD_DEF2("解除封鎖", char_unblock),	// @unblock 的中文別名
		ACMD_DEF2("unban", char_unban),
		ACMD_DEF2("charban", char_ban),
		ACMD_DEF2("charunban", char_unban),
		ACMD_DEF2("mount", mount_peco),
		ACMD_DEF(guildspy),
		ACMD_DEF(partyspy),
		ACMD_DEF(clanspy),
		ACMD_DEF(repairall),
		ACMD_DEF(guildrecall),
		ACMD_DEF(partyrecall),
		ACMD_DEF(nuke),
		ACMD_DEF(shownpc),
		ACMD_DEF(hidenpc),
		ACMD_DEF(loadnpc),
		ACMD_DEF2("重新加載NPC", loadnpc),	// @loadnpc 的中文別名
		ACMD_DEF(unloadnpc),
		ACMD_DEF(reloadnpcfile),
		ACMD_DEF2("time", servertime),
		ACMD_DEF(jail),
		ACMD_DEF(unjail),
		ACMD_DEF(jailfor),
		ACMD_DEF(jailtime),
		ACMD_DEF(disguise),
		ACMD_DEF(undisguise),
		ACMD_DEF(email),
		ACMD_DEF(effect),
		ACMD_DEF(follow),
		ACMD_DEF(addwarp),
		ACMD_DEF(skillon),
		ACMD_DEF(skilloff),
		ACMD_DEF(killer),
		ACMD_DEF(npcmove),
		ACMD_DEF(killable),
		ACMD_DEF(dropall),
		ACMD_DEF(stockall),
		ACMD_DEF(storeall),
		ACMD_DEF(skillid),
		ACMD_DEF(useskill),
		ACMD_DEF(displayskill),
		ACMD_DEF(displayskillcast),
		ACMD_DEF(displayskillunit),
		ACMD_DEF(snow),
		ACMD_DEF2("下雪", snow),	// @snow 的中文別名
		ACMD_DEF(sakura),
		ACMD_DEF2("櫻花", sakura),	// @sakura 的中文別名
		ACMD_DEF(clouds),
		ACMD_DEF(clouds2),
		ACMD_DEF(fog),
		ACMD_DEF(fireworks),
		ACMD_DEF(leaves),
		ACMD_DEF(summon),
		ACMD_DEF(adjgroup),
		ACMD_DEF(trade),
		ACMD_DEF(send),
		ACMD_DEF(setbattleflag),
		ACMD_DEF(unmute),
		ACMD_DEF(clearweather),
		ACMD_DEF(uptime),
		ACMD_DEF(changesex),
		ACMD_DEF(changecharsex),
		ACMD_DEF(mute),
		ACMD_DEF(refresh),
		ACMD_DEF(refreshall),
		ACMD_DEF(identify),
		ACMD_DEF(identifyall),
		ACMD_DEF(gmotd),
		ACMD_DEF(misceffect),
		ACMD_DEF(mobsearch),
		ACMD_DEF(cleanmap),
		ACMD_DEF(cleanarea),
		ACMD_DEF(npctalk),
		ACMD_DEF(pettalk),
		ACMD_DEF(users),
		ACMD_DEF(reset),
		ACMD_DEF(skilltree),
		ACMD_DEF(marry),
		ACMD_DEF(divorce),
		ACMD_DEF(sound),
		ACMD_DEF(undisguiseall),
		ACMD_DEF(disguiseall),
		ACMD_DEF(changelook),
		ACMD_DEF(autoloot),
		ACMD_DEF2("alootid", autolootitem),
		ACMD_DEF(autoloottype),
		ACMD_DEF(mobinfo),
		ACMD_DEF(exp),
		ACMD_DEF(version),
		ACMD_DEF(mutearea),
		ACMD_DEF(rates),
		ACMD_DEF(iteminfo),
		ACMD_DEF(whodrops),
		ACMD_DEF(whereis),
		ACMD_DEF(mapflag),
		ACMD_DEF(me),
		ACMD_DEF(monsterignore),
		ACMD_DEF(fakename),
		ACMD_DEF(size),
		ACMD_DEF(showexp),
		ACMD_DEF(showzeny),
		ACMD_DEF(showdelay),
		ACMD_DEF(autotrade),
		ACMD_DEF(changegm),
		ACMD_DEF(changeleader),
		ACMD_DEF(partyoption),
		ACMD_DEF(invite),
		ACMD_DEF(duel),
		ACMD_DEF(leave),
		ACMD_DEF(accept),
		ACMD_DEF(reject),
		ACMD_DEF(clone),
		ACMD_DEF2("slaveclone", clone),
		ACMD_DEF2("evilclone", clone),
		ACMD_DEF(tonpc),
		ACMD_DEF(commands),
		ACMD_DEF(noask),
		ACMD_DEF(request),
		ACMD_DEF(homlevel),
		ACMD_DEF(homevolution),
		ACMD_DEF(hommutate),
		ACMD_DEF(makehomun),
		ACMD_DEF(homfriendly),
		ACMD_DEF(homhungry),
		ACMD_DEF(homtalk),
		ACMD_DEF(hominfo),
		ACMD_DEF(homstats),
		ACMD_DEF(homshuffle),
		ACMD_DEF(showmobs),
		ACMD_DEF(feelreset),
		ACMD_DEF(hatereset),
		ACMD_DEF(auction),
		ACMD_DEF(mail),
		ACMD_DEF2("noks", ksprotection),
		ACMD_DEF(allowks),
		ACMD_DEF(cash),
		ACMD_DEF2("現金點數", cash),	// @cash 的中文別名
		ACMD_DEF2("points", cash),
		ACMD_DEF2("免費點數", cash),	// @points 的中文別名
		ACMD_DEF(agitstart2),
		ACMD_DEF(agitend2),
		ACMD_DEF(resetskill),
		ACMD_DEF(resetstat),
		ACMD_DEF2("storagelist", itemlist),
		ACMD_DEF2("cartlist", itemlist),
		ACMD_DEF2("itemlist", itemlist),
		ACMD_DEF(stats),
		ACMD_DEF(delitem),
		ACMD_DEF(charcommands),
		ACMD_DEF(font),
		ACMD_DEF(accinfo),
		ACMD_DEF(set),
		ACMD_DEF(undisguiseguild),
		ACMD_DEF(disguiseguild),
		ACMD_DEF(sizeall),
		ACMD_DEF(sizeguild),
		ACMD_DEF(addperm),
		ACMD_DEF2("rmvperm", addperm),
		ACMD_DEF(unloadnpcfile),
		ACMD_DEF(cart),
		ACMD_DEF(mount2),
		ACMD_DEF(join),
		ACMD_DEFR(channel,ATCMD_NOSCRIPT),
		ACMD_DEF(fontcolor),
#ifndef Pandas_Message_Reorganize
		ACMD_DEF(langtype),
#endif // Pandas_Message_Reorganize
#ifdef VIP_ENABLE
		ACMD_DEF(vip),
		ACMD_DEF(showrate),
#endif
		ACMD_DEF(fullstrip),
		ACMD_DEF(costume),
		ACMD_DEF(cloneequip),
		ACMD_DEF(clonestat),
		ACMD_DEF(bodystyle),
		ACMD_DEF(adopt),
		ACMD_DEF(agitstart3),
		ACMD_DEF(agitend3),
		ACMD_DEFR(limitedsale, ATCMD_NOCONSOLE|ATCMD_NOAUTOTRADE),
		ACMD_DEFR(changedress, ATCMD_NOCONSOLE|ATCMD_NOAUTOTRADE),
		ACMD_DEFR(camerainfo, ATCMD_NOCONSOLE|ATCMD_NOAUTOTRADE),
		ACMD_DEFR(resurrect, ATCMD_NOCONSOLE),
		ACMD_DEF2("setquest", quest),
		ACMD_DEF2("erasequest", quest),
		ACMD_DEF2("completequest", quest),
		ACMD_DEF2("checkquest", quest),
		ACMD_DEF(refineui),
		ACMD_DEFR(stylist, ATCMD_NOCONSOLE|ATCMD_NOAUTOTRADE),
		ACMD_DEF(addfame),
		ACMD_DEFR(enchantgradeui, ATCMD_NOCONSOLE|ATCMD_NOAUTOTRADE),
		ACMD_DEFR(roulette, ATCMD_NOCONSOLE|ATCMD_NOAUTOTRADE),
		ACMD_DEF(setcard),
	};
	AtCommandInfo* atcommand;
	int i;

	for( i = 0; i < ARRAYLENGTH(atcommand_base); i++ ) {
		if(atcommand_exists(atcommand_base[i].command)) { // Should not happen if atcommand_base[] array is OK
			ShowDebug("atcommand_basecommands: duplicate ACMD_DEF for '%s'.\n", atcommand_base[i].command);
			continue;
		}
		CREATE(atcommand, AtCommandInfo, 1);
		safestrncpy(atcommand->command, atcommand_base[i].command, sizeof(atcommand->command));
		atcommand->func = atcommand_base[i].func;
		atcommand->restriction = atcommand_base[i].restriction;
		strdb_put(atcommand_db, atcommand->command, atcommand);
	}
	return;
}

/*==========================================
 * Command lookup functions
 *------------------------------------------*/
bool atcommand_exists(const char* name)
{
	return strdb_exists(atcommand_db, name);
}

static AtCommandInfo* get_atcommandinfo_byname(const char *name)
{
	if (strdb_exists(atcommand_db, name))
		return (AtCommandInfo*)strdb_get(atcommand_db, name);
	return nullptr;
}

/// AtCommand suggestion
static void atcommand_get_suggestions(map_session_data* sd, const char *name, bool atcommand) {
	DBIterator* atcommand_iter;
	AtCommandInfo* command_info = nullptr;
	AtCommandType type = atcommand ? COMMAND_ATCOMMAND : COMMAND_CHARCOMMAND;
	char* full_match[MAX_SUGGESTIONS];
	char* suggestions[MAX_SUGGESTIONS];
	char* match;
	int prefix_count = 0, full_count = 0;
	bool can_use;

	if (!battle_config.atcommand_suggestions_enabled)
		return;

	atcommand_iter = db_iterator(atcommand_db);

	// 建立符合的項目
	for (command_info = (AtCommandInfo*)dbi_first(atcommand_iter); dbi_exists(atcommand_iter); command_info = (AtCommandInfo*)dbi_next(atcommand_iter))     {
		match = strstr(command_info->command, name);
		can_use = pc_can_use_command(sd, command_info->command, type);
		if ( prefix_count < MAX_SUGGESTIONS && match == command_info->command && can_use ) {
			suggestions[prefix_count] = command_info->command;
			++prefix_count;
		}
		if ( full_count < MAX_SUGGESTIONS && match != nullptr && match != command_info->command && can_use ) {
			full_match[full_count] = command_info->command;
			++full_count;
		}
	}

	for( auto& pair : atcommand_alias_db ){
		std::shared_ptr<s_atcommand_alias_info> info = pair.second;

		if( pc_can_use_command( sd, info->command->command, type ) ){
			for( const std::string& alias_str : info->aliases ){
				char* alias = const_cast<char *>(alias_str.c_str());

				match = strstr( alias, name );

				if( prefix_count < MAX_SUGGESTIONS && match == alias ){
					suggestions[prefix_count] = alias;
					++prefix_count;
				}

				if( full_count < MAX_SUGGESTIONS && match != nullptr && match != alias ){
					full_match[full_count] = alias;
					++full_count;
				}
			}
		}
	}

	if ((full_count+prefix_count) > 0) {
		char buffer[512];
		int i;

		// 合併完全符合與前綴符合的結果
		if (prefix_count < MAX_SUGGESTIONS) {
			memmove(&suggestions[prefix_count], full_match, sizeof(char*) * (MAX_SUGGESTIONS-prefix_count));
			prefix_count = min(prefix_count+full_count, MAX_SUGGESTIONS);
		}

		// 建立建議字串
		strcpy(buffer, msg_txt(sd,205)); // 或許您是指:
		strcat(buffer,"\n");

		for(i=0; i < prefix_count; ++i) {
			strcat(buffer,suggestions[i]);
			strcat(buffer," ");
		}

		clif_displaymessage(sd->fd, buffer);
	}

	dbi_destroy(atcommand_iter);
}

#ifdef Pandas_BattleConfig_AtCmd_No_Permission
//************************************
// Method:      atcommand_noperm_halt
// Description: 判斷當前角色是否無權執行 GM 指令, 並根據 atcmd_no_permission 設定進行處理
// Parameter:   const int fd
// Parameter:   map_session_data * sd
// Parameter:   const char * command
// Parameter:   int fromtype
// Parameter:   bool is_atcommand
// Returns:     bool 回傳 true 表示應該立刻中斷後續流程
// Author:      Sola丶小克(CairoLee)  2020/03/01 11:11
//************************************
static bool atcommand_noperm_halt(const int fd, map_session_data* sd, const char* command, int fromtype, bool is_atcommand) {
	AtCommandInfo* info;

	nullpo_retr(false, sd);
	if (fd < 0) return false;

	info = get_atcommandinfo_byname(atcommand_alias_db.checkAlias(command + 1));
	if (fromtype == 1 && info != NULL) {
		if ((is_atcommand && info->at_groups[sd->group->index] == 0) ||
			(!is_atcommand && info->char_groups[sd->group->index] == 0)) {
			if (battle_config.atcmd_no_permission == 1) {
				clif_displaymessage(fd, msg_txt_cn(sd, 0));
				return true;
			}
			else if (battle_config.atcmd_no_permission == 2) {
				return true;
			}
		}
	}
	return false;
}
#endif // Pandas_BattleConfig_AtCmd_No_Permission

/**
 * 執行 at-command
 * @param fd
 * @param sd
 * @param message
 * @param type 類型
 *  0 : 腳本呼叫 (atcommand)
 *  1 : 一般玩家 @atcommand
 *  2 : 主控台 (admin:@atcommand)
 *  3 : 腳本呼叫 (useatcmd)
 */
bool is_atcommand(const int fd, map_session_data* sd, const char* message, int type)
{
	char command[CHAT_SIZE_MAX], params[CHAT_SIZE_MAX];
	char output[CHAT_SIZE_MAX];

	//重建後的訊息
	char atcmd_msg[CHAT_SIZE_MAX * 2];

	TBL_PC * ssd = nullptr; //目標的 sd
	AtCommandInfo * info;

	bool is_atcommand = true; // 若為 charcommand 則為 false

	nullpo_retr(false, sd);

	//不應該發生
	if ( !message || !*message )
		return false;

	//若與 NPC 對話時無法使用 atcommand [Kichi]
	if (type == 1 && sd->npc_id && sd->state.disable_atcommand_on_npc)
		return false;

	//阻擋 NOCHAT 但不顯示為一般訊息
	if ( sd->sc.getSCE(SC_NOCHAT) && sd->sc.getSCE(SC_NOCHAT)->val1&MANNER_NOCOMMAND )
		return true;

	// 跳過 10/11-langtype 的字碼頁指示器, 若偵測到
	if ( message[0] == '|' && strlen(message) >= 4 && (message[3] == atcommand_symbol || message[3] == charcommand_symbol) )
		message += 3;

	//應顯示為一般訊息
	if ( *message != atcommand_symbol && *message != charcommand_symbol )
		return false;

	// type 值 0|2 = 腳本|主控台呼叫: 繞過限制
	if ( type == 1 || type == 3) {
		//在標記為 'nocommand' 的地圖上指令被停用
		if ( pc_get_group_level(sd) < map_getmapflag(sd->bl.m, MF_NOCOMMAND) ) {
			clif_displaymessage(fd, msg_txt(sd,143)); // Commands are disabled on this map.
			return false;
		}
	}

	if (*message == charcommand_symbol)
		is_atcommand = false;

	if (is_atcommand) { // @command
		sprintf(atcmd_msg, "%s", message);
		ssd = sd;
	} else { // #command
		char charname[NAME_LENGTH];
		int n;

		//檢查 #command 是否帶有名稱或名稱 + 參數。
		if ((n = sscanf(message, "%255s \"%23[^\"]\" %255[^\n]", command, charname, params)) < 2
		 && (n = sscanf(message, "%255s %23s %255[^\n]", command, charname, params)) < 2
		) {
			if (pc_get_group_level(sd) == 0) {
				if (n < 1)
					return false; // 找不到指令。顯示為一般訊息。

#ifdef Pandas_BattleConfig_AtCmd_No_Permission
				if (atcommand_noperm_halt(fd, sd, command, type, is_atcommand)) return true;
#endif // Pandas_BattleConfig_AtCmd_No_Permission

				info = get_atcommandinfo_byname(atcommand_alias_db.checkAlias(command + 1));
				if (!info || info->char_groups[sd->group->index] == 0)  // If we can't use or doesn't exist: don't even display the command failed message
					return false;
			}

			sprintf(output, msg_txt(sd,1388), charcommand_symbol); // Charcommand failed (usage: %c<command> <char name> <parameters>).
			clif_displaymessage(fd, output);
			return true;
		}

		ssd = map_nick2sd(charname,true);
		if (ssd == nullptr) {

#ifdef Pandas_BattleConfig_AtCmd_No_Permission
			if (atcommand_noperm_halt(fd, sd, command, type, is_atcommand)) return true;
#endif // Pandas_BattleConfig_AtCmd_No_Permission

			sprintf(output, msg_txt(sd,1389), command); // %s failed. Player not found.
			clif_displaymessage(fd, output);
			return true;
		}

		if (n > 2)
			sprintf(atcmd_msg, "%s %s", command, params);
		else
			sprintf(atcmd_msg, "%s", command);
	}

	if (battle_config.idletime_option&IDLE_ATCOMMAND)
		sd->idletime = last_tick;
	if (battle_config.hom_idle_no_share && sd->hd && battle_config.idletime_hom_option&IDLE_ATCOMMAND)
		sd->idletime_hom = last_tick;
	if (battle_config.mer_idle_no_share && sd->md && battle_config.idletime_mer_option&IDLE_ATCOMMAND)
		sd->idletime_mer = last_tick;

	//清除這些以再次使用。
	memset(command, '\0', sizeof(command));
	memset(params, '\0', sizeof(params));

	//檢查此指令中是否有任何參數
	if( sscanf(atcmd_msg, "%255s %255[^\n]", command, params) < 2 )
		params[0] = '\0';

	if (type == 1 && (sd->state.block_action & PCBLOCK_COMMANDS)) {
		sprintf(output,msg_txt(sd,154), command); // %s failed.
		clif_displaymessage(fd, output);
		return true;
	}

	// @commands (script based)
	if((type == 1 || type == 3) && atcmd_binding_count > 0) {
		struct atcmd_binding_data *binding = get_atcommandbind_byname(command);

		// 檢查 binding 是否不為 nullptr 且有 NPC 事件、使用等級符合等條件
		if( binding != nullptr && binding->npc_event[0] &&
			((is_atcommand && pc_get_group_level(sd) >= binding->level) ||
			 (!is_atcommand && pc_get_group_level(sd) >= binding->level2)))
		{
			// 檢查是自身或角色呼叫; 若自身 == 被呼叫的角色, 則為自身呼叫。
			npc_do_atcmd_event(ssd, command, params, binding->npc_event);
			return true;
		}
	}

	//取得指令資訊並檢查使用它所需的適當 GM 等級或指令是否存在
	info = get_atcommandinfo_byname(atcommand_alias_db.checkAlias(command + 1));
	if (info == nullptr) {
		if (pc_get_group_level(sd) == 0) // TODO: remove or replace with proper permission
			return false;

		sprintf(output, msg_txt(sd,153), command); // "%s is Unknown Command."
		clif_displaymessage(fd, output);
		atcommand_get_suggestions(sd, command + 1, is_atcommand);
		return true;
	}

	//檢查限制
	if (info->restriction) {
		if (info->restriction&ATCMD_NOCONSOLE && type == 2) //主控台阻止
			return true;
		if (info->restriction&ATCMD_NOSCRIPT && (type == 0 || type == 3)) //腳本阻止
			return true;
		if (info->restriction&ATCMD_NOAUTOTRADE && (type == 0 || type == 3)
			&& ((is_atcommand && sd && sd->state.autotrade) || (ssd && ssd->state.autotrade)))
			return true;
	}

#ifdef Pandas_BattleConfig_AtCmd_No_Permission
	if (atcommand_noperm_halt(fd, sd, command, type, is_atcommand)) return true;
#endif // Pandas_BattleConfig_AtCmd_No_Permission

	// type == 1 : 玩家呼叫
	if (type == 1) {
		if ((is_atcommand && info->at_groups[sd->group->index] == 0) ||
			(!is_atcommand && info->char_groups[sd->group->index] == 0) )
			return false;

		if( pc_isdead(sd) && pc_has_permission(sd,PC_PERM_DISABLE_CMD_DEAD) ) {
			clif_displaymessage(fd, msg_txt(sd,1393)); // You can't use commands while dead
			return true;
		}
	}

	//嘗試使用指令
	if ( (info->func(fd, ssd, command, params) != 0) )
	{
		sprintf(output,msg_txt(sd,154), command); // %s failed.
		clif_displaymessage(fd, output);
		return true;
	}

	//僅在成功時記錄。
	log_atcommand(sd, is_atcommand ? atcmd_msg : message);

	return true;
}

void atcommand_db_load_groups(){
	DBIterator *iter = db_iterator(atcommand_db);
	AtCommandInfo* cmd;
	int pc_group_max = player_group_db.size();

	for (cmd = (AtCommandInfo*)dbi_first(iter); dbi_exists(iter); cmd = (AtCommandInfo*)dbi_next(iter)) {
		cmd->at_groups = (char*)aMalloc( pc_group_max * sizeof(char) );
		cmd->char_groups = (char*)aMalloc( pc_group_max * sizeof(char) );

		for( auto& it : player_group_db ){
			cmd->at_groups[it.second->index] = it.second->can_use_command( cmd->command, COMMAND_ATCOMMAND );
			cmd->char_groups[it.second->index] = it.second->can_use_command( cmd->command, COMMAND_CHARCOMMAND );
		}
	}

	dbi_destroy(iter);
}
void atcommand_db_clear(void) {

	if (atcommand_db != nullptr) {
		DBIterator *iter = db_iterator(atcommand_db);
		AtCommandInfo* cmd;

		for (cmd = (AtCommandInfo*)dbi_first(iter); dbi_exists(iter); cmd = (AtCommandInfo*)dbi_next(iter)) {
			aFree(cmd->at_groups);
			aFree(cmd->char_groups);
		}

		dbi_destroy(iter);

		db_destroy(atcommand_db);
	}

	atcommand_alias_db.clear();
}

void atcommand_doload(void) {
	atcommand_db_clear();
	atcommand_db = stridb_alloc((DBOptions)(DB_OPT_DUP_KEY|DB_OPT_RELEASE_DATA), ATCOMMAND_LENGTH);
	atcommand_basecommands(); //用已知指令填入初始的 atcommand_db
	atcommand_alias_db.load();
}

void do_init_atcommand(void) {
	atcommand_doload();
}

void do_final_atcommand(void) {
	atcommand_db_clear();
}
