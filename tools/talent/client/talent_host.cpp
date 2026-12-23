// talent_host.cpp — 脫離遊戲驗證天賦視窗用的宿主程式（不需要、也不會啟動 freero.exe）
//
// 用法：
//   talent_host.exe              開一個「模擬遊戲視窗」並載入 talent_hook.dll；按 Alt+T 開關、點節點，看 talent_hook.log
//   talent_host.exe --selftest   自動測試：模擬 Alt+T、真實滑鼠點節點、截圖，結果寫進 log 後自動關閉
//                                （結束碼 = 失敗項數；截圖在 selftest\ 資料夾）
//   --no-mock                    不模擬伺服器回覆（網頁點數會停在 "-"）

#include <windows.h>
#include <gdiplus.h>
#include <cstdarg>
#include <cstdio>
#include <mutex>
#include <set>
#include <string>
#include <vector>

typedef void(__cdecl* TalentMsgCallback)(const wchar_t*);
typedef void(__cdecl* PFN_VOID)();
typedef BOOL(__cdecl* PFN_BOOL)();
typedef void(__cdecl* PFN_POSTJS)(const wchar_t*);
typedef void(__cdecl* PFN_SETCB)(TalentMsgCallback);
typedef HWND(__cdecl* PFN_GETWND)();
typedef BOOL(__cdecl* PFN_ORIGIN)(POINT*);
typedef int(__cdecl* PFN_EXEC)(const wchar_t*, wchar_t*, int, DWORD);
typedef void(__cdecl* PFN_SHUTDOWN)(DWORD);

