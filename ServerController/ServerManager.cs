using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Threading.Tasks;

namespace FreeROController
{
    public class ServerProcessInfo
    {
        public string Name { get; set; } = "";
        public string ExePath { get; set; } = "";
        public Process? Process { get; set; }
        public bool IsExternallyAttached { get; set; }
        public bool IsRunning
        {
            get
            {
                if (Process == null)
                    return false;
                try
                {
                    return !Process.HasExited;
                }
                catch
                {
                    return false;
                }
            }
        }
    }

    public class ServerManager
    {
        private readonly string _serverDir;
        private readonly Dictionary<string, ServerProcessInfo> _servers = new();
        private readonly HashSet<int> _managedPids = new();
        private readonly Dictionary<string, LogFileTailer> _logTailers = new();
        private readonly Action<string, string, Color>? _logCallback;
        private readonly object _processLock = new();

        public ServerManager(string serverDir, Action<string, string, Color>? logCallback = null)
        {
            _serverDir = serverDir;
            _logCallback = logCallback;

            _servers["login"] = new ServerProcessInfo { Name = "登入伺服器", ExePath = Path.Combine(serverDir, "login-server.exe") };
            _servers["char"] = new ServerProcessInfo { Name = "角色伺服器", ExePath = Path.Combine(serverDir, "char-server.exe") };
            _servers["map"] = new ServerProcessInfo { Name = "地圖伺服器", ExePath = Path.Combine(serverDir, "map-server.exe") };
            _servers["web"] = new ServerProcessInfo { Name = "網頁 API", ExePath = Path.Combine(serverDir, "web-server.exe") };
        }

        public ServerProcessInfo? GetServer(string key) => _servers.TryGetValue(key, out var info) ? info : null;

        public IEnumerable<KeyValuePair<string, ServerProcessInfo>> GetAllServers() => _servers;

        public bool IsAnyRunning()
        {
            foreach (var s in _servers.Values)
                if (s.IsRunning) return true;
            return false;
        }

        public bool IsAllRunning()
        {
            foreach (var s in _servers.Values)
                if (!s.IsRunning) return false;
            return true;
        }

        public bool IsExternallyAttached(string key)
        {
            if (!_servers.TryGetValue(key, out var info))
                return false;
            return info.IsRunning && info.IsExternallyAttached;
        }

        /// <summary>掃描本目錄 exe 是否已在運行（重開控制器時接管狀態顯示）。</summary>
        public List<(string Key, string Name, int Pid, bool External)> RefreshProcessState()
        {
            var found = new List<(string, string, int, bool)>();
            foreach (var kv in _servers)
            {
                lock (_processLock)
                {
                    var info = kv.Value;
                    if (info.IsRunning)
                    {
                        if (info.IsExternallyAttached)
                            StartLogTailer(kv.Key);
                        continue;
                    }

                    StopLogTailer(kv.Key);
                    info.Process = null;
                    info.IsExternallyAttached = false;

                    var existing = FindExistingByExePath(info.ExePath);
                    if (existing == null)
                        continue;

                    info.Process = existing;
                    info.IsExternallyAttached = !_managedPids.Contains(existing.Id);
                    if (info.IsExternallyAttached)
                        StartLogTailer(kv.Key);
                    found.Add((kv.Key, info.Name, existing.Id, info.IsExternallyAttached));
                }
            }

            return found;
        }

        private static Process? FindExistingByExePath(string exePath)
        {
            var baseName = Path.GetFileNameWithoutExtension(exePath);
            var fullExePath = Path.GetFullPath(exePath);
            foreach (var p in Process.GetProcessesByName(baseName))
            {
                try
                {
                    if (p.HasExited)
                        continue;

                    var procPath = p.MainModule?.FileName;
                    if (procPath != null &&
                        string.Equals(Path.GetFullPath(procPath), fullExePath, StringComparison.OrdinalIgnoreCase))
                        return p;
                }
                catch { }
            }

            return null;
        }

        private void MarkManaged(Process p)
        {
            lock (_processLock)
            {
                _managedPids.Add(p.Id);
            }
        }

        private void MarkExternal(ServerProcessInfo info)
        {
            info.IsExternallyAttached = true;
        }

        private static string LogBaseName(string exePath) =>
            Path.GetFileNameWithoutExtension(exePath);

