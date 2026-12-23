# -*- coding: utf-8 -*-
import io, sys, shutil, os
p = r"C:\Users\adi\Desktop\Pandas-1.2.4\tools\FreeRO_UI\main.cpp"
bak = p + ".bak_20261019_sendfix"
if not os.path.exists(bak):
    shutil.copy2(p, bak)
s = io.open(p, "r", encoding="utf-8", newline="").read()

def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        print("FAIL count=%d for:\n%s" % (n, old[:120])); sys.exit(1)
    s = s.replace(old, new)

# 1) PendingCmd: remember whether the "blocked" notice was shown
rep("struct PendingCmd { std::wstring text; bool needHello; DWORD enqueued; };",
    "struct PendingCmd { std::wstring text; bool needHello; DWORD enqueued; bool noticed = false; };")

# 2) KeyWatchWorker: ignore L/R modifiers, Win, NumLock/Scroll, IME process key, VK_PACKET;
#    a key held down continuously > 1.5 s is treated as stuck (remote tools / gamepad mappers / IME)
old_kw = """static DWORD WINAPI KeyWatchWorker(LPVOID) {
    for (;;) {
        bool any = false;
        for (int vk = 0x08; vk <= 0xFE; ++vk) {
            if (vk == VK_LBUTTON || vk == VK_RBUTTON || vk == VK_MBUTTON || vk == VK_XBUTTON1 || vk == VK_XBUTTON2) continue;"""
new_kw = """// sendfix 2026-10-19：遠端／串流工具、手把對應軟體、中文輸入法常讓某些虛擬鍵（左右 Shift/Ctrl/Alt、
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
static DWORD WINAPI KeyWatchWorker(LPVOID) {
    static DWORD downSince[256] = { 0 };
    for (;;) {
        bool any = false;
        DWORD nowK = GetTickCount();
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
static DWORD WINAPI KeyWatchWorker_old_unused(LPVOID) {
    for (;;) {
        bool any = false;
        for (int vk = 0x08; vk <= 0xFE; ++vk) {
            if (vk == VK_LBUTTON || vk == VK_RBUTTON || vk == VK_MBUTTON || vk == VK_XBUTTON1 || vk == VK_XBUTTON2) continue;"""
rep(old_kw, new_kw)

# 3) typing speed back to v166 (30 ms) for slower / remote PCs
rep("""    PostMessageW(hTarget, WM_KEYUP, VK_RETURN, 0xC01C0001);
    Sleep(20);
    for (wchar_t ch : text) PostMessageW(hTarget, WM_CHAR, (WPARAM)ch, 1);
    Sleep(20);""",
"""    PostMessageW(hTarget, WM_KEYUP, VK_RETURN, 0xC01C0001);
    Sleep(35);
    for (wchar_t ch : text) PostMessageW(hTarget, WM_CHAR, (WPARAM)ch, 1);
    Sleep(35);""")

# 4) CmdWorker: show the block reason after 2 s (not silently wait 15 s), drop after 10 s
rep("""        if (reason) {
            if (GetTickCount() - cmd.enqueued > 15000) {""",
"""        if (reason) {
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
            if (GetTickCount() - cmd.enqueued > 10000) {""")

# 5) PollWorker: map connection reset used to clear the queue silently
rep("""                InterlockedExchange(&g_srvBusy, 0);
                EnterCriticalSection(&g_cs);
                g_cmdQ.clear();
                LeaveCriticalSection(&g_cs);""",
"""                InterlockedExchange(&g_srvBusy, 0);
                EnterCriticalSection(&g_cs);
                bool hadCmd = !g_cmdQ.empty();
                g_cmdQ.clear();
                LeaveCriticalSection(&g_cs);
                if (hadCmd) PostNoticeFromWorker(L"地圖連線變動，指令已取消，請再按一次");""")

# 6) ButtonClick: not on a map yet -> say so instead of queueing a command that can never be sent
rep("""    if (!g_helloOk && InGame()) { SetNotice(L"與伺服器同步中，稍後再試"); EnqueueCmd(L"@autofarm ui", false); return; }""",
"""    if (!InGame()) { SetNotice(L"尚未偵測到地圖連線，請 2 秒後再按"); Log("click ignored: not in game"); return; }
    if (!g_helloOk) { SetNotice(L"與伺服器同步中，稍後再試"); EnqueueCmd(L"@autofarm ui", false); return; }""")

io.open(p, "w", encoding="utf-8", newline="").write(s)
print("OK patched", len(s))
