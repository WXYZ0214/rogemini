using System.Collections.Generic;
using System.Windows.Forms;

namespace FreeROController
{
    /// <summary>背景執行緒 enqueue、定時批次刷新 RichTextBox，並限制行數。</summary>
    internal sealed class ConsoleLogBuffer
    {
        public const int MaxLines = 3000;
        public const int FlushIntervalMs = 200;
        private const int MaxPendingPerKey = 5000;

        private readonly object _lock = new();
        private readonly Dictionary<string, List<LogEntry>> _pending = new();
        private readonly HashSet<string> _dirtyTabs = new();
        private readonly System.Windows.Forms.Timer _flushTimer;
        private readonly Control _uiRoot;
        private readonly Dictionary<string, RichTextBox> _consoles;
        private readonly TabControl? _logTabs;

        private struct LogEntry
        {
            public string Line;
            public Color Color;
        }

        public ConsoleLogBuffer(Control uiRoot, Dictionary<string, RichTextBox> consoles, TabControl? logTabs)
        {
            _uiRoot = uiRoot;
            _consoles = consoles;
            _logTabs = logTabs;
            _flushTimer = new System.Windows.Forms.Timer { Interval = FlushIntervalMs };
            _flushTimer.Tick += (_, _) => Flush();
            _flushTimer.Start();
        }

        public void Enqueue(string key, string msg, Color color)
        {
            var line = $"[{DateTime.Now:HH:mm:ss}] {msg}\n";
            lock (_lock)
            {
                if (!_pending.TryGetValue(key, out var list))
                {
                    list = new List<LogEntry>();
                    _pending[key] = list;
                }

                list.Add(new LogEntry { Line = line, Color = color });
                if (list.Count > MaxPendingPerKey)
                    list.RemoveRange(0, list.Count - MaxPendingPerKey);

                _dirtyTabs.Add(key);
            }
        }

        public void Flush()
        {
            Dictionary<string, List<LogEntry>> snapshot;
            HashSet<string> dirty;
            lock (_lock)
            {
                if (_pending.Count == 0)
                    return;

                snapshot = new Dictionary<string, List<LogEntry>>();
                foreach (var kv in _pending)
                {
                    if (kv.Value.Count == 0)
                        continue;
                    snapshot[kv.Key] = new List<LogEntry>(kv.Value);
                    kv.Value.Clear();
                }

                if (snapshot.Count == 0)
                    return;

                dirty = new HashSet<string>(_dirtyTabs);
                _dirtyTabs.Clear();
            }

            if (_uiRoot.IsDisposed || !_uiRoot.IsHandleCreated)
                return;

            try
            {
                if (_uiRoot.InvokeRequired)
                    _uiRoot.BeginInvoke((Action)(() => ApplyFlush(snapshot, dirty)));
                else
                    ApplyFlush(snapshot, dirty);
            }
            catch { }
        }

        private void ApplyFlush(Dictionary<string, List<LogEntry>> snapshot, HashSet<string> dirty)
        {
            foreach (var kv in snapshot)
            {
                if (!_consoles.TryGetValue(kv.Key, out var rtb))
                    rtb = _consoles.GetValueOrDefault("map");
                if (rtb == null)
                    continue;

                rtb.SuspendLayout();
                foreach (var entry in kv.Value)
                {
                    rtb.SelectionStart = rtb.TextLength;
                    rtb.SelectionLength = 0;
                    rtb.SelectionColor = entry.Color;
                    rtb.AppendText(entry.Line);
                }

                TrimRichTextBoxLines(rtb, MaxLines);
                rtb.ScrollToCaret();
                rtb.ResumeLayout();

                if (_logTabs == null || !dirty.Contains(kv.Key))
                    continue;
                if (_logTabs.SelectedTab?.Tag as string == kv.Key)
                    continue;

                foreach (TabPage page in _logTabs.TabPages)
                {
                    if (page.Tag as string != kv.Key)
                        continue;
                    page.Text = page.Text.TrimEnd('*') + "*";
                    break;
                }
            }
        }

        public void ClearTab(string key)
        {
            if (!_consoles.TryGetValue(key, out var rtb))
                return;

            void Clear()
            {
                rtb.Clear();
                lock (_lock)
                {
                    if (_pending.TryGetValue(key, out var list))
                        list.Clear();
                    _dirtyTabs.Remove(key);
                }
            }

            if (_uiRoot.IsDisposed)
                return;

            try
            {
                if (_uiRoot.InvokeRequired)
                    _uiRoot.Invoke((Action)Clear);
                else
                    Clear();
            }
            catch { }
        }

        public void Stop()
        {
            _flushTimer.Stop();
            Flush();
        }

        public static void TrimRichTextBoxLines(RichTextBox rtb, int maxLines)
        {
            if (maxLines <= 0)
                return;

            var text = rtb.Text;
            if (string.IsNullOrEmpty(text))
                return;

            int newlines = 0;
            foreach (char c in text)
            {
                if (c == '\n')
                    newlines++;
            }

            int totalLines = newlines + (text[^1] == '\n' ? 0 : 1);
            if (totalLines <= maxLines)
                return;

            int toRemove = totalLines - maxLines;
            int seen = 0;
            int cutAt = 0;
            for (int i = 0; i < text.Length; i++)
            {
                if (text[i] != '\n')
                    continue;
                seen++;
                if (seen >= toRemove)
                {
                    cutAt = i + 1;
                    break;
                }
            }

            if (cutAt <= 0)
                return;

            rtb.Select(0, cutAt);
            rtb.SelectedText = "";
        }
    }
}