        private string ConsoleLogPath(string key)
        {
            if (!_servers.TryGetValue(key, out var info))
                return Path.Combine(_serverDir, "log", "unknown_console.log");
            return Path.Combine(_serverDir, "log", LogBaseName(info.ExePath) + "_console.log");
        }

        private IEnumerable<string> ConsoleLogPaths(string key)
        {
            yield return ConsoleLogPath(key);
            // 相容舊版 map_console.log
            if (key == "map")
                yield return Path.Combine(_serverDir, "log", "map_console.log");
        }

        private string ErrorLogPath(string key)
        {
            if (!_servers.TryGetValue(key, out var info))
                return Path.Combine(_serverDir, "log", "unknown_error.log");
            return Path.Combine(_serverDir, "log", LogBaseName(info.ExePath) + "_error.log");
        }

        private IEnumerable<string> ErrorLogPaths(string key)
        {
            yield return ErrorLogPath(key);
            if (key == "map")
                yield return Path.Combine(_serverDir, "log", "map_error.log");
        }

        private void AppendLogFile(string key, string line, bool isError)
        {
            try
            {
                var path = isError ? ErrorLogPath(key) : ConsoleLogPath(key);
                var dir = Path.GetDirectoryName(path);
                if (!string.IsNullOrEmpty(dir) && !Directory.Exists(dir))
                    Directory.CreateDirectory(dir);
                File.AppendAllText(path, line + Environment.NewLine, Encoding.GetEncoding(950));
            }
            catch
            {
                // 寫 log 失敗不影響 UI
            }
        }

        private void StartLogTailer(string key)
        {
            if (_logCallback == null)
                return;

            lock (_processLock)
            {
                if (_logTailers.ContainsKey(key))
                    return;

                var paths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                foreach (var p in ConsoleLogPaths(key))
                    paths.Add(p);
                foreach (var p in ErrorLogPaths(key))
                    paths.Add(p);

                var tailer = new LogFileTailer(key, paths, _logCallback);
                tailer.Start(readRecentHistory: true);
                _logTailers[key] = tailer;
            }
        }

        private void StopLogTailer(string key)
        {
            lock (_processLock)
            {
                if (!_logTailers.TryGetValue(key, out var tailer))
                    return;
                tailer.Dispose();
                _logTailers.Remove(key);
            }
        }

        public void StopAllLogTailers()
        {
            lock (_processLock)
            {
                foreach (var tailer in _logTailers.Values)
                    tailer.Dispose();
                _logTailers.Clear();
            }
        }

        public void StartServer(string key)
        {
            if (!_servers.TryGetValue(key, out var info))
                return;

            lock (_processLock)
            {
                if (info.IsRunning)
                {
                    _logCallback?.Invoke(key, $"{info.Name} 已在運行中", DarkTheme.Warning);
                    return;
                }

                var existing = FindExistingByExePath(info.ExePath);
                if (existing != null)
                {
                    info.Process = existing;
                    if (_managedPids.Contains(existing.Id))
                        info.IsExternallyAttached = false;
                    else
                        MarkExternal(info);
                    _logCallback?.Invoke(key,
                        info.IsExternallyAttached
                            ? $"{info.Name} 偵測到既有行程 PID={existing.Id}（外部啟動；已 tail log 檔，GM 指令需由控制器啟動）"
                            : $"{info.Name} 偵測到既有行程 PID={existing.Id}，已接管",
                        DarkTheme.Warning);
                    if (info.IsExternallyAttached)
                        StartLogTailer(key);
                    return;
                }
            }

            try
            {
                var psi = new ProcessStartInfo
                {
                    FileName = info.ExePath,
                    WorkingDirectory = _serverDir,
                    UseShellExecute = false,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    RedirectStandardInput = true,
                    CreateNoWindow = true,
                    StandardOutputEncoding = System.Text.Encoding.GetEncoding(950),
                    StandardErrorEncoding = System.Text.Encoding.GetEncoding(950),
                };

                var p = new Process { StartInfo = psi, EnableRaisingEvents = true };
                p.OutputDataReceived += (_, e) =>
                {
                    if (!string.IsNullOrEmpty(e.Data))
                    {
                        _logCallback?.Invoke(key, e.Data, DarkTheme.Text);
                        AppendLogFile(key, e.Data, false);
                    }
                };
                p.ErrorDataReceived += (_, e) =>
                {
                    if (!string.IsNullOrEmpty(e.Data))
                    {
                        _logCallback?.Invoke(key, e.Data, DarkTheme.Warning);
                        AppendLogFile(key, e.Data, true);
                    }
                };
                p.Exited += (_, _) => _logCallback?.Invoke(key, $"{info.Name} 進程已結束", DarkTheme.Error);

                p.Start();
                p.BeginOutputReadLine();
                p.BeginErrorReadLine();

                lock (_processLock)
                {
                    info.Process = p;
                    info.IsExternallyAttached = false;
                    MarkManaged(p);
                }

                _logCallback?.Invoke(key, $"{info.Name} 已啟動", DarkTheme.Success);
            }
            catch (Exception ex)
            {
                _logCallback?.Invoke(key, $"{info.Name} 啟動失敗: {ex.Message}", DarkTheme.Error);
            }
        }

