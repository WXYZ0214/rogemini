// Copyright (c) rAthena Dev Teams - Licensed under GNU GPL
// For more information, see LICENCE in the main folder

#include "cli.hpp"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

#ifdef WIN32
	#include <deque>
	#include <mutex>
	#include <thread>
	#include <conio.h>
	#include <windows.h>
#else
	#include <poll.h>
#endif

#include "cbasetypes.hpp"
#include "core.hpp"
#include "showmsg.hpp"
#include "timer.hpp"

using namespace rathena::server_core;

//map confs
const char* MAP_CONF_NAME;
const char* INTER_CONF_NAME;
const char* LOG_CONF_NAME;
const char* BATTLE_CONF_FILENAME;
const char* SCRIPT_CONF_NAME;
const char* GRF_PATH_FILENAME;
//char confs
const char* CHAR_CONF_NAME;
const char* SQL_CONF_NAME;
//login confs
const char* LOGIN_CONF_NAME;
//common conf (used by multiple serv)
const char* LAN_CONF_NAME; //char-login
const char* MSG_CONF_NAME_EN; //all

/**
 * Function to check if the specified option has an argument following it.
 * @param option: actual args string
 * @param i: index of current args
 * @param argc: arguments count
 * @return
 *   false : no other args found, and throw a warning
 *   true : something following us
 */
bool opt_has_next_value(const char* option, int i, int argc){
	if (i >= argc - 1) {
		ShowWarning("Missing value for option '%s'.\n", option);
		return false;
	}

	return true;
}

/**
 * Display some information about the emulator, such as:
 *   svn version
 *   website/forum address
 *   irc hangout
 * @param do_exit: terminate execution ?
 */
void display_versionscreen(bool do_exit)
{
	const char* svn = get_svn_revision();
	if( svn[0] != UNKNOWN_VERSION )
		ShowInfo("rAthena SVN Revision: '" CL_WHITE "%s" CL_RESET "'\n", svn);
	else {
		const char* git = get_git_hash();
		if( git[0] != UNKNOWN_VERSION )
			ShowInfo("rAthena Git Hash: '" CL_WHITE "%s" CL_RESET "'\n", git);
	}
	ShowInfo(CL_GREEN "Website/Forum:" CL_RESET "\thttp://rathena.org/\n");
	ShowInfo("Open " CL_WHITE "README.md" CL_RESET " for more information.\n");
	if (do_exit)
		exit(EXIT_SUCCESS);
}

/**
 * Read the option specified in the command line
 * and assign the confs used by the different servers.
 * @TODO remove and place into csnlif of different serv
 * @param argc: arguments count (from main)
 * @param argv: arguments values (from main)
 * @return true or exit on failure
 */
