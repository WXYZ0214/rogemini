// talent_hook.cpp — 天賦樹浮動視窗 DLL（Win32 / x86，給 32 位元 freero.exe 用）
//
// - DllMain 開一條背景執行緒：建立置頂、無邊框的視窗 + WebView2，載入 <DLL 目錄>\web\index.html
// - Alt+T：WH_KEYBOARD_LL 掛鉤；只有前景視窗屬於本行程（遊戲或天賦視窗）時才切換並吃掉按鍵
// - 網頁 postMessage("learn#id" / "info" / "reset") → 本階段只寫 log（talent_hook.log）
// - TalentPostToJs()：C++ → window.onTalentMessage(line)，日後接伺服器回覆
// - 設定檔：<DLL 目錄>\talent.ini（[talent] 區段）
//
// 本階段封包收發：見下方 namespace net（行內 hook ws2_32 send/recv/connect）。

#include <winsock2.h>
#include <windows.h>
#include <windowsx.h>
#include <shlobj.h>
#include <shlwapi.h>
#include <wrl.h>
#include <atomic>
#include <cstdarg>
#include <cstdio>
#include <memory>
#include <map>
#include <mutex>
#include <string>
#include <vector>
#include <cstring>
#include "WebView2.h"

using Microsoft::WRL::Callback;
using Microsoft::WRL::ComPtr;

#define TALENT_API extern "C" __declspec(dllexport)

typedef void(__cdecl* TalentMsgCallback)(const wchar_t* msg);

namespace {

constexpr wchar_t kWndClass[]    = L"FreeRO_TalentOverlay";
constexpr wchar_t kVirtualHost[] = L"talent.freero";
constexpr wchar_t kOrigin[]      = L"https://talent.freero/";
constexpr wchar_t kStartUrl[]    = L"https://talent.freero/index.html";
constexpr int kTitleH = 28;   // 自繪標題列高度（可拖曳）
constexpr int kBorder = 4;    // 外框（可拉大小）
constexpr int kCloseW = 40;   // 右上關閉鈕寬度
constexpr int kGrip   = 6;    // 邊緣拉伸判定寬度
constexpr UINT_PTR kTimerWatch = 1;

enum : UINT {
    WM_APP_TOGGLE = WM_APP + 1,
    WM_APP_SHOW,     // wParam: 0 隱藏 / 1 顯示
    WM_APP_POSTJS,   // lParam: std::wstring*（接收端 delete）
    WM_APP_EXEC,     // lParam: std::shared_ptr<ExecReq>*（接收端 delete）
    WM_APP_CAPTURE,  // lParam: std::wstring*（接收端 delete）
    WM_APP_QUIT,
};

struct Config {
    int width = 900;
    int height = 640;
    int opacity = 255;   // < 255 時整窗半透明（WS_EX_LAYERED）
    bool topMost = true;
    bool startVisible = false;
    bool keyboardHook = true;
    bool devTools = false;
    std::wstring webDir;
};

struct ExecReq {
    std::wstring script;
    std::wstring result;
    HANDLE done = nullptr;
    ~ExecReq() { if (done) CloseHandle(done); }
};

HMODULE g_module;
std::wstring g_dir;   // DLL 所在資料夾（含結尾 '\'）
Config g_cfg;
HANDLE g_thread;
DWORD g_threadId;
std::atomic<HWND> g_wnd{nullptr};
std::atomic<bool> g_started{false};
std::atomic<bool> g_visible{false};
std::atomic<bool> g_navDone{false};
std::atomic<TalentMsgCallback> g_msgCb{nullptr};
HHOOK g_kbHook;
bool g_quitting;
bool g_placed;
bool g_hoverClose;
HFONT g_font;
ComPtr<ICoreWebView2Controller> g_controller;
ComPtr<ICoreWebView2> g_webview;
std::vector<std::wstring> g_pendingJs;   // 網頁載入完成前收到的 onTalentMessage，載完再補送
std::mutex g_logMu;

// ---------------------------------------------------------------- log

std::string ToUtf8(const std::wstring& w) {
    if (w.empty()) return {};
    int n = WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), nullptr, 0, nullptr, nullptr);
    std::string s(n, '\0');
    WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), &s[0], n, nullptr, nullptr);
    return s;
}

void Log(const wchar_t* fmt, ...) {
    wchar_t body[2048];
    va_list ap;
    va_start(ap, fmt);
    _vsnwprintf_s(body, _TRUNCATE, fmt, ap);
    va_end(ap);

    SYSTEMTIME st;
    GetLocalTime(&st);
    wchar_t line[2200];
    swprintf_s(line, L"%04d-%02d-%02d %02d:%02d:%02d.%03d [%5lu] %s\r\n", st.wYear, st.wMonth, st.wDay,
               st.wHour, st.wMinute, st.wSecond, st.wMilliseconds, GetCurrentThreadId(), body);
    OutputDebugStringW(line);

    std::string u = ToUtf8(line);
    std::lock_guard<std::mutex> lk(g_logMu);
    HANDLE h = CreateFileW((g_dir + L"talent_hook.log").c_str(), FILE_APPEND_DATA,
                           FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h != INVALID_HANDLE_VALUE) {
        DWORD written;
        WriteFile(h, u.data(), (DWORD)u.size(), &written, nullptr);
        CloseHandle(h);
    }
}

// ---------------------------------------------------------------- 設定

void LoadConfig() {
    const std::wstring ini = g_dir + L"talent.ini";
    auto geti = [&](const wchar_t* key, int def) {
        return (int)GetPrivateProfileIntW(L"talent", key, def, ini.c_str());
    };
    g_cfg.width        = max(480, geti(L"Width", 900));
    g_cfg.height       = max(360, geti(L"Height", 640));
    g_cfg.opacity      = min(255, max(60, geti(L"Opacity", 255)));
    g_cfg.topMost      = geti(L"TopMost", 1) != 0;
    g_cfg.startVisible = geti(L"StartVisible", 0) != 0;
    g_cfg.keyboardHook = geti(L"KeyboardHook", 1) != 0;
    g_cfg.devTools     = geti(L"DevTools", 0) != 0;

    wchar_t buf[MAX_PATH] = {};
    GetPrivateProfileStringW(L"talent", L"WebDir", L"web", buf, MAX_PATH, ini.c_str());
    g_cfg.webDir = PathIsRelativeW(buf) ? g_dir + buf : std::wstring(buf);
}

// ---------------------------------------------------------------- 視窗工具

HWND Wnd() { return g_wnd.load(); }

struct FindCtx { DWORD pid; HWND best; LONGLONG area; };

BOOL CALLBACK FindGameEnum(HWND h, LPARAM lp) {
    auto* c = reinterpret_cast<FindCtx*>(lp);
    DWORD pid = 0;
    GetWindowThreadProcessId(h, &pid);
    if (pid != c->pid || h == Wnd() || !IsWindowVisible(h) || GetWindow(h, GW_OWNER)) return TRUE;
    RECT r;
    GetWindowRect(h, &r);
    LONGLONG a = (LONGLONG)(r.right - r.left) * (r.bottom - r.top);
    if (a > c->area) { c->area = a; c->best = h; }
    return TRUE;
}

