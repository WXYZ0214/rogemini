# -*- coding: utf-8 -*-
import io, sys, shutil, os
p = r"C:\Users\adi\Desktop\Pandas-1.2.4\tools\FreeRO_UI\main.cpp"
bak = p + ".bak_20261019_chatmode"
if not os.path.exists(bak):
    shutil.copy2(p, bak)
s = io.open(p, "r", encoding="utf-8", newline="").read()
def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        print("FAIL count=%d for:\n%s" % (n, old[:160])); sys.exit(1)
    s = s.replace(old, new)

# A) remove the unused old KeyWatchWorker copy left by sendfix
rep("""static DWORD WINAPI KeyWatchWorker_old_unused(LPVOID) {
    for (;;) {
        bool any = false;
        for (int vk = 0x08; vk <= 0xFE; ++vk) {
            if (vk == VK_LBUTTON || vk == VK_RBUTTON || vk == VK_MBUTTON || vk == VK_XBUTTON1 || vk == VK_XBUTTON2) continue;
            // 排除修飾鍵與常用操作鍵
            if (vk == VK_SHIFT || vk == VK_CONTROL || vk == VK_MENU || vk == VK_CAPITAL) continue;
            if (GetAsyncKeyState(vk) & 0x8000) any = true; // 當前按住中
        }
        if (any) g_lastKeyTick = GetTickCount();
        Sleep(30);
    }
    return 0;
}
""", "")

# B) chat-state tracking declarations before KeyWatchWorker
rep("""static DWORD WINAPI KeyWatchWorker(LPVOID) {
    static DWORD downSince[256] = { 0 };""",
"""// chatmode 2026-10-19：客戶端選項「ChangeChatMode=1」（Enter 開／關聊天輸入）時，DLL 送完第一句後輸入框維持開啟，
// 下一句開頭的 Enter 反而把空輸入框關掉 → 字元丟失、伺服器收不到（只有 hello 那一句會到）。
// g_chatOpenKnown=1：上一句由 DLL 送出、之後玩家沒按過 Enter／Esc → 輸入框確定是開的。
static volatile LONG g_chatOpenKnown = 0;
static LONG g_chatStateSession = -1;
static DWORD WINAPI KeyWatchWorker(LPVOID) {
    static DWORD downSince[256] = { 0 };
    static bool prevEnter = false, prevEsc = false;""")
rep("""        DWORD nowK = GetTickCount();
        for (int vk = 0x08; vk <= 0xFE; ++vk) {""",
"""        DWORD nowK = GetTickCount();
        // 玩家自己按 Enter／Esc → 聊天輸入框狀態未知（DLL 用 PostMessage 送的不會改 GetAsyncKeyState）
        bool curEnter = (GetAsyncKeyState(VK_RETURN) & 0x8000) != 0;
        bool curEsc = (GetAsyncKeyState(VK_ESCAPE) & 0x8000) != 0;
        if ((curEnter && !prevEnter) || (curEsc && !prevEsc)) InterlockedExchange(&g_chatOpenKnown, 0);
        prevEnter = curEnter; prevEsc = curEsc;
        for (int vk = 0x08; vk <= 0xFE; ++vk) {""")

# C) mode-aware send
rep("""static unsigned int g_antiSpam = 0;
static void SendChatCommandNow(HWND hTarget, const std::wstring& cmd) {
    // RO 客戶端同一句話不能連送三次：輪流加 0~2 個尾端空白（伺服器忽略）
    std::wstring text = cmd;
    text.append(g_antiSpam++ % 3, L' ');
    PostMessageW(hTarget, WM_KEYDOWN, VK_RETURN, 0x001C0001);
    PostMessageW(hTarget, WM_KEYUP, VK_RETURN, 0xC01C0001);
    Sleep(35);
    for (wchar_t ch : text) PostMessageW(hTarget, WM_CHAR, (WPARAM)ch, 1);
    Sleep(35);
    PostMessageW(hTarget, WM_KEYDOWN, VK_RETURN, 0x001C0001);
    PostMessageW(hTarget, WM_KEYUP, VK_RETURN, 0xC01C0001);
    Log("TX %s", cmd.rfind(L"@autofarm ui ", 0) == 0 ? "@autofarm ui <token>" : WToUtf8(text).c_str());
}""",
"""static unsigned int g_antiSpam = 0;
// 客戶端 savedata\\OptionInfo.lua 的 ChangeChatMode（0＝輸入框常駐；1＝Enter 開／關）。
// FreeRO_UI.ini [Advanced] chat_mode=0/1 可強制；-1（預設）自動讀檔。
static int ReadChangeChatMode() {
    int ov = GetPrivateProfileIntW(L"Advanced", L"chat_mode", -1, g_iniPath);
    if (ov == 0 || ov == 1) return ov;
    wchar_t path[MAX_PATH];
    DWORD n = GetModuleFileNameW(NULL, path, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return 0;
    wchar_t* sl = wcsrchr(path, L'\\\\');
    if (!sl) return 0;
    *(sl + 1) = 0;
    if (wcscat_s(path, L"savedata\\\\OptionInfo.lua") != 0) return 0;
    FILE* fp = NULL;
    if (_wfopen_s(&fp, path, L"rb") != 0 || !fp) return 0;
    char line[256];
    int mode = 0;
    while (fgets(line, sizeof(line), fp)) {
        const char* k = strstr(line, "\\"ChangeChatMode\\"");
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
}""")
io.open(p, "w", encoding="utf-8", newline="").write(s)
print("OK", len(s))