namespace {

struct Api {
    PFN_VOID toggle;
    PFN_BOOL isVisible, isReady;
    PFN_POSTJS postToJs, log, capture;
    PFN_SETCB setCallback;
    PFN_GETWND getWindow;
    PFN_ORIGIN contentOrigin;
    PFN_EXEC exec;
    PFN_SHUTDOWN shutdown;
} api;

HMODULE g_dll;
HWND g_host;
std::wstring g_exeDir;
bool g_mock = true;
int g_failures;

std::mutex g_mu;
std::vector<std::wstring> g_received;
int g_sp = 20, g_spent = 0;
std::set<int> g_owned;

void HLog(const wchar_t* fmt, ...) {
    wchar_t buf[1024];
    va_list ap;
    va_start(ap, fmt);
    _vsnwprintf_s(buf, _TRUNCATE, fmt, ap);
    va_end(ap);
    if (api.log) api.log(buf);
}

void Check(bool ok, const wchar_t* what) {
    if (!ok) ++g_failures;
    HLog(L"[SELFTEST] %s  %s", ok ? L"PASS" : L"FAIL", what);
}

// 模擬伺服器：只為了脫機看網頁反應；不做相鄰檢查，每點固定扣 1
void PostSync() {
    std::wstring csv;
    for (int id : g_owned) { if (!csv.empty()) csv += L","; csv += std::to_wstring(id); }
    std::wstring line = L"[TALENT]SYNC|" + std::to_wstring(g_sp) + L"|" + std::to_wstring(g_spent) + L"|" + csv;
    api.postToJs(line.c_str());
}

void __cdecl OnTalentMessage(const wchar_t* msg) {
    std::lock_guard<std::mutex> lk(g_mu);
    g_received.push_back(msg);
    if (!g_mock) return;
    std::wstring m = msg;
    if (m == L"info") {
        PostSync();
    } else if (m == L"reset") {
        g_sp += g_spent; g_spent = 0; g_owned.clear();
        api.postToJs((L"[TALENT]RESET|" + std::to_wstring(g_sp)).c_str());
    } else if (m.compare(0, 6, L"learn#") == 0) {
        int id = _wtoi(m.c_str() + 6);
        if (g_owned.count(id)) {
            api.postToJs((L"[TALENT]ERR|" + std::to_wstring(id) + L"|OWNED").c_str());
        } else if (g_sp <= 0) {
            api.postToJs((L"[TALENT]ERR|" + std::to_wstring(id) + L"|NOPOINT").c_str());
        } else {
            g_owned.insert(id); --g_sp; ++g_spent;
            api.postToJs((L"[TALENT]OK|" + std::to_wstring(id) + L"|" + std::to_wstring(g_sp)).c_str());
        }
    }
}

bool Received(const std::wstring& m) {
    std::lock_guard<std::mutex> lk(g_mu);
    for (auto& r : g_received) if (r == m) return true;
    return false;
}

std::wstring Exec(const std::wstring& js) {
    wchar_t out[1024] = {};
    int n = api.exec(js.c_str(), out, 1024, 5000);
    if (n < 0) return L"<exec error " + std::to_wstring(n) + L">";
    std::wstring s = out;
    if (s.size() >= 2 && s.front() == L'"' && s.back() == L'"') s = s.substr(1, s.size() - 2);
    return s;
}

template <class F> bool WaitFor(F cond, DWORD ms) {
    DWORD t0 = GetTickCount();
    while (GetTickCount() - t0 < ms) {
        if (cond()) return true;
        Sleep(100);
    }
    return cond();
}

bool ForegroundIsOurs() {
    DWORD pid = 0;
    GetWindowThreadProcessId(GetForegroundWindow(), &pid);
    return pid == GetCurrentProcessId();
}

void SendAltT() {
    if (!ForegroundIsOurs()) {
        SetForegroundWindow(g_host);
        Sleep(300);
    }
    HLog(L"[SELFTEST] 送出 Alt+T（前景是本行程：%s）", ForegroundIsOurs() ? L"是" : L"否");
    INPUT in[4] = {};
    for (auto& i : in) i.type = INPUT_KEYBOARD;
    in[0].ki.wVk = VK_MENU;
    in[1].ki.wVk = 'T';
    in[2].ki.wVk = 'T';
    in[2].ki.dwFlags = KEYEVENTF_KEYUP;
    in[3].ki.wVk = VK_MENU;
    in[3].ki.dwFlags = KEYEVENTF_KEYUP;
    SendInput(4, in, sizeof(INPUT));
}

// 與 talent.js centerView() 相同的換算（scale 1、以節點外框中心置中）
std::wstring NodePosJs(int id) {
    return L"(function(){var x=new XMLHttpRequest();x.open('GET','talent_nodes.json',false);x.send();"
           L"var ns=JSON.parse(x.responseText).nodes;"
           L"var xs=ns.map(function(n){return n.x}),ys=ns.map(function(n){return n.y});"
           L"var cx=(Math.min.apply(null,xs)+Math.max.apply(null,xs))/2,cy=(Math.min.apply(null,ys)+Math.max.apply(null,ys))/2;"
           L"var c=document.getElementById('tree');var n=ns.filter(function(n){return n.id==" +
           std::to_wstring(id) + L"})[0];"
           L"return Math.round(n.x-cx+c.width/2)+','+Math.round(n.y-cy+c.height/2);})()";
}

bool RealClickNode(int id) {
    std::wstring pos = Exec(NodePosJs(id));
    int sx = 0, sy = 0;
    if (swscanf_s(pos.c_str(), L"%d,%d", &sx, &sy) != 2) {
        HLog(L"[SELFTEST] 取節點 %d 位置失敗：%s", id, pos.c_str());
        return false;
    }
    POINT o{};
    api.contentOrigin(&o);
    int x = o.x + sx, y = o.y + sy;
    HLog(L"[SELFTEST] 真實滑鼠點擊節點 %d：網頁座標 (%d,%d) → 螢幕 (%d,%d)", id, sx, sy, x, y);
    SetCursorPos(x, y);
    Sleep(150);
    INPUT in[2] = {};
    in[0].type = in[1].type = INPUT_MOUSE;
    in[0].mi.dwFlags = MOUSEEVENTF_LEFTDOWN;
    in[1].mi.dwFlags = MOUSEEVENTF_LEFTUP;
    SendInput(2, in, sizeof(INPUT));
    return true;
}

bool GetEncoderClsid(const wchar_t* mime, CLSID* clsid) {
    UINT num = 0, size = 0;
    Gdiplus::GetImageEncodersSize(&num, &size);
    if (!size) return false;
    std::vector<BYTE> buf(size);
    auto* info = reinterpret_cast<Gdiplus::ImageCodecInfo*>(buf.data());
    Gdiplus::GetImageEncoders(num, size, info);
    for (UINT i = 0; i < num; ++i)
        if (wcscmp(info[i].MimeType, mime) == 0) { *clsid = info[i].Clsid; return true; }
    return false;
}

// 只截「模擬視窗 ∪ 天賦視窗」的範圍
bool SaveScreenPng(const std::wstring& path) {
    RECT r, o;
    GetWindowRect(g_host, &r);
    HWND ov = api.getWindow();
    if (ov && IsWindowVisible(ov) && GetWindowRect(ov, &o)) UnionRect(&r, &r, &o);
    int w = r.right - r.left, h = r.bottom - r.top;
    HDC scr = GetDC(nullptr);
    HDC mem = CreateCompatibleDC(scr);
    HBITMAP bmp = CreateCompatibleBitmap(scr, w, h);
    HGDIOBJ old = SelectObject(mem, bmp);
    BitBlt(mem, 0, 0, w, h, scr, r.left, r.top, SRCCOPY | CAPTUREBLT);
    SelectObject(mem, old);
    bool ok = false;
    {
        Gdiplus::Bitmap b(bmp, nullptr);
        CLSID png;
        if (GetEncoderClsid(L"image/png", &png)) ok = b.Save(path.c_str(), &png, nullptr) == Gdiplus::Ok;
    }
    DeleteObject(bmp);
    DeleteDC(mem);
    ReleaseDC(nullptr, scr);
    HLog(L"[SELFTEST] 螢幕截圖 → %s %s", path.c_str(), ok ? L"OK" : L"失敗");
    return ok;
}

DWORD WINAPI SelfTestThread(LPVOID) {
    const std::wstring shots = g_exeDir + L"selftest\\";
    CreateDirectoryW(shots.c_str(), nullptr);
    HLog(L"[SELFTEST] ===== 開始（mock=%d）=====", g_mock);

    Check(WaitFor([] { return api.isReady() != FALSE; }, 30000), L"網頁在 30 秒內載入完成");
    std::wstring probe = Exec(L"document.title+'|'+typeof window.onTalentMessage+'|'+(!!window.talentBridge)+'|'+(!!(window.chrome&&window.chrome.webview))");
    HLog(L"[SELFTEST] 網頁探測：%s", probe.c_str());
    Check(probe.find(L"|function|true|true") != std::wstring::npos, L"onTalentMessage／talentBridge／chrome.webview 都存在");
    Check(WaitFor([] { return Received(L"info"); }, 5000), L"網頁載入時送出 info → C++ 收到");

    SetForegroundWindow(g_host);
    Sleep(500);
    SendAltT();
    Check(WaitFor([] { return api.isVisible() != FALSE; }, 3000), L"Alt+T → 天賦視窗顯示");
    Sleep(1200);

    if (g_mock) {
        Check(WaitFor([] { return Exec(L"document.getElementById('sp').textContent") == L"20"; }, 3000),
              L"C++ → JS：模擬 SYNC 後網頁可用點數顯示 20");
    }

    RealClickNode(2);
    Check(WaitFor([] { return Received(L"learn#2"); }, 3000), L"真實滑鼠點節點 2 → C++ 收到 learn#2");
    Sleep(600);
    RealClickNode(3);
    Check(WaitFor([] { return Received(L"learn#3"); }, 3000), L"真實滑鼠點節點 3 → C++ 收到 learn#3");
    Sleep(800);

    if (g_mock) {
        std::wstring hud = Exec(L"document.getElementById('sp').textContent+'/'+document.getElementById('spent').textContent");
        HLog(L"[SELFTEST] HUD 可用/已用 = %s", hud.c_str());
        Check(hud == L"18/2", L"網頁 HUD 依回覆更新為 18/2");
    }

    // 滑鼠移到節點 4 上讓 tooltip 出現，截圖較好看
    {
        std::wstring pos = Exec(NodePosJs(4));
        int sx = 0, sy = 0;
        POINT o{};
        if (swscanf_s(pos.c_str(), L"%d,%d", &sx, &sy) == 2 && api.contentOrigin(&o)) SetCursorPos(o.x + sx, o.y + sy);
    }
    Sleep(800);
    api.capture((shots + L"webview_open.png").c_str());
    SaveScreenPng(shots + L"screen_open.png");
    Sleep(800);

    api.postToJs(L"[TALENT]ERR|9|NOLINK");
    Check(WaitFor([] { return Exec(L"document.getElementById('status').textContent").find(L"無法學習 9") != std::wstring::npos; }, 3000),
          L"TalentPostToJs(ERR) → 網頁狀態列顯示「無法學習 9」");

    SendAltT();
    Check(WaitFor([] { return api.isVisible() == FALSE; }, 3000), L"再按 Alt+T → 天賦視窗隱藏");
    Sleep(800);
    SaveScreenPng(shots + L"screen_hidden.png");
    SendAltT();
    Check(WaitFor([] { return api.isVisible() != FALSE; }, 3000), L"第三次 Alt+T → 天賦視窗再次顯示");
    Sleep(800);

    HLog(L"[SELFTEST] ===== 結束：失敗 %d 項 =====", g_failures);
    PostMessageW(g_host, WM_CLOSE, 0, 0);
    return 0;
}

LRESULT CALLBACK HostProc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    switch (m) {
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc;
        GetClientRect(h, &rc);
        HBRUSH bg = CreateSolidBrush(RGB(0x3b, 0x5a, 0x3a));
        FillRect(dc, &rc, bg);
        DeleteObject(bg);
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, RGB(0xf0, 0xf0, 0xe0));
        RECT t = rc;
        InflateRect(&t, -24, -24);
        DrawTextW(dc,
                  L"這是「模擬遊戲視窗」（talent_host.exe），不是 freero.exe。\n\n"
                  L"按 Alt+T 開／關天賦樹；點節點後到 talent_hook.log 看 C++ 有沒有收到 learn#id。\n"
                  L"天賦視窗右上角 × 也可關閉；標題列可拖曳、邊緣可拉大小。",
                  -1, &t, DT_LEFT | DT_WORDBREAK | DT_NOPREFIX);
        EndPaint(h, &ps);
        return 0;
    }
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(h, m, wp, lp);
}