int cli_get_options(int argc, char ** argv) {
	int i = 0;
	for (i = 1; i < argc; i++) {
		const char* arg = argv[i];

		// to temporarily support mapgenerator options
		if (!arg)
			continue;

		if (arg[0] != '-' && (arg[0] != '/' || arg[1] == '-')) {// -, -- and /
			ShowError("Unknown option '%s'.\n", argv[i]);
			exit(EXIT_FAILURE);
		}
		else if ((++arg)[0] == '-') {// long option
			arg++;

			if (strcmp(arg, "help") == 0) {
				display_helpscreen(true);
			}
			else if (strcmp(arg, "version") == 0) {
				display_versionscreen(true);
			}
			else if (strcmp(arg, "msg-config") == 0) {
				if (opt_has_next_value(arg, i, argc))
					MSG_CONF_NAME_EN = argv[++i];
			}
			else if (strcmp(arg, "run-once") == 0) { // close the map-server as soon as its done.. for testing [Celest]
				global_core->set_run_once( true );
			}else if( global_core->get_type() == e_core_type::LOGIN || global_core->get_type() == e_core_type::CHARACTER ){
				if (strcmp(arg, "lan-config") == 0) {
					if (opt_has_next_value(arg, i, argc))
						LAN_CONF_NAME = argv[++i];
				}else if( global_core->get_type() == e_core_type::LOGIN ){
					if (strcmp(arg, "login-config") == 0) {
						if (opt_has_next_value(arg, i, argc))
							LOGIN_CONF_NAME = argv[++i];
					}
					else {
						ShowError("Unknown option '%s'.\n", argv[i]);
						exit(EXIT_FAILURE);
					}
				}else if( global_core->get_type() == e_core_type::CHARACTER ){
					if (strcmp(arg, "char-config") == 0) {
						if (opt_has_next_value(arg, i, argc))
							CHAR_CONF_NAME = argv[++i];
					}
					else if (strcmp(arg, "inter-config") == 0) {
						if (opt_has_next_value(arg, i, argc))
							INTER_CONF_NAME = argv[++i];
					}
					else {
						ShowError("Unknown option '%s'.\n", argv[i]);
						exit(EXIT_FAILURE);
					}
				}
			}else if( global_core->get_type() == e_core_type::MAP ){
				if (strcmp(arg, "map-config") == 0) {
					if (opt_has_next_value(arg, i, argc))
						MAP_CONF_NAME = argv[++i];
				}
				else if (strcmp(arg, "battle-config") == 0) {
					if (opt_has_next_value(arg, i, argc))
						BATTLE_CONF_FILENAME = argv[++i];
				}
				else if (strcmp(arg, "script-config") == 0) {
					if (opt_has_next_value(arg, i, argc))
						SCRIPT_CONF_NAME = argv[++i];
				}
				else if (strcmp(arg, "grf-path-file") == 0) {
					if (opt_has_next_value(arg, i, argc))
						GRF_PATH_FILENAME = argv[++i];
				}
				else if (strcmp(arg, "inter-config") == 0) {
					if (opt_has_next_value(arg, i, argc))
						INTER_CONF_NAME = argv[++i];
				}
				else if (strcmp(arg, "log-config") == 0) {
					if (opt_has_next_value(arg, i, argc))
						LOG_CONF_NAME = argv[++i];
				}
				else {
					ShowError("Unknown option '%s'.\n", argv[i]);
					exit(EXIT_FAILURE);
				}
			}
		}
		else {
			switch (arg[0]) {// short option
				case '?':
				case 'h':
					display_helpscreen(true);
					break;
				case 'v':
					display_versionscreen(true);
					break;
				default:
					ShowError("Unknown option '%s'.\n", argv[i]);
					exit(EXIT_FAILURE);
				}
		}
	}
	return 1;
}

/**
 * Detect if the console has some input to be read.
 * @return true if event, else false
 */
bool cli_hasevent(){
#ifdef WIN32
	if (_kbhit())
		return true;
	// 也偵測 pipe 重定向的 stdin (例如從控制器發送命令)
	HANDLE hStdin = GetStdHandle(STD_INPUT_HANDLE);
	if (hStdin != INVALID_HANDLE_VALUE) {
		DWORD avail = 0;
		if (PeekNamedPipe(hStdin, nullptr, 0, nullptr, &avail, nullptr) && avail > 0)
			return true;
	}
	return false;
#else
	struct pollfd fds;
	fds.fd = 0; /* this is STDIN */
	fds.events = POLLIN;
	return (poll(&fds, 1, 0)>0);
#endif
}

#ifdef WIN32
// ---------------------------------------------------------------------------
// [自由仙境] 主控台輸入改由背景執行緒讀取 (2026-09-29)
//
// 原本的做法: 主執行緒每秒 _kbhit() 一次, 有按鍵就呼叫 fgets() 讀一整行.
// 問題: 只要有人在主控台按了任何一個鍵但還沒按 Enter, fgets() 就會一直卡住,
//       整個伺服器主迴圈 (封包/計時器/NPC) 全部停住, 玩家端就像當機.
// 現在: 背景執行緒阻塞讀取一整行 (主控台用 ReadConsoleW, 管線用 ReadFile),
//       讀到完整的一行才放進佇列; 主執行緒的 parse_console_timer 只從佇列取出
//       完整指令交給 parse_console 執行 (所有遊戲邏輯仍然只在主執行緒跑).
// 編碼: 讀進來的文字一律轉成伺服器/客戶端使用的 ANSI 編碼 (繁中系統 = Big5/CP950).
//       - 主控台: ReadConsoleW 取得 UTF-16, 不受主控台字碼頁影響, 再轉成 Big5.
//       - 管線 (自由仙境控制器): 若內容是合法 UTF-8 就轉成 Big5, 否則視為已經是 Big5.
// 另外: 啟動時關閉主控台的「快速編輯模式」(QuickEdit), 避免滑鼠點一下視窗
//       進入選取狀態後, 伺服器輸出被凍結導致主迴圈卡住.
// ---------------------------------------------------------------------------
#ifndef ENABLE_QUICK_EDIT_MODE
	#define ENABLE_QUICK_EDIT_MODE 0x0040
#endif
#ifndef ENABLE_EXTENDED_FLAGS
	#define ENABLE_EXTENDED_FLAGS 0x0080
#endif

#define CLI_INPUT_MAX_LINE 1024 // 單行最多保留的字元數 (超過的部分丟棄)
#define CLI_INPUT_MAX_QUEUE 64 // 佇列最多暫存的指令數

