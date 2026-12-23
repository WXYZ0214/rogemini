using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading;

namespace FreeROController
{
    /// <summary>外部啟動的伺服器：tail log 檔補上控制台訊息（無法綁定已存在行程的 stdout）。</summary>
    internal sealed class LogFileTailer : IDisposable
    {
        private const int PollMs = 300;
        private const int TailLinesOnStart = 150;

        private readonly string _key;
        private readonly string[] _logPaths;
        private readonly Action<string, string, Color> _logCallback;
        private readonly Encoding _encoding = Encoding.GetEncoding(950);
        private readonly object _lock = new();
        private readonly Dictionary<string, long> _positions = new();
        private System.Threading.Timer? _timer;
        private bool _started;

        public LogFileTailer(string key, IEnumerable<string> logPaths, Action<string, string, Color> logCallback)
        {
            _key = key;
            _logPaths = new List<string>(logPaths).ToArray();
            _logCallback = logCallback;
        }

        public void Start(bool readRecentHistory = true)
        {
            lock (_lock)
            {
                if (_started)
                    return;
                _started = true;

                foreach (var path in _logPaths)
                {
                    if (!File.Exists(path))
                    {
                        _positions[path] = 0;
                        continue;
                    }

                    if (readRecentHistory)
                        TailRecentLines(path, TailLinesOnStart);
                    else
                        _positions[path] = new FileInfo(path).Length;
                }

                _timer = new System.Threading.Timer(_ => ReadNewLines(), null, PollMs, PollMs);
            }
        }

        public void Dispose()
        {
            lock (_lock)
            {
                _started = false;
                _timer?.Dispose();
                _timer = null;
            }
        }

        private void TailRecentLines(string path, int maxLines)
        {
            try
            {
                if (!File.Exists(path))
                    return;

                var lines = new Queue<string>(maxLines + 1);
                using var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
                using var reader = new StreamReader(fs, _encoding);
                string? line;
                while ((line = reader.ReadLine()) != null)
                {
                    if (lines.Count >= maxLines)
                        lines.Dequeue();
                    lines.Enqueue(line);
                }

                foreach (var l in lines)
                    _logCallback(_key, l, DarkTheme.TextDim);

                _positions[path] = fs.Length;
            }
            catch
            {
                _positions[path] = 0;
            }
        }

        private void ReadNewLines()
        {
            lock (_lock)
            {
                if (!_started)
                    return;

                foreach (var path in _logPaths)
                {
                    try
                    {
                        if (!File.Exists(path))
                            continue;

                        if (!_positions.TryGetValue(path, out var pos))
                            pos = 0;

                        using var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
                        if (pos > fs.Length)
                            pos = 0;

                        fs.Seek(pos, SeekOrigin.Begin);
                        using var reader = new StreamReader(fs, _encoding);
                        string? line;
                        while ((line = reader.ReadLine()) != null)
                            _logCallback(_key, line, DarkTheme.Text);

                        _positions[path] = fs.Position;
                    }
                    catch
                    {
                        // 檔案被鎖或輪替，下一輪再試
                    }
                }
            }
        }
    }
}
