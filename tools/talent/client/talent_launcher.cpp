// talent_launcher.cpp — 測試用啟動器：啟動 freero.exe 並把 talent_hook.dll 注入進去（Win32 / x86）
//
// 做法（標準的「掛起啟動＋遠端執行緒載入 DLL」）：
//   1. CreateProcessW(freero.exe, CREATE_SUSPENDED)  以掛起狀態啟動遊戲（freero 本體完全不改）
//   2. 把 DLL 完整路徑字串寫進遊戲行程記憶體（VirtualAllocEx + WriteProcessMemory）
//   3. CreateRemoteThread，入口點 = kernel32!LoadLibraryW，參數 = 剛寫入的 DLL 路徑
//      → 遊戲行程自己呼叫 LoadLibraryW("...\\talent_hook.dll")，DllMain 開天賦視窗執行緒
//   4. ResumeThread(主執行緒)，遊戲正常跑起來
//
// ★★★ GameGuard 風險警告（務必先讀 天賦系統.md 第五節）★★★
//   自由仙境客戶端啟用 nProtect GameGuard（GameMon）。GameGuard 會主動偵測：
//     - 被注入的外來 DLL（本程式做的事）
//     - 對 ws2_32 的 IAT/inline hook（talent_hook.dll 的 namespace net 做的事）
//     - 外來視窗／overlay（天賦浮動視窗）
//   因此【直接對正式客戶端注入極可能被偵測 → 被踢線／GG 錯誤／封號】。
//   本程式【只能】用於：① 已關閉/白名單 GameGuard 的測試客戶端，或 ② 無 GG 的測試版，
//   並且只連「測服（Pandas，login 6901）＋專用測試帳號」，嚴禁用正式帳號／正式服。
//
// ★ 預設不會真的注入：必須加 --confirm 旗標才會啟動遊戲並注入（避免誤觸）。
//
// 用法：
//   talent_launcher.exe                       只印說明與風險，不做任何事
//   talent_launcher.exe --confirm             用預設路徑啟動 freero 並注入（需主人處理好 GG）
//   talent_launcher.exe --confirm --game "C:\...\freero.exe" --dll "C:\...\talent_hook.dll"
//   talent_launcher.exe --confirm --no-inject 只掛起啟動遊戲、不注入（純測 CreateProcess）
//
// 本檔必須以系統管理員執行（freero.exe manifest 為 requireAdministrator）；
// 連結時已嵌入 requireAdministrator manifest（見 build.ps1）。必須編成 x86 才能注入 32 位元 freero。

#include <windows.h>
#include <shlwapi.h>
#include <string>
#include <vector>
#include <cstdarg>
#include <cstdio>

namespace {

// 預設路徑（可用 --game / --dll 覆蓋）
constexpr wchar_t kDefaultGame[] = L"C:\\Users\\adi\\Desktop\\自由仙境\\freero.exe";

void Msg(const wchar_t* fmt, ...) {
    wchar_t buf[2048];
    va_list ap;
    va_start(ap, fmt);
    _vsnwprintf_s(buf, _TRUNCATE, fmt, ap);
    va_end(ap);
    wprintf(L"%s\n", buf);
}

// 從命令列取 --key value；找不到回傳 def
std::wstring ArgValue(int argc, wchar_t** argv, const wchar_t* key, const std::wstring& def) {
    for (int i = 1; i < argc - 1; ++i)
        if (_wcsicmp(argv[i], key) == 0) return argv[i + 1];
    return def;
}

bool HasFlag(int argc, wchar_t** argv, const wchar_t* key) {
    for (int i = 1; i < argc; ++i)
        if (_wcsicmp(argv[i], key) == 0) return true;
    return false;
}

// 以遊戲資料夾\talent\talent_hook.dll 當 DLL 預設路徑
std::wstring DefaultDllPath(const std::wstring& gamePath) {
    wchar_t dir[MAX_PATH] = {};
    wcsncpy_s(dir, gamePath.c_str(), _TRUNCATE);
    PathRemoveFileSpecW(dir);                       // → 遊戲資料夾
    return std::wstring(dir) + L"\\talent\\talent_hook.dll";
}

// 把 talent_hook.dll 注入已掛起的遊戲行程
bool InjectDll(HANDLE hProc, const std::wstring& dllPath) {
    const SIZE_T bytes = (dllPath.size() + 1) * sizeof(wchar_t);

    // 1. 在遊戲行程配置記憶體放 DLL 路徑字串
    void* remote = VirtualAllocEx(hProc, nullptr, bytes, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!remote) { Msg(L"[注入] VirtualAllocEx 失敗 err=%lu", GetLastError()); return false; }

    if (!WriteProcessMemory(hProc, remote, dllPath.c_str(), bytes, nullptr)) {
        Msg(L"[注入] WriteProcessMemory 失敗 err=%lu", GetLastError());
        VirtualFreeEx(hProc, remote, 0, MEM_RELEASE);
        return false;
    }

    // 2. kernel32 在所有行程的載入位址相同（同一 OS session），本行程取到的 LoadLibraryW
    //    位址可直接當遠端執行緒入口（x86→x86 相容，這也是 launcher 必須 x86 的原因）
    HMODULE k32 = GetModuleHandleW(L"kernel32.dll");
    auto pLoadLibraryW = reinterpret_cast<LPTHREAD_START_ROUTINE>(
        GetProcAddress(k32, "LoadLibraryW"));
    if (!pLoadLibraryW) { Msg(L"[注入] 找不到 LoadLibraryW"); VirtualFreeEx(hProc, remote, 0, MEM_RELEASE); return false; }

    // 3. 遊戲行程自己執行 LoadLibraryW(remote) → 載入 talent_hook.dll
    HANDLE hThread = CreateRemoteThread(hProc, nullptr, 0, pLoadLibraryW, remote, 0, nullptr);
    if (!hThread) {
        Msg(L"[注入] CreateRemoteThread 失敗 err=%lu", GetLastError());
        VirtualFreeEx(hProc, remote, 0, MEM_RELEASE);
        return false;
    }

    WaitForSingleObject(hThread, 15000);
    DWORD exitCode = 0;                             // = 載入後 HMODULE 低 32 位元；0 代表載入失敗
    GetExitCodeThread(hThread, &exitCode);
    CloseHandle(hThread);
    VirtualFreeEx(hProc, remote, 0, MEM_RELEASE);

    if (exitCode == 0) {
        Msg(L"[注入] LoadLibraryW 在遊戲行程回傳 0（DLL 載入失敗；路徑或相依是否正確？）");
        return false;
    }
    Msg(L"[注入] 成功：talent_hook.dll 已載入遊戲行程（HMODULE 低位=0x%08X）", exitCode);
    return true;
}

}  // namespace