        /// <summary>四個伺服器同時啟動（不等待前一個完成）</summary>
        public void StartAll()
        {
            var keys = new[] { "login", "char", "map", "web" };
            foreach (var key in keys)
                Task.Run(() => StartServer(key));
        }

        public void StopServer(string key)
        {
            if (!_servers.TryGetValue(key, out var info))
                return;

            var targets = new List<Process>();
            lock (_processLock)
            {
                if (info.IsRunning)
                    targets.Add(info.Process!);
            }

            if (targets.Count == 0)
            {
                var orphan = FindExistingByExePath(info.ExePath);
                if (orphan != null)
                    targets.Add(orphan);
            }

            var baseName = Path.GetFileNameWithoutExtension(info.ExePath);
            foreach (var p in Process.GetProcessesByName(baseName))
            {
                try
                {
                    if (!p.HasExited && !targets.Exists(t => t.Id == p.Id))
                        targets.Add(p);
                }
                catch { }
            }

            if (targets.Count == 0)
            {
                _logCallback?.Invoke(key, $"{info.Name} 未在運行", DarkTheme.Warning);
                lock (_processLock) { info.Process = null; }
                return;
            }

            foreach (var p in targets)
            {
                try
                {
                    if (!p.HasExited)
                    {
                        p.Kill(true);
                        p.WaitForExit(3000);
                    }
                    _logCallback?.Invoke(key, $"{info.Name} 已停止 (PID={p.Id})", DarkTheme.Success);
                }
                catch (Exception ex)
                {
                    _logCallback?.Invoke(key, $"{info.Name} 停止失敗: {ex.Message}", DarkTheme.Error);
                }
            }

            lock (_processLock)
            {
                foreach (var p in targets)
                    _managedPids.Remove(p.Id);
                info.Process = null;
                info.IsExternallyAttached = false;
            }
            StopLogTailer(key);
        }

        public void StopAll()
        {
            foreach (var key in new[] { "map", "char", "login", "web" })
                Task.Run(() => StopServer(key));
        }

        public void SendCommand(string key, string command)
        {
            if (!_servers.TryGetValue(key, out var info))
                return;

            Process? proc;
            lock (_processLock) { proc = info.Process; }

            if (proc == null || proc.HasExited)
            {
                RefreshProcessState();
                lock (_processLock) { proc = info.Process; }
            }

            if (proc == null || proc.HasExited)
            {
                _logCallback?.Invoke(key, $"{info.Name} 未在運行，無法發送指令", DarkTheme.Warning);
                return;
            }

            if (info.IsExternallyAttached || !_managedPids.Contains(proc.Id))
            {
                _logCallback?.Invoke(key,
                    $"{info.Name} 為外部啟動，控制器無法轉發指令（請用遊戲內 @ 或由控制器重新啟動）",
                    DarkTheme.Warning);
                return;
            }

            try
            {
                proc.StandardInput.WriteLine(command);
                _logCallback?.Invoke(key, ">> " + command, DarkTheme.Accent);
            }
            catch (Exception ex)
            {
                _logCallback?.Invoke(key, $"發送指令失敗: {ex.Message}", DarkTheme.Error);
            }
        }

        public void SendMapCommand(string command) => SendCommand("map", command);
    }
}