// 本行程中最大的可見頂層視窗（遊戲時是 freero 主視窗；talent_host 時是模擬視窗）
HWND FindGameWindow() {
    FindCtx c{GetCurrentProcessId(), nullptr, 0};
    EnumWindows(FindGameEnum, reinterpret_cast<LPARAM>(&c));
    return c.best;
}

bool ForegroundIsOurs() {
    HWND fg = GetForegroundWindow();
    if (!fg) return false;
    DWORD pid = 0;
    GetWindowThreadProcessId(fg, &pid);
    return pid == GetCurrentProcessId();
}

void ResizeWebView() {
    HWND w = Wnd();
    if (!g_controller || !w) return;
    RECT rc;
    GetClientRect(w, &rc);
    RECT b{kBorder, kTitleH, max((LONG)kBorder, rc.right - kBorder), max((LONG)kTitleH, rc.bottom - kBorder)};
    g_controller->put_Bounds(b);
}

void PlaceWindow() {
    HWND w = Wnd();
    HWND game = FindGameWindow();
    RECT anchor{};
    if (game && !IsIconic(game)) GetWindowRect(game, &anchor);

    HMONITOR mon = MonitorFromWindow(game ? game : w, MONITOR_DEFAULTTOPRIMARY);
    MONITORINFO mi{sizeof(mi)};
    GetMonitorInfoW(mon, &mi);
    const RECT& work = mi.rcWork;
    if (IsRectEmpty(&anchor)) anchor = work;

    int width  = min(g_cfg.width, (int)(work.right - work.left));
    int height = min(g_cfg.height, (int)(work.bottom - work.top));
    int x = anchor.left + ((anchor.right - anchor.left) - width) / 2;
    int y = anchor.top + ((anchor.bottom - anchor.top) - height) / 2;
    x = max((int)work.left, min(x, (int)work.right - width));
    y = max((int)work.top, min(y, (int)work.bottom - height));
    SetWindowPos(w, nullptr, x, y, width, height, SWP_NOZORDER | SWP_NOACTIVATE);
    Log(L"[視窗] 位置 (%d,%d) %dx%d，對齊視窗 %p", x, y, width, height, game);
}

void ShowOverlay(bool show) {
    HWND w = Wnd();
    if (!w) return;
    if (show) {
        if (!g_placed) { PlaceWindow(); g_placed = true; }
        SetWindowPos(w, g_cfg.topMost ? HWND_TOPMOST : HWND_TOP, 0, 0, 0, 0,
                     SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW);
        SetForegroundWindow(w);
        if (g_controller) {
            g_controller->put_IsVisible(TRUE);
            g_controller->MoveFocus(COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC);
        }
    } else {
        if (g_controller) g_controller->put_IsVisible(FALSE);
        ShowWindow(w, SW_HIDE);
        if (HWND game = FindGameWindow()) SetForegroundWindow(game);
    }
    g_visible = show;
    Log(L"[視窗] %s", show ? L"顯示" : L"隱藏");
}

// ---------------------------------------------------------------- C++ → JS

std::wstring JsQuote(const std::wstring& s) {
    std::wstring o = L"\"";
    for (wchar_t c : s) {
        switch (c) {
        case L'\\': o += L"\\\\"; break;
        case L'"':  o += L"\\\""; break;
        case L'\n': o += L"\\n"; break;
        case L'\r': o += L"\\r"; break;
        case L'<':  o += L"\\u003c"; break;
        case L'>':  o += L"\\u003e"; break;
        case 0x2028: o += L"\\u2028"; break;
        case 0x2029: o += L"\\u2029"; break;
        default:
            if (c < 0x20) { wchar_t b[8]; swprintf_s(b, L"\\u%04x", c); o += b; }
            else o += c;
        }
    }
    return o + L"\"";
}

void RunOnTalentMessage(const std::wstring& line) {
    if (!g_webview || !g_navDone) {
        g_pendingJs.push_back(line);
        Log(L"[JS] 網頁尚未載入，排隊：%s", line.c_str());
        return;
    }
    std::wstring js = L"window.onTalentMessage&&window.onTalentMessage(" + JsQuote(line) + L");";
    HRESULT hr = g_webview->ExecuteScript(js.c_str(), nullptr);
    Log(L"[JS] onTalentMessage(%s) hr=0x%08X", line.c_str(), hr);
}