// 刻意使用 new 且永不釋放: 背景執行緒在程式結束時可能仍在等待輸入,
// 不能讓全域物件的解構和它競爭.
static std::mutex* cli_input_mutex = nullptr;
static std::deque<std::string>* cli_input_queue = nullptr;
static int cli_input_state = 0; // 0 = 尚未啟動, 1 = 背景執行緒運作中, -1 = 無法啟動 (退回原本的輪詢方式)
static UINT cli_input_codepage = CP_ACP;

/// 放入一行完整的指令 (背景執行緒呼叫; 不可使用 ShowXXX / aMalloc 等非執行緒安全的函式)
static void cli_input_push(std::string line) {
	while (!line.empty() && (line.back() == '\r' || line.back() == '\n' || line.back() == ' ' || line.back() == '\t'))
		line.pop_back();
	if (line.empty())
		return;

	std::lock_guard<std::mutex> lock(*cli_input_mutex);
	if (cli_input_queue->size() < CLI_INPUT_MAX_QUEUE)
		cli_input_queue->push_back(std::move(line));
}

/// UTF-16 -> 伺服器 ANSI 編碼 (Big5)
static std::string cli_input_wide_to_ansi(const std::wstring& ws) {
	if (ws.empty())
		return std::string();
	int len = WideCharToMultiByte(cli_input_codepage, 0, ws.c_str(), (int)ws.size(), nullptr, 0, nullptr, nullptr);
	if (len <= 0)
		return std::string();
	std::string out((size_t)len, '\0');
	WideCharToMultiByte(cli_input_codepage, 0, ws.c_str(), (int)ws.size(), &out[0], len, nullptr, nullptr);
	return out;
}

/// 管線輸入: 合法 UTF-8 (含非 ASCII) -> 轉成 ANSI 編碼; 否則視為已經是 ANSI (Big5) 原樣保留
static std::string cli_input_bytes_to_ansi(std::string s) {
	if (s.size() >= 3 && (unsigned char)s[0] == 0xEF && (unsigned char)s[1] == 0xBB && (unsigned char)s[2] == 0xBF)
		s.erase(0, 3); // 移除 UTF-8 BOM

	bool has_high = false;
	for (unsigned char c : s) {
		if (c >= 0x80) {
			has_high = true;
			break;
		}
	}
	if (!has_high || cli_input_codepage == CP_UTF8)
		return s;

	int wlen = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s.c_str(), (int)s.size(), nullptr, 0);
	if (wlen <= 0)
		return s; // 不是合法 UTF-8 -> 已經是 Big5
	std::wstring ws((size_t)wlen, L'\0');
	MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s.c_str(), (int)s.size(), &ws[0], wlen);
	return cli_input_wide_to_ansi(ws);
}

/// 背景執行緒: 從主控台視窗讀取
static void cli_input_thread_console(HANDLE hIn) {
	wchar_t wbuf[256];
	std::wstring wline;
	int failures = 0;

	for (;;) {
		DWORD nread = 0;
		if (!ReadConsoleW(hIn, wbuf, (DWORD)(sizeof(wbuf) / sizeof(wbuf[0])), &nread, nullptr)) {
			if (++failures > 50)
				return; // 主控台已失效, 結束執行緒
			Sleep(200);
			continue;
		}
		failures = 0;
		if (nread == 0) {
			Sleep(50);
			continue;
		}
		for (DWORD i = 0; i < nread; i++) {
			wchar_t ch = wbuf[i];
			if (ch == L'\n') {
				cli_input_push(cli_input_wide_to_ansi(wline));
				wline.clear();
			}
			else if (ch != L'\r' && wline.size() < CLI_INPUT_MAX_LINE)
				wline.push_back(ch);
		}
	}
}

/// 背景執行緒: 從管線 / 檔案讀取 (例如 自由仙境控制器 轉送的指令)
static void cli_input_thread_pipe(HANDLE hIn) {
	char buf[512];
	std::string line;

	for (;;) {
		DWORD nread = 0;
		if (!ReadFile(hIn, buf, (DWORD)sizeof(buf), &nread, nullptr) || nread == 0)
			break; // 管線已關閉 / EOF
		for (DWORD i = 0; i < nread; i++) {
			char ch = buf[i];
			if (ch == '\n') {
				cli_input_push(cli_input_bytes_to_ansi(line));
				line.clear();
			}
			else if (ch != '\r' && line.size() < CLI_INPUT_MAX_LINE)
				line.push_back(ch);
		}
	}
	if (!line.empty())
		cli_input_push(cli_input_bytes_to_ansi(line));
}

