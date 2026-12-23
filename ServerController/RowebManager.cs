using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net.NetworkInformation;
using System.Threading.Tasks;

namespace FreeROController
{
    /// <summary>管理 ROWEB（RemoteClient :3338 + Vite :5173）</summary>
    public class RowebManager
    {
        private readonly string _rowebDir;
        private readonly Action<string, Color>? _logCallback;
        private Process? _remoteClient;
        private Process? _vite;

        public RowebManager(string rowebDir, Action<string, Color>? logCallback = null)
        {
            _rowebDir = rowebDir;
            _logCallback = logCallback;
        }

        public bool IsRemoteClientRunning =>
            (_remoteClient != null && !_remoteClient.HasExited) || IsPortListening(3338);

        public bool IsViteRunning =>
            (_vite != null && !_vite.HasExited) || IsPortListening(5173);

        public bool IsRunning => IsRemoteClientRunning || IsViteRunning;

        public bool IsExternallyRunning =>
            IsRunning && (_remoteClient == null || _remoteClient.HasExited) &&
            (_vite == null || _vite.HasExited);

        public static bool IsPortListening(int port)
        {
            try
            {
                return IPGlobalProperties.GetIPGlobalProperties()
                    .GetActiveTcpListeners()
                    .Any(ep => ep.Port == port);
            }
            catch
            {
                return false;
            }
        }

        public void RefreshRunningState()
        {
            // 僅供狀態顯示；外部 ROWEB 由 停止.bat 處理
        }

        public void Start()
        {
            if (!Directory.Exists(_rowebDir))
            {
                _logCallback?.Invoke($"ROWEB 目錄不存在: {_rowebDir}", DarkTheme.Error);
                return;
            }

            Task.Run(() => StartProcess(
                "RemoteClient",
                Path.Combine(_rowebDir, "RemoteClient"),
                "node",
                "index.js",
                ref _remoteClient));

            Task.Run(() => StartProcess(
                "Vite",
                Path.Combine(_rowebDir, "roBrowserLegacy"),
                "npx",
                "vite --host --port 5173",
                ref _vite));
        }

        private void StartProcess(string label, string workDir, string exe, string args, ref Process? slot)
        {
            if (slot != null && !slot.HasExited)
            {
                _logCallback?.Invoke($"[{label}] 已在運行中", DarkTheme.Warning);
                return;
            }

            if (!Directory.Exists(workDir))
            {
                _logCallback?.Invoke($"[{label}] 目錄不存在: {workDir}", DarkTheme.Error);
                return;
            }

            try
            {
                ProcessStartInfo psi;
                if (exe.Equals("npx", StringComparison.OrdinalIgnoreCase))
                {
                    psi = new ProcessStartInfo
                    {
                        FileName = "cmd.exe",
                        Arguments = $"/c {exe} {args}",
                        WorkingDirectory = workDir,
                        UseShellExecute = false,
                        RedirectStandardOutput = true,
                        RedirectStandardError = true,
                        CreateNoWindow = true,
                        StandardOutputEncoding = System.Text.Encoding.UTF8,
                        StandardErrorEncoding = System.Text.Encoding.UTF8,
                    };
                }
                else
                {
                    psi = new ProcessStartInfo
                    {
                        FileName = exe,
                        Arguments = args,
                        WorkingDirectory = workDir,
                        UseShellExecute = false,
                        RedirectStandardOutput = true,
                        RedirectStandardError = true,
                        CreateNoWindow = true,
                        StandardOutputEncoding = System.Text.Encoding.UTF8,
                        StandardErrorEncoding = System.Text.Encoding.UTF8,
                    };
                }

                var p = new Process { StartInfo = psi, EnableRaisingEvents = true };
                p.OutputDataReceived += (_, e) =>
                {
                    if (!string.IsNullOrEmpty(e.Data))
                        _logCallback?.Invoke($"[{label}] {e.Data}", DarkTheme.Text);
                };
                p.ErrorDataReceived += (_, e) =>
                {
                    if (!string.IsNullOrEmpty(e.Data))
                        _logCallback?.Invoke($"[{label}] {e.Data}", DarkTheme.Warning);
                };
                p.Exited += (_, _) => _logCallback?.Invoke($"[{label}] 進程已結束", DarkTheme.Error);

                p.Start();
                p.BeginOutputReadLine();
                p.BeginErrorReadLine();
                slot = p;
                _logCallback?.Invoke($"[{label}] 已啟動", DarkTheme.Success);
            }
            catch (Exception ex)
            {
                _logCallback?.Invoke($"[{label}] 啟動失敗: {ex.Message}", DarkTheme.Error);
            }
        }

        public void Stop()
        {
            KillTracked(_remoteClient, "RemoteClient");
            _remoteClient = null;
            KillTracked(_vite, "Vite");
            _vite = null;

            var stopBat = Path.Combine(_rowebDir, "停止.bat");
            if (File.Exists(stopBat))
            {
                try
                {
                    var psi = new ProcessStartInfo
                    {
                        FileName = "cmd.exe",
                        Arguments = $"/c \"{stopBat}\" silent",
                        WorkingDirectory = _rowebDir,
                        CreateNoWindow = true,
                        UseShellExecute = false,
                    };
                    using var p = Process.Start(psi);
                    p?.WaitForExit(8000);
                    _logCallback?.Invoke("[ROWEB] 已執行停止腳本", DarkTheme.Success);
                }
                catch (Exception ex)
                {
                    _logCallback?.Invoke($"[ROWEB] 停止腳本失敗: {ex.Message}", DarkTheme.Warning);
                }
            }
        }

        private void KillTracked(Process? p, string label)
        {
            if (p == null) return;
            try
            {
                if (!p.HasExited)
                {
                    p.Kill(true);
                    p.WaitForExit(3000);
                    _logCallback?.Invoke($"[{label}] 已停止", DarkTheme.Success);
                }
            }
            catch (Exception ex)
            {
                _logCallback?.Invoke($"[{label}] 停止失敗: {ex.Message}", DarkTheme.Error);
            }
        }
    }
}