// ================================================================ 封包收發（net）
//
// 目標：在 freero.exe 行程內攔截 ws2_32 的 recv/send/connect，用遊戲既有連線收送天賦私訊。
//   - 送：WebMessage(learn#id/info/reset) → 組 0x0096 私訊封包（對象 NPC:TalentCore）從遊戲 socket 送出
//   - 收：recv 攔到 0x008E 且負載開頭為 "[TALENT]" → 轉給網頁，並從回給遊戲的資料流移除（不進聊天框）
//
// ★ 此段必須注入進 freero 才會真的生效；在 talent_host／非 freero 環境 InstallNetHooks 找不到
//   ws2_32 → 自動停用（g_netReady=false），SendWhisper 只記錄、Hook 不安裝，不影響脫機自測。
//
// ★★★ 根因（2026-10-07 實機追查，見 天賦系統.md）：
//   原本用「IAT hook」改 freero 匯入表的 send/recv 槽，但 freero 在網路初始化時用
//   GetProcAddress("send")/("recv") 把真正函式位址【快取到自己的全域變數】
//   （send→[0x11D4D1C]、recv→[0x11D4D20]），之後一律 `call dword ptr [那個全域]`；
//   IAT 槽只在 GetProcAddress 失敗時當 fallback。→ 改 IAT 根本不會被呼叫到（Hook 從未觸發）。
//   connect（序號 4）則是直接 `call dword ptr [IAT]`，IAT hook 對它本來有效，但為求一致也走行內。
//
//   解法：改用【行內 hook／trampoline】直接改 ws2_32.dll 匯出函式「入口」的前 5 bytes 成
//   `E9 rel32` 跳到我們的 Hook；不論呼叫端是走 IAT 還是快取指標，最終都會進到被改過的入口。
//   Windows 的 send/recv/connect 入口都是標準 hotpatch prologue（8B FF 55 8B EC，正好 5 bytes），
//   可乾淨地切出 5 bytes 做 trampoline（原 5 bytes + jmp 回入口+5）。prologue 不吻合時保守跳過。
//
// 封包格式（已對照伺服端原碼，PACKETVER 20250716、明文無混淆）：
//   客→服 私訊 0x0096（clif_parse_WisMessage）：
//     WORD 0x0096 | WORD packetLength | char target[24]（位移 4）| char message[]（位移 28，含 null）
//     packetLength = 28 + strlen(message) + 1；target 以 "NPC:" 開頭 → 觸發該 NPC OnWhisperGlobal
//   服→客 訊息 0x008E（ZC_NOTIFY_PLAYERCHAT，clif_displaymessage 走這）：
//     WORD 0x008E | WORD len(=5+strlen) | char message[]（位移 4，含 null）
//     玩家自己說話也是 0x008E 但一定有「名字 : 」前綴，故開頭就是 "[TALENT]" 必為伺服器送的
//
// 收包策略（不需完整封包長度表，降低切錯斷線風險）：
//   0x008E 自帶長度，且 "[TALENT]" 是極罕見的 8 位元組標記；因此只在資料流中「定位」0x008E+[TALENT]
//   封包，其餘位元組一律原樣直通，不嘗試解析其他封包長度。無法確定時一律保守直通（最壞只是 [TALENT]
//   那行出現在聊天框，不會斷線）。跨 recv 的殘尾用 carry 暫存、下回合接續。
namespace net {

typedef int (WSAAPI* PFN_send)(SOCKET, const char*, int, int);
typedef int (WSAAPI* PFN_recv)(SOCKET, char*, int, int);
typedef int (WSAAPI* PFN_connect)(SOCKET, const struct sockaddr*, int);

constexpr WORD kPktWhisper = 0x0096;   // CZ_WHISPER（客→服）
constexpr WORD kPktChat    = 0x008E;   // ZC_NOTIFY_PLAYERCHAT（服→客）
constexpr int  kNameLength = 24;       // NAME_LENGTH
constexpr int  kMarkerLen  = 8;        // "[TALENT]"
constexpr int  kMaxTalentPkt = 1024;   // TALENT 封包長度上限（防誤判吞資料）
const char     kMarker[kMarkerLen] = {'[','T','A','L','E','N','T',']'};

std::atomic<PFN_send>    g_origSend{nullptr};     // trampoline → 原始 send
std::atomic<PFN_recv>    g_origRecv{nullptr};     // trampoline → 原始 recv
std::atomic<PFN_connect> g_origConnect{nullptr};  // trampoline → 原始 connect
std::atomic<SOCKET>   g_mapSock{INVALID_SOCKET};  // connect 到 map 埠（5121/5122）認定的遊戲連線（權威）
std::atomic<SOCKET>   g_lastSendSock{INVALID_SOCKET};  // 最近一次 send 用的 socket（備援；map 未認定時用）
std::atomic<bool>     g_netReady{false};
std::atomic<bool>     g_loggedSend{false};
std::atomic<bool>     g_loggedRecv{false};

// 每條 socket 的收包狀態（通常只有目前連線一條）：
//   carry = 可能是 TALENT 封包開頭、尚未收齊的殘尾；pend = 已解析、待交給遊戲的直通位元組
struct Stream { std::string carry; std::string pend; };
std::map<SOCKET, Stream> g_streams;
std::mutex g_netMu;   // 保護 g_streams（recv 可能在遊戲網路執行緒）

// 收到完整 [TALENT] 封包 → 轉成 UTF-16 丟給網頁（和 TalentPostToJs 同路：PostMessage 到視窗執行緒）
void EmitTalent(const char* msg, size_t bytes) {
    size_t slen = bytes;
    while (slen > 0 && msg[slen - 1] == '\0') --slen;   // 去尾端 null
    int wlen = MultiByteToWideChar(CP_ACP, 0, msg, (int)slen, nullptr, 0);
    std::wstring w((size_t)wlen, L'\0');
    if (wlen > 0) MultiByteToWideChar(CP_ACP, 0, msg, (int)slen, &w[0], wlen);
    Log(L"[NET] 攔截伺服器 TALENT 回覆：%s", w.c_str());
    HWND h = Wnd();
    auto* s = new std::wstring(std::move(w));
    if (!h || !PostMessageW(h, WM_APP_POSTJS, 0, reinterpret_cast<LPARAM>(s))) delete s;
}

// 掃描 work：把直通位元組塞進 st.pend，抽掉完整 [TALENT] 封包，殘尾（可能是半個封包）放回 st.carry
void ScanStream(const std::string& work, Stream& st) {
    const char* p = work.data();
    const size_t N = work.size();
    size_t i = 0;
    while (i < N) {
        // 找下一個 0x8E 0x00（0x008E 的小端）
        size_t j = i;
        bool found = false;
        for (; j + 1 < N; ++j) {
            if ((unsigned char)p[j] == 0x8E && (unsigned char)p[j + 1] == 0x00) { found = true; break; }
        }
        if (!found) {
            // 沒有候選；若最後一個位元組是 0x8E，可能是下回合 0x8E|0x00 的開頭 → 保留
            if (N > i && (unsigned char)p[N - 1] == 0x8E) {
                st.pend.append(p + i, (N - 1) - i);
                st.carry.assign(1, (char)0x8E);
            } else {
                st.pend.append(p + i, N - i);
            }
            return;
        }
        st.pend.append(p + i, j - i);           // 候選之前的位元組直通
        size_t avail = N - j;
        if (avail < 4) { st.carry.assign(p + j, avail); return; }   // 連 4 位元組 header 都不夠 → 保留
        WORD L = (WORD)((unsigned char)p[j + 2] | ((unsigned char)p[j + 3] << 8));
        size_t cmp = min((size_t)kMarkerLen, avail - 4);
        if (cmp > 0 && memcmp(p + j + 4, kMarker, cmp) != 0) {
            st.pend.push_back(p[j]); i = j + 1; continue;           // 確定不是 [TALENT] → 直通 1 byte 再找
        }
        if (avail - 4 < (size_t)kMarkerLen) { st.carry.assign(p + j, avail); return; }  // marker 未收齊 → 保留
        if (L < 5 || L > kMaxTalentPkt) {       // marker 吻合但長度不合理 → 保守當非我方
            st.pend.push_back(p[j]); i = j + 1; continue;
        }
        if (avail < L) { st.carry.assign(p + j, avail); return; }   // 封包還沒收完 → 保留
        EmitTalent(p + j + 4, (size_t)L - 4);   // 完整 [TALENT] 封包：抽訊息給網頁、從串流移除
        i = j + L;
    }
}

// 在原始 recv 之後呼叫：把攔截後要交給遊戲的位元組寫回 buf，回傳實際長度
int FilterRecv(SOCKET s, char* buf, int len, int n) {
    // 只掃描遊戲 map 連線（避免掃到 libcurl／HTTP 等其他 socket，省 CPU 也更安全）；
    // 若尚未認定 map socket（connect 埠非 5121/5122），退化為全掃以確保仍能收到 [TALENT]
    SOCKET mapSock = g_mapSock.load();
    if (mapSock != INVALID_SOCKET && s != mapSock) return n;

    std::lock_guard<std::mutex> lk(g_netMu);
    Stream& st = g_streams[s];
    if (n > 0) {
        std::string work;
        work.reserve(st.carry.size() + (size_t)n);
        work = st.carry;
        st.carry.clear();
        work.append(buf, (size_t)n);
        ScanStream(work, st);
    }
    if (!st.pend.empty()) {                     // 有直通位元組就交付（受 len 上限）
        int k = (int)min((size_t)len, st.pend.size());
        memcpy(buf, st.pend.data(), (size_t)k);
        st.pend.erase(0, (size_t)k);
        return k;
    }
    if (n == 0) { g_streams.erase(s); return 0; }       // 連線關閉
    if (n < 0) return n;                                 // 原本就沒資料（WouldBlock/錯誤），保留 LastError
    // n>0 但全被攔截或全是殘尾 → 假裝這回合沒資料（假設非阻塞 socket；RO 用非阻塞＋select）
    SetLastError(WSAEWOULDBLOCK);
    return SOCKET_ERROR;
}

int WSAAPI Hook_send(SOCKET s, const char* buf, int len, int flags) {
    if (!g_loggedSend.exchange(true))
        Log(L"[NET] Hook_send 首次觸發 socket=%Iu len=%d（行內 hook 生效）", (SIZE_T)s, len);
    g_lastSendSock.store(s);                      // 備援：記住遊戲用來送資料的 socket
    PFN_send orig = g_origSend.load();
    return orig ? orig(s, buf, len, flags) : SOCKET_ERROR;
}

int WSAAPI Hook_recv(SOCKET s, char* buf, int len, int flags) {
    PFN_recv orig = g_origRecv.load();
    if (!orig) return SOCKET_ERROR;
    if (!g_loggedRecv.exchange(true))
        Log(L"[NET] Hook_recv 首次觸發 socket=%Iu len=%d（行內 hook 生效）", (SIZE_T)s, len);
    int n = orig(s, buf, len, flags);
    return FilterRecv(s, buf, len, n);
}

// 攔 connect：遊戲連到 map（測服 127.0.0.1:5122 / 正式 :5121）時記下 socket 當權威遊戲連線。
// sockaddr.sa_data[0..1]=埠（big-endian）、sa_data[2..5]=IPv4；手動解析避免相依 ws2_32.lib。
int WSAAPI Hook_connect(SOCKET s, const struct sockaddr* name, int namelen) {
    if (name && namelen >= 16) {
        const unsigned char* d = reinterpret_cast<const unsigned char*>(name->sa_data);
        WORD port = (WORD)((d[0] << 8) | d[1]);
        Log(L"[NET] connect socket=%Iu → %u.%u.%u.%u:%u", (SIZE_T)s, d[2], d[3], d[4], d[5], port);
        if (port == 5122 || port == 5121) {      // map-server 埠（測服／正式）→ 認定為遊戲連線
            g_mapSock.store(s);
            Log(L"[NET] 認定為 map 連線（socket=%Iu，私訊將從這送出）", (SIZE_T)s);
        }
    }
    PFN_connect orig = g_origConnect.load();
    return orig ? orig(s, name, namelen) : SOCKET_ERROR;
}

// 組 0x0096 私訊封包，對象 NPC:TalentCore，內容 message（learn#id / info / reset，純 ASCII），從遊戲 socket 送出
bool SendWhisper(const std::wstring& message) {
    PFN_send send = g_origSend.load();
    SOCKET s = g_mapSock.load();                  // 優先用 connect 認定的 map 連線
    if (s == INVALID_SOCKET) s = g_lastSendSock.load();   // 備援：最近一次 send 的 socket
    if (!g_netReady.load() || !send || s == INVALID_SOCKET) {
        // 未注入遊戲 / 尚未取得連線時的 fallback：只記錄（脫機自測屬正常）
        Log(L"[NET] 未注入或未取得連線，僅記錄「%s」（未注入時的預期行為）", message.c_str());
        return false;
    }
    char msg[64] = {};
    int mlen = WideCharToMultiByte(CP_ACP, 0, message.c_str(), (int)message.size(),
                                   msg, (int)sizeof(msg) - 1, nullptr, nullptr);
    if (mlen <= 0) return false;
    msg[mlen] = '\0';

    // packetLength = 4(header) + 24(target) + mlen + 1(訊息結尾 null) = 28 + strlen + 1
    WORD pktLen = (WORD)(4 + kNameLength + mlen + 1);
    std::vector<char> pkt((size_t)pktLen, 0);
    pkt[0] = (char)(kPktWhisper & 0xFF);
    pkt[1] = (char)((kPktWhisper >> 8) & 0xFF);
    pkt[2] = (char)(pktLen & 0xFF);
    pkt[3] = (char)((pktLen >> 8) & 0xFF);
    strncpy_s(&pkt[4], kNameLength, "NPC:TalentCore", _TRUNCATE);   // target[24]，其餘 0（vector 已清零）
    memcpy(&pkt[4 + kNameLength], msg, (size_t)mlen);               // message（位移 28）
    // pkt[4 + kNameLength + mlen] 已是 0（結尾 null）

    int sent = send(s, pkt.data(), (int)pktLen, 0);
    Log(L"[NET] 送出私訊 NPC:TalentCore「%s」len=%d sent=%d", message.c_str(), (int)pktLen, sent);
    return sent == (int)pktLen;
}

// 行內 hook：把 target 函式入口前 5 bytes 改成 `E9 rel32` 跳到 hook；回傳可當「原始函式」呼叫的
// trampoline（原 5 bytes + jmp 回 target+5），失敗回 nullptr。
//   僅支援標準 hotpatch prologue（8B FF 55 8B EC，正好 5 bytes），不吻合時保守跳過（回 nullptr）。
//   send/recv/connect 在 Windows ws2_32 皆為此 prologue，可乾淨切出 trampoline 不需反組譯器。
void* InstallInlineHook(void* target, void* hook, const char* tag) {
    static const BYTE kProlog[5] = {0x8B, 0xFF, 0x55, 0x8B, 0xEC};   // mov edi,edi; push ebp; mov ebp,esp
    BYTE* t = reinterpret_cast<BYTE*>(target);
    if (!t) return nullptr;
    if (memcmp(t, kProlog, 5) != 0) {
        Log(L"[NET] %S 入口非 hotpatch prologue（%02X %02X %02X %02X %02X）→ 保守跳過行內 hook",
            tag, t[0], t[1], t[2], t[3], t[4]);
        return nullptr;
    }
    BYTE* tramp = reinterpret_cast<BYTE*>(
        VirtualAlloc(nullptr, 16, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE));
    if (!tramp) { Log(L"[NET] %S trampoline 配置失敗", tag); return nullptr; }
    memcpy(tramp, t, 5);                                       // 原始 5 bytes
    tramp[5] = 0xE9;                                           // jmp 回 target+5
    *reinterpret_cast<DWORD*>(tramp + 6) = (DWORD)((t + 5) - (tramp + 10));
    FlushInstructionCache(GetCurrentProcess(), tramp, 16);

    DWORD prot = 0;
    if (!VirtualProtect(t, 5, PAGE_EXECUTE_READWRITE, &prot)) {
        Log(L"[NET] %S VirtualProtect 失敗 err=%lu", tag, GetLastError());
        VirtualFree(tramp, 0, MEM_RELEASE);
        return nullptr;
    }
    t[0] = 0xE9;                                               // target 入口改跳 hook
    *reinterpret_cast<DWORD*>(t + 1) = (DWORD)((BYTE*)hook - (t + 5));
    VirtualProtect(t, 5, prot, &prot);
    FlushInstructionCache(GetCurrentProcess(), t, 5);
    return tramp;                                              // 當作原始函式呼叫（跑原 prologue 再續原函式）
}

// 安裝 send/recv/connect 行內 hook（直接改 ws2_32.dll 匯出入口，不論呼叫端走 IAT 或快取指標都會進來）
void InstallNetHooks() {
    HMODULE ws2 = GetModuleHandleW(L"ws2_32.dll");
    if (!ws2) ws2 = LoadLibraryW(L"ws2_32.dll");
    if (!ws2) {
        Log(L"[NET] 找不到 ws2_32.dll（非 freero 環境屬正常），不安裝網路 hook");
        return;
    }
    void* pSend    = reinterpret_cast<void*>(GetProcAddress(ws2, "send"));
    void* pRecv    = reinterpret_cast<void*>(GetProcAddress(ws2, "recv"));
    void* pConnect = reinterpret_cast<void*>(GetProcAddress(ws2, "connect"));

    void* tSend    = pSend    ? InstallInlineHook(pSend,    reinterpret_cast<void*>(&Hook_send),    "send")    : nullptr;
    void* tRecv    = pRecv    ? InstallInlineHook(pRecv,    reinterpret_cast<void*>(&Hook_recv),    "recv")    : nullptr;
    void* tConnect = pConnect ? InstallInlineHook(pConnect, reinterpret_cast<void*>(&Hook_connect), "connect") : nullptr;

    if (tSend)    g_origSend.store(reinterpret_cast<PFN_send>(tSend));
    if (tRecv)    g_origRecv.store(reinterpret_cast<PFN_recv>(tRecv));
    if (tConnect) g_origConnect.store(reinterpret_cast<PFN_connect>(tConnect));

    if (tSend && tRecv) {
        g_netReady.store(true);
        Log(L"[NET] 行內 hook 安裝成功（send=%p recv=%p connect=%p）→ 可收送天賦封包",
            pSend, pRecv, pConnect);
    } else {
        Log(L"[NET] 行內 hook 未完整安裝（send=%p recv=%p connect=%p）；非 freero 環境屬正常，只記錄不送封包",
            pSend, pRecv, pConnect);
    }
}

}  // namespace net

