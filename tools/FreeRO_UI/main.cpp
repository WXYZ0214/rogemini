// FreeRO_UI.dll — 自由仙境 自動掛機懸浮窗（32 位元，由 freero 測試版 exe 啟動時 LoadLibrary 載入）
// 2026-10-18 autofarmfix / autofarmfix2 重寫重點：
//  * 不攔截任何 API（沒有 IAT/inline hook、沒有鍵盤 hook）。
//  * 伺服器→客戶端：DLL 產生隨機 token，以 @autofarm ui <token> 告訴伺服器；伺服器只在有變化時把
//    「這個玩家」的狀態寫成檔案，DLL 每秒用 HTTP 讀 <http_base>/s.php?t=<token>（WinHTTP）。
//  * 是否在地圖上：讀本程序的 TCP 連線表（GetExtendedTcpTable），看有沒有連到 map 連接埠。
//  * 玩家是否在打字：背景執行緒每 25ms 以 GetAsyncKeyState 輪詢「鍵盤」按鍵（不含滑鼠鍵、無 hook）；
//    autofarmfix3：滑鼠移動/點擊（含點懸浮窗）不再算輸入，原 GetLastInputInfo 會被滑鼠重置導致指令逾時。
//  * 客戶端→伺服器：仍以模擬 Enter＋打字送 @autofarm 指令，但改由背景工作執行緒排隊送出，且只在
//    「已進入地圖、伺服器回報沒有 NPC 對話/輸入框、玩家鍵盤閒置」時才送；登入畫面絕不打字。
//  * 「保存並套用」只送有變更的項目（@autofarm mset 合併多項）。
//  * 拖曳：移動超過 4px 才算拖曳，放開且沒移動才算點擊；位置存讀一致使用 [Position]。
//  * 字型一次建立重複使用（修 GDI 漏失）；視窗程序/訊息迴圈一律使用 W 版 API；移除寫死路徑。
#define WIN32_LEAN_AND_MEAN
#define _CRT_RAND_S
#include <winsock2.h>
#include <windows.h>
#include <iphlpapi.h>
#include <winhttp.h>
#include <wincrypt.h>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>
#include <vector>
#include <string>
#include <deque>
#include <unordered_map>
#include <algorithm>

// 舊版 freero.exe（匯入表注入版）引用此匯出；新版測試 exe 以 LoadLibrary 載入，不需要但保留相容
extern "C" __declspec(dllexport) void FreeRO_UI_Init() {}

static HINSTANCE g_hInstance = NULL;
static HWND g_hGameWnd = NULL;
static HWND g_hBtnWnd = NULL;
static HWND g_hSettingsWnd = NULL;

#define WM_APP_SRVMSG   (WM_APP + 1)
#define WM_APP_NOTICE   (WM_APP + 2)
#define WM_APP_NETRESET (WM_APP + 3)

#define BTN_WIDTH       228
#define BTN_HEIGHT      48
#define SETTINGS_WIDTH  560
#define SETTINGS_HEIGHT 660
#define TIMER_SYNC      101
#define DRAG_THRESHOLD  4

static bool g_bAutofarmOn = false;
static int  g_remainSeconds = -2; // -2: 未取得, -1: 不限制, >=0: 剩餘秒數
static int  g_vipLevel = -1;
static int  g_weightPct = 0;
static int  g_playerAp = 0;
static int  g_mapMode = 0;
static int  g_warnMask = 0;
static int  g_curProfile = 0;
static int  g_profileMask = 0;
static int  g_relX = -225;
static int  g_relY = 45;

static bool  g_btnPressed = false;
static bool  g_bDragging = false;
static POINT g_ptPress = { 0, 0 };
static POINT g_ptDragOffset = { 0, 0 };

static int g_currentTab = 0;  // 0=戰鬥, 1=補給, 2=拾取, 3=魔物, 4=方案/工具
static int g_lootSubTab = 0;  // 0=拾取與名單, 1=附魔過濾
static int g_tabScrollY = 0;  // 垂直滾動位移 (px)
static const int kVisibleTabCount = 5;
static int  g_openDropdown = 0; // 1 一般HP補品 2 SP補品 5 拾取 8 白名單 9 輔助技 10 攻擊技 11 輔助道具 12 彈藥 13 名單魔物 14 附魔條數 15 黑名單 16 緊急HP補品
static int  g_dropdownScroll = 0;
static int  g_dropdownHoverIdx = -1;
static RECT g_dropdownRect = { 0, 0, 0, 0 };

static std::wstring g_notice;
static DWORD g_noticeTick = 0;

struct DropdownOption { unsigned int id; std::wstring text; bool isSelected; };
struct PotionItem { unsigned int id; int amount; std::wstring name; };
static std::vector<PotionItem> g_hpPotions, g_spPotions;
static std::vector<PotionItem> g_rxHp, g_rxSp;

struct AutofarmConfig {
    int hp_pct;         // hp 一般 HP 門檻
    int sp_pct;         // sp SP 門檻
    int hp_item;        // hi 一般 HP 補品
    int sp_item;        // si SP 補品
    int hp2_pct;        // hp2 第二階段緊急 HP 門檻
    int hp2_item;       // hi2 緊急 HP 補品
    int heal_hp_pct;    // he 治癒門檻
    int fly_sec;        // fl 0=關閉, 3~300
    int target_mode;    // tm 0~3（主動優先／距離優先／無視主動／全部攻擊）
    int move_mode;      // mm 0/1
    int autoloot_mode;  // al -1 或 0~6
    int loot_storage;   // ls
    int escape_hp_pct;  // eh 0~99
    int escape_mob;     // em 0~20
    // 依部位隨機附魔篩選 (p0~p6)
    int op0_m, op0_k, op0_v;
    int op1_m, op1_k, op1_v;
    int op2_m, op2_k, op2_v;
    int op3_m, op3_k, op3_v;
    int op4_m, op4_k, op4_v;
    int op5_m, op5_k, op5_v;
    int op6_m, op6_k, op6_v;
    // 常駐守護（吃水與輔助技能獨立）
    int auto_potion;        // ap 0/1 常駐自動吃水
    int auto_assist;        // as 0/1 常駐輔助技能
    // 四轉四層自動拾取開關
    int loot_force_card;    // fc 0/1 強制必撿卡片
    int loot_force_shadow;  // fs 0/1 強制必撿影子裝備
    int loot_keep_noopt;    // kn 0/1 保留無隨機詞條固定裝備
    int loot_storage_manual;// lsm 0/1 手動打怪也直入倉庫 [VIP]
    // 一鍵頭目防護
    int flee_mvp;           // fm 0/1 遇 MVP 逃離
    int flee_mini;          // fmi 0/1 遇 Mini 逃離
    int skip_boss;          // skb 0/1 不主動打王
};
static AutofarmConfig g_cfg = { 70, 40, 504, 505, 0, 0, 80, 5, 0, 0, 6, 0, 20, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 0, 0, 0, 0 };
static AutofarmConfig g_srvCfg = g_cfg;
static bool g_srvCfgValid = false;
static bool g_uiDirty = false;
static DWORD g_autoApplyTick = 0; // unified auto-save debounce (0.8s)
// 使用者從「拾取」下拉明確選了 0~4 預設模式（才允許 mset al= 清掉自訂清單）
static bool g_userChoseAlMode = false;
// 「保存並套用」已送出、等伺服器 C 確認前，禁止用舊 C 蓋回本地（避免記不住）
static bool g_applyPending = false;
static DWORD g_applyPendingTick = 0;

static inline int& GetPartMin(AutofarmConfig& c, int p) {
    switch (p) {
    case 0: return c.op0_m; case 1: return c.op1_m; case 2: return c.op2_m;
    case 3: return c.op3_m; case 4: return c.op4_m; case 5: return c.op5_m;
    case 6: return c.op6_m; default: return c.op0_m;
    }
}
static inline int& GetPartMask(AutofarmConfig& c, int p) {
    switch (p) {
    case 0: return c.op0_k; case 1: return c.op1_k; case 2: return c.op2_k;
    case 3: return c.op3_k; case 4: return c.op4_k; case 5: return c.op5_k;
    case 6: return c.op6_k; default: return c.op0_k;
    }
}
static inline int& GetPartVal(AutofarmConfig& c, int p) {
    switch (p) {
    case 0: return c.op0_v; case 1: return c.op1_v; case 2: return c.op2_v;
    case 3: return c.op3_v; case 4: return c.op4_v; case 5: return c.op5_v;
    case 6: return c.op6_v; default: return c.op0_v;
    }
}

static int g_optPartIdx = 0; // 當前選擇編輯的部位 (0:武器, 1:鎧甲, 2:盾牌, 3:鞋子, 4:披肩, 5:頭部, 6:飾品)
static const wchar_t* kPartNames[7] = { L"武器", L"鎧甲", L"盾牌", L"鞋子", L"披肩", L"頭部", L"飾品" };

struct PartOptDef {
    int count;
    const wchar_t* names[16];
    int bits[16];
    const wchar_t* valLabel;
};

static const PartOptDef kPartOptDefs[7] = {
    // 0: 武器
    { 16,
      { L"物攻/P.ATK", L"魔攻/S.MATK", L"遠傷", L"暴擊/CRATE", L"攻速", L"詠唱/延遲", L"破防/增傷", L"屬性/四轉",
        L"力量STR", L"敏捷AGI", L"智力INT", L"靈巧DEX", L"幸運LUK", L"命中HIT", L"HP/SP", L"任意詞條" },
      { 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15 },
      L"攻擊/增傷門檻:" },
    // 1: 鎧甲
    { 9,
      { L"屬性甲", L"近戰減傷", L"HP/SP/RES", L"屬性耐性", L"種族抗性", L"素質/攻防", L"四轉特性", L"後延遲/減詠", L"任意詞條" },
      { 0, 1, 2, 3, 4, 5, 6, 7, 15 },
      L"減傷/HP%門檻:" },
    // 2: 盾牌
    { 9,
      { L"魔法減免", L"近戰反彈", L"種族抗性", L"MaxHP%", L"防禦/RES", L"體質VIT", L"四轉特性", L"後延遲/減詠", L"任意詞條" },
      { 0, 1, 2, 3, 4, 5, 6, 7, 15 },
      L"減免/HP%門檻:" },
    // 3: 鞋子
    { 9,
      { L"移動速度", L"MaxHP%", L"MaxSP%", L"HP恢復", L"SP恢復", L"AGI/VIT", L"四轉特性", L"後延遲/減詠", L"任意詞條" },
      { 0, 1, 2, 3, 4, 5, 6, 7, 15 },
      L"移動速度門檻 (%):" },
    // 4: 披肩
    { 7,
      { L"屬性耐性", L"種族抗性", L"迴避FLEE", L"AGI/VIT/DEX", L"四轉特性", L"延遲/詠唱/暴", L"任意詞條" },
      { 0, 1, 2, 3, 4, 5, 15 },
      L"抗性門檻 (%):" },
    // 5: 頭部
    { 7,
      { L"延遲/減詠", L"MaxHP%", L"魔法防禦", L"SP恢復", L"STR/INT/DEX", L"四轉特性", L"任意詞條" },
      { 0, 1, 2, 3, 4, 5, 15 },
      L"延遲/HP%門檻:" },
    // 6: 飾品
    { 8,
      { L"經驗加成", L"變動詠唱/延遲", L"攻速ASPD", L"暴擊/CRATE", L"MaxHP%", L"六維素質", L"四轉特性", L"任意詞條" },
      { 0, 1, 2, 3, 4, 5, 6, 15 },
      L"擊殺經驗加成門檻 (%):" },
};

// 部位按鈕超過 8 個（武器 16 個）時，其下方控制列整體往下移（2026-11-03 新增素質類詞條與「任意詞條」）
static int OptGridShift(int p) {
    int rows = (kPartOptDefs[p].count + 3) / 4;
    return rows > 2 ? (rows - 2) * 36 : 0;
}

struct CfgField { const char* key; const wchar_t* iniKey; int AutofarmConfig::* ptr; };
static const CfgField kCfgFields[] = {
    { "hp", L"hp_pct", &AutofarmConfig::hp_pct },          { "sp", L"sp_pct", &AutofarmConfig::sp_pct },
    { "hi", L"hp_item", &AutofarmConfig::hp_item },        { "si", L"sp_item", &AutofarmConfig::sp_item },
    { "hp2", L"hp2_pct", &AutofarmConfig::hp2_pct },       { "hi2", L"hp2_item", &AutofarmConfig::hp2_item },
    { "he", L"heal_hp_pct", &AutofarmConfig::heal_hp_pct },{ "fl", L"fly_sec", &AutofarmConfig::fly_sec },
    { "tm", L"target_mode", &AutofarmConfig::target_mode },{ "mm", L"move_mode", &AutofarmConfig::move_mode },
    { "al", L"autoloot_mode", &AutofarmConfig::autoloot_mode },
    { "ls", L"loot_storage", &AutofarmConfig::loot_storage },   { "eh", L"escape_hp_pct", &AutofarmConfig::escape_hp_pct },
    { "em", L"escape_mob", &AutofarmConfig::escape_mob },
    { "op0_m", L"opt_p0_m", &AutofarmConfig::op0_m },      { "op0_k", L"opt_p0_k", &AutofarmConfig::op0_k },      { "op0_v", L"opt_p0_v", &AutofarmConfig::op0_v },
    { "op1_m", L"opt_p1_m", &AutofarmConfig::op1_m },      { "op1_k", L"opt_p1_k", &AutofarmConfig::op1_k },      { "op1_v", L"opt_p1_v", &AutofarmConfig::op1_v },
    { "op2_m", L"opt_p2_m", &AutofarmConfig::op2_m },      { "op2_k", L"opt_p2_k", &AutofarmConfig::op2_k },      { "op2_v", L"opt_p2_v", &AutofarmConfig::op2_v },
    { "op3_m", L"opt_p3_m", &AutofarmConfig::op3_m },      { "op3_k", L"opt_p3_k", &AutofarmConfig::op3_k },      { "op3_v", L"opt_p3_v", &AutofarmConfig::op3_v },
    { "op4_m", L"opt_p4_m", &AutofarmConfig::op4_m },      { "op4_k", L"opt_p4_k", &AutofarmConfig::op4_k },      { "op4_v", L"opt_p4_v", &AutofarmConfig::op4_v },
    { "op5_m", L"opt_p5_m", &AutofarmConfig::op5_m },      { "op5_k", L"opt_p5_k", &AutofarmConfig::op5_k },      { "op5_v", L"opt_p5_v", &AutofarmConfig::op5_v },
    { "op6_m", L"opt_p6_m", &AutofarmConfig::op6_m },      { "op6_k", L"opt_p6_k", &AutofarmConfig::op6_k },      { "op6_v", L"opt_p6_v", &AutofarmConfig::op6_v },
    { "ap", L"auto_potion", &AutofarmConfig::auto_potion },
    { "as", L"auto_assist", &AutofarmConfig::auto_assist },
    { "fc", L"loot_force_card", &AutofarmConfig::loot_force_card },
    { "fs", L"loot_force_shadow", &AutofarmConfig::loot_force_shadow },
    { "kn", L"loot_keep_noopt", &AutofarmConfig::loot_keep_noopt },
    { "lsm", L"loot_storage_manual", &AutofarmConfig::loot_storage_manual },
    { "fm", L"flee_mvp", &AutofarmConfig::flee_mvp },
    { "fmi", L"flee_mini", &AutofarmConfig::flee_mini },
    { "skb", L"skip_boss", &AutofarmConfig::skip_boss },
};

static std::vector<unsigned short> g_mapPorts;
static std::wstring g_httpBase = L"http://freero.duckdns.org/api/afui_test";
static std::wstring g_staticBase;       // 靜態狀態檔網址（<static_base>/<md5(token)>.txt）；空＝只用 s.php
static int  g_pollSec = 60;             // 沒事件時的保底輪詢秒數（預設 60，20~120；事件驅動，800 人同時在線時降低網站負載）
static volatile DWORD g_lastCmdSent = 0; // 最近一次送出指令的時間（hello 後短時間內加速確認）
static wchar_t g_tokenHash[33] = { 0 }; // md5(token)，靜態檔名
static volatile DWORD g_fastPollAt = 0; // 送出指令後約 1 秒提早讀一次
static wchar_t g_token[33] = { 0 };
static bool g_autoHello = true;
static bool g_debugLog = false;
static wchar_t g_iniPath[MAX_PATH] = { 0 };
static wchar_t g_logPath[MAX_PATH] = { 0 };

static HFONT g_fTitle, g_fLabel, g_fVal, g_fBtn, g_fScan, g_fTime, g_fHint, g_fDrop, g_fMain, g_fSub, g_fTab;

// 跨執行緒共用（輪詢執行緒、UI 執行緒、指令工作執行緒）
static CRITICAL_SECTION g_cs;
static volatile DWORD g_mapSinceTick = 0;  // 第一次看到 map 連線的時間；0＝沒連線
static volatile LONG  g_mapSession = 0;    // 每次 map 連線重新出現就 +1
static volatile LONG  g_helloOk = 0;       // 最近有成功讀到自己的狀態檔
static volatile DWORD g_lastPollOk = 0;
static volatile LONG  g_srvBusy = 0;
static std::deque<std::string> g_inbox;
static HANDLE g_pollEvent = NULL;

struct PendingCmd { std::wstring text; bool needHello; DWORD enqueued; bool noticed = false; };
static std::deque<PendingCmd> g_cmdQ;
static HANDLE g_cmdEvent = NULL;

static void Log(const char* fmt, ...) {
    if (!g_debugLog || !g_logPath[0]) return;
    char buf[1024];
    va_list ap; va_start(ap, fmt); _vsnprintf_s(buf, _TRUNCATE, fmt, ap); va_end(ap);
    FILE* fp = NULL;
    if (_wfopen_s(&fp, g_logPath, L"a") == 0 && fp) {
        SYSTEMTIME st; GetLocalTime(&st);
        fprintf(fp, "%02d:%02d:%02d.%03d [%lu] %s\n", st.wHour, st.wMinute, st.wSecond, st.wMilliseconds, GetCurrentThreadId(), buf);
        fclose(fp);
    }
}

static std::string WToUtf8(const std::wstring& w) {
    if (w.empty()) return std::string();
    int n = WideCharToMultiByte(CP_UTF8, 0, w.c_str(), (int)w.size(), NULL, 0, NULL, NULL);
    std::string s(n, '\0');
    WideCharToMultiByte(CP_UTF8, 0, w.c_str(), (int)w.size(), &s[0], n, NULL, NULL);
    return s;
}

static void SetNotice(const std::wstring& text) {
    g_notice = text;
    g_noticeTick = GetTickCount();
    if (g_hBtnWnd) InvalidateRect(g_hBtnWnd, NULL, FALSE);
    if (g_hSettingsWnd && IsWindowVisible(g_hSettingsWnd)) InvalidateRect(g_hSettingsWnd, NULL, FALSE);
}

static void PostNoticeFromWorker(const wchar_t* text) {
    HWND h = g_hBtnWnd;
    if (!h) return;
    std::wstring* p = new std::wstring(text);
    if (!PostMessageW(h, WM_APP_NOTICE, 0, (LPARAM)p)) delete p;
}

static void InitPaths() {
    GetModuleFileNameW(g_hInstance, g_iniPath, MAX_PATH);
    wchar_t* p = wcsrchr(g_iniPath, L'\\');
    if (p) *(p + 1) = L'\0';
    wcscpy_s(g_logPath, g_iniPath);
    wcscat_s(g_iniPath, L"FreeRO_UI.ini");
    wcscat_s(g_logPath, L"FreeRO_UI.log");
}

static int ClampPoll(int v) { return v < 20 ? 20 : (v > 120 ? 120 : v); }

static void LoadConfig() {
    if (!g_iniPath[0]) return;
    for (const auto& f : kCfgFields)
        g_cfg.*(f.ptr) = (int)GetPrivateProfileIntW(L"Autofarm", f.iniKey, g_cfg.*(f.ptr), g_iniPath);
    g_relX = (int)GetPrivateProfileIntW(L"Position", L"relX", g_relX, g_iniPath);
    g_relY = (int)GetPrivateProfileIntW(L"Position", L"relY", g_relY, g_iniPath);
    wchar_t ports[128] = { 0 };
    GetPrivateProfileStringW(L"Advanced", L"map_ports", L"5121,5122", ports, 128, g_iniPath);
    g_mapPorts.clear();
    wchar_t* ctx = NULL;
    for (wchar_t* tok = wcstok_s(ports, L", ;", &ctx); tok; tok = wcstok_s(NULL, L", ;", &ctx)) {
        int v = _wtoi(tok);
        if (v > 0 && v < 65536) g_mapPorts.push_back((unsigned short)v);
    }
    wchar_t base[512] = { 0 };
    GetPrivateProfileStringW(L"Advanced", L"http_base", L"http://freero.duckdns.org/api/afui_test", base, 512, g_iniPath);
    g_httpBase = base;
    while (!g_httpBase.empty() && (g_httpBase.back() == L'/' || g_httpBase.back() == L' ')) g_httpBase.pop_back();
    // 靜態狀態檔：預設關閉（none）＝只用 s.php；網站放好 d 資料夾後可在 ini 設 static_base=<網址>（或 default＝<http_base>/d）
    wchar_t sbase[512] = { 0 };
    GetPrivateProfileStringW(L"Advanced", L"static_base", L"none", sbase, 512, g_iniPath);
    g_staticBase = sbase;
    if (_wcsicmp(g_staticBase.c_str(), L"default") == 0) g_staticBase = g_httpBase + L"/d";
    if (g_staticBase.empty() || _wcsicmp(g_staticBase.c_str(), L"none") == 0) g_staticBase.clear();
    while (!g_staticBase.empty() && (g_staticBase.back() == L'/' || g_staticBase.back() == L' ')) g_staticBase.pop_back();
    g_pollSec = ClampPoll((int)GetPrivateProfileIntW(L"Advanced", L"poll_sec", 60, g_iniPath));
    g_autoHello   = GetPrivateProfileIntW(L"Advanced", L"auto_hello", 1, g_iniPath) != 0;
    g_debugLog    = GetPrivateProfileIntW(L"Advanced", L"debug_log", 0, g_iniPath) != 0;
}

static void SaveConfig() {
    if (!g_iniPath[0]) return;
    wchar_t buf[32];
    for (const auto& f : kCfgFields) {
        swprintf_s(buf, L"%d", g_cfg.*(f.ptr));
        WritePrivateProfileStringW(L"Autofarm", f.iniKey, buf, g_iniPath);
    }
}

static void SavePosition() {
    if (!g_iniPath[0]) return;
    wchar_t buf[32];
    swprintf_s(buf, L"%d", g_relX); WritePrivateProfileStringW(L"Position", L"relX", buf, g_iniPath);
    swprintf_s(buf, L"%d", g_relY); WritePrivateProfileStringW(L"Position", L"relY", buf, g_iniPath);
}