static void cli_input_thread_main(HANDLE hIn, bool is_console) {
	if (is_console)
		cli_input_thread_console(hIn);
	else
		cli_input_thread_pipe(hIn);
}

/// 在主執行緒呼叫: 關閉 QuickEdit 並啟動背景讀取執行緒
static bool cli_input_start() {
	HANDLE hIn = GetStdHandle(STD_INPUT_HANDLE);
	if (hIn == INVALID_HANDLE_VALUE || hIn == nullptr) {
		ShowWarning("主控台指令: 找不到標準輸入, 改用原本的輪詢方式.\n");
		return false;
	}

	// 目標編碼與 Pandas 的 getSystemEncoding(true) 相同: 用系統 ANSI 字碼頁 (繁中 = 950);
	// 若系統開了 Beta: UTF-8 (ACP = 65001), 則依介面語言決定 (繁中 950 / 簡中 936 / 其他 1252)
	cli_input_codepage = GetACP();
	if (cli_input_codepage == CP_UTF8) {
		switch (GetUserDefaultUILanguage()) {
			case 0x0404: case 0x0c04: cli_input_codepage = 950; break;
			case 0x0804: cli_input_codepage = 936; break;
			default: cli_input_codepage = 1252; break;
		}
	}

	DWORD mode = 0;
	bool is_console = (GetConsoleMode(hIn, &mode) != 0);

	if (is_console) {
		// 關閉快速編輯模式: 避免滑鼠點選主控台視窗時暫停輸出而卡住伺服器
		if ((mode & ENABLE_QUICK_EDIT_MODE) != 0 || (mode & ENABLE_EXTENDED_FLAGS) == 0) {
			DWORD newmode = (mode | ENABLE_EXTENDED_FLAGS) & ~((DWORD)ENABLE_QUICK_EDIT_MODE);
			if (SetConsoleMode(hIn, newmode))
				ShowInfo("主控台指令: 已關閉主控台「快速編輯模式」, 滑鼠點選視窗不會再卡住伺服器.\n");
			else
				ShowWarning("主控台指令: 無法關閉快速編輯模式 (錯誤碼 %lu), 請勿用滑鼠點選主控台視窗.\n", (unsigned long)GetLastError());
		}
	}
	else {
		DWORD type = GetFileType(hIn);
		if (type != FILE_TYPE_PIPE && type != FILE_TYPE_DISK) {
			ShowWarning("主控台指令: 不支援的標準輸入類型 (%lu), 改用原本的輪詢方式.\n", (unsigned long)type);
			return false;
		}
	}

	cli_input_mutex = new std::mutex();
	cli_input_queue = new std::deque<std::string>();

	try {
		std::thread(cli_input_thread_main, hIn, is_console).detach();
	}
	catch (...) {
		ShowWarning("主控台指令: 無法建立讀取執行緒, 改用原本的輪詢方式.\n");
		return false;
	}

	ShowStatus("主控台指令: 背景讀取已啟動 (%s, 字碼頁 %u), 輸入 help 查看可用指令.\n", is_console ? "主控台視窗" : "管線", (unsigned int)cli_input_codepage);
	return true;
}
#endif // WIN32

/**
 * Timered function to check if the console has a new event to be read.
 * @param tid: timer id
 * @param tick: tick of execution
 * @param id: user account id
 * @param data: unused
 * @return 0
 */
TIMER_FUNC(parse_console_timer){
	char buf[MAX_CONSOLE_IN]; //max cmd atm is 63+63+63+3+3

#ifdef WIN32
	// [自由仙境] 背景執行緒讀取 (見上方說明), 主執行緒只處理已經讀完的完整指令, 不會被輸入卡住
	if (cli_input_state == 0)
		cli_input_state = cli_input_start() ? 1 : -1;

	if (cli_input_state == 1) {
		std::deque<std::string> lines;
		{
			std::lock_guard<std::mutex> lock(*cli_input_mutex);
			lines.swap(*cli_input_queue);
		}
		for (auto& line : lines) {
			line += "\n"; // 與原本 fgets 的格式相同 (行尾含換行)
			parse_console(line.c_str());
		}
		return 0;
	}
#endif // WIN32

	memset(buf,0,MAX_CONSOLE_IN); //clear out buf

	if(cli_hasevent()){
		if(fgets(buf, MAX_CONSOLE_IN, stdin)==nullptr)
			return -1;
		else if(strlen(buf)>MIN_CONSOLE_IN)
			parse_console(buf);
	}
	return 0;
}