// ---------------------------------------------------------------- JS → C++

// 只接受 info / reset / learn#<1..99999>，其餘一律拒絕（避免網頁被塞奇怪內容後轉送伺服器）
bool ParseTalentCommand(const std::wstring& m, std::wstring& action, int& id) {
    id = 0;
    if (m == L"info" || m == L"reset") { action = m; return true; }
    if (m.size() > 6 && m.size() <= 11 && m.compare(0, 6, L"learn#") == 0) {
        for (size_t i = 6; i < m.size(); ++i)
            if (m[i] < L'0' || m[i] > L'9') return false;
        id = _wtoi(m.c_str() + 6);
        if (id < 1 || id > 99999) return false;
        action = L"learn";
        return true;
    }
    return false;
}

void OnWebMessage(const std::wstring& m) {
    std::wstring action;
    int id = 0;
    if (!ParseTalentCommand(m, action, id)) {
        Log(L"[WebMessage] 拒絕不合法內容（長度 %u）", (unsigned)m.size());
        return;
    }
    Log(L"[WebMessage] 收到「%s」 action=%s id=%d → 轉送伺服器（私訊 NPC:TalentCore）", m.c_str(), action.c_str(), id);
    net::SendWhisper(m);
    if (TalentMsgCallback cb = g_msgCb.load()) cb(m.c_str());
}