template <class T> bool Bind(T& fn, const char* name) {
    fn = reinterpret_cast<T>(GetProcAddress(g_dll, name));
    return fn != nullptr;
}

}  // namespace

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE, PWSTR cmdLine, int) {
    const std::wstring args = cmdLine ? cmdLine : L"";
    const bool selftest = args.find(L"--selftest") != std::wstring::npos;
    g_mock = args.find(L"--no-mock") == std::wstring::npos;

    wchar_t path[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, path, MAX_PATH);
    if (wchar_t* slash = wcsrchr(path, L'\\')) slash[1] = L'\0';
    g_exeDir = path;

    Gdiplus::GdiplusStartupInput gsi;
    ULONG_PTR gdipToken = 0;
    Gdiplus::GdiplusStartup(&gdipToken, &gsi, nullptr);

    WNDCLASSEXW wc{sizeof(wc)};
    wc.lpfnWndProc = HostProc;
    wc.hInstance = inst;
    wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    wc.lpszClassName = L"TalentHostMockGame";
    RegisterClassExW(&wc);
    g_host = CreateWindowExW(0, wc.lpszClassName, L"自由仙境（模擬遊戲視窗）— talent_host", WS_OVERLAPPEDWINDOW,
                             CW_USEDEFAULT, CW_USEDEFAULT, 1100, 780, nullptr, nullptr, inst, nullptr);
    ShowWindow(g_host, SW_SHOW);
    UpdateWindow(g_host);
    SetForegroundWindow(g_host);

    // 模擬視窗先出現，再載入 DLL（DLL 會找本行程最大的頂層視窗當「遊戲視窗」）
    g_dll = LoadLibraryW((g_exeDir + L"talent_hook.dll").c_str());
    if (!g_dll) {
        wchar_t msg[256];
        swprintf_s(msg, L"載入 talent_hook.dll 失敗（err=%lu）", GetLastError());
        MessageBoxW(g_host, msg, L"talent_host", MB_ICONERROR);
        return 100;
    }
    bool ok = Bind(api.toggle, "TalentToggle") && Bind(api.isVisible, "TalentIsVisible") &&
              Bind(api.isReady, "TalentIsReady") && Bind(api.postToJs, "TalentPostToJs") &&
              Bind(api.log, "TalentLog") && Bind(api.capture, "TalentCapturePreviewForTest") &&
              Bind(api.setCallback, "TalentSetMessageCallback") && Bind(api.getWindow, "TalentGetWindow") &&
              Bind(api.contentOrigin, "TalentGetContentOrigin") && Bind(api.exec, "TalentExecScriptForTest") &&
              Bind(api.shutdown, "TalentShutdown");
    if (!ok) {
        MessageBoxW(g_host, L"talent_hook.dll 缺少匯出函式", L"talent_host", MB_ICONERROR);
        return 101;
    }
    if (PFN_BOOL start = reinterpret_cast<PFN_BOOL>(GetProcAddress(g_dll, "TalentStart"))) start();   // AutoStart=0 時
    api.setCallback(OnTalentMessage);
    HLog(L"[HOST] talent_host 啟動（selftest=%d mock=%d）", selftest, g_mock);

    if (selftest) CloseHandle(CreateThread(nullptr, 0, SelfTestThread, nullptr, 0, nullptr));

    MSG msg;
    while (GetMessageW(&msg, nullptr, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }

    api.setCallback(nullptr);
    HLog(L"[HOST] 結束");
    api.shutdown(5000);
    FreeLibrary(g_dll);
    Gdiplus::GdiplusShutdown(gdipToken);
    return selftest ? g_failures : 0;
}