int wmain(int argc, wchar_t** argv) {
    const std::wstring game   = ArgValue(argc, argv, L"--game", kDefaultGame);
    const std::wstring dll    = ArgValue(argc, argv, L"--dll", DefaultDllPath(game));
    const bool confirm   = HasFlag(argc, argv, L"--confirm");
    const bool noInject  = HasFlag(argc, argv, L"--no-inject");

    Msg(L"=== 天賦視窗測試啟動器（talent_launcher）===");
    Msg(L"遊戲：%s", game.c_str());
    Msg(L"DLL ：%s", dll.c_str());
    Msg(L"");
    Msg(L"[GameGuard 警告] 自由仙境啟用 nProtect GameGuard，注入／hook 可能被偵測 → 踢線或封號。");
    Msg(L"  僅限『已關閉/白名單 GG 的測試客戶端』＋『測服 6901』＋『專用測試帳號』。");
    Msg(L"");

    if (!confirm) {
        Msg(L"[未執行] 未加 --confirm，安全起見不啟動遊戲、不注入。");
        Msg(L"  確認已處理好 GameGuard 與測試環境後，再執行：talent_launcher.exe --confirm");
        return 0;
    }

    if (!PathFileExistsW(game.c_str())) { Msg(L"[錯誤] 找不到遊戲執行檔：%s", game.c_str()); return 2; }
    if (!noInject && !PathFileExistsW(dll.c_str())) { Msg(L"[錯誤] 找不到 DLL：%s（先跑 build.ps1 / install_to_client.ps1）", dll.c_str()); return 3; }

    // 以遊戲所在資料夾為工作目錄，避免相對路徑資源找不到
    wchar_t workDir[MAX_PATH] = {};
    wcsncpy_s(workDir, game.c_str(), _TRUNCATE);
    PathRemoveFileSpecW(workDir);

    STARTUPINFOW si{sizeof(si)};
    PROCESS_INFORMATION pi{};
    std::wstring cmd = L"\"" + game + L"\"";        // CreateProcessW 可能改寫 cmd 緩衝，需可寫
    std::vector<wchar_t> cmdBuf(cmd.begin(), cmd.end());
    cmdBuf.push_back(L'\0');

    // CREATE_SUSPENDED：主執行緒掛起，注入完才 ResumeThread
    // 本程式已是系統管理員，才能啟動 requireAdministrator 的 freero 並對它注入
    if (!CreateProcessW(game.c_str(), cmdBuf.data(), nullptr, nullptr, FALSE,
                        CREATE_SUSPENDED, nullptr, workDir, &si, &pi)) {
        DWORD e = GetLastError();
        Msg(L"[錯誤] CreateProcess 失敗 err=%lu%s", e,
            e == ERROR_ELEVATION_REQUIRED ? L"（需要系統管理員權限：請以管理員身分執行本程式）" : L"");
        return 4;
    }
    Msg(L"[啟動] freero.exe 已以掛起狀態建立 pid=%lu", pi.dwProcessId);

    bool ok = true;
    if (!noInject) {
        ok = InjectDll(pi.hProcess, dll);
        if (!ok) {
            Msg(L"[收尾] 注入失敗，結束遊戲行程避免半殘狀態。");
            TerminateProcess(pi.hProcess, 1);
        }
    } else {
        Msg(L"[略過注入] --no-inject：只掛起啟動遊戲。");
    }

    if (ok) {
        ResumeThread(pi.hThread);                   // 放行主執行緒，遊戲開始跑
        Msg(L"[放行] ResumeThread；遊戲開始執行。登入測服後按 Alt+T 開天賦視窗。");
    }

    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return ok ? 0 : 5;
}