// ---------------------------------------------------------------- WebView2

void CreateWebView() {
    wchar_t local[MAX_PATH] = {};
    SHGetFolderPathW(nullptr, CSIDL_LOCAL_APPDATA, nullptr, SHGFP_TYPE_CURRENT, local);
    std::wstring udf = std::wstring(local) + L"\\FreeRO\\TalentWebView2";
    SHCreateDirectoryExW(nullptr, udf.c_str(), nullptr);

    HRESULT hr = CreateCoreWebView2EnvironmentWithOptions(nullptr, udf.c_str(), nullptr,
        Callback<ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler>(
            [](HRESULT result, ICoreWebView2Environment* env) -> HRESULT {
                if (FAILED(result) || !env) {
                    Log(L"[WebView2] 建立環境失敗 hr=0x%08X（是否已安裝 WebView2 Runtime？）", result);
                    return S_OK;
                }
                return env->CreateCoreWebView2Controller(Wnd(),
                    Callback<ICoreWebView2CreateCoreWebView2ControllerCompletedHandler>(
                        [](HRESULT result, ICoreWebView2Controller* controller) -> HRESULT {
                            if (FAILED(result) || !controller) {
                                Log(L"[WebView2] 建立控制器失敗 hr=0x%08X", result);
                                return S_OK;
                            }
                            g_controller = controller;
                            g_controller->get_CoreWebView2(&g_webview);

                            ComPtr<ICoreWebView2Settings> s;
                            g_webview->get_Settings(&s);
                            s->put_AreDevToolsEnabled(g_cfg.devTools);
                            s->put_AreDefaultContextMenusEnabled(g_cfg.devTools);
                            s->put_IsStatusBarEnabled(FALSE);
                            s->put_IsZoomControlEnabled(FALSE);
                            s->put_IsWebMessageEnabled(TRUE);

                            ComPtr<ICoreWebView2Controller2> c2;
                            if (SUCCEEDED(g_controller.As(&c2))) {
                                COREWEBVIEW2_COLOR transparent{0, 0, 0, 0};
                                c2->put_DefaultBackgroundColor(transparent);
                            }

                            ComPtr<ICoreWebView2_3> w3;
                            HRESULT mh = E_NOINTERFACE;
                            if (SUCCEEDED(g_webview.As(&w3)))
                                mh = w3->SetVirtualHostNameToFolderMapping(kVirtualHost, g_cfg.webDir.c_str(),
                                         COREWEBVIEW2_HOST_RESOURCE_ACCESS_KIND_DENY_CORS);
                            Log(L"[WebView2] 對應 https://%s/ → %s hr=0x%08X", kVirtualHost, g_cfg.webDir.c_str(), mh);

                            g_webview->AddScriptToExecuteOnDocumentCreated(
                                L"window.talentBridge={send:function(p){window.chrome.webview.postMessage(String(p));}};",
                                nullptr);

                            EventRegistrationToken tok;
                            g_webview->add_WebMessageReceived(
                                Callback<ICoreWebView2WebMessageReceivedEventHandler>(
                                    [](ICoreWebView2*, ICoreWebView2WebMessageReceivedEventArgs* args) -> HRESULT {
                                        LPWSTR msg = nullptr;
                                        if (SUCCEEDED(args->TryGetWebMessageAsString(&msg)) && msg) {
                                            OnWebMessage(msg);
                                            CoTaskMemFree(msg);
                                        } else {
                                            Log(L"[WebMessage] 收到非字串訊息，忽略");
                                        }
                                        return S_OK;
                                    }).Get(), &tok);

                            // 只允許天賦網頁本身，擋掉任何外部導覽與彈窗
                            g_webview->add_NavigationStarting(
                                Callback<ICoreWebView2NavigationStartingEventHandler>(
                                    [](ICoreWebView2*, ICoreWebView2NavigationStartingEventArgs* args) -> HRESULT {
                                        LPWSTR uri = nullptr;
                                        args->get_Uri(&uri);
                                        if (!uri || wcsncmp(uri, kOrigin, wcslen(kOrigin)) != 0) {
                                            args->put_Cancel(TRUE);
                                            Log(L"[WebView2] 擋下外部導覽：%s", uri ? uri : L"(null)");
                                        }
                                        if (uri) CoTaskMemFree(uri);
                                        return S_OK;
                                    }).Get(), &tok);
                            g_webview->add_NewWindowRequested(
                                Callback<ICoreWebView2NewWindowRequestedEventHandler>(
                                    [](ICoreWebView2*, ICoreWebView2NewWindowRequestedEventArgs* args) -> HRESULT {
                                        args->put_Handled(TRUE);
                                        return S_OK;
                                    }).Get(), &tok);

                            g_webview->add_NavigationCompleted(
                                Callback<ICoreWebView2NavigationCompletedEventHandler>(
                                    [](ICoreWebView2*, ICoreWebView2NavigationCompletedEventArgs* args) -> HRESULT {
                                        BOOL ok = FALSE;
                                        COREWEBVIEW2_WEB_ERROR_STATUS err = COREWEBVIEW2_WEB_ERROR_STATUS_UNKNOWN;
                                        args->get_IsSuccess(&ok);
                                        args->get_WebErrorStatus(&err);
                                        Log(L"[WebView2] 網頁載入%s（WebErrorStatus=%d）", ok ? L"完成" : L"失敗", (int)err);
                                        if (ok) {
                                            g_navDone = true;
                                            std::vector<std::wstring> pending;
                                            pending.swap(g_pendingJs);
                                            for (auto& line : pending) RunOnTalentMessage(line);
                                        }
                                        return S_OK;
                                    }).Get(), &tok);

                            g_webview->add_ProcessFailed(
                                Callback<ICoreWebView2ProcessFailedEventHandler>(
                                    [](ICoreWebView2*, ICoreWebView2ProcessFailedEventArgs* args) -> HRESULT {
                                        COREWEBVIEW2_PROCESS_FAILED_KIND kind;
                                        args->get_ProcessFailedKind(&kind);
                                        Log(L"[WebView2] 瀏覽器行程異常 kind=%d", (int)kind);
                                        return S_OK;
                                    }).Get(), &tok);

                            // 鍵盤掛鉤關閉時的備援：焦點在網頁內時仍可用 Alt+T 關閉
                            g_controller->add_AcceleratorKeyPressed(
                                Callback<ICoreWebView2AcceleratorKeyPressedEventHandler>(
                                    [](ICoreWebView2Controller*, ICoreWebView2AcceleratorKeyPressedEventArgs* args) -> HRESULT {
                                        if (g_kbHook) return S_OK;
                                        COREWEBVIEW2_KEY_EVENT_KIND kind;
                                        UINT key = 0;
                                        args->get_KeyEventKind(&kind);
                                        args->get_VirtualKey(&key);
                                        if (kind == COREWEBVIEW2_KEY_EVENT_KIND_SYSTEM_KEY_DOWN && key == 'T') {
                                            args->put_Handled(TRUE);
                                            PostMessageW(Wnd(), WM_APP_TOGGLE, 0, 0);
                                        }
                                        return S_OK;
                                    }).Get(), &tok);

                            ResizeWebView();
                            g_controller->put_IsVisible(g_visible ? TRUE : FALSE);
                            HRESULT nh = g_webview->Navigate(kStartUrl);
                            Log(L"[WebView2] 控制器就緒，導覽 %s hr=0x%08X", kStartUrl, nh);
                            return S_OK;
                        }).Get());
            }).Get());
    Log(L"[WebView2] CreateCoreWebView2EnvironmentWithOptions hr=0x%08X，資料夾 %s", hr, udf.c_str());
}