static int ClampI(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

// UI 與伺服器 atcmd_autofarm_apply 完全一致的範圍（避免面板把伺服器值截斷後又送回）
static void ClampConfig(AutofarmConfig& c) {
    c.hp_pct = ClampI(c.hp_pct, 0, 99);
    c.sp_pct = ClampI(c.sp_pct, 0, 99);
    c.hp2_pct = ClampI(c.hp2_pct, 0, 99);
    c.heal_hp_pct = ClampI(c.heal_hp_pct, 0, 99);
    c.fly_sec = (c.fly_sec <= 0) ? 0 : ClampI(c.fly_sec, 3, 300);
    c.target_mode = ClampI(c.target_mode, 0, 3);
    c.move_mode = c.move_mode ? 1 : 0;
    c.autoloot_mode = (c.autoloot_mode == -1) ? -1 : ClampI(c.autoloot_mode, 0, 6);
    c.loot_storage = c.loot_storage ? 1 : 0;
    c.loot_force_card = c.loot_force_card ? 1 : 0;
    c.loot_force_shadow = c.loot_force_shadow ? 1 : 0;
    c.loot_keep_noopt = c.loot_keep_noopt ? 1 : 0;
    c.loot_storage_manual = c.loot_storage_manual ? 1 : 0;
    c.escape_hp_pct = ClampI(c.escape_hp_pct, 0, 99);
    c.escape_mob = ClampI(c.escape_mob, 0, 20);
    if (c.hp_item < 0) c.hp_item = 0;
    if (c.sp_item < 0) c.sp_item = 0;
    if (c.hp2_item < 0) c.hp2_item = 0;
    c.op0_m = ClampI(c.op0_m, 0, 5); c.op0_k = ClampI(c.op0_k, 0, 65535); c.op0_v = ClampI(c.op0_v, 0, 999);
    c.op1_m = ClampI(c.op1_m, 0, 5); c.op1_k = ClampI(c.op1_k, 0, 65535); c.op1_v = ClampI(c.op1_v, 0, 999);
    c.op2_m = ClampI(c.op2_m, 0, 5); c.op2_k = ClampI(c.op2_k, 0, 65535); c.op2_v = ClampI(c.op2_v, 0, 999);
    c.op3_m = ClampI(c.op3_m, 0, 5); c.op3_k = ClampI(c.op3_k, 0, 65535); c.op3_v = ClampI(c.op3_v, 0, 999);
    c.op4_m = ClampI(c.op4_m, 0, 5); c.op4_k = ClampI(c.op4_k, 0, 65535); c.op4_v = ClampI(c.op4_v, 0, 999);
    c.op5_m = ClampI(c.op5_m, 0, 5); c.op5_k = ClampI(c.op5_k, 0, 65535); c.op5_v = ClampI(c.op5_v, 0, 999);
    c.op6_m = ClampI(c.op6_m, 0, 5); c.op6_k = ClampI(c.op6_k, 0, 65535); c.op6_v = ClampI(c.op6_v, 0, 999);
    c.auto_potion = ClampI(c.auto_potion, 0, 1);
    c.auto_assist = ClampI(c.auto_assist, 0, 1);
    c.flee_mvp = ClampI(c.flee_mvp, 0, 1);
    c.flee_mini = ClampI(c.flee_mini, 0, 1);
    c.skip_boss = ClampI(c.skip_boss, 0, 1);
}

// ---------------------------------------------------------------------------
// 道具名稱（相對 exe 目錄的 System\iteminfo_sak.lub / iteminfo.lub）
// ---------------------------------------------------------------------------
static std::string g_itemInfoData;
static bool g_itemInfoLoaded = false;
static std::unordered_map<unsigned int, std::wstring> g_itemNameCache;

static std::wstring GetClientItemName(unsigned int itemId) {
    if (itemId == 0) return L"";
    auto it = g_itemNameCache.find(itemId);
    if (it != g_itemNameCache.end()) return it->second;
    if (!g_itemInfoLoaded) {
        g_itemInfoLoaded = true;
        wchar_t exeDir[MAX_PATH] = { 0 };
        GetModuleFileNameW(NULL, exeDir, MAX_PATH);
        wchar_t* pSlash = wcsrchr(exeDir, L'\\');
        if (pSlash) *pSlash = L'\0';
        const wchar_t* names[] = { L"System\\iteminfo_sak.lub", L"System\\iteminfo.lub" };
        FILE* fp = NULL;
        for (const wchar_t* n : names) {
            wchar_t path[MAX_PATH];
            swprintf_s(path, L"%s\\%s", exeDir, n);
            if (_wfopen_s(&fp, path, L"rb") == 0 && fp) break;
            fp = NULL;
        }
        if (fp) {
            fseek(fp, 0, SEEK_END);
            long sz = ftell(fp);
            fseek(fp, 0, SEEK_SET);
            if (sz > 0 && sz < 40 * 1024 * 1024) {
                g_itemInfoData.resize(sz);
                if (fread(&g_itemInfoData[0], 1, sz, fp) != (size_t)sz) g_itemInfoData.clear();
            }
            fclose(fp);
        }
    }
    std::wstring result;
    if (!g_itemInfoData.empty()) {
        char pat[32];
        sprintf_s(pat, "[%u] =", itemId);
        size_t pos = g_itemInfoData.find(pat);
        if (pos == std::string::npos) { sprintf_s(pat, "[%u]=", itemId); pos = g_itemInfoData.find(pat); }
        if (pos != std::string::npos) {
            size_t nextPos = g_itemInfoData.find("\n[", pos + 1);
            if (nextPos == std::string::npos) nextPos = g_itemInfoData.find("\n\t[", pos + 1);
            if (nextPos == std::string::npos || nextPos > pos + 8192) nextPos = pos + 8192;
            if (nextPos > g_itemInfoData.size()) nextPos = g_itemInfoData.size();
            size_t keyPos = pos;
            while (keyPos != std::string::npos && keyPos < nextPos) {
                keyPos = g_itemInfoData.find("identifiedDisplayName", keyPos);
                if (keyPos == std::string::npos || keyPos >= nextPos) {
                    keyPos = std::string::npos;
                    break;
                }
                // 排除 "unidentifiedDisplayName"（前面若是 un 則跳過）
                if (keyPos >= 2 && g_itemInfoData[keyPos - 2] == 'u' && g_itemInfoData[keyPos - 1] == 'n') {
                    keyPos += 21; // strlen("identifiedDisplayName")
                    continue;
                }
                break;
            }
            if (keyPos != std::string::npos && keyPos < nextPos) {
                size_t q1 = g_itemInfoData.find('"', keyPos);
                size_t q2 = (q1 == std::string::npos) ? q1 : g_itemInfoData.find('"', q1 + 1);
                if (q1 != std::string::npos && q2 != std::string::npos && q2 <= nextPos) {
                    std::string raw = g_itemInfoData.substr(q1 + 1, q2 - q1 - 1);
                    wchar_t wBuf[128] = { 0 };
                    MultiByteToWideChar(950, 0, raw.c_str(), -1, wBuf, 127);
                    result = wBuf;
                }
            }
        }
    }
    g_itemNameCache[itemId] = result;
    return result;
}

static std::wstring GetFallbackItemName(unsigned int id) {
    switch (id) {
    case 39001: return L"無限紅色藥水";  case 39002: return L"無限赤色藥水";
    case 39003: return L"無限白色藥水";  case 39009: return L"無限藍色藥水";
    case 39012: return L"無限葡萄";      case 39486: return L"無限瑪絲黛拉果實";
    case 39489: return L"九轉還魂丹(小)"; case 39490: return L"九轉還魂丹(中)";
    case 39491: return L"九轉還魂丹(大)"; case 39492: return L"大還丹(小)";
    case 39493: return L"大還丹(中)";   case 39494: return L"大還丹(大)";
    case 12020: return L"暗水";
    case 12114: return L"火屬性肯";
    case 12115: return L"水屬性肯";
    case 12116: return L"地屬性肯";
    case 12117: return L"風屬性肯";
    case 12210: return L"掉寶率倍增糖";
    case 12412: return L"超黏掉寶率倍增糖";
    case 501: return L"紅色藥水";
    case 502: return L"橙色藥水";        case 503: return L"黃色藥水";
    case 504: return L"白色藥水";        case 505: return L"藍色藥水";
    case 509: return L"白色草藥";        case 511: return L"蘆薈汁";
    case 514: return L"葡萄";            case 517: return L"巨大包子";
    case 520: return L"濃縮紅色藥水";    case 526: return L"聖水";
    case 528: return L"蛋糕";            case 536: return L"美味橘子";
    case 546: return L"藍色纖細藥水";    case 547: return L"白色纖細藥水";
    case 579: return L"棒棒糖";          case 607: return L"天地樹果實";
    case 608: return L"天地樹芽";        case 609: return L"蜂膠";
    case 610: return L"天地樹葉子";      case 611: return L"蜂王乳";
    case 1750: return L"箭矢";          case 1751: return L"銀箭矢";
    case 1752: return L"火箭矢";        case 1753: return L"鋼鐵箭矢";
    case 1770: return L"鐵箭矢";
    case 13200: return L"子彈";         case 13201: return L"血色子彈";
    case 13202: return L"銀色子彈";     case 13250: return L"手榴彈";
    case 13251: return L"冰凍榴彈";     case 13252: return L"閃光榴彈";
    case 13253: return L"大地榴彈";     case 13254: return L"燃燒榴彈";
    case 13255: return L"冰火彈";       case 13256: return L"電磁彈";
    case 13257: return L"貫穿彈";       case 13258: return L"黑石彈";
    case 13259: return L"毒素彈";
    default: return L"";
    }
}

static bool IsInfinitePotion(unsigned int id) {
    return (id == 39001 || id == 39002 || id == 39003 || id == 39009 || id == 39012 || id == 39486);
}

static std::wstring ResolveChineseItemName(unsigned int id) {
    std::wstring name = GetClientItemName(id);
    if (name.empty()) name = GetFallbackItemName(id);
    if (name.empty()) {
        wchar_t tmp[32];
        swprintf_s(tmp, L"道具 ID:%u", id);
        name = tmp;
    }
    return name;
}

static const unsigned int kDefHp[] = { 39486, 39003, 39002, 39001, 504, 607, 608, 547, 503, 502, 501, 520, 511, 610 };
static const unsigned int kDefSp[] = { 39009, 39012, 505, 609, 611, 514, 526, 546 };

static void InitDefaultPotions() {
    g_hpPotions.clear();
    for (unsigned int id : kDefHp) g_hpPotions.push_back({ id, 0, ResolveChineseItemName(id) });
    g_spPotions.clear();
    for (unsigned int id : kDefSp) g_spPotions.push_back({ id, 0, ResolveChineseItemName(id) });
}

// 持有中的無限水 → 持有中的一般補品 → 常用預設（未持有）
static void MergePotionList(const std::vector<PotionItem>& rx, const unsigned int* defs, size_t defCount,
                            std::vector<PotionItem>& out, int& selected, bool isHp) {
    std::vector<PotionItem> merged;
    for (const auto& it : rx) if (it.amount > 0 && IsInfinitePotion(it.id)) merged.push_back(it);
    for (const auto& it : rx) if (it.amount > 0 && !IsInfinitePotion(it.id)) merged.push_back(it);
    for (size_t i = 0; i < defCount; ++i) {
        bool exists = false;
        for (const auto& m : merged) if (m.id == defs[i]) { exists = true; break; }
        if (!exists) merged.push_back({ defs[i], 0, ResolveChineseItemName(defs[i]) });
    }
    out = merged;
    // 目前選的補品身上沒有 → 只在面板上改選並標示未保存（按「保存並套用」才會送到伺服器）
    int cur = 0;
    for (const auto& it : out) if ((int)it.id == selected) { cur = it.amount; break; }
    if (cur == 0) {
        int best = 0;
        for (const auto& it : out) if (it.amount > 0 && IsInfinitePotion(it.id)) { best = (int)it.id; break; }
        if (!best) for (const auto& it : out) if (it.amount > 0) { best = (int)it.id; break; }
        if (best && best != selected) {
            selected = best;
            g_uiDirty = true;
            SetNotice(isHp ? L"身上沒有原 HP 補品，已改選（按保存套用）" : L"身上沒有原 SP 補品，已改選（按保存套用）");
        }
    }
}

// ---------------------------------------------------------------------------
// 不攔截網路：用 TCP 連線表判斷是否在地圖上，用 HTTP 讀伺服器寫好的狀態檔
// ---------------------------------------------------------------------------
static bool IsMapPort(unsigned short port) {
    for (unsigned short p : g_mapPorts) if (p == port) return true;
    return false;
}

// 本程序是否有 ESTABLISHED 的 TCP 連線連到 map 連接埠（只讀查詢，不攔截）
// connId：連線識別（本機埠＋遠端位址），換 map-server／重登時會變 → 視為新連線
// queryOk：API／緩衝區是否成功讀到表；失敗時不要當成「真的斷線」（否則會反覆 @autofarm ui）
static bool MapConnected(unsigned long long* connId = NULL, bool* queryOk = NULL) {
    if (queryOk) *queryOk = false;
    for (int attempt = 0; attempt < 2; ++attempt) {
        DWORD size = 0;
        DWORD err = GetExtendedTcpTable(NULL, &size, FALSE, AF_INET, TCP_TABLE_OWNER_PID_CONNECTIONS, 0);
        if (err != ERROR_INSUFFICIENT_BUFFER || size == 0) {
            if (attempt == 0) continue;
            return false;
        }
        std::vector<BYTE> buf(size + 4096);
        size = (DWORD)buf.size();
        err = GetExtendedTcpTable(buf.data(), &size, FALSE, AF_INET, TCP_TABLE_OWNER_PID_CONNECTIONS, 0);
        if (err == ERROR_INSUFFICIENT_BUFFER || err != NO_ERROR) {
            if (attempt == 0) continue;
            return false;
        }
        if (queryOk) *queryOk = true;
        const MIB_TCPTABLE_OWNER_PID* t = (const MIB_TCPTABLE_OWNER_PID*)buf.data();
        DWORD pid = GetCurrentProcessId();
        for (DWORD i = 0; i < t->dwNumEntries; ++i) {
            const MIB_TCPROW_OWNER_PID& r = t->table[i];
            if (r.dwOwningPid != pid || r.dwState != MIB_TCP_STATE_ESTAB) continue;
            unsigned short port = (unsigned short)(((r.dwRemotePort & 0xff) << 8) | ((r.dwRemotePort >> 8) & 0xff));
            if (IsMapPort(port)) {
                if (connId) *connId = ((unsigned long long)r.dwRemoteAddr << 32) ^ ((unsigned long long)port << 16) ^ (unsigned long long)(r.dwLocalPort & 0xffff);
                return true;
            }
        }
        return false;
    }
    return false;
}

static void MakeToken() {
    static const wchar_t hex[] = L"0123456789abcdef";
    for (int i = 0; i < 4; ++i) {
        unsigned int v = 0;
        if (rand_s(&v) != 0) v = GetTickCount() ^ (GetCurrentProcessId() << 16) ^ (unsigned int)(i * 2654435761u);
        for (int k = 0; k < 8; ++k) g_token[i * 8 + k] = hex[(v >> (k * 4)) & 0xf];
    }
    g_token[32] = 0;
    // md5(token)：與伺服器 pc_afui_enable 相同（小寫 hex），作為靜態狀態檔檔名
    g_tokenHash[0] = 0;
    HCRYPTPROV prov = 0;
    HCRYPTHASH h = 0;
    if (CryptAcquireContextW(&prov, NULL, NULL, PROV_RSA_FULL, CRYPT_VERIFYCONTEXT)) {
        if (CryptCreateHash(prov, CALG_MD5, 0, 0, &h)) {
            char a[33];
            for (int i = 0; i < 32; ++i) a[i] = (char)g_token[i];
            BYTE d[16];
            DWORD dl = sizeof(d);
            if (CryptHashData(h, (const BYTE*)a, 32, 0) && CryptGetHashParam(h, HP_HASHVAL, d, &dl, 0) && dl == 16) {
                for (int i = 0; i < 16; ++i) { g_tokenHash[i * 2] = hex[d[i] >> 4]; g_tokenHash[i * 2 + 1] = hex[d[i] & 15]; }
                g_tokenHash[32] = 0;
            }
            CryptDestroyHash(h);
        }
        CryptReleaseContext(prov, 0);
    }
}

// GET url：回傳 HTTP 狀態碼（0＝連線失敗），body 為內容。etag 非空時帶 If-None-Match（靜態檔沒變回 304，不傳內容）
static int HttpGet(HINTERNET hSession, const std::wstring& url, std::string& body, std::wstring* etag) {
    body.clear();
    URL_COMPONENTS uc = { sizeof(uc) };
    wchar_t host[256] = { 0 }, path[1024] = { 0 };
    uc.lpszHostName = host; uc.dwHostNameLength = 255;
    uc.lpszUrlPath = path;  uc.dwUrlPathLength = 1023;
    wchar_t extra[1024] = { 0 };
    uc.lpszExtraInfo = extra; uc.dwExtraInfoLength = 1023;
    if (!WinHttpCrackUrl(url.c_str(), 0, 0, &uc)) return 0;
    std::wstring obj = std::wstring(path) + extra;
    int status = 0;
    HINTERNET hConn = WinHttpConnect(hSession, host, uc.nPort, 0);
    if (!hConn) return 0;
    DWORD flags = WINHTTP_FLAG_REFRESH | (uc.nScheme == INTERNET_SCHEME_HTTPS ? WINHTTP_FLAG_SECURE : 0);
    HINTERNET hReq = WinHttpOpenRequest(hConn, L"GET", obj.c_str(), NULL, WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES, flags);
    std::wstring hdr;
    if (etag && !etag->empty()) hdr = L"If-None-Match: " + *etag + L"\r\n";
    if (hReq && WinHttpSendRequest(hReq, hdr.empty() ? WINHTTP_NO_ADDITIONAL_HEADERS : hdr.c_str(), hdr.empty() ? 0 : (DWORD)-1L, WINHTTP_NO_REQUEST_DATA, 0, 0, 0) &&
        WinHttpReceiveResponse(hReq, NULL)) {
        DWORD code = 0, len = sizeof(code);
        WinHttpQueryHeaders(hReq, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, WINHTTP_HEADER_NAME_BY_INDEX, &code, &len, WINHTTP_NO_HEADER_INDEX);
        status = (int)code;
        if (etag) {
            wchar_t et[128] = { 0 };
            DWORD el = sizeof(et);
            if (status == 200) {
                if (WinHttpQueryHeaders(hReq, WINHTTP_QUERY_ETAG, WINHTTP_HEADER_NAME_BY_INDEX, et, &el, WINHTTP_NO_HEADER_INDEX)) *etag = et;
                else etag->clear();
            }
        }
        for (;;) {
            DWORD avail = 0;
            if (!WinHttpQueryDataAvailable(hReq, &avail) || avail == 0) break;
            if (body.size() + avail > 16384) break; // 狀態檔很小；異常大就不讀
            size_t old = body.size();
            body.resize(old + avail);
            DWORD got = 0;
            if (!WinHttpReadData(hReq, &body[old], avail, &got)) { body.resize(old); break; }
            body.resize(old + got);
        }
    }
    if (hReq) WinHttpCloseHandle(hReq);
    WinHttpCloseHandle(hConn);
    return status;
}

// 把狀態檔內容拆行交給 UI 執行緒（只在內容有變時）
static void DeliverBody(const std::string& body) {
    std::vector<std::string> lines;
    size_t p = 0;
    while (p < body.size()) {
        size_t e = body.find('\n', p);
        if (e == std::string::npos) e = body.size();
        std::string l = body.substr(p, e - p);
        while (!l.empty() && (l.back() == '\r' || l.back() == ' ')) l.pop_back();
        if (!l.empty()) lines.push_back(l);
        p = e + 1;
    }
    for (const auto& l : lines) {
        if (l.rfind("S ", 0) == 0) {
            const char* b = strstr(l.c_str(), "busy=");
            if (b) InterlockedExchange(&g_srvBusy, atoi(b + 5) ? 1 : 0);
        }
    }
    EnterCriticalSection(&g_cs);
    for (const auto& l : lines) if (g_inbox.size() < 256) g_inbox.push_back(l);
    LeaveCriticalSection(&g_cs);
    HWND h = g_hBtnWnd;
    if (h) PostMessageW(h, WM_APP_SRVMSG, 0, 0);
}

static volatile LONG g_helloSent = 0; // 本次 map 連線已送過 @autofarm ui

// 輪詢執行緒（afparity 事件驅動）：
//  * map 連線每秒檢查（只讀本機 TCP 表，不連網路）；連線消失或換了一條（換 map-server／重登）→ 重新同步
//  * 只在「事件」時讀狀態檔：hello／任何指令送出後約 1 秒、送指令前狀態超過 3 秒沒更新、本機倒數到 0
//  * 沒事件時每 g_pollSec 秒（預設 60）保底讀一次，加 ±3 秒隨機，800 個客戶端不會同一秒一起打網站
//  * 讀取失敗 → 5 秒後重試，連續 3 次失敗才算斷線（重新 hello）；hello 後還沒讀到 → 每 2 秒試（最多 20 秒）
//  * 靜態檔路線預設關閉（static_base=none）；開啟時先讀 <static_base>/<md5(token)>.txt，失敗再讀 s.php
static unsigned int PollJitterMs() {
    unsigned int v = 0;
    if (rand_s(&v) != 0) v = GetTickCount() * 2654435761u;
    return v % 6001; // 0~6000 → -3~+3 秒
}
static void RequestPoll(DWORD delayMs) {
    g_fastPollAt = GetTickCount() + delayMs;
    if (g_fastPollAt == 0) g_fastPollAt = 1;
    SetEvent(g_pollEvent);
}
static DWORD WINAPI PollWorker(LPVOID) {
    HINTERNET hSession = WinHttpOpen(L"FreeRO_UI/2.2", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY, WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (hSession) WinHttpSetTimeouts(hSession, 3000, 3000, 3000, 3000);
    std::string last;
    std::wstring etag;
    int fails = 0, staticFails = 0;
    DWORD staticOffUntil = 0;
    bool wasConnected = false;
    unsigned long long lastConn = 0;
    DWORD nextPoll = 0;
    int goneMisses = 0; // 連續「查表成功但找不到 map 連線」次數；防 TCP 表瞬間漏列導致刷 @autofarm ui
    const int kGoneConfirm = 8; // ~8 秒才認定真的斷線（日誌曾見 1～13 秒假 gone）
    for (;;) {
        DWORD now = GetTickCount();
        DWORD wait = 1000;
        if (g_helloSent && nextPoll && (LONG)(nextPoll - now) > 0 && nextPoll - now < wait) wait = nextPoll - now;
        DWORD fast = g_fastPollAt;
        if (fast && (LONG)(fast - now) > 0 && fast - now < wait) wait = fast - now;
        if (fast && (LONG)(fast - now) <= 0) wait = 0;
        WaitForSingleObject(g_pollEvent, wait);
        now = GetTickCount();
        unsigned long long connId = 0;
        bool queryOk = false;
        bool conn = MapConnected(&connId, &queryOk);
        // API／緩衝失敗：維持上一狀態，不當 gone（否則會重置 hello → 自動重送 ui token）
        if (!queryOk) continue;
        if (conn) {
            goneMisses = 0;
        } else if (wasConnected) {
            if (++goneMisses < kGoneConfirm) continue;
        }
        bool changed = conn && wasConnected && connId != lastConn;
        if (!conn || changed) {
            if (wasConnected) {
                Log(changed ? "map connection changed" : "map connection gone");
                g_mapSinceTick = 0;
                InterlockedExchange(&g_helloOk, 0);
                InterlockedExchange(&g_helloSent, 0);
                InterlockedExchange(&g_srvBusy, 0);
                EnterCriticalSection(&g_cs);
                bool hadCmd = !g_cmdQ.empty();
                g_cmdQ.clear();
                LeaveCriticalSection(&g_cs);
                if (hadCmd) PostNoticeFromWorker(L"地圖連線變動，指令已取消，請再按一次");
                last.clear();
                etag.clear();
                fails = 0;
                nextPoll = 0;
                g_fastPollAt = 0;
                goneMisses = 0;
                HWND h = g_hBtnWnd;
                if (h) PostMessageW(h, WM_APP_NETRESET, 0, 0);
            }
            wasConnected = false;
            if (!conn) continue;
        }
        if (!wasConnected) {
            wasConnected = true;
            lastConn = connId;
            goneMisses = 0;
            g_mapSinceTick = GetTickCount();
            InterlockedIncrement(&g_mapSession);
            Log("map connection seen");
        }
        if (!g_helloSent || !hSession) continue;
        fast = g_fastPollAt;
        bool due = (nextPoll == 0 || (LONG)(now - nextPoll) >= 0) || (fast && (LONG)(now - fast) >= 0);
        if (!due) continue;
        g_fastPollAt = 0;

        std::string body;
        int code = 0;
        bool ok = false, unchanged = false;
        bool useStatic = !g_staticBase.empty() && g_tokenHash[0] && (staticOffUntil == 0 || (LONG)(now - staticOffUntil) >= 0);
        if (useStatic) {
            code = HttpGet(hSession, g_staticBase + L"/" + g_tokenHash + L".txt", body, &etag);
            if (code == 304) { ok = true; unchanged = true; staticFails = 0; }
            else if (code == 200 && body.rfind("S ", 0) == 0) staticFails = 0;
        }
        if (!ok && !(code == 200 && body.rfind("S ", 0) == 0)) {
            int scode = HttpGet(hSession, g_httpBase + L"/s.php?t=" + g_token, body, NULL);
            if (useStatic && scode == 200 && body.rfind("S ", 0) == 0 && ++staticFails >= 3) {
                staticOffUntil = GetTickCount() + 600000;
                staticFails = 0;
                etag.clear();
                Log("static status file not served (http %d); using s.php for 10 min", code);
            }
            code = scode;
        }
        if (!ok && code == 200 && body.rfind("S ", 0) == 0) ok = true;
        now = GetTickCount();
        if (ok) {
            fails = 0;
            g_lastPollOk = now;
            if (!g_helloOk) { InterlockedExchange(&g_helloOk, 1); Log("status file ok"); }
            if (!unchanged && body != last) { last = body; DeliverBody(body); }
            nextPoll = now + (DWORD)g_pollSec * 1000 - 3000 + PollJitterMs();
        } else {
            ++fails;
            if (fails == 1 || fails % 10 == 0) Log("poll http %d", code);
            if (g_helloOk) {
                if (fails >= 3) { // 連續 3 次讀不到（換角、ui off、伺服器重開）→ 重新 hello
                    InterlockedExchange(&g_helloOk, 0);
                    InterlockedExchange(&g_helloSent, 0);
                    last.clear();
                    etag.clear();
                    nextPoll = 0;
                    Log("status file lost; re-sync");
                } else {
                    nextPoll = now + 5000;
                }
            } else {
                // hello 後還沒讀到：每 2 秒再試，送出後 20 秒內；之後等 CmdWorker 重送 hello（會再觸發）
                nextPoll = (now - g_lastCmdSent < 20000) ? now + 2000 : now + (DWORD)g_pollSec * 1000;
            }
        }
    }
}

// ---------------------------------------------------------------------------
// 指令佇列：UI 執行緒只排隊，工作執行緒在安全時機送出（UI 執行緒不 Sleep、不 AttachThreadInput）
// ---------------------------------------------------------------------------
static bool InGame() {
    DWORD since = g_mapSinceTick;
    return since != 0 && (GetTickCount() - since) >= 1500;
}

// 距離玩家最後一次真實「鍵盤」輸入的毫秒數
static volatile DWORD g_lastKeyTick = 0;
// sendfix 2026-10-19：遠端／串流工具、手把對應軟體、中文輸入法常讓某些虛擬鍵（左右 Shift/Ctrl/Alt、
// VK_PROCESSKEY、VK_PACKET…）一直回報「按住」，IdleMs 永遠 < 300 → 懸浮窗指令永遠送不出（點掛機沒反應）。
// 修法：排除這些鍵；任何鍵連續按住超過 1.5 秒視為卡鍵，放開前不再算「正在打字」。
static bool IsIgnoredWatchKey(int vk) {
    if (vk == VK_LBUTTON || vk == VK_RBUTTON || vk == VK_MBUTTON || vk == VK_XBUTTON1 || vk == VK_XBUTTON2) return true;
    if (vk == VK_SHIFT || vk == VK_CONTROL || vk == VK_MENU || vk == VK_CAPITAL) return true;
    if (vk >= VK_LSHIFT && vk <= VK_RMENU) return true;            // 0xA0~0xA5 左右修飾鍵
    if (vk == VK_LWIN || vk == VK_RWIN || vk == VK_APPS) return true;
    if (vk == VK_NUMLOCK || vk == VK_SCROLL) return true;
    if (vk == VK_PROCESSKEY || vk == VK_PACKET) return true;       // 輸入法／注入字元
    if (vk >= 0x15 && vk <= 0x1A) return true;                     // IME 切換鍵
    return false;
}
// chatmode 2026-10-19：客戶端選項「ChangeChatMode=1」（Enter 開／關聊天輸入）時，DLL 送完第一句後輸入框維持開啟，
// 下一句開頭的 Enter 反而把空輸入框關掉 → 字元丟失、伺服器收不到（只有 hello 那一句會到）。
// g_chatOpenKnown=1：上一句由 DLL 送出、之後玩家沒按過 Enter／Esc → 輸入框確定是開的。
static volatile LONG g_chatOpenKnown = 0;
static LONG g_chatStateSession = -1;
static DWORD WINAPI KeyWatchWorker(LPVOID) {
    static DWORD downSince[256] = { 0 };
    static bool prevEnter = false, prevEsc = false;
    for (;;) {
        bool any = false;
        DWORD nowK = GetTickCount();
        // 玩家自己按 Enter／Esc → 聊天輸入框狀態未知（DLL 用 PostMessage 送的不會改 GetAsyncKeyState）
        bool curEnter = (GetAsyncKeyState(VK_RETURN) & 0x8000) != 0;
        bool curEsc = (GetAsyncKeyState(VK_ESCAPE) & 0x8000) != 0;
        if ((curEnter && !prevEnter) || (curEsc && !prevEsc)) InterlockedExchange(&g_chatOpenKnown, 0);
        prevEnter = curEnter; prevEsc = curEsc;
        for (int vk = 0x08; vk <= 0xFE; ++vk) {
            if (IsIgnoredWatchKey(vk)) { downSince[vk] = 0; continue; }
            if (!(GetAsyncKeyState(vk) & 0x8000)) { downSince[vk] = 0; continue; }
            if (downSince[vk] == 0) downSince[vk] = nowK ? nowK : 1;
            if (nowK - downSince[vk] > 1500) continue;                // 卡鍵：忽略
            any = true;
        }
        if (any) g_lastKeyTick = GetTickCount();
        Sleep(30);
    }
    return 0;
}
static DWORD IdleMs() {
    DWORD t = g_lastKeyTick;
    if (t == 0) return 0xFFFFFFFF;
    return GetTickCount() - t;
}

static void EnqueueCmd(const std::wstring& text, bool needHello = true) {
    EnterCriticalSection(&g_cs);
    bool dup = false;
    for (const auto& c : g_cmdQ) if (c.text == text) { dup = true; break; }
    if (!dup && g_cmdQ.size() < 32) g_cmdQ.push_back({ text, needHello, GetTickCount() });
    LeaveCriticalSection(&g_cs);
    SetEvent(g_cmdEvent);
}

static bool HasPendingCmd() {
    EnterCriticalSection(&g_cs);
    bool r = !g_cmdQ.empty();
    LeaveCriticalSection(&g_cs);
    return r;
}

static const wchar_t* CmdBlockReason(bool needHello) {
    if (!g_hGameWnd || !IsWindow(g_hGameWnd)) return L"找不到遊戲視窗";
    if (!InGame()) return L"尚未進入遊戲地圖";
    if (IsIconic(g_hGameWnd)) return L"遊戲視窗最小化中";
    if (needHello && !g_helloOk) return L"尚未與伺服器同步";
    if (g_srvBusy) return L"NPC 對話或輸入框開啟中";
    // 降低閒置判定為 300ms（避免干擾玩家正常點擊按鈕）
    if (IdleMs() < 300) return L"偵測到正在打字";
    return NULL;
}

static unsigned int g_antiSpam = 0;
// 客戶端 savedata\OptionInfo.lua 的 ChangeChatMode（0＝輸入框常駐；1＝Enter 開／關）。
// FreeRO_UI.ini [Advanced] chat_mode=0/1 可強制；-1（預設）自動讀檔。
static int ReadChangeChatMode() {
    int ov = GetPrivateProfileIntW(L"Advanced", L"chat_mode", -1, g_iniPath);
    if (ov == 0 || ov == 1) return ov;
    wchar_t path[MAX_PATH];
    DWORD n = GetModuleFileNameW(NULL, path, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return 0;
    wchar_t* sl = wcsrchr(path, L'\\');
    if (!sl) return 0;
    *(sl + 1) = 0;
    if (wcscat_s(path, L"savedata\\OptionInfo.lua") != 0) return 0;
    FILE* fp = NULL;
    if (_wfopen_s(&fp, path, L"rb") != 0 || !fp) return 0;
    char line[256];
    int mode = 0;
    while (fgets(line, sizeof(line), fp)) {
        const char* k = strstr(line, "\"ChangeChatMode\"");
        if (!k) continue;
        const char* eq = strchr(k, '=');
        if (eq) mode = atoi(eq + 1) ? 1 : 0;
        break;
    }
    fclose(fp);
    return mode;
}
static void PostEnterKey(HWND h) {
    PostMessageW(h, WM_KEYDOWN, VK_RETURN, 0x001C0001);
    PostMessageW(h, WM_KEYUP, VK_RETURN, 0xC01C0001);
}
static void PostTextChars(HWND h, const std::wstring& t) {
    for (wchar_t ch : t) PostMessageW(h, WM_CHAR, (WPARAM)ch, 1);
}
static std::wstring NextAntiSpamText(const std::wstring& cmd) {
    // RO 客戶端同一句話不能連送三次：輪流加 0~2 個尾端空白（伺服器忽略；log 裡空白數不同是這個原因）
    std::wstring text = cmd;
    text.append(g_antiSpam++ % 3, L' ');
    return text;
}
static void SendChatCommandNow(HWND hTarget, const std::wstring& cmd) {
    const int mode = ReadChangeChatMode();
    if (g_chatStateSession != g_mapSession) { g_chatStateSession = g_mapSession; InterlockedExchange(&g_chatOpenKnown, 0); }
    std::wstring text = NextAntiSpamText(cmd);
    const char* how;
    if (mode == 0) {
        // 輸入框常駐：Enter（空輸入無作用）→ 打字 → Enter 送出（v166～v170 原行為，主機端驗證可用）
        PostEnterKey(hTarget); Sleep(35);
        PostTextChars(hTarget, text); Sleep(35);
        PostEnterKey(hTarget);
        how = "std";
    } else if (g_chatOpenKnown) {
        // Enter 開關模式且輸入框確定開著：不要先按 Enter（會把它關掉），直接打字＋Enter
        PostTextChars(hTarget, text); Sleep(35);
        PostEnterKey(hTarget);
        how = "open";
    } else {
        // 狀態未知：打字＋Enter，再打字＋Enter。
        // 原本開著 → 送出兩次（指令皆可重複執行，第二次通常被冷卻或回「已在執行中」）；
        // 原本關著 → 第一段字元被忽略、Enter 打開輸入框，第二段送出。兩種情況至少送達一次。
        PostTextChars(hTarget, text); Sleep(35);
        PostEnterKey(hTarget); Sleep(150);
        std::wstring text2 = NextAntiSpamText(cmd);
        PostTextChars(hTarget, text2); Sleep(35);
        PostEnterKey(hTarget);
        how = "dual";
    }
    if (mode == 1) InterlockedExchange(&g_chatOpenKnown, 1); // 送出後輸入框維持開啟
    Log("TX[%s m%d] %s", how, mode, cmd.rfind(L"@autofarm ui ", 0) == 0 ? "@autofarm ui <token>" : WToUtf8(text).c_str());
}

static DWORD WINAPI CmdWorker(LPVOID) {
    DWORD lastHelloTry = 0;
    int helloTries = 0;
    LONG helloSession = -1;
    bool wasOk = false;
    for (;;) {
        WaitForSingleObject(g_cmdEvent, 100);
        if (!g_hGameWnd || !IsWindow(g_hGameWnd)) continue;
        DWORD now = GetTickCount();

        // 自動同步：進地圖 1.5 秒且非打字狀態立即送出 @autofarm ui <token>
        if (g_helloOk) wasOk = true;
        if (g_autoHello && InGame() && !g_helloOk) {
            if (helloSession != g_mapSession || wasOk) { helloSession = g_mapSession; wasOk = false; helloTries = 0; lastHelloTry = 0; }
            DWORD since = g_mapSinceTick;
            if (helloTries < 5 && since && now - since >= 1500 && IdleMs() >= 300 &&
                (lastHelloTry == 0 || now - lastHelloTry >= 4000) && !HasPendingCmd()) {
                lastHelloTry = now;
                ++helloTries;
                EnqueueCmd(std::wstring(L"@autofarm ui ") + g_token, false);
            }
        }

        PendingCmd cmd;
        bool have = false;
        EnterCriticalSection(&g_cs);
        if (!g_cmdQ.empty()) { cmd = g_cmdQ.front(); have = true; }
        LeaveCriticalSection(&g_cs);
        if (!have) continue;

        const wchar_t* reason = CmdBlockReason(cmd.needHello);
        if (cmd.needHello && g_helloOk && GetTickCount() - g_lastPollOk > 3000 && g_srvBusy) {
            DWORD req = GetTickCount();
            RequestPoll(0);
            while (GetTickCount() - req < 1500 && (LONG)(g_lastPollOk - req) < 0 && g_helloOk) Sleep(50);
            reason = CmdBlockReason(cmd.needHello);
        }
        if (reason) {
            if (!cmd.noticed && GetTickCount() - cmd.enqueued > 2000) {
                EnterCriticalSection(&g_cs);
                if (!g_cmdQ.empty() && g_cmdQ.front().text == cmd.text) g_cmdQ.front().noticed = true;
                LeaveCriticalSection(&g_cs);
                wchar_t wmsg[128];
                swprintf_s(wmsg, L"指令等待中：%s", reason);
                PostNoticeFromWorker(wmsg);
                Log("cmd blocked: %s (idle=%lu busy=%ld hello=%ld ingame=%d)", WToUtf8(reason).c_str(),
                    (unsigned long)IdleMs(), (long)g_srvBusy, (long)g_helloOk, InGame() ? 1 : 0);
            }
            // 拾取／mset 相關多等一會兒（打字／busy 常卡 >10 秒，過早丟棄會「設 N 次才記住」）
            const bool lootish = cmd.text.find(L"loot") != std::wstring::npos || cmd.text.find(L"mset") != std::wstring::npos;
            const DWORD dropMs = lootish ? 25000u : 10000u;
            if (GetTickCount() - cmd.enqueued > dropMs) {
                EnterCriticalSection(&g_cs);
                if (!g_cmdQ.empty() && g_cmdQ.front().text == cmd.text) g_cmdQ.pop_front();
                LeaveCriticalSection(&g_cs);
                wchar_t msg[128];
                swprintf_s(msg, L"指令未送出：%s", reason);
                PostNoticeFromWorker(msg);
                Log("drop cmd: %s", WToUtf8(reason).c_str());
            }
            continue;
        }
        EnterCriticalSection(&g_cs);
        if (!g_cmdQ.empty() && g_cmdQ.front().text == cmd.text) g_cmdQ.pop_front();
        LeaveCriticalSection(&g_cs);
        SendChatCommandNow(g_hGameWnd, cmd.text);
        if (cmd.text.rfind(L"@autofarm ui ", 0) == 0) InterlockedExchange(&g_helloSent, 1);
        g_lastCmdSent = GetTickCount();
        Sleep(600); // afparity：伺服器設定指令冷卻 0.5 秒，連續送多句時不會被擋
        // 指令送出約 1 秒後（含上面 0.6 秒）讀一次狀態檔；後面還有排隊的指令就延後，整批送完只讀一次
        RequestPoll(HasPendingCmd() ? 1500 : 400);
    }
    return 0;
}


// ---------------------------------------------------------------------------
// 伺服器訊息（UI 執行緒）
// ---------------------------------------------------------------------------
static bool ParseKV(const std::string& body, const char* key, int& out) {
    std::string k = std::string(" ") + key + "=";
    std::string b = " " + body;
    size_t p = b.find(k);
    if (p == std::string::npos) return false;
    out = atoi(b.c_str() + p + k.size());
    return true;
}

// ---- afparity：隨身管家同步資料（伺服器狀態檔 SUP/ATK/ITM/SN/LF/LO/LS/AL/KB..KE/MB..ME/I/V）----
struct SupSlot { int id, lv, sp; };
struct AtkSlot { int id, lv, delay, sp, mob; };
struct SupEdit { bool active; SupSlot v; DWORD tick; };
struct AtkEdit { bool active; AtkSlot v; DWORD tick; };
static SupSlot g_sup[10] = {};
static AtkSlot g_atk[6] = {};
static SupEdit g_supEdit[10] = {};
static AtkEdit g_atkEdit[6] = {};
static int g_itm[10] = {};
static std::unordered_map<int, std::wstring> g_skillNames;
struct LearnedSkill { int id, lv, cat; std::wstring name; };
static std::vector<LearnedSkill> g_learned, g_learnedRx;
static bool g_skillsLoaded = false;
static DWORD g_skillsReqTick = 0;
struct MobEnt { int id; std::wstring name; };
struct MobList { int on, vip; std::vector<MobEnt> ents; };
static MobList g_lists[3] = { { 0, 0, {} }, { 0, 1, {} }, { 0, 1, {} } };
static int g_listSel = 0;
static std::vector<MobEnt> g_mapMobs, g_mapMobsRx;
static bool g_mobsLoaded = false;
static DWORD g_mobsReqTick = 0;
static int g_lootRate = 0, g_lootType = 0;
static std::vector<unsigned int> g_lootIds;
static std::vector<unsigned int> g_lootPendingAdd; // 已樂觀新增、尚未被 AL 確認
static std::vector<unsigned int> g_lootPendingRem; // 已樂觀移除、尚未被 AL 確認
static std::vector<unsigned int> g_lootBlIds;
static std::vector<unsigned int> g_lootBlPendingAdd;
static std::vector<unsigned int> g_lootBlPendingRem;
static int g_lootRateEdit = -1;
static DWORD g_lootRateEditTick = 0;
static void SendNowOrNotice(const std::wstring& cmd, const wchar_t* notice); // 下方定義

static bool HasCustomLootUi() {
    if (!g_lootIds.empty() || !g_lootPendingAdd.empty()) return true;
    if (!g_lootBlIds.empty() || !g_lootBlPendingAdd.empty()) return true;
    if (g_lootType != 0) return true;
    if (g_lootRateEdit > 0 || g_lootRate > 0) return true;
    if (g_srvCfgValid && g_srvCfg.autoloot_mode < 0) return true;
    return false;
}

static void LootPendingErase(std::vector<unsigned int>& v, unsigned int id) {
    v.erase(std::remove(v.begin(), v.end(), id), v.end());
}

static void MergeListFromServer(const std::vector<unsigned int>& srvIds, std::vector<unsigned int>& dst,
                                std::vector<unsigned int>& pendingAdd, std::vector<unsigned int>& pendingRem) {
    for (unsigned int id : srvIds) LootPendingErase(pendingAdd, id);
    std::vector<unsigned int> stillRem;
    for (unsigned int id : pendingRem) {
        if (std::find(srvIds.begin(), srvIds.end(), id) != srvIds.end())
            stillRem.push_back(id);
    }
    pendingRem.swap(stillRem);
    dst = srvIds;
    for (unsigned int id : pendingRem) LootPendingErase(dst, id);
    for (unsigned int id : pendingAdd) {
        if (std::find(dst.begin(), dst.end(), id) == dst.end())
            dst.push_back(id);
    }
}

static bool AddLootIdLocal(unsigned int id, const wchar_t* notice) {
    if (id == 0) { SetNotice(L"請輸入有效的道具編號"); return false; }
    if (g_lootIds.size() >= 40) { SetNotice(L"白名單最多 40 個"); return false; }
    if (std::find(g_lootIds.begin(), g_lootIds.end(), id) != g_lootIds.end()) {
        SetNotice(L"此道具已在白名單中");
        return false;
    }
    // 若在黑名單中則同步移出本地黑名單
    LootPendingErase(g_lootBlPendingAdd, id);
    LootPendingErase(g_lootBlIds, id);
    LootPendingErase(g_lootPendingRem, id);
    g_lootPendingAdd.push_back(id);
    g_lootIds.push_back(id);
    g_cfg.autoloot_mode = -1;
    g_userChoseAlMode = false;
    wchar_t c[64];
    swprintf_s(c, L"@autofarm loot id +%u", id);
    SendNowOrNotice(c, notice ? notice : L"新增白名單必撿道具中…");
    return true;
}

static bool AddBlacklistIdLocal(unsigned int id, const wchar_t* notice) {
    if (id == 0) { SetNotice(L"請輸入有效的道具編號"); return false; }
    if (g_lootBlIds.size() >= 30) { SetNotice(L"黑名單最多 30 個"); return false; }
    if (std::find(g_lootBlIds.begin(), g_lootBlIds.end(), id) != g_lootBlIds.end()) {
        SetNotice(L"此道具已在黑名單中");
        return false;
    }
    // 若在白名單中則同步移出本地白名單
    LootPendingErase(g_lootPendingAdd, id);
    LootPendingErase(g_lootIds, id);
    LootPendingErase(g_lootBlPendingRem, id);
    g_lootBlPendingAdd.push_back(id);
    g_lootBlIds.push_back(id);
    wchar_t c[64];
    swprintf_s(c, L"@autofarm loot bl +%u", id);
    SendNowOrNotice(c, notice ? notice : L"新增黑名單排除道具中…");
    return true;
}
static std::vector<unsigned int> g_invIds, g_assistCand, g_invRx, g_candRx;
struct ArrowCfg { int id, th, qty; };
static ArrowCfg g_cfgArrow = { 0, 100, 500 }, g_arrowEdit = { 0, 100, 500 };
static bool g_arrowEditActive = false;
static DWORD g_arrowEditTick = 0;
static int g_assistOn = 0;

// 伺服器名稱以 hex 傳送：先試 UTF-8（自創技能名），不合法再當 CP950（資料庫／魔物名）
static std::wstring DecodeHexName(const char* p, const char* end) {
    std::string raw;
    auto hv = [](char c) -> int { return (c >= '0' && c <= '9') ? c - '0' : (c >= 'a' && c <= 'f') ? c - 'a' + 10 : (c >= 'A' && c <= 'F') ? c - 'A' + 10 : -1; };
    while (p + 1 < end) {
        int a = hv(p[0]), b = hv(p[1]);
        if (a < 0 || b < 0) break;
        raw.push_back((char)(a * 16 + b));
        p += 2;
    }
    if (raw.empty() || raw == "-") return L"";
    wchar_t w[128] = { 0 };
    for (int cut = 0; cut <= 3 && (int)raw.size() > cut; ++cut) { // 名稱可能在 UTF-8 字中間被截斷
        int n = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, raw.data(), (int)raw.size() - cut, w, 127);
        if (n > 0) { w[n] = 0; return w; }
    }
    int n = MultiByteToWideChar(950, 0, raw.data(), (int)raw.size(), w, 127);
    if (n > 0) w[n] = 0;
    return w;
}

// 逐一處理 " a:b:c..." 形式的欄位
template <typename F> static void ForEachTok(const std::string& m, size_t start, F fn) {
    const char* p = m.c_str() + start;
    while (*p) {
        while (*p == ' ') ++p;
        if (!*p) break;
        const char* e = strchr(p, ' ');
        if (!e) e = p + strlen(p);
        fn(p, e);
        p = e;
    }
}
static const char* NthField(const char* p, const char* e, int n) { // 第 n 個 ':' 之後
    for (int i = 0; i < n && p < e; ++p) if (*p == ':') ++i;
    return p;
}

static bool HandleParityMsg(const std::string& m) {
    if (m.rfind("SUP", 0) == 0) {
        ForEachTok(m, 3, [](const char* p, const char* e) {
            int s = 0, id = 0, lv = 0, sp = 0;
            if (sscanf_s(p, "%d:%d:%d:%d", &s, &id, &lv, &sp) == 4 && s >= 1 && s <= 10) {
                g_sup[s - 1] = { id, lv, sp };
                SupEdit& ed = g_supEdit[s - 1];
                if (ed.active && ed.v.id == id && ed.v.lv == lv && ed.v.sp == sp) ed.active = false;
            }
            (void)e;
        });
        return true;
    }
    if (m.rfind("ATK", 0) == 0) {
        ForEachTok(m, 3, [](const char* p, const char* e) {
            int s = 0, id = 0, lv = 0, dl = 0, sp = 0, mob = 0;
            int n = sscanf_s(p, "%d:%d:%d:%d:%d:%d", &s, &id, &lv, &dl, &sp, &mob);
            if (n >= 5 && s >= 1 && s <= 6) {
                g_atk[s - 1] = { id, lv, dl, sp, mob };
                AtkEdit& ed = g_atkEdit[s - 1];
                if (ed.active && ed.v.id == id && ed.v.lv == lv && ed.v.delay == dl && ed.v.sp == sp && ed.v.mob == mob) ed.active = false;
            }
            (void)e;
        });
        return true;
    }
    if (m.rfind("ITM", 0) == 0) {
        ForEachTok(m, 3, [](const char* p, const char* e) {
            int s = 0, id = 0;
            if (sscanf_s(p, "%d:%d", &s, &id) == 2 && s >= 1 && s <= 10) g_itm[s - 1] = id;
            (void)e;
        });
        return true;
    }
    if (m == "SN" || m.rfind("SN ", 0) == 0) {
        ForEachTok(m, 2, [](const char* p, const char* e) {
            int id = atoi(p);
            if (id > 0) g_skillNames[id] = DecodeHexName(NthField(p, e, 1), e);
        });
        return true;
    }
    if (m.rfind("LF ", 0) == 0 || m.rfind("LO ", 0) == 0 || m.rfind("LS ", 0) == 0) {
        MobList& l = g_lists[m[1] == 'F' ? 0 : (m[1] == 'O' ? 1 : 2)];
        l.ents.clear();
        ForEachTok(m, 3, [&l](const char* p, const char* e) {
            if (strncmp(p, "on=", 3) == 0) l.on = atoi(p + 3);
            else if (strncmp(p, "vip=", 4) == 0) l.vip = atoi(p + 4) != 0 ? 1 : 0;
            else { int id = atoi(p); if (id > 0) l.ents.push_back({ id, DecodeHexName(NthField(p, e, 1), e) }); }
        });
        return true;
    }
    if (m.rfind("AL ", 0) == 0) {
        int v;
        if (ParseKV(m.substr(3), "rate", v)) { g_lootRate = v; if (g_lootRateEdit == v) g_lootRateEdit = -1; }
        if (ParseKV(m.substr(3), "type", v)) g_lootType = v;
        auto parseCsv = [&](const char* key, std::vector<unsigned int>& outVec) {
            size_t ip = m.find(key);
            if (ip == std::string::npos) return;
            const char* p = m.c_str() + ip + strlen(key);
            while (*p && *p != ' ') {
                unsigned int id = (unsigned int)strtoul(p, NULL, 10);
                if (id) outVec.push_back(id);
                const char* c = strchr(p, ',');
                if (!c) break;
                p = c + 1;
            }
        };
        std::vector<unsigned int> srvIds, srvBlIds;
        parseCsv("ids=", srvIds);
        parseCsv("bl=", srvBlIds);
        MergeListFromServer(srvIds, g_lootIds, g_lootPendingAdd, g_lootPendingRem);
        MergeListFromServer(srvBlIds, g_lootBlIds, g_lootBlPendingAdd, g_lootBlPendingRem);
        if (HasCustomLootUi() && g_srvCfg.autoloot_mode != 5 && g_cfg.autoloot_mode != 5) {
            g_srvCfg.autoloot_mode = -1;
            if (!g_userChoseAlMode) g_cfg.autoloot_mode = -1;
        }
        return true;
    }
    if (m == "KB") { g_learnedRx.clear(); return true; }
    if (m.rfind("K ", 0) == 0) {
        ForEachTok(m, 2, [](const char* p, const char* e) {
            int id = 0, lv = 0, cat = 0;
            if (sscanf_s(p, "%d:%d:%d", &id, &lv, &cat) == 3 && id > 0) {
                std::wstring n = DecodeHexName(NthField(p, e, 3), e);
                g_learnedRx.push_back({ id, lv, cat, n });
                if (!n.empty()) g_skillNames[id] = n;
            }
        });
        return true;
    }
    if (m == "KE") { g_learned = g_learnedRx; g_skillsLoaded = true; return true; }
    if (m == "MB") { g_mapMobsRx.clear(); return true; }
    if (m.rfind("M ", 0) == 0) {
        ForEachTok(m, 2, [](const char* p, const char* e) {
            int id = atoi(p);
            if (id > 0) g_mapMobsRx.push_back({ id, DecodeHexName(NthField(p, e, 1), e) });
        });
        return true;
    }
    if (m == "ME") { g_mapMobs = g_mapMobsRx; g_mobsLoaded = true; return true; }
    if (m == "I" || m.rfind("I ", 0) == 0 || m == "V" || m.rfind("V ", 0) == 0) {
        std::vector<unsigned int>& dst = (m[0] == 'I') ? g_candRx : g_invRx;
        dst.clear();
        ForEachTok(m, 1, [&dst](const char* p, const char* e) { unsigned int id = (unsigned int)strtoul(p, NULL, 10); if (id) dst.push_back(id); (void)e; });
        if (m[0] == 'I') g_assistCand = g_candRx; else g_invIds = g_invRx;
        return true;
    }
    return false;
}

static void HandleSrvMsg(const std::string& m) {
    if (HandleParityMsg(m)) return;
    if (m.rfind("S ", 0) == 0) {
        std::string body = m.substr(2);
        int v;
        if (ParseKV(body, "run", v)) g_bAutofarmOn = (v != 0);
        if (ParseKV(body, "rem", v)) g_remainSeconds = v;
        if (ParseKV(body, "vip", v)) g_vipLevel = v != 0 ? 1 : 0;
        if (ParseKV(body, "wt", v)) g_weightPct = ClampI(v, 0, 100);
        if (ParseKV(body, "ap", v)) g_playerAp = v;
        if (ParseKV(body, "map", v)) g_mapMode = v;
        if (ParseKV(body, "warn", v)) g_warnMask = v;
    } else if (m.rfind("C ", 0) == 0) {
        AutofarmConfig c = g_srvCfg;
        std::string body = m.substr(2);
        int v;
        for (const auto& f : kCfgFields) {
            if (!ParseKV(body, f.key, v)) continue;
            c.*(f.ptr) = v;
        }
        for (int p = 0; p < 7; ++p) {
            char key[8];
            snprintf(key, sizeof(key), "op%d=", p);
            const char* pos = strstr(body.c_str(), key);
            if (pos && (pos == body.c_str() || *(pos - 1) == ' ')) {
                int pm = 0, pk = 0, pv = 0;
                if (sscanf_s(pos + strlen(key), "%d,%d,%d", &pm, &pk, &pv) == 3) {
                    GetPartMin(c, p) = pm;
                    GetPartMask(c, p) = pk;
                    GetPartVal(c, p) = pv;
                }
            }
        }
        if (ParseKV(body, "aw", v)) g_cfgArrow.id = v;
        if (ParseKV(body, "at", v)) g_cfgArrow.th = v > 0 ? v : 100;
        if (ParseKV(body, "aq", v)) g_cfgArrow.qty = v > 0 ? v : 500;
        if (ParseKV(body, "as", v)) g_assistOn = v;
        if (ParseKV(body, "pf", v)) g_curProfile = ClampI(v, 0, 3);
        if (ParseKV(body, "pfm", v)) g_profileMask = ClampI(v, 0, 7);
        if (g_arrowEditActive && g_arrowEdit.id == g_cfgArrow.id && (g_arrowEdit.id == 0 || (g_arrowEdit.th == g_cfgArrow.th && g_arrowEdit.qty == g_cfgArrow.qty))) g_arrowEditActive = false;
        ClampConfig(c);
        g_srvCfg = c;
        g_srvCfgValid = true;
        if (g_applyPending) {
            DWORD now = GetTickCount();
            bool match = true;
            for (const auto& f : kCfgFields) {
                if (g_cfg.*(f.ptr) != c.*(f.ptr)) { match = false; break; }
            }
            if (match) {
                for (int p = 0; p < 7; ++p) {
                    if (GetPartMin(g_cfg, p) != GetPartMin(c, p) || GetPartMask(g_cfg, p) != GetPartMask(c, p) || GetPartVal(g_cfg, p) != GetPartVal(c, p)) {
                        match = false; break;
                    }
                }
            }
            if (match || now - g_applyPendingTick > 15000) {
                g_applyPending = false;
                g_uiDirty = false;
                g_autoApplyTick = 0;
                g_userChoseAlMode = false;
                g_cfg = c;
                if (HasCustomLootUi() && g_cfg.autoloot_mode >= 0 && g_cfg.autoloot_mode != 5) g_cfg.autoloot_mode = -1;
                SaveConfig();
            }
        } else if (!g_uiDirty) {
            g_cfg = c;
            if (HasCustomLootUi() && !g_userChoseAlMode && g_cfg.autoloot_mode >= 0 && g_cfg.autoloot_mode != 5) g_cfg.autoloot_mode = -1;
            SaveConfig();
        } else if (HasCustomLootUi() && !g_userChoseAlMode && g_cfg.autoloot_mode != 5) {
            g_cfg.autoloot_mode = -1;
        }
    } else if (m == "PB") {
        g_candRx.clear();
        g_invRx.clear();
        g_rxHp.clear();
        g_rxSp.clear();
    } else if (m.rfind("H ", 0) == 0 || m.rfind("X ", 0) == 0) {
        std::vector<PotionItem>& dst = (m[0] == 'H') ? g_rxHp : g_rxSp;
        const char* p = m.c_str() + 2;
        while (*p) {
            unsigned int id = 0; int amt = 0;
            if (sscanf_s(p, "%u:%d", &id, &amt) == 2 && id) dst.push_back({ id, amt, ResolveChineseItemName(id) });
            const char* sp = strchr(p, ' ');
            if (!sp) break;
            p = sp + 1;
        }
    } else if (m == "PE") {
        MergePotionList(g_rxHp, kDefHp, _countof(kDefHp), g_hpPotions, g_cfg.hp_item, true);
        MergePotionList(g_rxSp, kDefSp, _countof(kDefSp), g_spPotions, g_cfg.sp_item, false);
    }
}

static void DrainInbox() {
    std::deque<std::string> local;
    EnterCriticalSection(&g_cs);
    local.swap(g_inbox);
    LeaveCriticalSection(&g_cs);
    for (const auto& m : local) HandleSrvMsg(m);
    if (!local.empty()) {
        if (g_hBtnWnd) InvalidateRect(g_hBtnWnd, NULL, FALSE);
        if (g_hSettingsWnd && IsWindowVisible(g_hSettingsWnd)) InvalidateRect(g_hSettingsWnd, NULL, FALSE);
    }
}

static DWORD g_lastScanTick = 0;
static void RequestScan() {
    DWORD now = GetTickCount();
    if (g_lastScanTick && now - g_lastScanTick < 2100) return; // 與伺服器 2 秒冷卻一致
    g_lastScanTick = now;
    EnqueueCmd(L"@autofarm scan");
}

// 「保存並套用」：只送與伺服器不同的項目，合併為 @autofarm mset（每句 ≤ 60 字元）
static void ApplySettings(bool silent = false) {
    // 自訂清單還在、又沒明確選預設／只撿篩選 → 強制 al=-1，避免 INI／dirty 殘留 0~4 被送出去洗清單
    if (HasCustomLootUi() && !g_userChoseAlMode && g_cfg.autoloot_mode != 5) g_cfg.autoloot_mode = -1;
    ClampConfig(g_cfg);
    SaveConfig();
    std::vector<std::wstring> tokens;
    for (const auto& f : kCfgFields) {
        int v = g_cfg.*(f.ptr);
        if (strcmp(f.key, "al") == 0) {
            if (v < 0) continue;
            if (!g_userChoseAlMode && HasCustomLootUi()) continue;
        }
        if (g_srvCfgValid && g_srvCfg.*(f.ptr) == v) continue;
        wchar_t t[32];
        swprintf_s(t, L"%S=%d", f.key, v);
        tokens.push_back(t);
    }
    if (tokens.empty()) {
        g_uiDirty = false;
        g_autoApplyTick = 0;
        g_applyPending = false;
        if (!silent) SetNotice(L"設定已是最新狀態");
        return;
    }
    const std::wstring prefix = L"@autofarm mset";
    std::wstring line = prefix;
    int cmds = 0;
    for (const auto& t : tokens) {
        if (line != prefix && line.size() + 1 + t.size() > 60) { EnqueueCmd(line); ++cmds; line = prefix; }
        line += L" " + t;
    }
    if (line != prefix) { EnqueueCmd(line); ++cmds; }
    g_applyPending = true;
    g_applyPendingTick = GetTickCount();
    g_autoApplyTick = 0;
    wchar_t msg[96];
    swprintf_s(msg, silent ? L"已自動儲存並同步（%d 項）" : L"套用 %d 項變更中（%d 句指令）", silent ? (int)tokens.size() : (int)tokens.size(), cmds);
    SetNotice(msg);
}

// ---------------------------------------------------------------------------
// 顯示輔助
// ---------------------------------------------------------------------------
static std::wstring GetPotionDisplayName(bool isHp, unsigned int id) {
    if (id == 0) return L"未指定";
    const auto& list = isHp ? g_hpPotions : g_spPotions;
    wchar_t buf[160];
    for (const auto& item : list) {
        if (item.id != id) continue;
        if (IsInfinitePotion(id)) swprintf_s(buf, item.amount > 0 ? L"★ [無限] %s" : L"★ [無限] %s (未持有)", item.name.c_str());
        else if (item.amount > 0) swprintf_s(buf, L"%s (x%d)", item.name.c_str(), item.amount);
        else swprintf_s(buf, L"%s (0)", item.name.c_str());
        return buf;
    }
    std::wstring n = ResolveChineseItemName(id);
    swprintf_s(buf, IsInfinitePotion(id) ? L"★ [無限] %s" : L"%s", n.c_str());
    return buf;
}

// ---------------------------------------------------------------------------
// 5 分頁整合 + 統一自動儲存 (0.8 秒防抖) + 即時指令
// ---------------------------------------------------------------------------
#define LBL_L 20
#define CTL_L 280
#define CTL_R 525
#define EDIT_DEBOUNCE_MS 700

static std::vector<DropdownOption> GetCurrentDropdownOptions();

static void SendNowOrNotice(const std::wstring& cmd, const wchar_t* notice) {
    EnqueueCmd(cmd);
    if (notice) SetNotice(notice);
}

// 簡易「輸入編號」對話框（不依賴 .rc）；回傳 0＝取消／無效
static unsigned int PromptNumericId(const wchar_t* title, const wchar_t* label) {
    HWND owner = g_hSettingsWnd ? g_hSettingsWnd : g_hGameWnd;
    RECT pr = { 0, 0, 320, 140 };
    AdjustWindowRectEx(&pr, WS_CAPTION | WS_SYSMENU | WS_POPUP, FALSE, WS_EX_DLGMODALFRAME | WS_EX_TOPMOST);
    int w = pr.right - pr.left, h = pr.bottom - pr.top;
    int sx = 200, sy = 200;
    if (owner) {
        RECT r; GetWindowRect(owner, &r);
        sx = r.left + ((r.right - r.left) - w) / 2;
        sy = r.top + ((r.bottom - r.top) - h) / 2;
    }
    HWND hDlg = CreateWindowExW(WS_EX_DLGMODALFRAME | WS_EX_TOPMOST, L"#32770", title,
        WS_CAPTION | WS_SYSMENU | WS_POPUP | WS_VISIBLE, sx, sy, w, h, owner, NULL, g_hInstance, NULL);
    if (!hDlg) { SetNotice(L"無法開啟編號輸入框"); return 0; }
    CreateWindowExW(0, L"STATIC", label, WS_CHILD | WS_VISIBLE,
        16, 16, 240, 20, hDlg, NULL, g_hInstance, NULL);
    HWND hEdit = CreateWindowExW(WS_EX_CLIENTEDGE, L"EDIT", L"",
        WS_CHILD | WS_VISIBLE | WS_TABSTOP | ES_NUMBER | ES_AUTOHSCROLL,
        16, 40, 270, 24, hDlg, (HMENU)1001, g_hInstance, NULL);
    CreateWindowExW(0, L"BUTTON", L"確定", WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_DEFPUSHBUTTON,
        70, 78, 80, 28, hDlg, (HMENU)IDOK, g_hInstance, NULL);
    CreateWindowExW(0, L"BUTTON", L"取消", WS_CHILD | WS_VISIBLE | WS_TABSTOP,
        170, 78, 80, 28, hDlg, (HMENU)IDCANCEL, g_hInstance, NULL);
    HFONT f = g_fLabel ? g_fLabel : (HFONT)GetStockObject(DEFAULT_GUI_FONT);
    EnumChildWindows(hDlg, [](HWND c, LPARAM lf) -> BOOL {
        SendMessageW(c, WM_SETFONT, (WPARAM)lf, TRUE); return TRUE;
    }, (LPARAM)f);
    SetFocus(hEdit);
    if (owner) EnableWindow(owner, FALSE);
    struct PromptDlgState {
        HWND hEdit;
        unsigned int result;
        bool running;
        WNDPROC origProc;
    } state = { hEdit, 0, true, nullptr };
    SetWindowLongPtrW(hDlg, GWLP_USERDATA, (LONG_PTR)&state);
    state.origProc = (WNDPROC)SetWindowLongPtrW(hDlg, GWLP_WNDPROC, (LONG_PTR)(WNDPROC)[](HWND hw, UINT msg, WPARAM wp, LPARAM lp) -> LRESULT {
        auto* st = (PromptDlgState*)GetWindowLongPtrW(hw, GWLP_USERDATA);
        if (st) {
            if (msg == WM_COMMAND) {
                if (LOWORD(wp) == IDOK) {
                    wchar_t buf[32] = {};
                    GetWindowTextW(st->hEdit, buf, 32);
                    st->result = (unsigned int)_wtoi(buf);
                    st->running = false;
                    return 0;
                }
                if (LOWORD(wp) == IDCANCEL) {
                    st->running = false;
                    return 0;
                }
            }
            if (msg == WM_CLOSE) {
                st->running = false;
                return 0;
            }
            if (st->origProc)
                return CallWindowProcW(st->origProc, hw, msg, wp, lp);
        }
        return DefDlgProcW(hw, msg, wp, lp);
    });
    MSG msg = {};
    while (state.running && GetMessageW(&msg, NULL, 0, 0) > 0) {
        if (msg.message == WM_KEYDOWN && msg.wParam == VK_ESCAPE) { state.running = false; break; }
        if (msg.message == WM_KEYDOWN && msg.wParam == VK_RETURN) {
            wchar_t buf[32] = {};
            GetWindowTextW(hEdit, buf, 32);
            state.result = (unsigned int)_wtoi(buf);
            state.running = false;
            break;
        }
        if (!IsDialogMessageW(hDlg, &msg)) {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
    }
    if (state.origProc)
        SetWindowLongPtrW(hDlg, GWLP_WNDPROC, (LONG_PTR)state.origProc);
    unsigned int result = state.result;
    if (owner) EnableWindow(owner, TRUE);
    DestroyWindow(hDlg);
    if (owner) { EnableWindow(owner, TRUE); SetActiveWindow(owner); }
    return result;
}
static unsigned int PromptItemId() { return PromptNumericId(L"輸入道具編號", L"道具 ID（數字）："); }
static unsigned int PromptMobId() { return PromptNumericId(L"輸入魔物編號", L"魔物 ID（數字）："); }

// 延遲合併送出（同一 key 只保留最後一次）
struct DebouncedCmd { std::string key; std::wstring cmd; DWORD tick; };
static std::vector<DebouncedCmd> g_debounce;
static void Debounce(const std::string& key, const std::wstring& cmd) {
    for (auto& d : g_debounce) if (d.key == key) { d.cmd = cmd; d.tick = GetTickCount(); return; }
    g_debounce.push_back({ key, cmd, GetTickCount() });
}
static void FlushDebounce(bool all) {
    DWORD now = GetTickCount();
    for (size_t i = 0; i < g_debounce.size();) {
        if (all || now - g_debounce[i].tick >= EDIT_DEBOUNCE_MS) { EnqueueCmd(g_debounce[i].cmd); g_debounce.erase(g_debounce.begin() + i); }
        else ++i;
    }
}

static bool HitRow(int x, int y, int rowY) { return y >= rowY && y <= rowY + 32 && x >= CTL_L && x <= CTL_R; }
static bool HitRect(int x, int y, const RECT& r) { return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom; }
static bool HitMinus(int x, int y, int rowY) { return y >= rowY && y <= rowY + 32 && x >= CTL_L && x <= CTL_L + 38; }
static bool HitPlus(int x, int y, int rowY) { return y >= rowY && y <= rowY + 32 && x >= CTL_R - 38 && x <= CTL_R; }

static std::wstring SkillName(int id) {
    if (id <= 0) return L"";
    auto it = g_skillNames.find(id);
    if (it != g_skillNames.end() && !it->second.empty()) return it->second;
    wchar_t b[32];
    swprintf_s(b, L"技能#%d", id);
    return b;
}
static std::wstring MobName(int id) {
    for (const auto& l : g_lists) for (const auto& e : l.ents) if (e.id == id && !e.name.empty()) return e.name;
    for (const auto& m : g_mapMobs) if (m.id == id && !m.name.empty()) return m.name;
    wchar_t b[32];
    swprintf_s(b, L"魔物#%d", id);
    return b;
}

static const unsigned int kArrowIds[] = {
    1750, 1751, 1752, 1753, 1754, 1755, 1756, 1757, 1762, 1765, 1770, 1773, 1774,
    13200, 13201, 13202, 13215, 13216, 13217, 13218, 13219, 13220, 13221, 13222, 13228, 13229, 13230, 13231, 13232,
    13250, 13251, 13252, 13253, 13254, 13255, 13256, 13257, 13258, 13259, 13294,
    18000, 18001, 18002, 18003, 18004
};
static const struct { int type; const wchar_t* name; int bit; } kLootTypes[] = {
    { 0, L"恢復品", 1 }, { 2, L"消耗品/碎片", 4 }, { 3, L"其他", 8 }, { 4, L"防具", 16 },
    { 5, L"武器", 32 }, { 6, L"卡片", 64 }, { 10, L"彈藥", 1024 }, { 12, L"影子裝備", 4096 },
};
struct Tab2Layout {
    int wlHeaderY, wlGridY, wlRows, wlBtnsY;
    int blHeaderY, blGridY, blRows, blBtnsY;
    int totalH;
};
static Tab2Layout CalcTab2Layout() {
    Tab2Layout L;
    int wlCount = (int)g_lootIds.size();
    L.wlRows = (wlCount > 0) ? ((wlCount + 1) / 2) : 1;
    if (L.wlRows < 2) L.wlRows = 2;
    L.wlHeaderY = 420;
    L.wlGridY = 446;
    L.wlBtnsY = L.wlGridY + L.wlRows * 30 + 6;
    int blCount = (int)g_lootBlIds.size();
    L.blRows = (blCount > 0) ? ((blCount + 1) / 2) : 1;
    L.blHeaderY = L.wlBtnsY + 42;
    L.blGridY = L.blHeaderY + 26;
    L.blBtnsY = L.blGridY + L.blRows * 30 + 6;
    L.totalH = L.blBtnsY + 58;
    return L;
}
struct Tab3Layout {
    int listHeaderY, listGridY, rows, btns1Y, btns2Y, helpY, totalH;
};
static Tab3Layout CalcTab3Layout() {
    Tab3Layout L;
    L.listHeaderY = 246;
    L.listGridY = 272;
    int n = (int)g_lists[g_listSel].ents.size();
    L.rows = (n > 0) ? ((n + 1) / 2) : 2;
    if (L.rows < 2) L.rows = 2;
    if (L.rows > 10) L.rows = 10;
    L.btns1Y = L.listGridY + L.rows * 30 + 8;
    L.btns2Y = L.btns1Y + 40;
    L.helpY = L.btns2Y + 38;
    L.totalH = L.helpY + 34;
    return L;
}

// 顯示用：有待送／剛送出的本地修改就顯示本地值
static SupSlot ShownSup(int i) { return g_supEdit[i].active ? g_supEdit[i].v : g_sup[i]; }
static AtkSlot ShownAtk(int i) { return g_atkEdit[i].active ? g_atkEdit[i].v : g_atk[i]; }
static void ExpireEdits() {
    DWORD now = GetTickCount();
    for (int i = 0; i < 10; ++i) if (g_supEdit[i].active && now - g_supEdit[i].tick > 5000) g_supEdit[i].active = false;
    for (int i = 0; i < 6; ++i) if (g_atkEdit[i].active && now - g_atkEdit[i].tick > 5000) g_atkEdit[i].active = false;
    if (g_lootRateEdit >= 0 && now - g_lootRateEditTick > 5000) g_lootRateEdit = -1;
    if (g_arrowEditActive && now - g_arrowEditTick > 5000) g_arrowEditActive = false;
}

static void EditSup(int i, const SupSlot& v) {
    g_supEdit[i].active = true; g_supEdit[i].v = v; g_supEdit[i].tick = GetTickCount();
    wchar_t c[96];
    swprintf_s(c, L"@autofarm sup %d %d %d %d", i + 1, v.id, v.lv, v.sp);
    char k[16]; sprintf_s(k, "sup%d", i);
    Debounce(k, c);
}
static void EditAtk(int i, const AtkSlot& v) {
    g_atkEdit[i].active = true; g_atkEdit[i].v = v; g_atkEdit[i].tick = GetTickCount();
    wchar_t c[96];
    swprintf_s(c, L"@autofarm atk %d %d %d %d %d %d", i + 1, v.id, v.lv, v.delay, v.sp, v.mob);
    char k[16]; sprintf_s(k, "atk%d", i);
    Debounce(k, c);
}
static void SwapAtkSlots(int a, int b) {
    if (a < 0 || a >= 6 || b < 0 || b >= 6 || a == b) return;
    AtkSlot va = ShownAtk(a), vb = ShownAtk(b);
    g_atk[a] = vb; g_atk[b] = va;
    g_atkEdit[a].active = true; g_atkEdit[a].v = vb; g_atkEdit[a].tick = GetTickCount();
    g_atkEdit[b].active = true; g_atkEdit[b].v = va; g_atkEdit[b].tick = GetTickCount();
    wchar_t c[64];
    swprintf_s(c, L"@autofarm atk swap %d %d", a + 1, b + 1);
    SendNowOrNotice(c, L"調整攻擊技能順序中…");
}
static void EditArrow() {
    g_arrowEditActive = true; g_arrowEditTick = GetTickCount();
    wchar_t c[96];
    if (g_arrowEdit.id == 0) swprintf_s(c, L"@autofarm mset aw=0");
    else swprintf_s(c, L"@autofarm mset aw=%d at=%d aq=%d", g_arrowEdit.id, g_arrowEdit.th, g_arrowEdit.qty);
    Debounce("arrow", c);
}

static void RequestSkills(bool force) {
    DWORD now = GetTickCount();
    if (!force && g_skillsLoaded && now - g_skillsReqTick < 60000) return;
    if (g_skillsReqTick && now - g_skillsReqTick < 3100) return;
    g_skillsReqTick = now;
    EnqueueCmd(L"@autofarm skills");
}
static void RequestMobs(bool force) {
    DWORD now = GetTickCount();
    if (!force && g_mobsLoaded && now - g_mobsReqTick < 15000) return;
    if (g_mobsReqTick && now - g_mobsReqTick < 3100) return;
    g_mobsReqTick = now;
    EnqueueCmd(L"@autofarm mobs");
}

static std::vector<DropdownOption> GetCurrentDropdownOptions() {
    std::vector<DropdownOption> opts;
    if (g_openDropdown == 1 || g_openDropdown == 2 || g_openDropdown == 16) {
        bool isHp = (g_openDropdown == 1 || g_openDropdown == 16);
        const auto& list = isHp ? g_hpPotions : g_spPotions;
        unsigned int curId = (unsigned int)(g_openDropdown == 1 ? g_cfg.hp_item : (g_openDropdown == 16 ? g_cfg.hp2_item : g_cfg.sp_item));
        if (g_openDropdown == 16) opts.push_back({ 0, L"不使用緊急 HP 補品", curId == 0 });
        bool found = (curId == 0);
        for (const auto& item : list) if (item.id == curId) found = true;
        if (!found && curId > 0) opts.push_back({ curId, GetPotionDisplayName(isHp, curId), true });
        for (const auto& item : list) {
            wchar_t text[160];
            if (IsInfinitePotion(item.id)) swprintf_s(text, item.amount > 0 ? L"★ [無限] %s  [已持有]" : L"★ [無限] %s  (未持有)", item.name.c_str());
            else if (item.amount > 0) swprintf_s(text, L"%s  [持有:%d]", item.name.c_str(), item.amount);
            else swprintf_s(text, L"%s  (0)", item.name.c_str());
            opts.push_back({ item.id, text, item.id == curId });
        }
    } else if (g_openDropdown == 5) {
        const wchar_t* lootItems[] = {
            L"全部拾取 (100%，不看詞條)", L"僅卡片 (0重量純淨衝等)", L"裝備與卡片 (附魔不合格不撿)",
            L"衝等推薦 (卡片+附魔特赦)", L"關閉拾取 (不看篩選/不特赦)", L"只撿篩選 (附魔特赦+自訂清單)" };
        for (unsigned int i = 0; i < 6; ++i) opts.push_back({ i, lootItems[i], (int)i == g_cfg.autoloot_mode });
    } else if (g_openDropdown == 8) { // 白名單：從背包新增
        for (unsigned int id : g_invIds) {
            if (std::find(g_lootIds.begin(), g_lootIds.end(), id) != g_lootIds.end()) continue;
            wchar_t text[160];
            swprintf_s(text, L"%s (%u)", ResolveChineseItemName(id).c_str(), id);
            opts.push_back({ id, text, false });
        }
    } else if (g_openDropdown == 15) { // 黑名單：從背包新增
        for (unsigned int id : g_invIds) {
            if (std::find(g_lootBlIds.begin(), g_lootBlIds.end(), id) != g_lootBlIds.end()) continue;
            wchar_t text[160];
            swprintf_s(text, L"%s (%u)", ResolveChineseItemName(id).c_str(), id);
            opts.push_back({ id, text, false });
        }
    } else if (g_openDropdown == 9 || g_openDropdown == 10) { // 輔助／攻擊技能
        int cat = (g_openDropdown == 9) ? 1 : 2;
        for (const auto& k : g_learned) {
            if (k.cat != cat) continue;
            bool used = false;
            for (int i = 0; i < 10; ++i) if (ShownSup(i).id == k.id) used = true;
            for (int i = 0; i < 6; ++i) if (ShownAtk(i).id == k.id) used = true;
            if (used) continue;
            wchar_t text[160];
            swprintf_s(text, L"%s Lv.%d", k.name.empty() ? SkillName(k.id).c_str() : k.name.c_str(), k.lv);
            opts.push_back({ (unsigned int)k.id, text, false });
        }
    } else if (g_openDropdown == 11) { // 輔助道具候選 (10格)
        for (unsigned int id : g_assistCand) {
            bool used = false;
            for (int i = 0; i < 10; ++i) if ((unsigned int)g_itm[i] == id) used = true;
            if (used) continue;
            wchar_t text[160];
            swprintf_s(text, L"%s (%u)", ResolveChineseItemName(id).c_str(), id);
            opts.push_back({ id, text, false });
        }
    } else if (g_openDropdown == 12) { // 彈藥 (含四轉箭矢/子彈/忍具/砲彈)
        int cur = g_arrowEditActive ? g_arrowEdit.id : g_cfgArrow.id;
        opts.push_back({ 0, L"關閉自動補彈藥", cur == 0 });
        for (unsigned int id : kArrowIds) opts.push_back({ id, ResolveChineseItemName(id), (int)id == cur });
    } else if (g_openDropdown == 13) { // 名單：本地圖魔物
        const auto& l = g_lists[g_listSel];
        for (const auto& m : g_mapMobs) {
            bool used = false;
            for (const auto& e : l.ents) if (e.id == m.id) used = true;
            if (used) continue;
            wchar_t text[160];
            swprintf_s(text, L"%s (%d)", m.name.c_str(), m.id);
            opts.push_back({ (unsigned int)m.id, text, false });
        }
    } else if (g_openDropdown == 14) { // 附魔最少條數
        const wchar_t* txt[] = { L"0 條 (不限)", L"最少 1 條符合分類的詞條", L"最少 2 條符合分類的詞條", L"最少 3 條符合分類的詞條", L"最少 4 條符合分類的詞條", L"最少 5 條符合分類的詞條" };
        for (unsigned int i = 0; i <= 5; ++i) {
            opts.push_back({ i, txt[i], (int)i == GetPartMin(g_cfg, g_optPartIdx) });
        }
    }
    return opts;
}

static void OpenDropdown(int id, int top, int left = CTL_L, int right = CTL_R) {
    if (g_openDropdown == id) { g_openDropdown = 0; return; }
    g_openDropdown = id;
    g_dropdownScroll = 0;
    g_dropdownHoverIdx = -1;
    int total = (int)GetCurrentDropdownOptions().size();
    if (total == 0) {
        g_openDropdown = 0;
        if (id == 9 || id == 10) { RequestSkills(true); SetNotice(g_skillsLoaded ? L"沒有可新增的技能" : L"讀取技能中，請稍候再點一次"); }
        else if (id == 13) { RequestMobs(true); SetNotice(g_mobsLoaded ? L"此地圖沒有可新增的魔物" : L"讀取地圖魔物中，請稍候再點一次"); }
        else if (id == 8 || id == 11) { RequestScan(); SetNotice(L"背包沒有可新增的道具（已重新讀取背包）"); }
        return;
    }
    int visible = total > 7 ? 7 : total;
    int h = visible * 28 + 4;
    if (top + h > SETTINGS_HEIGHT - 6) top = SETTINGS_HEIGHT - 6 - h;
    if (top < 86) top = 86;
    g_dropdownRect = { left, top, right, top + h };
}

// 遊戲主視窗：本程序中可見、非工具視窗、非本 DLL 視窗中面積最大者
struct FindCtx { HWND best; LONG bestArea; };
static BOOL CALLBACK EnumWindowsCallback(HWND hwnd, LPARAM lParam) {
    DWORD pid = 0;
    GetWindowThreadProcessId(hwnd, &pid);
    if (pid != GetCurrentProcessId() || !IsWindowVisible(hwnd)) return TRUE;
    if (GetWindowLongW(hwnd, GWL_EXSTYLE) & WS_EX_TOOLWINDOW) return TRUE;
    wchar_t cls[64] = { 0 };
    GetClassNameW(hwnd, cls, 64);
    if (wcsncmp(cls, L"FreeRO_", 7) == 0) return TRUE;
    RECT rc;
    GetWindowRect(hwnd, &rc);
    LONG area = (rc.right - rc.left) * (rc.bottom - rc.top);
    FindCtx* ctx = (FindCtx*)lParam;
    if (area > ctx->bestArea) { ctx->bestArea = area; ctx->best = hwnd; }
    return TRUE;
}

static HWND FindGameWindow() {
    FindCtx ctx = { NULL, 0 };
    EnumWindows(EnumWindowsCallback, (LPARAM)&ctx);
    return ctx.best;
}

static HFONT MakeFont(int h, int w) {
    return CreateFontW(h, 0, 0, 0, w, FALSE, FALSE, FALSE, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                       CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_DONTCARE, L"Microsoft JhengHei");
}

static void CreateFonts() {
    g_fTitle = MakeFont(20, FW_BOLD); g_fLabel = MakeFont(17, FW_BOLD); g_fVal = MakeFont(17, FW_BOLD);
    g_fBtn = MakeFont(18, FW_BOLD);   g_fScan = MakeFont(15, FW_BOLD);  g_fTime = MakeFont(16, FW_BOLD);
    g_fHint = MakeFont(13, FW_NORMAL);g_fDrop = MakeFont(16, FW_BOLD);  g_fMain = MakeFont(15, FW_BOLD);
    g_fSub = MakeFont(13, FW_BOLD);   g_fTab = MakeFont(15, FW_BOLD);
}

static void DeleteFonts() {
    HFONT* all[] = { &g_fTitle, &g_fLabel, &g_fVal, &g_fBtn, &g_fScan, &g_fTime, &g_fHint, &g_fDrop, &g_fMain, &g_fSub, &g_fTab };
    for (HFONT* f : all) if (*f) { DeleteObject(*f); *f = NULL; }
}

static int GetTabContentHeight(int tab, int subTab) {
    switch (tab) {
    case 0: return 1024;
    case 1: return 1170;
    case 2: return (subTab == 0) ? CalcTab2Layout().totalH : (600 + OptGridShift(g_optPartIdx));
    case 3: return CalcTab3Layout().totalH;
    case 4: return 530;
    default: return 440;
    }
}

static int GetMaxTabScroll() {
    int h = GetTabContentHeight(g_currentTab, g_lootSubTab);
    int vh = 522 - 86; // 436
    return (h > vh) ? (h - vh) : 0;
}

static bool NoticeActive() { return !g_notice.empty() && GetTickCount() - g_noticeTick < 8000; }

// ---------------------------------------------------------------------------
// 繪圖（字型由 CreateFonts 一次建立；每次 Paint 先記住原字型、結束前還原再刪 DC）
// ---------------------------------------------------------------------------
static void FormatRemain(wchar_t* buf, size_t cch, bool longForm, COLORREF& col) {
    if (g_remainSeconds == -2) {
        swprintf_s(buf, cch, longForm ? L"⏱ 今日剩餘掛機時數：%s" : L"⏱ %s", InGame() ? L"同步中..." : L"未進入遊戲");
        col = RGB(156, 163, 175);
    } else if (g_remainSeconds < 0) {
        swprintf_s(buf, cch, longForm ? L"⏱ 今日剩餘掛機時數：不限制 (VIP享有不限時掛機)" : L"⏱ 剩餘: 不限時");
        col = RGB(251, 191, 36);
    } else if (g_remainSeconds == 0) {
        swprintf_s(buf, cch, longForm ? L"⏱ 今日剩餘掛機時數：已用盡 (00:00:00)" : L"⏱ 時數已用盡");
        col = RGB(239, 68, 68);
    } else {
        int h = g_remainSeconds / 3600, m = (g_remainSeconds % 3600) / 60, s = g_remainSeconds % 60;
        swprintf_s(buf, cch, longForm ? L"⏱ 今日剩餘掛機時數：%02d:%02d:%02d" : L"⏱ %02d:%02d:%02d", h, m, s);
        col = RGB(56, 189, 248);
    }
}

static void FillSolid(HDC dc, const RECT& r, COLORREF c) {
    HBRUSH b = CreateSolidBrush(c);
    FillRect(dc, &r, b);
    DeleteObject(b);
}

static int LearnedLv(int id, int fallback) {
    for (const auto& k : g_learned) if (k.id == id) return k.lv;
    return fallback > 0 ? fallback : 10;
}

static void PaintSettings(HWND hwnd) {
    PAINTSTRUCT ps;
    HDC hdc = BeginPaint(hwnd, &ps);
    RECT rc;
    GetClientRect(hwnd, &rc);
    HDC memDC = CreateCompatibleDC(hdc);
    HBITMAP memBM = CreateCompatibleBitmap(hdc, rc.right, rc.bottom);
    HBITMAP oldBM = (HBITMAP)SelectObject(memDC, memBM);
    HFONT oldFont = (HFONT)SelectObject(memDC, g_fTitle);

    FillSolid(memDC, rc, RGB(24, 28, 36));
    RECT titleRc = { 0, 0, rc.right, 42 };
    FillSolid(memDC, titleRc, RGB(17, 24, 39));
    {
        HPEN pen = CreatePen(PS_SOLID, 1, RGB(55, 65, 81));
        HPEN op = (HPEN)SelectObject(memDC, pen);
        HBRUSH ob = (HBRUSH)SelectObject(memDC, GetStockObject(NULL_BRUSH));
        Rectangle(memDC, 0, 0, rc.right, rc.bottom);
        SelectObject(memDC, ob);
        SelectObject(memDC, op);
        DeleteObject(pen);
    }
    SetBkMode(memDC, TRANSPARENT);
    SetTextColor(memDC, RGB(243, 244, 246));
    RECT tTextRc = { 16, 0, rc.right - 160, 42 };
    DrawTextW(memDC, L"FreeRO 自動掛機詳細設置", -1, &tTextRc, DT_SINGLELINE | DT_VCENTER | DT_LEFT);

    RECT scanRc = { rc.right - 146, 6, rc.right - 46, 36 };
    FillSolid(memDC, scanRc, RGB(37, 99, 235));
    SetTextColor(memDC, RGB(255, 255, 255));
    SelectObject(memDC, g_fScan);
    DrawTextW(memDC, L"🔄 讀取背包", -1, &scanRc, DT_SINGLELINE | DT_VCENTER | DT_CENTER);

    RECT closeRc = { rc.right - 42, 0, rc.right, 42 };
    SelectObject(memDC, g_fTitle);
    SetTextColor(memDC, RGB(156, 163, 175));
    DrawTextW(memDC, L"✕", -1, &closeRc, DT_SINGLELINE | DT_VCENTER | DT_CENTER);

    // 5 分頁：戰鬥 / 補給 / 拾取 / 魔物 / 方案
    const wchar_t* tabNames[5] = { L"⚔️ 戰鬥", L"🧪 補給", L"🎒 拾取", L"🎯 魔物", L"⚙️ 方案" };
    SelectObject(memDC, g_fTab);
    for (int k = 0; k < kVisibleTabCount; ++k) {
        RECT t = { 12 + k * 108, 46, 12 + k * 108 + 104, 80 };
        FillSolid(memDC, t, g_currentTab == k ? RGB(31, 41, 55) : RGB(17, 24, 39));
        FrameRect(memDC, &t, (HBRUSH)GetStockObject(g_currentTab == k ? WHITE_BRUSH : GRAY_BRUSH));
        SetTextColor(memDC, g_currentTab == k ? RGB(52, 211, 153) : RGB(156, 163, 175));
        DrawTextW(memDC, tabNames[k], -1, &t, DT_SINGLELINE | DT_VCENTER | DT_CENTER);
    }

    {
        HPEN pen = CreatePen(PS_SOLID, 1, RGB(55, 65, 81));
        HPEN op = (HPEN)SelectObject(memDC, pen);
        MoveToEx(memDC, 0, 84, NULL);
        LineTo(memDC, rc.right, 84);
        SelectObject(memDC, op);
        DeleteObject(pen);
    }

    int maxScroll = GetMaxTabScroll();
    if (g_tabScrollY > maxScroll) g_tabScrollY = maxScroll;
    if (g_tabScrollY < 0) g_tabScrollY = 0;

    HRGN hClip = CreateRectRgn(0, 86, rc.right - 18, 522);
    SelectClipRgn(memDC, hClip);

    auto R = [&](RECT r) -> RECT {
        return { r.left, r.top - g_tabScrollY, r.right, r.bottom - g_tabScrollY };
    };
    auto Text = [&](RECT r, const wchar_t* s, HFONT f, COLORREF c, UINT fl) {
        SelectObject(memDC, f);
        SetTextColor(memDC, c);
        DrawTextW(memDC, s, -1, &r, fl | DT_SINGLELINE | DT_VCENTER | DT_END_ELLIPSIS);
    };
    auto Btn = [&](RECT r, const wchar_t* s, COLORREF bg, COLORREF fg) {
        FillSolid(memDC, r, bg);
        FrameRect(memDC, &r, (HBRUSH)GetStockObject(GRAY_BRUSH));
        Text(r, s, g_fScan, fg, DT_CENTER);
    };
    auto DrawNumRow = [&](int y, const wchar_t* label, const wchar_t* valText) {
        int ry = y - g_tabScrollY;
        Text({ LBL_L, ry, CTL_L - 8, ry + 32 }, label, g_fLabel, RGB(229, 231, 235), DT_LEFT);
        RECT bm = { CTL_L, ry + 1, CTL_L + 38, ry + 31 }, bp = { CTL_R - 38, ry + 1, CTL_R, ry + 31 }, vr = { CTL_L + 42, ry, CTL_R - 42, ry + 32 };
        FillSolid(memDC, bm, RGB(31, 41, 55));
        FillSolid(memDC, bp, RGB(31, 41, 55));
        FrameRect(memDC, &bm, (HBRUSH)GetStockObject(GRAY_BRUSH));
        FrameRect(memDC, &bp, (HBRUSH)GetStockObject(GRAY_BRUSH));
        Text(bm, L"-", g_fVal, RGB(209, 213, 219), DT_CENTER);
        Text(bp, L"+", g_fVal, RGB(209, 213, 219), DT_CENTER);
        Text(vr, valText, g_fVal, RGB(16, 185, 129), DT_CENTER);
    };
    auto DrawComboRow = [&](int y, const wchar_t* label, const wchar_t* comboText, COLORREF txtCol) {
        int ry = y - g_tabScrollY;
        Text({ LBL_L, ry, CTL_L - 8, ry + 32 }, label, g_fLabel, RGB(229, 231, 235), DT_LEFT);
        RECT cr = { CTL_L, ry + 1, CTL_R, ry + 31 };
        FillSolid(memDC, cr, RGB(31, 41, 55));
        FrameRect(memDC, &cr, (HBRUSH)GetStockObject(GRAY_BRUSH));
        Text({ cr.left + 8, cr.top, cr.right - 8, cr.bottom }, comboText, g_fVal, txtCol, DT_LEFT);
    };
    auto Small = [&](int x1, int y, int x2, int y2, const wchar_t* s) {
        int ry1 = y - g_tabScrollY, ry2 = y2 - g_tabScrollY;
        Btn({ x1, ry1, x2, ry2 }, s, RGB(31, 41, 55), RGB(209, 213, 219));
    };
    const COLORREF kGray = RGB(156, 163, 175), kWhite = RGB(229, 231, 235), kGreen = RGB(52, 211, 153);

    wchar_t sb[160];
    if (g_currentTab == 0) {
        // Tab 0: 戰鬥 (攻擊技能 6 招 + 輔助技能 10 格)
        swprintf_s(sb, L"攻擊技能 6 招（上方優先；AP 不足自動跳過；目前 AP: %d）", g_playerAp);
        Text(R({ LBL_L, 94, CTL_R, 116 }), sb, g_fHint, RGB(251, 191, 36), DT_LEFT);
        for (int i = 0; i < 6; ++i) {
            int y = 120 + i * 64;
            AtkSlot a = ShownAtk(i);
            FillSolid(memDC, R({ LBL_L, y, CTL_R, y + 58 }), RGB(28, 34, 46));
            if (a.id > 0) {
                swprintf_s(sb, L"%d. %s", i + 1, SkillName(a.id).c_str());
                Text(R({ LBL_L + 6, y + 2, 258, y + 26 }), sb, g_fScan, kWhite, DT_LEFT);
                if (i > 0) Small(262, y + 2, 288, y + 26, L"↑");
                if (i < 5) Small(290, y + 2, 316, y + 26, L"↓");
                Small(322, y + 2, 352, y + 26, L"-");
                swprintf_s(sb, L"Lv.%d", a.lv);
                Text(R({ 354, y + 2, 398, y + 26 }), sb, g_fScan, kGreen, DT_CENTER);
                Small(400, y + 2, 430, y + 26, L"+");
                Btn(R({ 440, y + 2, CTL_R - 2, y + 26 }), L"✕", RGB(31, 41, 55), RGB(248, 113, 113));

                Text(R({ 26, y + 30, 60, y + 54 }), L"暫停", g_fScan, kGray, DT_LEFT);
                Small(62, y + 30, 90, y + 54, L"-");
                swprintf_s(sb, L"%d秒", a.delay);
                Text(R({ 92, y + 30, 136, y + 54 }), sb, g_fScan, kGreen, DT_CENTER);
                Small(138, y + 30, 166, y + 54, L"+");

                Text(R({ 174, y + 30, 198, y + 54 }), L"SP", g_fScan, kGray, DT_LEFT);
                Small(200, y + 30, 228, y + 54, L"-");
                if (a.sp > 0) swprintf_s(sb, L"≥%d%%", a.sp); else wcscpy_s(sb, L"不限");
                Text(R({ 230, y + 30, 278, y + 54 }), sb, g_fScan, kGreen, DT_CENTER);
                Small(280, y + 30, 308, y + 54, L"+");

                Text(R({ 316, y + 30, 350, y + 54 }), L"怪數", g_fScan, kGray, DT_LEFT);
                Small(352, y + 30, 380, y + 54, L"-");
                if (a.mob >= 2) swprintf_s(sb, L"≥%d隻", a.mob); else wcscpy_s(sb, L"不限");
                Text(R({ 382, y + 30, 434, y + 54 }), sb, g_fScan, a.mob >= 2 ? RGB(96, 165, 250) : kGray, DT_CENTER);
                Small(436, y + 30, 464, y + 54, L"+");
            } else {
                swprintf_s(sb, L"%d. （空）", i + 1);
                Text(R({ LBL_L + 6, y + 2, 258, y + 26 }), sb, g_fScan, kGray, DT_LEFT);
            }
        }
        Btn(R({ LBL_L, 508, 220, 540 }), L"＋ 新增攻擊技能 ▾", RGB(30, 58, 138), kWhite);
        Btn(R({ 230, 508, 350, 540 }), L"全部清除", RGB(127, 29, 29), kWhite);
        Btn(R({ 360, 508, CTL_R, 540 }), L"🔄 讀取技能", RGB(31, 41, 55), kWhite);

        DrawComboRow(562, L"常駐輔助技能:", g_cfg.auto_assist ? L"✔ 開啟中（手動/掛機皆補Buff）" : L"✖ 關閉（僅關閉補Buff）", g_cfg.auto_assist ? kGreen : kGray);
        Text(R({ LBL_L, 602, CTL_R, 624 }), L"輔助技能 10 格（支援等級 Lv 調整與 SP 門檻）：", g_fHint, kGreen, DT_LEFT);
        for (int i = 0; i < 10; ++i) {
            int y = 630 + i * 34;
            SupSlot s = ShownSup(i);
            if (s.id > 0) {
                swprintf_s(sb, L"%d. %s", i + 1, SkillName(s.id).c_str());
                Text(R({ LBL_L, y, 218, y + 28 }), sb, g_fScan, kWhite, DT_LEFT);
                Small(222, y + 2, 248, y + 26, L"-");
                swprintf_s(sb, L"Lv.%d", s.lv);
                Text(R({ 250, y, 294, y + 28 }), sb, g_fScan, RGB(147, 197, 253), DT_CENTER);
                Small(296, y + 2, 322, y + 26, L"+");
                Small(330, y + 2, 356, y + 26, L"-");
                if (s.sp > 0) swprintf_s(sb, L"SP>%d%%", s.sp); else wcscpy_s(sb, L"不限SP");
                Text(R({ 358, y, 434, y + 28 }), sb, g_fScan, kGreen, DT_CENTER);
                Small(436, y + 2, 462, y + 26, L"+");
                Btn(R({ 470, y + 2, CTL_R, y + 26 }), L"✕", RGB(31, 41, 55), RGB(248, 113, 113));
            } else {
                swprintf_s(sb, L"%d. （空）", i + 1);
                Text(R({ LBL_L, y, 218, y + 28 }), sb, g_fScan, kGray, DT_LEFT);
            }
        }
        Btn(R({ LBL_L, 976, 340, 1008 }), L"＋ 新增輔助技能 ▾", RGB(30, 58, 138), kWhite);
        Btn(R({ 350, 976, CTL_R, 1008 }), L"🔄 重新讀取技能", RGB(31, 41, 55), kWhite);
    } else if (g_currentTab == 1) {
        // Tab 1: 補給 (常駐吃水 + 雙階HP/SP + 智能治癒 + 目標/移動/逃跑 + 10輔助道具 + 45彈藥)
        DrawComboRow(94, L"常駐自動吃水:", g_cfg.auto_potion ? L"✔ 開啟中（手動/掛機皆吃水）" : L"✖ 關閉（手動/掛機不吃水）", g_cfg.auto_potion ? kGreen : kGray);
        swprintf_s(sb, L"%d %%", g_cfg.hp_pct);       DrawNumRow(136, L"一般 HP 喝水:", sb);
        std::wstring hp = GetPotionDisplayName(true, g_cfg.hp_item) + L" ▾";
        DrawComboRow(176, L"一般 HP 補品:", hp.c_str(), kGreen);
        if (g_cfg.hp2_pct > 0) swprintf_s(sb, L"%d %%", g_cfg.hp2_pct); else wcscpy_s(sb, L"關閉");
        DrawNumRow(216, L"緊急 HP 搶救:", sb);
        std::wstring hp2 = g_cfg.hp2_item > 0 ? (GetPotionDisplayName(true, g_cfg.hp2_item) + L" ▾") : std::wstring(L"未使用（天地樹果實/大還丹） ▾");
        DrawComboRow(256, L"緊急 HP 補品:", hp2.c_str(), g_cfg.hp2_item > 0 ? RGB(251, 146, 60) : kGray);
        swprintf_s(sb, L"%d %%", g_cfg.sp_pct);       DrawNumRow(296, L"SP 補魔門檻:", sb);
        std::wstring sp = GetPotionDisplayName(false, g_cfg.sp_item) + L" ▾";
        DrawComboRow(336, L"SP 補品選擇:", sp.c_str(), RGB(96, 165, 250));
        if (g_cfg.heal_hp_pct > 0) swprintf_s(sb, L"%d %%", g_cfg.heal_hp_pct); else wcscpy_s(sb, L"關閉");
        DrawNumRow(376, L"智能治癒(含四轉):", sb);
        const wchar_t* tm[] = { L"主動攻擊優先 ▾", L"距離優先 ▾", L"無視主動怪 ▾", L"全部攻擊 ▾" };
        DrawComboRow(416, L"目標魔物偏好:", tm[g_cfg.target_mode % 4], RGB(251, 191, 36));
        const wchar_t* mm[] = { L"巡邏尋怪 ▾", L"原地警戒 ▾" };
        DrawComboRow(456, L"掛機移動模式:", mm[g_cfg.move_mode % 2], RGB(244, 114, 182));
        if (g_cfg.fly_sec > 0) swprintf_s(sb, L"%d 秒", g_cfg.fly_sec); else wcscpy_s(sb, L"關閉");
        DrawNumRow(496, L"無怪瞬移飛走:", sb);
        if (g_cfg.escape_hp_pct > 0) swprintf_s(sb, L"%d %%", g_cfg.escape_hp_pct); else wcscpy_s(sb, L"關閉");
        DrawNumRow(536, L"低血瞬移逃跑:", sb);
        if (g_cfg.escape_mob > 0) swprintf_s(sb, L"%d 隻", g_cfg.escape_mob); else wcscpy_s(sb, L"關閉");
        DrawNumRow(576, L"被圍逃跑門檻:", sb);

        Text(R({ LBL_L, 620, CTL_R, 642 }), L"自動輔助道具（料理、覺醒、還魂丹、毒水等；最多 10 格）：", g_fHint, RGB(147, 197, 253), DT_LEFT);
        for (int i = 0; i < 10; ++i) {
            int y = 646 + i * 32;
            if (g_itm[i] > 0) swprintf_s(sb, L"槽位%2d：%s (%d)", i + 1, ResolveChineseItemName((unsigned int)g_itm[i]).c_str(), g_itm[i]);
            else swprintf_s(sb, L"槽位%2d：未設定", i + 1);
            Text(R({ LBL_L, y, 470, y + 28 }), sb, g_fScan, g_itm[i] > 0 ? kWhite : kGray, DT_LEFT);
            if (g_itm[i] > 0) Btn(R({ 478, y + 2, CTL_R, y + 26 }), L"✕", RGB(31, 41, 55), RGB(248, 113, 113));
        }
        Btn(R({ LBL_L, 972, 250, 1004 }), L"＋ 背包新增輔助道具 ▾", RGB(30, 58, 138), kWhite);
        Btn(R({ 258, 972, 388, 1004 }), L"ID 新增道具", RGB(67, 56, 202), kWhite);
        Btn(R({ 396, 972, CTL_R, 1004 }), L"全部清除", RGB(127, 29, 29), kWhite);

        ArrowCfg ac = g_arrowEditActive ? g_arrowEdit : g_cfgArrow;
        Text(R({ LBL_L, 1016, CTL_R, 1038 }), L"自動補彈藥（支援四轉箭矢／子彈／忍具／砲彈；消耗 Zeny）：", g_fHint, RGB(251, 191, 36), DT_LEFT);
        std::wstring an = ac.id > 0 ? ResolveChineseItemName((unsigned int)ac.id) + L" ▾" : std::wstring(L"關閉 ▾");
        Text(R({ LBL_L, 1042, CTL_L - 8, 1074 }), L"彈藥種類:", g_fLabel, kWhite, DT_LEFT);
        Btn(R({ CTL_L, 1043, 452, 1073 }), an.c_str(), RGB(31, 41, 55), ac.id > 0 ? kGreen : kGray);
        Btn(R({ 458, 1043, CTL_R, 1073 }), L"ID輸入", RGB(67, 56, 202), kWhite);
        swprintf_s(sb, L"少於 %d 支", ac.th); DrawNumRow(1082, L"何時補充:", sb);
        swprintf_s(sb, L"%d 支", ac.qty);     DrawNumRow(1122, L"每次補充:", sb);
    } else if (g_currentTab == 2) {
        // Tab 2: 拾取 (合併常規拾取 + 自訂黑白名單 + 附魔過濾)
        RECT rSub0 = { LBL_L, 94, LBL_L + 168, 126 };
        RECT rSub1 = { LBL_L + 178, 94, LBL_L + 346, 126 };
        Btn(R(rSub0), L"📦 拾取與黑白名單", g_lootSubTab == 0 ? RGB(59, 130, 246) : RGB(31, 41, 55), g_lootSubTab == 0 ? kWhite : kGray);
        Btn(R(rSub1), L"✨ 裝備附魔過濾", g_lootSubTab == 1 ? RGB(168, 85, 247) : RGB(31, 41, 55), g_lootSubTab == 1 ? kWhite : kGray);

        if (g_lootSubTab == 0) {
            Text(R({ LBL_L, 134, CTL_R, 156 }), L"一鍵預設方案（自動保留白／黑名單）：", g_fLabel, kWhite, DT_LEFT);
            const wchar_t* presets[] = { L"四轉農裝", L"副本刷材", L"全部拾取", L"關閉拾取" };
            COLORREF pcols[] = { RGB(5, 150, 105), RGB(37, 99, 235), RGB(217, 119, 6), RGB(127, 29, 29) };
            for (int i = 0; i < 4; ++i) {
                RECT rp = { LBL_L + i * 126, 158, LBL_L + i * 126 + 120, 188 };
                Btn(R(rp), presets[i], pcols[i], kWhite);
            }
            struct { const wchar_t* lbl; int val; } tgl[] = {
                { L"必撿卡片", g_cfg.loot_force_card },
                { L"必撿影子裝", g_cfg.loot_force_shadow },
                { L"保留無詞條裝", g_cfg.loot_keep_noopt },
                { L"手動入倉[VIP]", g_cfg.loot_storage_manual },
            };
            for (int i = 0; i < 4; ++i) {
                RECT rt = { LBL_L + i * 126, 196, LBL_L + i * 126 + 120, 226 };
                wchar_t tb[32];
                swprintf_s(tb, L"%s:%s", tgl[i].lbl, tgl[i].val ? L"開" : L"關");
                Btn(R(rt), tb, tgl[i].val ? RGB(5, 150, 105) : RGB(31, 41, 55), tgl[i].val ? kWhite : kGray);
            }
            DrawComboRow(236, L"拾取入庫（VIP 功能）:", g_cfg.loot_storage ? L"開啟 (存入個人倉庫) ▾" : L"關閉 (放背包) ▾",
                         g_cfg.loot_storage ? kGreen : kGray);
            int rate = g_lootRateEdit >= 0 ? g_lootRateEdit : g_lootRate;
            if (rate > 0) swprintf_s(sb, L"掉率 ≤ %d%%", rate); else wcscpy_s(sb, L"關閉");
            DrawNumRow(278, L"稀有掉率必撿:", sb);
            Text(R({ LBL_L, 318, CTL_R, 338 }), L"第3層 類型拾取（消耗品含碎片；點一下開／關）：", g_fHint, kWhite, DT_LEFT);
            for (int i = 0; i < 8; ++i) {
                RECT r = { LBL_L + (i % 4) * 126, 342 + (i / 4) * 34, LBL_L + (i % 4) * 126 + 120, 342 + (i / 4) * 34 + 30 };
                bool on = (g_lootType & kLootTypes[i].bit) != 0;
                Btn(R(r), kLootTypes[i].name, on ? RGB(5, 150, 105) : RGB(31, 41, 55), on ? kWhite : kGray);
            }
            Tab2Layout t2 = CalcTab2Layout();
            swprintf_s(sb, L"第1層 白名單必撿（%d/40，點 ✕ 移除）：", (int)g_lootIds.size());
            Text(R({ LBL_L, t2.wlHeaderY, CTL_R, t2.wlHeaderY + 24 }), sb, g_fLabel, RGB(147, 197, 253), DT_LEFT);
            int wlSlots = t2.wlRows * 2;
            for (int i = 0; i < wlSlots; ++i) {
                RECT r = { LBL_L + (i % 2) * 256, t2.wlGridY + (i / 2) * 30, LBL_L + (i % 2) * 256 + 248, t2.wlGridY + (i / 2) * 30 + 26 };
                FillSolid(memDC, R(r), RGB(31, 41, 55));
                if (i < (int)g_lootIds.size()) {
                    Text(R({ r.left + 8, r.top, r.right - 28, r.bottom }), ResolveChineseItemName(g_lootIds[i]).c_str(), g_fScan, kWhite, DT_LEFT);
                    Text(R({ r.right - 26, r.top, r.right, r.bottom }), L"✕", g_fScan, RGB(248, 113, 113), DT_CENTER);
                }
            }
            Btn(R({ LBL_L, t2.wlBtnsY, 250, t2.wlBtnsY + 32 }), L"＋ 背包加白名單 ▾", RGB(30, 58, 138), kWhite);
            Btn(R({ 258, t2.wlBtnsY, 390, t2.wlBtnsY + 32 }), L"ID 加白名單", RGB(67, 56, 202), kWhite);
            Btn(R({ 398, t2.wlBtnsY, CTL_R, t2.wlBtnsY + 32 }), L"清空白名單", RGB(127, 29, 29), kWhite);

            swprintf_s(sb, L"第2層 黑名單必不撿（%d/30，優先於掉率/類型/強制）：", (int)g_lootBlIds.size());
            Text(R({ LBL_L, t2.blHeaderY, CTL_R, t2.blHeaderY + 24 }), sb, g_fLabel, RGB(248, 113, 113), DT_LEFT);
            int blSlots = t2.blRows * 2;
            for (int i = 0; i < blSlots; ++i) {
                RECT r = { LBL_L + (i % 2) * 256, t2.blGridY + (i / 2) * 30, LBL_L + (i % 2) * 256 + 248, t2.blGridY + (i / 2) * 30 + 26 };
                FillSolid(memDC, R(r), RGB(38, 28, 34));
                if (i < (int)g_lootBlIds.size()) {
                    Text(R({ r.left + 8, r.top, r.right - 28, r.bottom }), ResolveChineseItemName(g_lootBlIds[i]).c_str(), g_fScan, kWhite, DT_LEFT);
                    Text(R({ r.right - 26, r.top, r.right, r.bottom }), L"✕", g_fScan, RGB(248, 113, 113), DT_CENTER);
                }
            }
            Btn(R({ LBL_L, t2.blBtnsY, 250, t2.blBtnsY + 32 }), L"＋ 背包加黑名單 ▾", RGB(88, 28, 52), kWhite);
            Btn(R({ 258, t2.blBtnsY, 390, t2.blBtnsY + 32 }), L"ID 加黑名單", RGB(153, 27, 27), kWhite);
            Btn(R({ 398, t2.blBtnsY, CTL_R, t2.blBtnsY + 32 }), L"清空黑名單", RGB(68, 64, 60), kWhite);
            Text(R({ LBL_L, t2.blBtnsY + 36, CTL_R, t2.blBtnsY + 56 }), L"※ 四層優先：白名單 ＞ 黑名單 ＞ 卡片/影子 ＞ 類型/掉率/附魔", g_fHint, kGray, DT_LEFT);
        } else {
            // 附魔過濾子分頁（含四轉詞條與保留無隨機詞條固定裝開關）
            RECT rKn = { LBL_L, 134, CTL_R, 164 };
            Btn(R(rKn),
                g_cfg.loot_keep_noopt
                    ? L"✔ 保留無隨機詞條固定裝備（R版／副本裝不封殺）：開啟"
                    : L"✖ 保留無隨機詞條固定裝備（R版／副本裝不封殺）：關閉",
                g_cfg.loot_keep_noopt ? RGB(5, 150, 105) : RGB(68, 64, 60), kWhite);

            for (int p = 0; p < 7; ++p) {
                int col = p % 4;
                int row = p / 4;
                RECT r = { LBL_L + col * 126, 172 + row * 36, LBL_L + col * 126 + 120, 172 + row * 36 + 30 };
                bool sel = (g_optPartIdx == p);
                bool hasCfg = (GetPartMin(g_cfg, p) > 0 || GetPartMask(g_cfg, p) > 0 || GetPartVal(g_cfg, p) > 0);
                wchar_t ptxt[32];
                if (hasCfg) swprintf_s(ptxt, L"● %s", kPartNames[p]);
                else swprintf_s(ptxt, L"%s", kPartNames[p]);
                COLORREF bg = sel ? RGB(124, 58, 237) : (hasCfg ? RGB(30, 58, 138) : RGB(31, 41, 55));
                COLORREF fg = sel ? kWhite : (hasCfg ? RGB(147, 197, 253) : kGray);
                Btn(R(r), ptxt, bg, fg);
            }
            RECT rPartClr = { LBL_L + 3 * 126, 208, LBL_L + 3 * 126 + 120, 238 };
            Btn(R(rPartClr), L"↺ 清空本部位", RGB(127, 29, 29), kWhite);

            const wchar_t* optMinTxt[] = { L"0 條 (不限) ▾", L"最少 1 條符合分類的詞條 ▾", L"最少 2 條符合分類的詞條 ▾", L"最少 3 條符合分類的詞條 ▾", L"最少 4 條符合分類的詞條 ▾", L"最少 5 條符合分類的詞條 ▾" };
            int curMin = ClampI(GetPartMin(g_cfg, g_optPartIdx), 0, 5);
            COLORREF minCol = (curMin > 0) ? RGB(250, 204, 21) : kGray;
            DrawComboRow(248, L"最少附魔條數:", optMinTxt[curMin], minCol);

            const PartOptDef& pod = kPartOptDefs[g_optPartIdx];
            wchar_t wLabel[64];
            swprintf_s(wLabel, L"【%s】專屬屬性白名單（含四轉詞條／影子裝）：", kPartNames[g_optPartIdx]);
            Text(R({ LBL_L, 290, CTL_R, 312 }), wLabel, g_fLabel, kWhite, DT_LEFT);

            for (int i = 0; i < pod.count; ++i) {
                RECT r = { LBL_L + (i % 4) * 126, 316 + (i / 4) * 36, LBL_L + (i % 4) * 126 + 120, 316 + (i / 4) * 36 + 30 };
                bool on = (GetPartMask(g_cfg, g_optPartIdx) & (1 << pod.bits[i])) != 0;
                Btn(R(r), pod.names[i], on ? RGB(5, 150, 105) : RGB(31, 41, 55), on ? kWhite : kGray);
            }

            int curVal = GetPartVal(g_cfg, g_optPartIdx);
            if (curVal > 0) swprintf_s(sb, L"≥ %d", curVal); else wcscpy_s(sb, L"不限");
            DrawNumRow(396 + OptGridShift(g_optPartIdx), pod.valLabel, sb);

            RECT rAllClr = { LBL_L, 440 + OptGridShift(g_optPartIdx), CTL_R, 470 + OptGridShift(g_optPartIdx) };
            Btn(R(rAllClr), L"✕ 清空所有部位之附魔過濾", RGB(68, 64, 60), RGB(209, 213, 219));

            const int optSh = OptGridShift(g_optPartIdx);
            Text(R({ LBL_L, 480 + optSh, CTL_R, 502 + optSh }), L"※ 符合詞條之裝備特赦必撿；開啟「保留無詞條固定裝」可保護 R版/副本裝", g_fHint, RGB(251, 191, 36), DT_LEFT);
            Text(R({ LBL_L, 504 + optSh, CTL_R, 526 + optSh }), L"※ 所有 7 個部位均支援勾選「任意詞條」（含影子武器/防具/盾/鞋/飾品）", g_fHint, kGreen, DT_LEFT);
            Text(R({ LBL_L, 528 + optSh, CTL_R, 550 + optSh }), L"※ 調整後 0.8 秒自動儲存生效（亦可按下方按鈕立即同步）", g_fHint, kGray, DT_LEFT);
        }
    } else if (g_currentTab == 3) {
        // Tab 3: 魔物 (一鍵頭目防護 + 3x20 名單 + 手動輸入ID)
        Text(R({ LBL_L, 94, CTL_R, 114 }), L"一鍵頭目／強敵防護（一般玩家可用，不需記魔物 ID）：", g_fHint, RGB(251, 191, 36), DT_LEFT);
        struct { const wchar_t* lbl; int val; } bTgl[3] = {
            { L"遇MVP逃離", g_cfg.flee_mvp },
            { L"遇Mini逃離", g_cfg.flee_mini },
            { L"不主動打王", g_cfg.skip_boss },
        };
        for (int i = 0; i < 3; ++i) {
            RECT r = { LBL_L + i * 170, 118, LBL_L + i * 170 + 162, 150 };
            swprintf_s(sb, L"%s:%s", bTgl[i].lbl, bTgl[i].val ? L"開" : L"關");
            Btn(R(r), sb, bTgl[i].val ? RGB(217, 119, 6) : RGB(31, 41, 55), bTgl[i].val ? kWhite : kGray);
        }
        const wchar_t* sub[3] = { L"遇怪逃離", L"只打指定怪（VIP）", L"不打指定怪（VIP）" };
        for (int i = 0; i < 3; ++i) {
            RECT r = { LBL_L + i * 170, 164, LBL_L + i * 170 + 162, 196 };
            Btn(R(r), sub[i], g_listSel == i ? RGB(30, 58, 138) : RGB(31, 41, 55), g_listSel == i ? kWhite : kGray);
        }
        MobList& l = g_lists[g_listSel];
        bool vipOk = g_vipLevel >= l.vip;
        DrawComboRow(206, L"名單功能開關:", !vipOk ? L"僅 VIP 可用" : (l.on ? L"開啟 ▾" : L"關閉 ▾"), l.on && vipOk ? kGreen : kGray);
        Tab3Layout t3 = CalcTab3Layout();
        swprintf_s(sb, L"名單（%d/20，點 ✕ 移除）：", (int)l.ents.size());
        Text(R({ LBL_L, t3.listHeaderY, CTL_R, t3.listHeaderY + 24 }), sb, g_fLabel, kWhite, DT_LEFT);
        int slots = t3.rows * 2;
        for (int i = 0; i < slots; ++i) {
            RECT r = { LBL_L + (i % 2) * 256, t3.listGridY + (i / 2) * 30, LBL_L + (i % 2) * 256 + 248, t3.listGridY + (i / 2) * 30 + 26 };
            FillSolid(memDC, R(r), RGB(31, 41, 55));
            if (i < (int)l.ents.size()) {
                swprintf_s(sb, L"%s (%d)", l.ents[i].name.empty() ? MobName(l.ents[i].id).c_str() : l.ents[i].name.c_str(), l.ents[i].id);
                Text(R({ r.left + 8, r.top, r.right - 28, r.bottom }), sb, g_fScan, kWhite, DT_LEFT);
                Text(R({ r.right - 26, r.top, r.right, r.bottom }), L"✕", g_fScan, RGB(248, 113, 113), DT_CENTER);
            }
        }
        Btn(R({ LBL_L, t3.btns1Y, 246, t3.btns1Y + 32 }), L"＋ 本地圖魔物新增 ▾", RGB(30, 58, 138), kWhite);
        Btn(R({ 254, t3.btns1Y, 382, t3.btns1Y + 32 }), L"ID 新增魔物", RGB(67, 56, 202), kWhite);
        Btn(R({ 390, t3.btns1Y, CTL_R, t3.btns1Y + 32 }), L"清空名單", RGB(127, 29, 29), kWhite);
        Btn(R({ LBL_L, t3.btns2Y, CTL_R, t3.btns2Y + 32 }), L"🔄 重新讀取本地圖魔物", RGB(31, 41, 55), kWhite);
        const wchar_t* help[3] = { L"一般玩家可用：偵測到名單怪時以蒼蠅翅膀逃離", L"VIP 功能：只攻擊名單中的怪（白名單）", L"VIP 功能：跳過名單中的怪（黑名單）" };
        Text(R({ LBL_L, t3.helpY, CTL_R, t3.helpY + 24 }), help[g_listSel], g_fHint, kGray, DT_LEFT);
    } else {
        // Tab 4: 方案 / 工具 (3組方案快速切換 + 常駐守護 + 倉庫 + 隨身管家)
        Text(R({ LBL_L, 94, CTL_R, 116 }), L"掛機方案快速切換（最多 3 組；載入／保存均保留拾取黑白名單）：", g_fHint, RGB(147, 197, 253), DT_LEFT);
        for (int i = 0; i < 3; ++i) {
            int y = 122 + i * 44;
            bool has = (g_profileMask & (1 << i)) != 0;
            bool cur = (g_curProfile == i + 1);
            FillSolid(memDC, R({ LBL_L, y, CTL_R, y + 36 }), cur ? RGB(26, 48, 42) : RGB(31, 41, 55));
            swprintf_s(sb, L"方案 %d  %s", i + 1, cur ? L"● 目前使用中" : (has ? L"（已儲存）" : L"（空白）"));
            Text(R({ LBL_L + 10, y, 240, y + 36 }), sb, g_fLabel, cur ? kGreen : (has ? kWhite : kGray), DT_LEFT);
            Btn(R({ 250, y + 3, 382, y + 33 }), L"套用載入", has ? RGB(37, 99, 235) : RGB(55, 65, 81), has ? kWhite : kGray);
            Btn(R({ 390, y + 3, CTL_R - 4, y + 33 }), L"覆蓋保存", RGB(5, 150, 105), kWhite);
        }
        Text(R({ LBL_L, 262, CTL_R, 284 }), L"常駐守護（即使停止自動掛機，手動練功依然持續生效）：", g_fHint, kGreen, DT_LEFT);
        DrawComboRow(288, L"常駐自動吃水:", g_cfg.auto_potion ? L"✔ 開啟中（點一下切換）" : L"✖ 關閉（點一下切換）", g_cfg.auto_potion ? kGreen : kGray);
        DrawComboRow(328, L"常駐輔助技能:", g_cfg.auto_assist ? L"✔ 開啟中（點一下切換）" : L"✖ 關閉（點一下切換）", g_cfg.auto_assist ? kGreen : kGray);
        Text(R({ LBL_L, 368, CTL_R, 390 }), L"遠程倉庫（VIP 功能）：", g_fLabel, kWhite, DT_LEFT);
        const wchar_t* st[4] = { L"一般倉庫", L"倉庫 1", L"倉庫 2", L"倉庫 3" };
        for (int i = 0; i < 4; ++i) Btn(R({ LBL_L + i * 126, 394, LBL_L + i * 126 + 120, 430 }), st[i], RGB(30, 58, 138), kWhite);
        Btn(R({ LBL_L, 444, CTL_R, 484 }), L"開啟 自由仙境隨身管家", RGB(5, 150, 105), kWhite);
        Text(R({ LBL_L, 492, CTL_R, 514 }), L"（背包須有隨身管家道具；稱號簿、天賦、魔物搜尋等在管家內）", g_fHint, kGray, DT_LEFT);
    }
    SelectClipRgn(memDC, NULL);
    DeleteObject(hClip);

    // 滾動條
    if (maxScroll > 0) {
        RECT trackRc = { 543, 90, 551, 518 };
        FillSolid(memDC, trackRc, RGB(31, 41, 55));
        FrameRect(memDC, &trackRc, (HBRUSH)GetStockObject(GRAY_BRUSH));
        int trackH = 518 - 90;
        int vh = 522 - 86;
        int totalH = GetTabContentHeight(g_currentTab, g_lootSubTab);
        int thumbH = (vh * trackH) / totalH;
        if (thumbH < 24) thumbH = 24;
        int thumbY = 90 + (g_tabScrollY * (trackH - thumbH)) / maxScroll;
        RECT thumbRc = { 544, thumbY, 550, thumbY + thumbH };
        FillSolid(memDC, thumbRc, RGB(107, 114, 128));
    }

    // 固定底部區域 (522 ~ 660)
    {
        HPEN pen = CreatePen(PS_SOLID, 1, RGB(55, 65, 81));
        HPEN op = (HPEN)SelectObject(memDC, pen);
        MoveToEx(memDC, 0, 524, NULL);
        LineTo(memDC, rc.right, 524);
        SelectObject(memDC, op);
        DeleteObject(pen);
    }

    RECT timeRc = { 18, 528, rc.right - 18, 550 };
    wchar_t tb[128];
    COLORREF tc;
    FormatRemain(tb, _countof(tb), true, tc);
    SelectObject(memDC, g_fTime);
    SetTextColor(memDC, tc);
    DrawTextW(memDC, tb, -1, &timeRc, DT_SINGLELINE | DT_CENTER | DT_VCENTER);

    RECT hintRc = { 18, 552, rc.right - 18, 574 };
    SelectObject(memDC, g_fHint);
    SetTextColor(memDC, g_warnMask ? RGB(251, 191, 36) : RGB(156, 163, 175));
    const wchar_t* hints[5] = {
        L"※ 戰鬥分頁點選即時生效；攻擊技按上方順序施放，AP不足自動跳過",
        L"※ 點擊「🔄 讀取背包」載入藥水；支援一般+緊急二段喝水及四轉彈藥",
        L"※ 白名單 ＞ 黑名單 ＞ 卡片/影子 ＞ 類型/掉率/附魔；設定自動儲存",
        L"※ 一鍵遇王防護免記ID；黑白名單上限擴充至 20 隻魔物",
        L"※ 3組掛機方案可一鍵切換，遠程倉庫為 VIP 專屬功能"
    };
    DrawTextW(memDC, hints[g_currentTab % 5], -1, &hintRc, DT_SINGLELINE | DT_CENTER);

    RECT btnSave = { 20, 580, rc.right - 20, 624 };
    FillSolid(memDC, btnSave, g_uiDirty ? RGB(217, 119, 6) : RGB(5, 150, 105));
    FrameRect(memDC, &btnSave, (HBRUSH)GetStockObject(WHITE_BRUSH));
    SelectObject(memDC, g_fBtn);
    SetTextColor(memDC, RGB(255, 255, 255));
    DrawTextW(memDC, g_uiDirty ? L"⏳ 立即套用變更（0.8 秒後自動儲存）" : L"✔ 設定已即時同步（點此強制重新同步）", -1, &btnSave, DT_SINGLELINE | DT_VCENTER | DT_CENTER);

    RECT noteRc = { 14, 628, rc.right - 14, 654 };
    SelectObject(memDC, g_fHint);
    if (NoticeActive()) {
        SetTextColor(memDC, RGB(253, 224, 71));
        DrawTextW(memDC, g_notice.c_str(), -1, &noteRc, DT_SINGLELINE | DT_CENTER | DT_VCENTER | DT_END_ELLIPSIS);
    } else if (!g_helloOk) {
        SetTextColor(memDC, RGB(156, 163, 175));
        DrawTextW(memDC, InGame() ? L"與伺服器同步中…" : L"尚未進入遊戲地圖", -1, &noteRc, DT_SINGLELINE | DT_CENTER | DT_VCENTER);
    } else if (HasPendingCmd() || !g_debounce.empty()) {
        SetTextColor(memDC, RGB(156, 163, 175));
        DrawTextW(memDC, L"送出設定中…", -1, &noteRc, DT_SINGLELINE | DT_CENTER | DT_VCENTER);
    }

    if (g_openDropdown != 0) {
        auto opts = GetCurrentDropdownOptions();
        int total = (int)opts.size();
        int vis = total > 7 ? 7 : total;
        HBRUSH dropBg = CreateSolidBrush(RGB(17, 24, 39));
        HPEN dropPen = CreatePen(PS_SOLID, 2, RGB(59, 130, 246));
        HPEN op = (HPEN)SelectObject(memDC, dropPen);
        HBRUSH ob = (HBRUSH)SelectObject(memDC, dropBg);
        Rectangle(memDC, g_dropdownRect.left, g_dropdownRect.top, g_dropdownRect.right, g_dropdownRect.bottom);
        SelectObject(memDC, ob);
        SelectObject(memDC, op);
        DeleteObject(dropBg);
        DeleteObject(dropPen);
        SelectObject(memDC, g_fDrop);
        for (int i = 0; i < vis; ++i) {
            int idx = i + g_dropdownScroll;
            if (idx >= total) break;
            RECT row = { g_dropdownRect.left + 2, g_dropdownRect.top + 2 + i * 28, g_dropdownRect.right - 2, g_dropdownRect.top + 2 + (i + 1) * 28 };
            bool sel = opts[idx].isSelected, hov = (idx == g_dropdownHoverIdx);
            if (sel) FillSolid(memDC, row, RGB(30, 58, 138));
            else if (hov) FillSolid(memDC, row, RGB(31, 41, 55));
            SetTextColor(memDC, sel ? RGB(52, 211, 153) : (hov ? RGB(255, 255, 255) : RGB(209, 213, 219)));
            RECT tr = { row.left + 8, row.top, row.right - 8, row.bottom };
            DrawTextW(memDC, opts[idx].text.c_str(), -1, &tr, DT_SINGLELINE | DT_VCENTER | DT_LEFT | DT_END_ELLIPSIS);
        }
    }

    BitBlt(hdc, 0, 0, rc.right, rc.bottom, memDC, 0, 0, SRCCOPY);
    SelectObject(memDC, oldFont);
    SelectObject(memDC, oldBM);
    DeleteObject(memBM);
    DeleteDC(memDC);
    EndPaint(hwnd, &ps);
}

static void PaintButton(HWND hwnd) {
    PAINTSTRUCT ps;
    HDC hdc = BeginPaint(hwnd, &ps);
    RECT rc;
    GetClientRect(hwnd, &rc);
    HDC memDC = CreateCompatibleDC(hdc);
    HBITMAP memBM = CreateCompatibleBitmap(hdc, rc.right, rc.bottom);
    HBITMAP oldBM = (HBITMAP)SelectObject(memDC, memBM);
    HFONT oldFont = (HFONT)SelectObject(memDC, g_fMain);

    FillSolid(memDC, rc, RGB(17, 24, 39));
    {
        HPEN pen = CreatePen(PS_SOLID, 1, RGB(75, 85, 99));
        HPEN op = (HPEN)SelectObject(memDC, pen);
        HBRUSH ob = (HBRUSH)SelectObject(memDC, GetStockObject(NULL_BRUSH));
        Rectangle(memDC, 0, 0, rc.right, rc.bottom);
        SelectObject(memDC, ob);
        SelectObject(memDC, op);
        DeleteObject(pen);
    }
    bool guardianOn = (g_cfg.auto_potion || g_cfg.auto_assist);
    COLORREF dot = g_bAutofarmOn ? RGB(34, 197, 94) : (HasPendingCmd() ? RGB(251, 191, 36) : (guardianOn ? RGB(56, 189, 248) : RGB(156, 163, 175)));
    {
        HBRUSH b = CreateSolidBrush(dot);
        HPEN p = CreatePen(PS_SOLID, 1, dot);
        HBRUSH ob = (HBRUSH)SelectObject(memDC, b);
        HPEN op = (HPEN)SelectObject(memDC, p);
        Ellipse(memDC, 10, 10, 21, 21);
        SelectObject(memDC, ob);
        SelectObject(memDC, op);
        DeleteObject(b);
        DeleteObject(p);
    }
    SetBkMode(memDC, TRANSPARENT);
    RECT txtRc = { 24, 3, 104, 24 };
    SetTextColor(memDC, g_bAutofarmOn ? RGB(34, 197, 94) : (guardianOn ? RGB(56, 189, 248) : RGB(243, 244, 246)));
    DrawTextW(memDC, g_bAutofarmOn ? L"掛機中" : (guardianOn ? L"🛡常駐" : L"自動掛機"), -1, &txtRc, DT_SINGLELINE | DT_VCENTER | DT_LEFT);

    SelectObject(memDC, g_fHint);
    if (g_cfg.auto_potion) {
        SetTextColor(memDC, RGB(56, 189, 248));
        RECT br = { 104, 3, 122, 24 };
        DrawTextW(memDC, L"水", -1, &br, DT_SINGLELINE | DT_VCENTER | DT_CENTER);
    }
    if (g_cfg.auto_assist) {
        SetTextColor(memDC, RGB(52, 211, 153));
        RECT br = { 122, 3, 140, 24 };
        DrawTextW(memDC, L"輔", -1, &br, DT_SINGLELINE | DT_VCENTER | DT_CENTER);
    }
    if (g_warnMask != 0) {
        SetTextColor(memDC, (g_warnMask & 8) ? RGB(248, 113, 113) : RGB(251, 191, 36));
        RECT wr = { 142, 3, 162, 24 };
        DrawTextW(memDC, L"⚠", -1, &wr, DT_SINGLELINE | DT_VCENTER | DT_CENTER);
    }

    SelectObject(memDC, g_fSub);
    wchar_t tb[96];
    COLORREF tc;
    if (NoticeActive()) {
        RECT noticeRc = { 10, 25, 162, 45 };
        wcsncpy_s(tb, g_notice.c_str(), _TRUNCATE);
        SetTextColor(memDC, RGB(253, 224, 71));
        DrawTextW(memDC, tb, -1, &noticeRc, DT_SINGLELINE | DT_VCENTER | DT_LEFT | DT_END_ELLIPSIS);
    } else {
        RECT timeRc = { 10, 25, 110, 45 };
        FormatRemain(tb, _countof(tb), false, tc);
        SetTextColor(memDC, tc);
        DrawTextW(memDC, tb, -1, &timeRc, DT_SINGLELINE | DT_VCENTER | DT_LEFT | DT_END_ELLIPSIS);
        wchar_t wb[24];
        swprintf_s(wb, L"重%d%%", g_weightPct);
        RECT wtRc = { 112, 25, 162, 45 };
        SetTextColor(memDC, g_weightPct >= 85 ? RGB(248, 113, 113) : (g_weightPct >= 70 ? RGB(253, 224, 71) : RGB(156, 163, 175)));
        DrawTextW(memDC, wb, -1, &wtRc, DT_SINGLELINE | DT_VCENTER | DT_RIGHT);
    }

    HPEN sep = CreatePen(PS_SOLID, 1, RGB(55, 65, 81));
    HPEN osp = (HPEN)SelectObject(memDC, sep);
    MoveToEx(memDC, 164, 6, NULL);
    LineTo(memDC, 164, rc.bottom - 6);
    SelectObject(memDC, osp);
    DeleteObject(sep);

    SelectObject(memDC, g_fMain);
    RECT gearRc = { 165, 0, rc.right - 2, rc.bottom };
    SetTextColor(memDC, RGB(156, 163, 175));
    DrawTextW(memDC, L"⚙設置", -1, &gearRc, DT_SINGLELINE | DT_VCENTER | DT_CENTER);

    BitBlt(hdc, 0, 0, rc.right, rc.bottom, memDC, 0, 0, SRCCOPY);
    SelectObject(memDC, oldFont);
    SelectObject(memDC, oldBM);
    DeleteObject(memBM);
    DeleteDC(memDC);
    EndPaint(hwnd, &ps);
}

// ---------------------------------------------------------------------------
// 設定視窗輸入
// ---------------------------------------------------------------------------
static void MarkDirty(HWND hwnd) {
    ClampConfig(g_cfg);
    g_uiDirty = true;
    g_autoApplyTick = GetTickCount();
    InvalidateRect(hwnd, NULL, FALSE);
}

// 回傳 true = 點到了 -/+ 按鈕
static bool StepButtons(HWND hwnd, int x, int cy, int rowY, int& val, int lo, int hi, int step) {
    if (cy < rowY || cy > rowY + 32) return false;
    if (x >= CTL_L && x <= CTL_L + 38) val = ClampI(val - step, lo, hi);
    else if (x >= CTL_R - 38 && x <= CTL_R) val = ClampI(val + step, lo, hi);
    else return false;
    MarkDirty(hwnd);
    return true;
}

static void ShowSettings(HWND btn) {
    if (!g_hSettingsWnd || !IsWindow(g_hSettingsWnd)) {
        g_hSettingsWnd = CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, L"FreeRO_SettingsWnd",
                                         L"掛機詳細設置", WS_POPUP, 0, 0, SETTINGS_WIDTH, SETTINGS_HEIGHT,
                                         g_hGameWnd, NULL, g_hInstance, NULL);
        if (!g_hSettingsWnd) return;
    }
    RECT br;
    GetWindowRect(btn, &br);
    int sx = br.left - (SETTINGS_WIDTH - BTN_WIDTH);
    int sy = br.bottom + 8;
    HMONITOR mon = MonitorFromWindow(btn, MONITOR_DEFAULTTONEAREST);
    MONITORINFO mi = { sizeof(mi) };
    if (GetMonitorInfoW(mon, &mi)) {
        if (sx < mi.rcWork.left + 4) sx = mi.rcWork.left + 4;
        if (sx + SETTINGS_WIDTH > mi.rcWork.right - 4) sx = mi.rcWork.right - 4 - SETTINGS_WIDTH;
        if (sy + SETTINGS_HEIGHT > mi.rcWork.bottom - 4) sy = br.top - 8 - SETTINGS_HEIGHT;
        if (sy < mi.rcWork.top + 4) sy = mi.rcWork.top + 4;
    }
    SetWindowPos(g_hSettingsWnd, HWND_TOPMOST, sx, sy, SETTINGS_WIDTH, SETTINGS_HEIGHT, SWP_SHOWWINDOW | SWP_NOACTIVATE);
    g_tabScrollY = 0;
    if (!g_uiDirty && g_srvCfgValid) g_cfg = g_srvCfg;
    RequestScan(); // 背景送出；結果由伺服器訊息回填
    if (g_currentTab == 0) RequestSkills(false);
    if (g_currentTab == 3) RequestMobs(false);
    InvalidateRect(g_hSettingsWnd, NULL, FALSE);
}

static int FirstEmptySup() { for (int i = 0; i < 10; ++i) if (ShownSup(i).id == 0) return i; return -1; }
static int FirstEmptyAtk() { for (int i = 0; i < 6; ++i) if (ShownAtk(i).id == 0) return i; return -1; }
static const wchar_t* kListName[3] = { L"flee", L"only", L"skip" };

// 下拉選單選到一項
static void DropdownPick(int v) {
    switch (g_openDropdown) {
    case 1: g_cfg.hp_item = v; g_uiDirty = true; g_autoApplyTick = GetTickCount(); break;
    case 2: g_cfg.sp_item = v; g_uiDirty = true; g_autoApplyTick = GetTickCount(); break;
    case 16: g_cfg.hp2_item = v; g_uiDirty = true; g_autoApplyTick = GetTickCount(); break;
    case 5: // 拾取模式 0~5
        g_cfg.autoloot_mode = v;
        g_userChoseAlMode = true;
        g_uiDirty = true;
        g_autoApplyTick = GetTickCount();
        if (v >= 0 && v <= 4) {
            g_lootIds.clear();
            g_lootPendingAdd.clear();
            g_lootPendingRem.clear();
            g_lootRate = 0;
            g_lootType = 0;
            g_lootRateEdit = -1;
        }
        break;
    case 14: GetPartMin(g_cfg, g_optPartIdx) = v; g_uiDirty = true; g_autoApplyTick = GetTickCount(); break;
    case 8: {
        AddLootIdLocal((unsigned int)v, L"新增白名單必撿道具中…");
        break;
    }
    case 15: {
        AddBlacklistIdLocal((unsigned int)v, L"新增黑名單排除道具中…");
        break;
    }
    case 9: {
        int s = FirstEmptySup();
        if (s < 0) { SetNotice(L"輔助技能槽位已滿（最多 10 個），請先移除"); break; }
        EditSup(s, { v, LearnedLv(v, 1), 0 });
        break;
    }
    case 10: {
        int s = FirstEmptyAtk();
        if (s < 0) { SetNotice(L"攻擊技能 6 招已滿，請先移除一招"); break; }
        EditAtk(s, { v, LearnedLv(v, 1), 0, 0, 0 });
        break;
    }
    case 11: {
        int s = -1;
        for (int i = 0; i < 10; ++i) if (g_itm[i] == 0) { s = i; break; }
        if (s < 0) { SetNotice(L"輔助道具 10 格已滿，請先移除"); break; }
        g_itm[s] = v;
        wchar_t c[64]; swprintf_s(c, L"@autofarm item %d %d", s + 1, v);
        SendNowOrNotice(c, L"設定輔助道具中…");
        break;
    }
    case 12: {
        g_arrowEdit = g_arrowEditActive ? g_arrowEdit : g_cfgArrow;
        g_arrowEdit.id = v;
        g_arrowEdit.th = ClampI(g_arrowEdit.th, 10, 1000);
        g_arrowEdit.qty = ClampI(g_arrowEdit.qty, 100, 5000);
        EditArrow();
        break;
    }
    case 13: {
        MobList& l = g_lists[g_listSel];
        if (l.ents.size() >= 20) { SetNotice(L"名單最多 20 筆"); break; }
        l.ents.push_back({ v, MobName(v) });
        wchar_t c[64]; swprintf_s(c, L"@autofarm list %s add %d", kListName[g_listSel], v);
        SendNowOrNotice(c, L"新增名單中…");
        break;
    }
    }
}

static void SettingsClick(HWND hwnd, int x, int y) {
    if (g_openDropdown != 0) {
        if (x >= g_dropdownRect.left && x <= g_dropdownRect.right && y >= g_dropdownRect.top + 2 && y <= g_dropdownRect.bottom - 2) {
            int idx = (y - (g_dropdownRect.top + 2)) / 28 + g_dropdownScroll;
            auto opts = GetCurrentDropdownOptions();
            if (idx >= 0 && idx < (int)opts.size()) DropdownPick((int)opts[idx].id);
            g_openDropdown = 0;
            InvalidateRect(hwnd, NULL, FALSE);
            return;
        }
        g_openDropdown = 0;
        InvalidateRect(hwnd, NULL, FALSE);
    }
    if (y < 42 && x >= SETTINGS_WIDTH - 42) {
        FlushDebounce(true);
        if (g_uiDirty) { ApplySettings(true); g_autoApplyTick = 0; }
        ShowWindow(hwnd, SW_HIDE);
        return;
    }
    if (y >= 6 && y <= 36 && x >= SETTINGS_WIDTH - 146 && x <= SETTINGS_WIDTH - 46) {
        if (g_lastScanTick && GetTickCount() - g_lastScanTick < 2100) SetNotice(L"讀取太頻繁，請稍候 2 秒");
        else { RequestScan(); SetNotice(L"讀取背包中…"); }
        return;
    }
    if (y >= 46 && y <= 80) {
        int k = (x >= 12) ? (x - 12) / 108 : -1;
        if (k >= 0 && k < kVisibleTabCount && x <= 12 + k * 108 + 104) {
            g_currentTab = k;
            g_tabScrollY = 0;
            g_openDropdown = 0;
            if (k == 0) RequestSkills(false);
            if (k == 1 || k == 2) RequestScan();
            if (k == 3) RequestMobs(false);
            InvalidateRect(hwnd, NULL, FALSE);
        }
        return;
    }
    // 點擊滾動條區域
    if (x >= 540 && x <= 556 && y >= 86 && y <= 522) {
        int maxScroll = GetMaxTabScroll();
        if (maxScroll > 0) {
            int vh = 522 - 86;
            int relY = y - 86;
            g_tabScrollY = (relY * maxScroll) / vh;
            g_tabScrollY = ClampI(g_tabScrollY, 0, maxScroll);
            InvalidateRect(hwnd, NULL, FALSE);
        }
        return;
    }
    // 保存按鈕
    if (y >= 580 && y <= 624 && x >= 20 && x <= SETTINGS_WIDTH - 20) {
        FlushDebounce(true);
        ApplySettings(false);
        InvalidateRect(hwnd, NULL, FALSE);
        return;
    }

    // 視窗內容區域（y: 86 ~ 522，映射為邏輯 cy = y + g_tabScrollY）
    if (y < 86 || y > 522) return;
    int cy = y + g_tabScrollY;

    wchar_t c[96];
    auto Redraw = [&]() { InvalidateRect(hwnd, NULL, FALSE); };
    if (g_currentTab == 0) {
        // Tab 0: 戰鬥 (攻擊技能 6 + 輔助技能 10)
        for (int i = 0; i < 6; ++i) {
            int yy = 120 + i * 64;
            if (cy < yy || cy > yy + 58) continue;
            AtkSlot a = ShownAtk(i);
            if (a.id <= 0) return;
            bool top = (cy <= yy + 28);
            int maxLv = LearnedLv(a.id, a.lv);
            if (top && i > 0 && x >= 262 && x <= 288) { SwapAtkSlots(i, i - 1); Redraw(); return; }
            if (top && i < 5 && x >= 290 && x <= 316) { SwapAtkSlots(i, i + 1); Redraw(); return; }
            if (top && x >= 322 && x <= 352) a.lv = ClampI(a.lv - 1, 1, maxLv);
            else if (top && x >= 400 && x <= 430) a.lv = ClampI(a.lv + 1, 1, maxLv);
            else if (top && x >= 440 && x <= CTL_R) a = { 0, 0, 0, 0, 0 };
            else if (!top && x >= 62 && x <= 90) a.delay = ClampI(a.delay - 1, 0, 60);
            else if (!top && x >= 138 && x <= 166) a.delay = ClampI(a.delay + 1, 0, 60);
            else if (!top && x >= 200 && x <= 228) a.sp = ClampI(a.sp - 5, 0, 100);
            else if (!top && x >= 280 && x <= 308) a.sp = ClampI(a.sp + 5, 0, 100);
            else if (!top && x >= 352 && x <= 380) a.mob = (a.mob <= 2) ? 0 : a.mob - 1;
            else if (!top && x >= 436 && x <= 464) a.mob = (a.mob <= 0) ? 2 : ClampI(a.mob + 1, 2, 10);
            else return;
            EditAtk(i, a);
            Redraw();
            return;
        }
        if (HitRect(x, cy, { LBL_L, 508, 220, 540 })) { OpenDropdown(10, 508 - g_tabScrollY - 200, LBL_L, CTL_R); Redraw(); return; }
        if (HitRect(x, cy, { 230, 508, 350, 540 })) {
            for (int i = 0; i < 6; ++i) { g_atkEdit[i].active = false; g_atk[i] = { 0, 0, 0, 0, 0 }; char k[16]; sprintf_s(k, "atk%d", i); g_debounce.erase(std::remove_if(g_debounce.begin(), g_debounce.end(), [&](const DebouncedCmd& d) { return d.key == k; }), g_debounce.end()); }
            SendNowOrNotice(L"@autofarm atk all 0", L"清除全部攻擊技能（改為普攻）…");
            Redraw();
            return;
        }
        if (HitRect(x, cy, { 360, 508, CTL_R, 540 })) { RequestSkills(true); SetNotice(L"重新讀取技能中…"); Redraw(); return; }

        if (HitRow(x, cy, 562)) {
            g_cfg.auto_assist = !g_cfg.auto_assist;
            MarkDirty(hwnd);
            SendNowOrNotice(g_cfg.auto_assist ? L"@autofarm set as 1" : L"@autofarm set as 0", g_cfg.auto_assist ? L"常駐輔助技能已開啟" : L"常駐輔助技能已關閉");
            Redraw();
            return;
        }
        for (int i = 0; i < 10; ++i) {
            int yy = 630 + i * 34;
            if (cy < yy || cy > yy + 28) continue;
            SupSlot s = ShownSup(i);
            if (s.id <= 0) return;
            int maxLv = LearnedLv(s.id, s.lv);
            if (x >= 222 && x <= 248) s.lv = ClampI(s.lv - 1, 1, maxLv);
            else if (x >= 296 && x <= 322) s.lv = ClampI(s.lv + 1, 1, maxLv);
            else if (x >= 330 && x <= 356) s.sp = ClampI(s.sp - 5, 0, 99);
            else if (x >= 436 && x <= 462) s.sp = ClampI(s.sp + 5, 0, 99);
            else if (x >= 470 && x <= CTL_R) s = { 0, 0, 0 };
            else return;
            EditSup(i, s);
            Redraw();
            return;
        }
        if (HitRect(x, cy, { LBL_L, 976, 340, 1008 })) { OpenDropdown(9, 976 - g_tabScrollY - 200, LBL_L, CTL_R); Redraw(); return; }
        if (HitRect(x, cy, { 350, 976, CTL_R, 1008 })) { RequestSkills(true); SetNotice(L"重新讀取技能中…"); Redraw(); return; }
    } else if (g_currentTab == 1) {
        // Tab 1: 補給 (吃水/治癒/目標/逃跑 + 10輔助道具 + 彈藥)
        if (HitRow(x, cy, 94)) {
            g_cfg.auto_potion = !g_cfg.auto_potion;
            MarkDirty(hwnd);
            SendNowOrNotice(g_cfg.auto_potion ? L"@autofarm set ap 1" : L"@autofarm set ap 0", g_cfg.auto_potion ? L"常駐自動吃水已開啟" : L"常駐自動吃水已關閉");
            Redraw();
            return;
        }
        if (StepButtons(hwnd, x, cy, 136, g_cfg.hp_pct, 0, 99, 5)) return;
        if (HitRow(x, cy, 176)) { OpenDropdown(1, 176 - g_tabScrollY + 34); Redraw(); return; }
        if (StepButtons(hwnd, x, cy, 216, g_cfg.hp2_pct, 0, 99, 5)) return;
        if (HitRow(x, cy, 256)) { OpenDropdown(16, 256 - g_tabScrollY + 34); Redraw(); return; }
        if (StepButtons(hwnd, x, cy, 296, g_cfg.sp_pct, 0, 99, 5)) return;
        if (HitRow(x, cy, 336)) { OpenDropdown(2, 336 - g_tabScrollY + 34); Redraw(); return; }
        if (StepButtons(hwnd, x, cy, 376, g_cfg.heal_hp_pct, 0, 99, 5)) return;
        if (HitRow(x, cy, 416)) { g_cfg.target_mode = (g_cfg.target_mode + 1) % 4; MarkDirty(hwnd); return; }
        if (HitRow(x, cy, 456)) { g_cfg.move_mode = (g_cfg.move_mode + 1) % 2; MarkDirty(hwnd); return; }
        if (cy >= 496 && cy <= 528) {
            int& v = g_cfg.fly_sec;
            if (HitMinus(x, cy, 496)) v = (v <= 3) ? 0 : (v > 60 ? v - 10 : v - 1);
            else if (HitPlus(x, cy, 496)) v = (v <= 0) ? 3 : (v >= 60 ? v + 10 : v + 1);
            else return;
            MarkDirty(hwnd);
            return;
        }
        if (StepButtons(hwnd, x, cy, 536, g_cfg.escape_hp_pct, 0, 99, 5)) return;
        if (StepButtons(hwnd, x, cy, 576, g_cfg.escape_mob, 0, 20, 1)) return;

        for (int i = 0; i < 10; ++i) {
            int yy = 646 + i * 32;
            if (cy < yy || cy > yy + 28 || x < 478 || x > CTL_R || g_itm[i] <= 0) continue;
            g_itm[i] = 0;
            swprintf_s(c, L"@autofarm item %d 0", i + 1);
            SendNowOrNotice(c, L"移除輔助道具中…");
            Redraw();
            return;
        }
        if (HitRect(x, cy, { LBL_L, 972, 250, 1004 })) { OpenDropdown(11, 972 - g_tabScrollY - 180, LBL_L, CTL_R); Redraw(); return; }
        if (HitRect(x, cy, { 258, 972, 388, 1004 })) {
            unsigned int nid = PromptItemId();
            if (nid > 0) {
                int s = -1;
                for (int i = 0; i < 10; ++i) if (g_itm[i] == 0) { s = i; break; }
                if (s < 0) SetNotice(L"輔助道具 10 格已滿，請先移除");
                else {
                    g_itm[s] = (int)nid;
                    swprintf_s(c, L"@autofarm item %d %u", s + 1, nid);
                    SendNowOrNotice(c, L"新增輔助道具中…");
                }
            }
            Redraw();
            return;
        }
        if (HitRect(x, cy, { 396, 972, CTL_R, 1004 })) {
            for (int i = 0; i < 10; ++i) g_itm[i] = 0;
            SendNowOrNotice(L"@autofarm item all 0", L"清除全部輔助道具中…");
            Redraw();
            return;
        }
        if (HitRect(x, cy, { CTL_L, 1043, 452, 1073 })) { OpenDropdown(12, 1043 - g_tabScrollY - 180); Redraw(); return; }
        if (HitRect(x, cy, { 458, 1043, CTL_R, 1073 })) {
            unsigned int nid = PromptItemId();
            if (nid > 0) {
                g_arrowEdit = g_arrowEditActive ? g_arrowEdit : g_cfgArrow;
                g_arrowEdit.id = (int)nid;
                g_arrowEdit.th = ClampI(g_arrowEdit.th, 10, 1000);
                g_arrowEdit.qty = ClampI(g_arrowEdit.qty, 100, 5000);
                EditArrow();
            }
            Redraw();
            return;
        }
        ArrowCfg ac = g_arrowEditActive ? g_arrowEdit : g_cfgArrow;
        bool changed = false;
        if (HitMinus(x, cy, 1082)) { ac.th = ClampI(ac.th - 10, 10, 1000); changed = true; }
        else if (HitPlus(x, cy, 1082)) { ac.th = ClampI(ac.th + 10, 10, 1000); changed = true; }
        else if (HitMinus(x, cy, 1122)) { ac.qty = ClampI(ac.qty - 100, 100, 5000); changed = true; }
        else if (HitPlus(x, cy, 1122)) { ac.qty = ClampI(ac.qty + 100, 100, 5000); changed = true; }
        if (changed) {
            if (ac.id == 0) { SetNotice(L"請先選擇彈藥種類"); return; }
            g_arrowEdit = ac;
            EditArrow();
            Redraw();
        }
    } else if (g_currentTab == 2) {
        // Tab 2: 拾取 (合併預設、開關、類型、黑白名單、附魔過濾)
        if (HitRect(x, cy, { LBL_L, 94, LBL_L + 168, 126 })) { g_lootSubTab = 0; g_tabScrollY = 0; Redraw(); return; }
        if (HitRect(x, cy, { LBL_L + 178, 94, LBL_L + 346, 126 })) { g_lootSubTab = 1; g_tabScrollY = 0; Redraw(); return; }

        if (g_lootSubTab == 0) {
            for (int i = 0; i < 4; ++i) {
                RECT rp = { LBL_L + i * 126, 158, LBL_L + i * 126 + 120, 188 };
                if (HitRect(x, cy, rp)) {
                    swprintf_s(c, L"@autofarm loot preset %d", i);
                    g_cfg.autoloot_mode = (i == 2) ? 0 : (i == 3 ? 4 : 6);
                    if (i != 3) { g_cfg.loot_force_card = 1; g_cfg.loot_force_shadow = 1; g_cfg.loot_keep_noopt = 1; }
                    if (i == 0) { g_lootRate = 0; g_lootType = 64 | 4096; }
                    else if (i == 1) { g_lootRate = 0; g_lootType = 1 | 4 | 8 | 64 | 2048 | 4096; }
                    else if (i == 2) { g_lootRate = 100; g_lootType = 0; }
                    else { g_lootRate = 0; g_lootType = 0; }
                    g_lootRateEdit = -1;
                    g_userChoseAlMode = false;
                    SendNowOrNotice(c, L"套用預設拾取方案中（已保留黑白名單）…");
                    Redraw();
                    return;
                }
            }
            for (int i = 0; i < 4; ++i) {
                RECT rt = { LBL_L + i * 126, 196, LBL_L + i * 126 + 120, 226 };
                if (HitRect(x, cy, rt)) {
                    if (i == 0) g_cfg.loot_force_card = !g_cfg.loot_force_card;
                    else if (i == 1) g_cfg.loot_force_shadow = !g_cfg.loot_force_shadow;
                    else if (i == 2) g_cfg.loot_keep_noopt = !g_cfg.loot_keep_noopt;
                    else g_cfg.loot_storage_manual = !g_cfg.loot_storage_manual;
                    MarkDirty(hwnd);
                    return;
                }
            }
            if (HitRow(x, cy, 236)) { g_cfg.loot_storage = !g_cfg.loot_storage; MarkDirty(hwnd); return; }
            int rate = g_lootRateEdit >= 0 ? g_lootRateEdit : g_lootRate;
            if (HitMinus(x, cy, 278) || HitPlus(x, cy, 278)) {
                int nr = ClampI(rate + (HitPlus(x, cy, 278) ? 1 : -1), 0, 100);
                if (nr != rate) {
                    g_lootRateEdit = nr; g_lootRateEditTick = GetTickCount();
                    g_cfg.autoloot_mode = -1;
                    swprintf_s(c, L"@autofarm loot rate %d", nr);
                    Debounce("lootrate", c);
                }
                Redraw();
                return;
            }
            for (int i = 0; i < 8; ++i) {
                RECT r = { LBL_L + (i % 4) * 126, 342 + (i / 4) * 34, LBL_L + (i % 4) * 126 + 120, 342 + (i / 4) * 34 + 30 };
                if (!HitRect(x, cy, r)) continue;
                bool on = (g_lootType & kLootTypes[i].bit) != 0;
                swprintf_s(c, L"@autofarm loot type %c%d", on ? L'-' : L'+', kLootTypes[i].type);
                g_lootType ^= kLootTypes[i].bit;
                g_cfg.autoloot_mode = -1;
                SendNowOrNotice(c, on ? L"移除拾取類型中…" : L"新增拾取類型中…");
                Redraw();
                return;
            }
            Tab2Layout t2 = CalcTab2Layout();
            for (int i = 0; i < (int)g_lootIds.size() && i < 40; ++i) {
                RECT r = { LBL_L + (i % 2) * 256, t2.wlGridY + (i / 2) * 30, LBL_L + (i % 2) * 256 + 248, t2.wlGridY + (i / 2) * 30 + 26 };
                if (!HitRect(x, cy, r) || x < r.right - 28) continue;
                unsigned int rid = g_lootIds[i];
                LootPendingErase(g_lootPendingAdd, rid);
                if (std::find(g_lootPendingRem.begin(), g_lootPendingRem.end(), rid) == g_lootPendingRem.end())
                    g_lootPendingRem.push_back(rid);
                g_lootIds.erase(g_lootIds.begin() + i);
                swprintf_s(c, L"@autofarm loot id -%u", rid);
                SendNowOrNotice(c, L"移除白名單道具中…");
                Redraw();
                return;
            }
            if (HitRect(x, cy, { LBL_L, t2.wlBtnsY, 250, t2.wlBtnsY + 32 })) { OpenDropdown(8, t2.wlBtnsY - g_tabScrollY - 200, LBL_L, CTL_R); Redraw(); return; }
            if (HitRect(x, cy, { 258, t2.wlBtnsY, 390, t2.wlBtnsY + 32 })) {
                unsigned int nid = PromptItemId();
                if (nid > 0) AddLootIdLocal(nid, L"以編號新增白名單中…");
                Redraw();
                return;
            }
            if (HitRect(x, cy, { 398, t2.wlBtnsY, CTL_R, t2.wlBtnsY + 32 })) {
                g_lootIds.clear(); g_lootPendingAdd.clear(); g_lootPendingRem.clear();
                SendNowOrNotice(L"@autofarm loot id reset", L"清空白名單中…");
                Redraw();
                return;
            }
            for (int i = 0; i < (int)g_lootBlIds.size() && i < 30; ++i) {
                RECT r = { LBL_L + (i % 2) * 256, t2.blGridY + (i / 2) * 30, LBL_L + (i % 2) * 256 + 248, t2.blGridY + (i / 2) * 30 + 26 };
                if (!HitRect(x, cy, r) || x < r.right - 28) continue;
                unsigned int rid = g_lootBlIds[i];
                LootPendingErase(g_lootBlPendingAdd, rid);
                if (std::find(g_lootBlPendingRem.begin(), g_lootBlPendingRem.end(), rid) == g_lootBlPendingRem.end())
                    g_lootBlPendingRem.push_back(rid);
                g_lootBlIds.erase(g_lootBlIds.begin() + i);
                swprintf_s(c, L"@autofarm loot bl -%u", rid);
                SendNowOrNotice(c, L"移除黑名單道具中…");
                Redraw();
                return;
            }
            if (HitRect(x, cy, { LBL_L, t2.blBtnsY, 250, t2.blBtnsY + 32 })) { OpenDropdown(15, t2.blBtnsY - g_tabScrollY - 200, LBL_L, CTL_R); Redraw(); return; }
            if (HitRect(x, cy, { 258, t2.blBtnsY, 390, t2.blBtnsY + 32 })) {
                unsigned int nid = PromptItemId();
                if (nid > 0) AddBlacklistIdLocal(nid, L"以編號新增黑名單中…");
                Redraw();
                return;
            }
            if (HitRect(x, cy, { 398, t2.blBtnsY, CTL_R, t2.blBtnsY + 32 })) {
                g_lootBlIds.clear(); g_lootBlPendingAdd.clear(); g_lootBlPendingRem.clear();
                SendNowOrNotice(L"@autofarm loot bl reset", L"清空黑名單中…");
                Redraw();
                return;
            }
        } else {
            RECT rKn = { LBL_L, 134, CTL_R, 164 };
            if (HitRect(x, cy, rKn)) {
                g_cfg.loot_keep_noopt = !g_cfg.loot_keep_noopt;
                MarkDirty(hwnd);
                return;
            }
            for (int p = 0; p < 7; ++p) {
                int col = p % 4;
                int row = p / 4;
                RECT r = { LBL_L + col * 126, 172 + row * 36, LBL_L + col * 126 + 120, 172 + row * 36 + 30 };
                if (HitRect(x, cy, r)) { g_optPartIdx = p; Redraw(); return; }
            }
            RECT rPartClr = { LBL_L + 3 * 126, 208, LBL_L + 3 * 126 + 120, 238 };
            if (HitRect(x, cy, rPartClr)) {
                GetPartMin(g_cfg, g_optPartIdx) = 0;
                GetPartMask(g_cfg, g_optPartIdx) = 0;
                GetPartVal(g_cfg, g_optPartIdx) = 0;
                MarkDirty(hwnd);
                return;
            }
            if (HitRow(x, cy, 248)) { OpenDropdown(14, 248 - g_tabScrollY + 34); Redraw(); return; }
            const PartOptDef& pod = kPartOptDefs[g_optPartIdx];
            for (int i = 0; i < pod.count; ++i) {
                RECT r = { LBL_L + (i % 4) * 126, 316 + (i / 4) * 36, LBL_L + (i % 4) * 126 + 120, 316 + (i / 4) * 36 + 30 };
                if (HitRect(x, cy, r)) {
                    GetPartMask(g_cfg, g_optPartIdx) ^= (1 << pod.bits[i]);
                    MarkDirty(hwnd);
                    return;
                }
            }
            int maxV = (g_optPartIdx == 0) ? 500 : 100;
            int stepV = (g_optPartIdx == 0) ? 10 : 5;
            if (StepButtons(hwnd, x, cy, 396 + OptGridShift(g_optPartIdx), GetPartVal(g_cfg, g_optPartIdx), 0, maxV, stepV)) return;

            RECT rAllClr = { LBL_L, 440 + OptGridShift(g_optPartIdx), CTL_R, 470 + OptGridShift(g_optPartIdx) };
            if (HitRect(x, cy, rAllClr)) {
                for (int p = 0; p < 7; ++p) {
                    GetPartMin(g_cfg, p) = 0;
                    GetPartMask(g_cfg, p) = 0;
                    GetPartVal(g_cfg, p) = 0;
                }
                MarkDirty(hwnd);
                return;
            }
        }
    } else if (g_currentTab == 3) {
        // Tab 3: 魔物 (一鍵防王 + 3x20 名單 + 手動ID)
        for (int i = 0; i < 3; ++i) {
            if (HitRect(x, cy, { LBL_L + i * 170, 118, LBL_L + i * 170 + 162, 150 })) {
                if (i == 0) g_cfg.flee_mvp = !g_cfg.flee_mvp;
                else if (i == 1) g_cfg.flee_mini = !g_cfg.flee_mini;
                else g_cfg.skip_boss = !g_cfg.skip_boss;
                MarkDirty(hwnd);
                return;
            }
        }
        for (int i = 0; i < 3; ++i) {
            if (HitRect(x, cy, { LBL_L + i * 170, 164, LBL_L + i * 170 + 162, 196 })) { g_listSel = i; g_tabScrollY = 0; Redraw(); return; }
        }
        MobList& l = g_lists[g_listSel];
        bool vipOk = g_vipLevel >= l.vip;
        Tab3Layout t3 = CalcTab3Layout();
        if (cy >= 206 && cy <= t3.btns2Y + 32 && !vipOk) {
            SetNotice(L"此名單需要 VIP 權限");
            Redraw();
            return;
        }
        if (HitRow(x, cy, 206)) {
            if (!l.on && l.ents.empty()) { SetNotice(L"請先新增至少一筆怪物再開啟"); Redraw(); return; }
            swprintf_s(c, L"@autofarm list %s %s", kListName[g_listSel], l.on ? L"off" : L"on");
            l.on = !l.on;
            SendNowOrNotice(c, l.on ? L"開啟名單中…" : L"關閉名單中…");
            Redraw();
            return;
        }
        for (int i = 0; i < (int)l.ents.size() && i < 20; ++i) {
            RECT r = { LBL_L + (i % 2) * 256, t3.listGridY + (i / 2) * 30, LBL_L + (i % 2) * 256 + 248, t3.listGridY + (i / 2) * 30 + 26 };
            if (!HitRect(x, cy, r) || x < r.right - 28) continue;
            swprintf_s(c, L"@autofarm list %s del %d", kListName[g_listSel], l.ents[i].id);
            l.ents.erase(l.ents.begin() + i);
            if (l.ents.empty()) l.on = 0;
            SendNowOrNotice(c, L"移除名單中…");
            Redraw();
            return;
        }
        if (HitRect(x, cy, { LBL_L, t3.btns1Y, 246, t3.btns1Y + 32 })) { RequestMobs(false); OpenDropdown(13, t3.btns1Y - g_tabScrollY - 150, LBL_L, CTL_R); Redraw(); return; }
        if (HitRect(x, cy, { 254, t3.btns1Y, 382, t3.btns1Y + 32 })) {
            unsigned int mid = PromptMobId();
            if (mid > 0) {
                if (l.ents.size() >= 20) SetNotice(L"名單最多 20 筆");
                else {
                    bool dup = false;
                    for (const auto& e : l.ents) if (e.id == (int)mid) dup = true;
                    if (dup) SetNotice(L"此魔物已在名單中");
                    else {
                        l.ents.push_back({ (int)mid, MobName((int)mid) });
                        swprintf_s(c, L"@autofarm list %s add %u", kListName[g_listSel], mid);
                        SendNowOrNotice(c, L"新增魔物 ID 到名單中…");
                    }
                }
            }
            Redraw();
            return;
        }
        if (HitRect(x, cy, { 390, t3.btns1Y, CTL_R, t3.btns1Y + 32 })) {
            l.ents.clear(); l.on = 0;
            swprintf_s(c, L"@autofarm list %s clear", kListName[g_listSel]);
            SendNowOrNotice(c, L"清空名單中…");
            Redraw();
            return;
        }
        if (HitRect(x, cy, { LBL_L, t3.btns2Y, CTL_R, t3.btns2Y + 32 })) { RequestMobs(true); SetNotice(L"讀取本地圖魔物中…"); Redraw(); return; }
    } else {
        // Tab 4: 方案 / 工具
        for (int i = 0; i < 3; ++i) {
            int yy = 122 + i * 44;
            if (HitRect(x, cy, { 250, yy + 3, 382, yy + 33 })) {
                if (!(g_profileMask & (1 << i))) { SetNotice(L"此方案尚未儲存設定"); return; }
                FlushDebounce(true);
                g_uiDirty = false;
                g_autoApplyTick = 0;
                swprintf_s(c, L"@autofarm profile load %d", i + 1);
                SendNowOrNotice(c, L"載入掛機方案中…");
                Redraw();
                return;
            }
            if (HitRect(x, cy, { 390, yy + 3, CTL_R - 4, yy + 33 })) {
                FlushDebounce(true);
                if (g_uiDirty) { ApplySettings(true); g_autoApplyTick = 0; }
                g_curProfile = i + 1;
                g_profileMask |= (1 << i);
                swprintf_s(c, L"@autofarm profile save %d", i + 1);
                SendNowOrNotice(c, L"保存目前設定為方案中…");
                Redraw();
                return;
            }
        }
        if (HitRow(x, cy, 288)) {
            g_cfg.auto_potion = !g_cfg.auto_potion;
            MarkDirty(hwnd);
            SendNowOrNotice(g_cfg.auto_potion ? L"@autofarm set ap 1" : L"@autofarm set ap 0", g_cfg.auto_potion ? L"常駐自動吃水已開啟" : L"常駐自動吃水已關閉");
            Redraw();
            return;
        }
        if (HitRow(x, cy, 328)) {
            g_cfg.auto_assist = !g_cfg.auto_assist;
            MarkDirty(hwnd);
            SendNowOrNotice(g_cfg.auto_assist ? L"@autofarm set as 1" : L"@autofarm set as 0", g_cfg.auto_assist ? L"常駐輔助技能已開啟" : L"常駐輔助技能已關閉");
            Redraw();
            return;
        }
        for (int i = 0; i < 4; ++i) {
            if (!HitRect(x, cy, { LBL_L + i * 126, 394, LBL_L + i * 126 + 120, 430 })) continue;
            if (g_vipLevel == 0) { SetNotice(L"遠程倉庫僅限 VIP 使用"); Redraw(); return; }
            swprintf_s(c, L"@autofarm storage %d", i);
            SendNowOrNotice(c, L"開啟倉庫中…");
            Redraw();
            return;
        }
        if (HitRect(x, cy, { LBL_L, 444, CTL_R, 484 })) {
            FlushDebounce(true);
            if (g_uiDirty) { ApplySettings(true); g_autoApplyTick = 0; }
            SendNowOrNotice(L"@autofarm butler", L"開啟隨身管家中…");
            Redraw();
            return;
        }
    }
}

static LRESULT CALLBACK SettingsWndProc(HWND hwnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    switch (msg) {
    case WM_MOUSEACTIVATE: return MA_NOACTIVATE; // 不搶遊戲焦點
    case WM_ERASEBKGND: return 1;
    case WM_PAINT: PaintSettings(hwnd); return 0;
    case WM_MOUSEMOVE: {
        int x = (short)LOWORD(lParam), y = (short)HIWORD(lParam);
        if (g_openDropdown != 0) {
            int nh = -1;
            if (x >= g_dropdownRect.left && x <= g_dropdownRect.right && y >= g_dropdownRect.top + 2 && y <= g_dropdownRect.bottom - 2)
                nh = (y - (g_dropdownRect.top + 2)) / 28 + g_dropdownScroll;
            if (nh != g_dropdownHoverIdx) { g_dropdownHoverIdx = nh; InvalidateRect(hwnd, &g_dropdownRect, FALSE); }
        }
        return 0;
    }
    case WM_MOUSEWHEEL: {
        if (g_openDropdown != 0) {
            int total = (int)GetCurrentDropdownOptions().size();
            int maxScroll = total > 7 ? total - 7 : 0;
            short d = GET_WHEEL_DELTA_WPARAM(wParam);
            if (d > 0 && g_dropdownScroll > 0) g_dropdownScroll--;
            else if (d < 0 && g_dropdownScroll < maxScroll) g_dropdownScroll++;
            InvalidateRect(hwnd, &g_dropdownRect, FALSE);
            return 0;
        } else {
            short d = GET_WHEEL_DELTA_WPARAM(wParam);
            int maxScroll = GetMaxTabScroll();
            if (maxScroll > 0) {
                int step = 40;
                if (d > 0) g_tabScrollY = max(0, g_tabScrollY - step);
                else if (d < 0) g_tabScrollY = min(maxScroll, g_tabScrollY + step);
                InvalidateRect(hwnd, NULL, FALSE);
            }
            return 0;
        }
        break;
    }
    case WM_LBUTTONDOWN:
        SettingsClick(hwnd, (short)LOWORD(lParam), (short)HIWORD(lParam));
        return 0;
    }
    return DefWindowProcW(hwnd, msg, wParam, lParam);
}

// ---------------------------------------------------------------------------
// 懸浮條：拖曳超過 4px 才算拖曳；放開且沒拖曳才算點擊
// ---------------------------------------------------------------------------
static void RepositionButton(HWND hwnd) {
    if (!g_hGameWnd || !IsWindow(g_hGameWnd)) return;
    bool show = !IsIconic(g_hGameWnd) && IsWindowVisible(g_hGameWnd) && InGame();
    if (!show) {
        if (IsWindowVisible(hwnd)) ShowWindow(hwnd, SW_HIDE);
        if (g_hSettingsWnd && IsWindowVisible(g_hSettingsWnd)) ShowWindow(g_hSettingsWnd, SW_HIDE);
        return;
    }
    if (g_bDragging) return;
    RECT gr;
    GetWindowRect(g_hGameWnd, &gr);
    int bx = gr.right + g_relX, by = gr.top + g_relY;
    bx = ClampI(bx, gr.left + 10, (int)gr.right - BTN_WIDTH - 10);
    by = ClampI(by, gr.top + 30, (int)gr.bottom - BTN_HEIGHT - 10);
    RECT cur;
    GetWindowRect(hwnd, &cur);
    if (!IsWindowVisible(hwnd) || cur.left != bx || cur.top != by)
        SetWindowPos(hwnd, HWND_TOPMOST, bx, by, BTN_WIDTH, BTN_HEIGHT, SWP_NOACTIVATE | SWP_SHOWWINDOW);
}

static void ButtonClick(HWND hwnd, int x) {
    if (x >= 164) { ShowSettings(hwnd); return; }
    if (!InGame()) { SetNotice(L"尚未偵測到地圖連線，請 2 秒後再按"); Log("click ignored: not in game"); return; }
    if (!g_helloOk) { SetNotice(L"與伺服器同步中，稍後再試"); EnqueueCmd(std::wstring(L"@autofarm ui ") + g_token, false); return; }
    EnqueueCmd(g_bAutofarmOn ? L"@autofarm stop" : L"@autofarm start"); // 狀態以伺服器回傳為準
    SetNotice(g_bAutofarmOn ? L"停止掛機中…" : L"啟動掛機中…");
}

static LRESULT CALLBACK BtnWndProc(HWND hwnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    switch (msg) {
    case WM_MOUSEACTIVATE: return MA_NOACTIVATE;
    case WM_ERASEBKGND: return 1;
    case WM_PAINT: PaintButton(hwnd); return 0;
    case WM_LBUTTONDOWN:
        g_btnPressed = true;
        g_bDragging = false;
        GetCursorPos(&g_ptPress);
        {
            RECT r;
            GetWindowRect(hwnd, &r);
            g_ptDragOffset.x = g_ptPress.x - r.left;
            g_ptDragOffset.y = g_ptPress.y - r.top;
        }
        SetCapture(hwnd);
        return 0;
    case WM_MOUSEMOVE:
        if (g_btnPressed) {
            POINT pt;
            GetCursorPos(&pt);
            if (!g_bDragging && (abs(pt.x - g_ptPress.x) > DRAG_THRESHOLD || abs(pt.y - g_ptPress.y) > DRAG_THRESHOLD))
                g_bDragging = true;
            if (g_bDragging && g_hGameWnd) {
                RECT gr;
                GetWindowRect(g_hGameWnd, &gr);
                int nx = ClampI(pt.x - g_ptDragOffset.x, gr.left + 10, (int)gr.right - BTN_WIDTH - 10);
                int ny = ClampI(pt.y - g_ptDragOffset.y, gr.top + 30, (int)gr.bottom - BTN_HEIGHT - 10);
                g_relX = nx - gr.right;
                g_relY = ny - gr.top;
                SetWindowPos(hwnd, HWND_TOPMOST, nx, ny, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE);
            }
        }
        return 0;
    case WM_LBUTTONUP:
        if (g_btnPressed) {
            bool wasDrag = g_bDragging;
            g_btnPressed = false;
            g_bDragging = false;
            ReleaseCapture();
            if (wasDrag) SavePosition();
            else ButtonClick(hwnd, (short)LOWORD(lParam));
        }
        return 0;
    case WM_CAPTURECHANGED:
        if (g_btnPressed && (HWND)lParam != hwnd) {
            if (g_bDragging) SavePosition();
            g_btnPressed = false;
            g_bDragging = false;
        }
        return 0;
    case WM_APP_SRVMSG:
        DrainInbox();
        return 0;
    case WM_APP_NOTICE: {
        std::wstring* p = (std::wstring*)lParam;
        if (p) { SetNotice(*p); delete p; }
        return 0;
    }
    case WM_APP_NETRESET:
        g_bAutofarmOn = false;
        g_remainSeconds = -2;
        g_vipLevel = -1;
        g_weightPct = 0;
        g_playerAp = 0;
        g_mapMode = 0;
        g_warnMask = 0;
        g_curProfile = 0;
        g_profileMask = 0;
        g_srvCfgValid = false;
        g_autoApplyTick = 0;
        g_debounce.clear();
        for (auto& e : g_supEdit) e.active = false;
        for (auto& e : g_atkEdit) e.active = false;
        g_arrowEditActive = false;
        g_lootRateEdit = -1;
        g_skillsLoaded = false;
        g_mobsLoaded = false;
        g_mapMobs.clear();
        InvalidateRect(hwnd, NULL, FALSE);
        return 0;
    case WM_TIMER:
        if (wParam == TIMER_SYNC) {
            static DWORD s_lastSec = 0, s_lastPaint = 0;
            static bool s_noticeShown = false;
            DWORD now = GetTickCount();
            if (!g_hGameWnd || !IsWindow(g_hGameWnd)) { PostQuitMessage(0); return 0; }
            if (now - s_lastSec >= 1000) {
                s_lastSec = now;
                if (g_bAutofarmOn && g_remainSeconds > 0) {
                    g_remainSeconds--;
                    if (g_remainSeconds == 0 && g_helloOk) RequestPoll(2000); // 本機倒數到 0 → 讀一次確認伺服器已停止
                    InvalidateRect(hwnd, NULL, FALSE);
                    if (g_hSettingsWnd && IsWindowVisible(g_hSettingsWnd)) InvalidateRect(g_hSettingsWnd, NULL, FALSE);
                }
            }
            bool na = NoticeActive();
            if (na != s_noticeShown || now - s_lastPaint >= 1000) { // 待送指令燈號/提示過期
                s_noticeShown = na;
                s_lastPaint = now;
                InvalidateRect(hwnd, NULL, FALSE);
                if (g_hSettingsWnd && IsWindowVisible(g_hSettingsWnd)) InvalidateRect(g_hSettingsWnd, NULL, FALSE);
            }
            if (!g_debounce.empty()) FlushDebounce(false); // 技能／道具等即時調整 0.7 秒後送出
            if (g_uiDirty && g_autoApplyTick && !g_applyPending && g_helloOk && InGame() && (now - g_autoApplyTick >= 800)) {
                ApplySettings(true);
            }
            ExpireEdits();
            RepositionButton(hwnd);
        }
        return 0;
    }
    return DefWindowProcW(hwnd, msg, wParam, lParam);
}

// ---------------------------------------------------------------------------
// UI 執行緒 / DLL 入口
// ---------------------------------------------------------------------------
static DWORD WINAPI UIThread(LPVOID) {
    InitDefaultPotions();
    for (int i = 0; i < 240 && !g_hGameWnd; ++i) { // 最多等 2 分鐘
        g_hGameWnd = FindGameWindow();
        if (!g_hGameWnd) Sleep(500);
    }
    if (!g_hGameWnd) { Log("game window not found"); return 0; }

    Log("game hwnd=%p", g_hGameWnd);

    CreateFonts();
    WNDCLASSEXW wc = { sizeof(WNDCLASSEXW) };
    wc.lpfnWndProc = BtnWndProc;
    wc.hInstance = g_hInstance;
    wc.lpszClassName = L"FreeRO_AutofarmBtn";
    wc.hCursor = LoadCursorW(NULL, IDC_ARROW);
    RegisterClassExW(&wc);
    WNDCLASSEXW ws = { sizeof(WNDCLASSEXW) };
    ws.lpfnWndProc = SettingsWndProc;
    ws.hInstance = g_hInstance;
    ws.lpszClassName = L"FreeRO_SettingsWnd";
    ws.hCursor = LoadCursorW(NULL, IDC_ARROW);
    RegisterClassExW(&ws);

    g_hBtnWnd = CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, L"FreeRO_AutofarmBtn", L"FreeRO Autofarm",
                                WS_POPUP, 0, 0, BTN_WIDTH, BTN_HEIGHT, g_hGameWnd, NULL, g_hInstance, NULL);
    if (!g_hBtnWnd) { DeleteFonts(); return 0; }
    SetTimer(g_hBtnWnd, TIMER_SYNC, 100, NULL);
    HANDLE hw = CreateThread(NULL, 0, CmdWorker, NULL, 0, NULL);
    if (hw) CloseHandle(hw);
    HANDLE hp = CreateThread(NULL, 0, PollWorker, NULL, 0, NULL);
    if (hp) CloseHandle(hp);
    HANDLE hk = CreateThread(NULL, 0, KeyWatchWorker, NULL, 0, NULL);
    if (hk) CloseHandle(hk);

    MSG msg;
    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    HWND b = g_hBtnWnd;
    g_hBtnWnd = NULL;
    if (g_hSettingsWnd && IsWindow(g_hSettingsWnd)) DestroyWindow(g_hSettingsWnd);
    if (b && IsWindow(b)) DestroyWindow(b);
    g_hSettingsWnd = NULL;
    DeleteFonts();
    return 0;
}

BOOL APIENTRY DllMain(HMODULE hModule, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(hModule);
        g_hInstance = hModule;
        InitializeCriticalSection(&g_cs);
        g_cmdEvent = CreateEventW(NULL, FALSE, FALSE, NULL);
        InitPaths();
        LoadConfig();
        ClampConfig(g_cfg);
        g_pollEvent = CreateEventW(NULL, FALSE, FALSE, NULL);
        MakeToken();
        Log("FreeRO_UI loaded");
        HANDLE h = CreateThread(NULL, 0, UIThread, NULL, 0, NULL);
        if (h) CloseHandle(h);
    }
    return TRUE;
}