// ---------------------------------------------------------------- 鍵盤掛鉤（Alt+T）

LRESULT CALLBACK LowLevelKbProc(int code, WPARAM wp, LPARAM lp) {
    static bool tHeld = false;
    if (code == HC_ACTION) {
        const auto* k = reinterpret_cast<const KBDLLHOOKSTRUCT*>(lp);
        if (k->vkCode == 'T') {
            const bool down = (wp == WM_KEYDOWN || wp == WM_SYSKEYDOWN);
            const bool alt = (k->flags & LLKHF_ALTDOWN) || (GetAsyncKeyState(VK_MENU) & 0x8000);
            const bool ctrl = (GetAsyncKeyState(VK_CONTROL) & 0x8000) != 0;
            if (down && alt && !ctrl && ForegroundIsOurs()) {
                if (!tHeld) {
                    tHeld = true;
                    PostMessageW(Wnd(), WM_APP_TOGGLE, 0, 0);
                }
                return 1;
            }
            if (!down && tHeld) {
                tHeld = false;
                return 1;
            }
        }
    }
    return CallNextHookEx(g_kbHook, code, wp, lp);
}

// ---------------------------------------------------------------- 視窗程序

void Paint(HWND h) {
    PAINTSTRUCT ps;
    HDC dc = BeginPaint(h, &ps);
    RECT rc;
    GetClientRect(h, &rc);

    HBRUSH frame = CreateSolidBrush(RGB(0x2a, 0x34, 0x50));
    FillRect(dc, &rc, frame);
    DeleteObject(frame);

    RECT title{0, 0, rc.right, kTitleH};
    HBRUSH tb = CreateSolidBrush(RGB(0x16, 0x1d, 0x33));
    FillRect(dc, &title, tb);
    DeleteObject(tb);

    RECT closeRc{rc.right - kCloseW, 0, rc.right, kTitleH};
    if (g_hoverClose) {
        HBRUSH cb = CreateSolidBrush(RGB(0xc4, 0x2b, 0x1c));
        FillRect(dc, &closeRc, cb);
        DeleteObject(cb);
    }

    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, RGB(0xcf, 0xd8, 0xf0));
    HGDIOBJ oldFont = SelectObject(dc, g_font);
    RECT text{12, 0, rc.right - kCloseW, kTitleH};
    DrawTextW(dc, L"天賦樹　（Alt+T 開／關）", -1, &text, DT_SINGLELINE | DT_VCENTER | DT_LEFT | DT_NOPREFIX);
    DrawTextW(dc, L"\u00D7", -1, &closeRc, DT_SINGLELINE | DT_VCENTER | DT_CENTER);
    SelectObject(dc, oldFont);
    EndPaint(h, &ps);
}

bool InCloseButton(HWND h, int x, int y) {
    RECT rc;
    GetClientRect(h, &rc);
    return y >= 0 && y < kTitleH && x >= rc.right - kCloseW && x < rc.right;
}

LRESULT CALLBACK WndProc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    switch (m) {
    case WM_NCHITTEST: {
        POINT pt{GET_X_LPARAM(lp), GET_Y_LPARAM(lp)};
        ScreenToClient(h, &pt);
        RECT rc;
        GetClientRect(h, &rc);
        const bool L = pt.x < kGrip, R = pt.x >= rc.right - kGrip;
        const bool T = pt.y < kGrip, B = pt.y >= rc.bottom - kGrip;
        if (T && L) return HTTOPLEFT;
        if (T && R) return HTTOPRIGHT;
        if (B && L) return HTBOTTOMLEFT;
        if (B && R) return HTBOTTOMRIGHT;
        if (L) return HTLEFT;
        if (R) return HTRIGHT;
        if (B) return HTBOTTOM;
        if (InCloseButton(h, pt.x, pt.y)) return HTCLIENT;
        if (T) return HTTOP;
        if (pt.y < kTitleH) return HTCAPTION;
        return HTCLIENT;
    }
    case WM_MOUSEMOVE: {
        bool hover = InCloseButton(h, GET_X_LPARAM(lp), GET_Y_LPARAM(lp));
        if (hover != g_hoverClose) {
            g_hoverClose = hover;
            RECT rc;
            GetClientRect(h, &rc);
            RECT title{0, 0, rc.right, kTitleH};
            InvalidateRect(h, &title, FALSE);
            if (hover) {
                TRACKMOUSEEVENT tme{sizeof(tme), TME_LEAVE, h, 0};
                TrackMouseEvent(&tme);
            }
        }
        return 0;
    }
    case WM_MOUSELEAVE:
        if (g_hoverClose) { g_hoverClose = false; InvalidateRect(h, nullptr, FALSE); }
        return 0;
    case WM_LBUTTONUP:
        if (InCloseButton(h, GET_X_LPARAM(lp), GET_Y_LPARAM(lp))) ShowOverlay(false);
        return 0;
    case WM_PAINT:
        Paint(h);
        return 0;
    case WM_ERASEBKGND:
        return 1;
    case WM_SIZE:
        ResizeWebView();
        InvalidateRect(h, nullptr, FALSE);
        return 0;
    case WM_MOVE:
        if (g_controller) g_controller->NotifyParentWindowPositionChanged();
        return 0;
    case WM_GETMINMAXINFO: {
        auto* mm = reinterpret_cast<MINMAXINFO*>(lp);
        mm->ptMinTrackSize = {480, 360};
        return 0;
    }
    case WM_TIMER:
        if (wp == kTimerWatch && g_visible) {
            HWND game = FindGameWindow();
            if (game && IsIconic(game)) ShowOverlay(false);   // 遊戲最小化時一起收起
        }
        return 0;
    case WM_APP_TOGGLE:
        ShowOverlay(!g_visible);
        return 0;
    case WM_APP_SHOW:
        ShowOverlay(wp != 0);
        return 0;
    case WM_APP_POSTJS: {
        std::unique_ptr<std::wstring> line(reinterpret_cast<std::wstring*>(lp));
        RunOnTalentMessage(*line);
        return 0;
    }
    case WM_APP_EXEC: {
        std::unique_ptr<std::shared_ptr<ExecReq>> holder(reinterpret_cast<std::shared_ptr<ExecReq>*>(lp));
        std::shared_ptr<ExecReq> req = *holder;
        if (!g_webview) { SetEvent(req->done); return 0; }
        HRESULT hr = g_webview->ExecuteScript(req->script.c_str(),
            Callback<ICoreWebView2ExecuteScriptCompletedHandler>(
                [req](HRESULT, LPCWSTR json) -> HRESULT {
                    req->result = json ? json : L"";
                    SetEvent(req->done);
                    return S_OK;
                }).Get());
        if (FAILED(hr)) SetEvent(req->done);
        return 0;
    }
    case WM_APP_CAPTURE: {
        std::unique_ptr<std::wstring> path(reinterpret_cast<std::wstring*>(lp));
        if (!g_webview) return 0;
        ComPtr<IStream> stream;
        HRESULT hr = SHCreateStreamOnFileEx(path->c_str(), STGM_CREATE | STGM_WRITE | STGM_SHARE_DENY_WRITE,
                                            FILE_ATTRIBUTE_NORMAL, TRUE, nullptr, &stream);
        if (FAILED(hr)) { Log(L"[截圖] 無法建立檔案 %s hr=0x%08X", path->c_str(), hr); return 0; }
        std::wstring p = *path;
        g_webview->CapturePreview(COREWEBVIEW2_CAPTURE_PREVIEW_IMAGE_FORMAT_PNG, stream.Get(),
            Callback<ICoreWebView2CapturePreviewCompletedHandler>(
                [stream, p](HRESULT r) -> HRESULT {
                    Log(L"[截圖] 網頁畫面 → %s hr=0x%08X", p.c_str(), r);
                    return S_OK;
                }).Get());
        return 0;
    }
    case WM_APP_QUIT:
        g_quitting = true;
        if (g_controller) g_controller->Close();
        DestroyWindow(h);
        return 0;
    case WM_CLOSE:
        if (!g_quitting) { ShowOverlay(false); return 0; }
        break;
    case WM_DESTROY:
        KillTimer(h, kTimerWatch);
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(h, m, wp, lp);
}

// ---------------------------------------------------------------- 背景執行緒

DWORD WINAPI OverlayThread(LPVOID) {
    HRESULT coHr = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    LoadConfig();

    wchar_t exe[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    Log(L"==== talent_hook 啟動 pid=%lu exe=%s", GetCurrentProcessId(), exe);
    net::InstallNetHooks();   // 注入 freero 時行內 hook ws2_32 send/recv/connect；非 freero（host）環境自動 no-op
    Log(L"[設定] %dx%d Opacity=%d TopMost=%d StartVisible=%d KeyboardHook=%d DevTools=%d WebDir=%s",
        g_cfg.width, g_cfg.height, g_cfg.opacity, g_cfg.topMost, g_cfg.startVisible, g_cfg.keyboardHook,
        g_cfg.devTools, g_cfg.webDir.c_str());
    if (!PathFileExistsW((g_cfg.webDir + L"\\index.html").c_str()))
        Log(L"[警告] 找不到 %s\\index.html", g_cfg.webDir.c_str());

    LPWSTR ver = nullptr;
    if (SUCCEEDED(GetAvailableCoreWebView2BrowserVersionString(nullptr, &ver)) && ver) {
        Log(L"[WebView2] Runtime 版本 %s", ver);
        CoTaskMemFree(ver);
    } else {
        Log(L"[WebView2] 找不到 WebView2 Runtime，天賦視窗無法顯示網頁");
    }

    g_font = CreateFontW(-14, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS,
                         CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, L"Microsoft JhengHei UI");

    WNDCLASSEXW wc{sizeof(wc)};
    wc.lpfnWndProc = WndProc;
    wc.hInstance = g_module;
    wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    wc.lpszClassName = kWndClass;
    RegisterClassExW(&wc);

    DWORD ex = WS_EX_TOOLWINDOW;
    if (g_cfg.topMost) ex |= WS_EX_TOPMOST;
    if (g_cfg.opacity < 255) ex |= WS_EX_LAYERED;
    HWND w = CreateWindowExW(ex, kWndClass, L"天賦樹", WS_POPUP | WS_CLIPCHILDREN, CW_USEDEFAULT, CW_USEDEFAULT,
                             g_cfg.width, g_cfg.height, nullptr, nullptr, g_module, nullptr);
    if (!w) {
        Log(L"[視窗] CreateWindowEx 失敗 err=%lu", GetLastError());
        if (SUCCEEDED(coHr)) CoUninitialize();
        return 1;
    }
    g_wnd = w;
    if (g_cfg.opacity < 255) SetLayeredWindowAttributes(w, 0, (BYTE)g_cfg.opacity, LWA_ALPHA);

    if (g_cfg.keyboardHook) {
        g_kbHook = SetWindowsHookExW(WH_KEYBOARD_LL, LowLevelKbProc, g_module, 0);
        Log(L"[鍵盤] Alt+T 掛鉤 %s（err=%lu）", g_kbHook ? L"成功" : L"失敗", g_kbHook ? 0 : GetLastError());
    }
    SetTimer(w, kTimerWatch, 500, nullptr);

    CreateWebView();
    if (g_cfg.startVisible) ShowOverlay(true);

    MSG msg;
    while (GetMessageW(&msg, nullptr, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }

    if (g_kbHook) { UnhookWindowsHookEx(g_kbHook); g_kbHook = nullptr; }
    g_webview.Reset();
    g_controller.Reset();
    g_wnd = nullptr;
    if (g_font) DeleteObject(g_font);
    Log(L"==== talent_hook 執行緒結束");
    if (SUCCEEDED(coHr)) CoUninitialize();
    return 0;
}

bool StartOverlayThread() {
    bool expected = false;
    if (!g_started.compare_exchange_strong(expected, true)) return false;
    g_thread = CreateThread(nullptr, 0, OverlayThread, nullptr, 0, &g_threadId);
    return g_thread != nullptr;
}

}  // namespace

// ================================================================ 匯出函式

TALENT_API BOOL __cdecl TalentStart() { return StartOverlayThread() ? TRUE : FALSE; }

TALENT_API void __cdecl TalentToggle() {
    if (HWND w = Wnd()) PostMessageW(w, WM_APP_TOGGLE, 0, 0);
}

TALENT_API void __cdecl TalentShow(BOOL show) {
    if (HWND w = Wnd()) PostMessageW(w, WM_APP_SHOW, show ? 1 : 0, 0);
}

TALENT_API BOOL __cdecl TalentIsVisible() { return g_visible ? TRUE : FALSE; }

// 網頁已載入完成（可以呼叫 onTalentMessage）
TALENT_API BOOL __cdecl TalentIsReady() { return g_navDone ? TRUE : FALSE; }

TALENT_API HWND __cdecl TalentGetWindow() { return Wnd(); }

// 任意執行緒可呼叫：在天賦網頁執行 window.onTalentMessage(line)（例："[TALENT]SYNC|10|0|"）
TALENT_API void __cdecl TalentPostToJs(const wchar_t* line) {
    HWND w = Wnd();
    if (!line || !w) return;
    auto* s = new std::wstring(line);
    if (!PostMessageW(w, WM_APP_POSTJS, 0, reinterpret_cast<LPARAM>(s))) delete s;
}

// 網頁送來的合法指令會再轉給這個回呼（在 DLL 執行緒上呼叫）；talent_host 用來模擬伺服器
TALENT_API void __cdecl TalentSetMessageCallback(TalentMsgCallback cb) { g_msgCb = cb; }

TALENT_API void __cdecl TalentLog(const wchar_t* text) {
    if (text) Log(L"%s", text);
}

// 網頁內容區左上角的螢幕座標（測試用：換算真實滑鼠點擊位置）
TALENT_API BOOL __cdecl TalentGetContentOrigin(POINT* pt) {
    HWND w = Wnd();
    if (!pt || !w) return FALSE;
    pt->x = kBorder;
    pt->y = kTitleH;
    return ClientToScreen(w, pt);
}

// 測試用：在網頁執行腳本並等結果（JSON 字串）。不可在 DLL 執行緒上呼叫。
TALENT_API int __cdecl TalentExecScriptForTest(const wchar_t* script, wchar_t* out, int outLen, DWORD timeoutMs) {
    HWND w = Wnd();
    if (!script || !w || GetCurrentThreadId() == g_threadId) return -1;
    auto req = std::make_shared<ExecReq>();
    req->script = script;
    req->done = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    auto* holder = new std::shared_ptr<ExecReq>(req);
    if (!PostMessageW(w, WM_APP_EXEC, 0, reinterpret_cast<LPARAM>(holder))) { delete holder; return -1; }
    if (WaitForSingleObject(req->done, timeoutMs) != WAIT_OBJECT_0) return -2;
    if (out && outLen > 0) wcsncpy_s(out, outLen, req->result.c_str(), _TRUNCATE);
    return (int)req->result.size();
}

// 測試用：把網頁目前畫面存成 PNG（非同步，完成時寫 log）
TALENT_API void __cdecl TalentCapturePreviewForTest(const wchar_t* pngPath) {
    HWND w = Wnd();
    if (!pngPath || !w) return;
    auto* s = new std::wstring(pngPath);
    if (!PostMessageW(w, WM_APP_CAPTURE, 0, reinterpret_cast<LPARAM>(s))) delete s;
}

// 卸載 DLL 前呼叫（talent_host 用）；遊戲結束時行程直接收掉即可
TALENT_API void __cdecl TalentShutdown(DWORD timeoutMs) {
    if (!g_thread) return;
    if (HWND w = Wnd()) PostMessageW(w, WM_APP_QUIT, 0, 0);
    else PostThreadMessageW(g_threadId, WM_QUIT, 0, 0);
    WaitForSingleObject(g_thread, timeoutMs);
    CloseHandle(g_thread);
    g_thread = nullptr;
}

BOOL APIENTRY DllMain(HMODULE module, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        g_module = module;
        DisableThreadLibraryCalls(module);
        wchar_t path[MAX_PATH] = {};
        GetModuleFileNameW(module, path, MAX_PATH);
        if (wchar_t* slash = wcsrchr(path, L'\\')) slash[1] = L'\0';
        g_dir = path;
        // 執行緒在 DllMain 返回（loader lock 釋放）後才真正開始跑，這裡只建立
        if (GetPrivateProfileIntW(L"talent", L"AutoStart", 1, (g_dir + L"talent.ini").c_str()) != 0)
            StartOverlayThread();
    }
    return TRUE;
}
