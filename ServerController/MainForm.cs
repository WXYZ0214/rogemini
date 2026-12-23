using System;
using System.Data;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;

namespace FreeROController
{
    public partial class MainForm : Form
    {
        private readonly ServerManager _serverMgr;
        private readonly RowebManager _rowebMgr;
        private readonly DatabaseManager _db;
        private readonly Dictionary<string, RichTextBox> _consoles = new();
        private readonly Dictionary<string, Label> _serverStatusLabels = new();
        private TabControl? _logTabs;
        private ConsoleLogBuffer? _logBuffer;
        private ToolStripStatusLabel? _lblOnlineStatus;
        private readonly System.Windows.Forms.Timer _refreshTimer;
        private readonly System.Windows.Forms.Timer _perfTimer;
        private int _refreshInterval = 5000;

        private static readonly (string Key, string Title)[] LogTabs = new[]
        {
            ("login", "登入"),
            ("char", "角色"),
            ("map", "地圖"),
            ("web", "網頁API"),
            ("roweb", "網頁版"),
        };

        public MainForm()
        {
            System.Text.Encoding.RegisterProvider(System.Text.CodePagesEncodingProvider.Instance);
            Text = "自由仙境控制器";
            Width = 1400;
            Height = 850;
            StartPosition = FormStartPosition.CenterScreen;
            MinimumSize = new Size(1100, 700);
            AutoScaleMode = AutoScaleMode.Dpi;
            AutoScaleDimensions = new SizeF(96F, 96F);
            Font = new Font("Microsoft JhengHei", 9F);

            var baseDir = AppDomain.CurrentDomain.BaseDirectory;
            _serverMgr = new ServerManager(baseDir, LogToConsole);
            _rowebMgr = new RowebManager(
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Desktop), "ROWEB"),
                (msg, color) => LogToConsole("roweb", msg, color));

            _db = new DatabaseManager("127.0.0.1", 3306, "wxyz0215", "5x78i76f", "ragnarok");

            BuildUI();
            DarkTheme.Apply(this);
            _logBuffer = new ConsoleLogBuffer(this, _consoles, _logTabs);

            _refreshTimer = new System.Windows.Forms.Timer { Interval = _refreshInterval };
            _refreshTimer.Tick += (s, e) => RefreshOnlinePlayers();
            _refreshTimer.Start();

            _perfTimer = new System.Windows.Forms.Timer { Interval = 2000 };
            _perfTimer.Tick += (s, e) => UpdatePerfStats();
            _perfTimer.Start();

            FormClosing += (s, e) =>
            {
                _serverMgr.RefreshProcessState();
                if (_serverMgr.IsAnyRunning() || _rowebMgr.IsRunning)
                {
                    var r = MessageBox.Show("伺服器或網頁版仍在運行中，要一併停止嗎？", "確認關閉",
                        MessageBoxButtons.YesNoCancel, MessageBoxIcon.Question);
                    if (r == DialogResult.Yes)
                    {
                        _serverMgr.StopAll();
                        _rowebMgr.Stop();
                    }
                    else if (r == DialogResult.Cancel)
                    {
                        e.Cancel = true;
                        return;
                    }
                }

                _logBuffer?.Stop();
                _serverMgr.StopAllLogTailers();
            };

            Shown += (_, _) => DiscoverRunningServices();
        }

        private void DiscoverRunningServices(bool logToConsole = true)
        {
            Task.Run(() =>
            {
                var attached = _serverMgr.RefreshProcessState();
                _rowebMgr.RefreshRunningState();

                if (!logToConsole && attached.Count == 0 && !_rowebMgr.IsRunning)
                    return;

                BeginInvoke((Action)(() =>
                {
                    UpdateServerStatusLabels();
                    if (!logToConsole)
                        return;

                    foreach (var item in attached)
                    {
                        var msg = item.External
                            ? $"偵測到 {item.Name} 已在運行 (PID={item.Pid}，外部啟動；已 tail log 檔)"
                            : $"偵測到 {item.Name} 已在運行 (PID={item.Pid})";
                        LogToConsole(item.Key, msg, DarkTheme.Warning);
                    }

                    if (_rowebMgr.IsRunning)
                    {
                        var rowebMsg = _rowebMgr.IsExternallyRunning
                            ? "偵測到網頁版 ROWEB 已在運行（:3338／:5173；外部啟動）"
                            : "偵測到網頁版 ROWEB 已在運行";
                        LogToConsole("roweb", rowebMsg, DarkTheme.Warning);
                    }

                    if (attached.Count == 0 && !_rowebMgr.IsRunning)
                        LogToConsole("map", "未偵測到運行中的伺服器，可按「一鍵啟動全部」", DarkTheme.TextDim);
                }));
            });
        }

        private void LogToConsole(string key, string msg, Color color)
        {
            if (IsDisposed)
                return;
            _logBuffer?.Enqueue(key, msg, color);
        }

        private void ClearCurrentLogTab()
        {
            if (_logTabs?.SelectedTab?.Tag is not string key)
                return;

            var title = _logTabs.SelectedTab.Text.TrimEnd('*');
            if (MessageBox.Show($"確定要清空「{title}」分頁的 log 嗎？", "清空 log",
                    MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes)
                return;

            _logBuffer?.ClearTab(key);
            _logTabs.SelectedTab.Text = title;
        }

        private void StartEverything()
        {
            _serverMgr.StartAll();
            _rowebMgr.Start();
            LogToConsole("map", "正在並行啟動 login／char／map／web-server 與網頁版 ROWEB…", DarkTheme.Accent);
        }

        private void StopEverything()
        {
            _serverMgr.StopAll();
            _rowebMgr.Stop();
            LogToConsole("map", "已送出停止全部伺服器與網頁版指令", DarkTheme.Warning);
        }

        private void UpdateServerStatusLabels()
        {
            foreach (var kv in _serverMgr.GetAllServers())
            {
                if (!_serverStatusLabels.TryGetValue(kv.Key, out var lbl)) continue;
                bool running = kv.Value.IsRunning;
                bool external = kv.Value.IsExternallyAttached;
                lbl.Text = running
                    ? (external ? "● 運行中(外部)" : "● 運行中")
                    : "○ 已停止";
                lbl.ForeColor = running ? DarkTheme.Success : DarkTheme.TextDim;
            }
            if (_serverStatusLabels.TryGetValue("roweb", out var rowebLbl))
            {
                bool running = _rowebMgr.IsRunning;
                bool external = _rowebMgr.IsExternallyRunning;
                rowebLbl.Text = running
                    ? (external ? "● 運行中(外部)" : "● 運行中")
                    : "○ 已停止";
                rowebLbl.ForeColor = running ? DarkTheme.Success : DarkTheme.TextDim;
            }
        }

        private void BuildUI()
        {
            var split = new SplitContainer
            {
                Dock = DockStyle.Fill,
                SplitterDistance = 680,
                Orientation = Orientation.Vertical,
                SplitterWidth = 6,
                SplitterIncrement = 10,
            };

            var leftPanel = new Panel { Dock = DockStyle.Fill, Padding = new Padding(6) };

            var consoleHeader = new Panel { Dock = DockStyle.Top, Height = 28 };
            var btnClearLog = new Button
            {
                Text = "清空此分頁 log",
                Dock = DockStyle.Right,
                Width = 110,
                Height = 26,
            };
            btnClearLog.Click += (_, _) => ClearCurrentLogTab();
            var consoleLabel = new Label
            {
                Text = $"伺服器輸出（最多保留 {ConsoleLogBuffer.MaxLines} 行；{ConsoleLogBuffer.FlushIntervalMs}ms 批次刷新）",
                Dock = DockStyle.Fill,
                TextAlign = ContentAlignment.MiddleLeft,
                ForeColor = DarkTheme.TextDim,
            };
            consoleHeader.Controls.Add(consoleLabel);
            consoleHeader.Controls.Add(btnClearLog);

            _logTabs = new TabControl
            {
                Dock = DockStyle.Fill,
                Padding = new Point(8, 6),
                ItemSize = new Size(72, 26),
                SizeMode = TabSizeMode.Fixed,
            };
            _logTabs.SelectedIndexChanged += (_, _) =>
            {
                if (_logTabs.SelectedTab != null)
                    _logTabs.SelectedTab.Text = _logTabs.SelectedTab.Text.TrimEnd('*');
            };

            foreach (var (key, title) in LogTabs)
            {
                var rtb = new RichTextBox
                {
                    Dock = DockStyle.Fill,
                    ReadOnly = true,
                    WordWrap = false,
                    BorderStyle = BorderStyle.None,
                    Font = new Font("Consolas", 9F),
                    BackColor = Color.FromArgb(25, 25, 30),
                    ForeColor = Color.FromArgb(200, 220, 200),
                };
                _consoles[key] = rtb;
                var page = new TabPage(title) { Tag = key };
                page.Controls.Add(rtb);
                _logTabs.TabPages.Add(page);
            }

            var cmdPanel = new Panel { Dock = DockStyle.Bottom, Height = 40, Padding = new Padding(0, 6, 0, 0) };
            var cmdInput = new TextBox
            {
                Dock = DockStyle.Fill,
                PlaceholderText = "輸入 GM 指令 (如 @broadcast 公告) 後按 Enter（送至 map-server）…",
            };
            var cmdSend = new Button { Text = "發送", Dock = DockStyle.Right, Width = 80, Height = 30 };
            cmdSend.Click += (s, e) => SendCommand(cmdInput.Text);
            cmdInput.KeyDown += (s, e) =>
            {
                if (e.KeyCode == Keys.Enter)
                {
                    SendCommand(cmdInput.Text);
                    cmdInput.Clear();
                    e.SuppressKeyPress = true;
                }
            };
            cmdPanel.Controls.Add(cmdSend);
            cmdPanel.Controls.Add(cmdInput);

            leftPanel.Controls.Add(_logTabs);
            leftPanel.Controls.Add(cmdPanel);
            leftPanel.Controls.Add(consoleHeader);

            split.Panel1.Controls.Add(leftPanel);

            var tabs = new TabControl
            {
                Dock = DockStyle.Fill,
                Padding = new Point(14, 8),
                ItemSize = new Size(90, 28),
                SizeMode = TabSizeMode.Fixed,
            };
            tabs.TabPages.Add(BuildServerTab());
            tabs.TabPages.Add(BuildPlayersTab());
            tabs.TabPages.Add(BuildItemTab());
            tabs.TabPages.Add(BuildAccountTab());
            tabs.TabPages.Add(BuildPerfTab());

            split.Panel2.Controls.Add(tabs);
            Controls.Add(split);

            var status = new StatusStrip { Dock = DockStyle.Bottom };
            status.Items.Add(new ToolStripStatusLabel("就緒"));
            status.Items.Add(new ToolStripSeparator());
            _lblOnlineStatus = new ToolStripStatusLabel("線上: 0");
            status.Items.Add(_lblOnlineStatus);
            Controls.Add(status);
        }

        private void SendCommand(string text)
        {
            if (string.IsNullOrWhiteSpace(text)) return;
            var cmd = text.Trim();
            if (!cmd.StartsWith("admin:", StringComparison.OrdinalIgnoreCase))
                cmd = "admin:" + cmd;
            _serverMgr.SendMapCommand(cmd);
        }

        // ===== Tab 1: 伺服器控制 =====
        private TabPage BuildServerTab()
        {
            var tab = new TabPage("伺服器控制");
            var panel = new Panel { Dock = DockStyle.Fill, Padding = new Padding(10), AutoScroll = true };

            var topRow = new FlowLayoutPanel
            {
                Dock = DockStyle.Top,
                Height = 52,
                FlowDirection = FlowDirection.LeftToRight,
                WrapContents = false,
                Padding = new Padding(0, 0, 0, 8),
            };

            var btnStartAll = DarkTheme.CreateSuccessButton("一鍵啟動全部（含網頁版）");
            btnStartAll.Width = 200;
            btnStartAll.Height = 40;
            btnStartAll.Click += (s, e) => StartEverything();

            var btnStopAll = DarkTheme.CreateDangerButton("一鍵停止全部（含網頁版）");
            btnStopAll.Width = 200;
            btnStopAll.Height = 40;
            btnStopAll.Click += (s, e) => StopEverything();

            var btnRescan = new Button { Text = "重新偵測", Width = 100, Height = 40 };
            btnRescan.Click += (_, _) => DiscoverRunningServices();

            var lblHint = new Label
            {
                Text = "重開控制器會自動偵測已運行的伺服器；外部啟動者會 tail log 目錄（log/*_console.log）",
                AutoSize = true,
                Padding = new Padding(8, 12, 0, 0),
                ForeColor = DarkTheme.TextDim,
            };

            topRow.Controls.Add(btnStartAll);
            topRow.Controls.Add(btnStopAll);
            topRow.Controls.Add(btnRescan);
            topRow.Controls.Add(lblHint);
            panel.Controls.Add(topRow);

            var serverGrid = new TableLayoutPanel
            {
                Dock = DockStyle.Top,
                ColumnCount = 5,
                RowCount = 1,
                Height = 110,
                Padding = new Padding(0, 4, 0, 12),
            };
            for (int i = 0; i < 5; i++)
                serverGrid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 20F));

            foreach (var kv in _serverMgr.GetAllServers())
            {
                var col = serverGrid.Controls.Count;
                serverGrid.Controls.Add(BuildServerCard(kv.Key, kv.Value.Name, () => _serverMgr.StartServer(kv.Key), () => _serverMgr.StopServer(kv.Key)), col, 0);
            }
            serverGrid.Controls.Add(BuildServerCard("roweb", "網頁版 ROWEB", () => _rowebMgr.Start(), () => _rowebMgr.Stop()), 4, 0);

            panel.Controls.Add(serverGrid);

            var announceGroup = new GroupBox
            {
                Text = "發送全服公告",
                Dock = DockStyle.Top,
                Height = 130,
                Padding = new Padding(10, 8, 10, 10),
            };
            var btnAnnounce = new Button { Text = "發送公告", Dock = DockStyle.Bottom, Height = 36 };
            var txtAnnounce = new TextBox
            {
                Dock = DockStyle.Fill,
                PlaceholderText = "輸入公告內容…",
                Multiline = true,
            };
            btnAnnounce.Click += (s, e) =>
            {
                var msg = txtAnnounce.Text.Trim();
                if (string.IsNullOrEmpty(msg))
                {
                    MessageBox.Show("請輸入公告內容", "提示");
                    return;
                }
                _serverMgr.SendMapCommand($"admin:@broadcast {msg}");
                LogToConsole("map", $"已發送公告: {msg}", DarkTheme.Accent);
                txtAnnounce.Clear();
            };
            announceGroup.Controls.Add(btnAnnounce);
            announceGroup.Controls.Add(txtAnnounce);
            panel.Controls.Add(announceGroup);

            tab.Controls.Add(panel);
            return tab;
        }

        private void SelectLogTab(string key)
        {
            if (_logTabs == null) return;
            foreach (TabPage page in _logTabs.TabPages)
            {
                if (page.Tag as string == key)
                {
                    _logTabs.SelectedTab = page;
                    page.Text = page.Text.TrimEnd('*');
                    break;
                }
            }
        }

        private Panel BuildServerCard(string key, string title, Action onStart, Action onStop)
        {
            var card = new Panel
            {
                Dock = DockStyle.Fill,
                Margin = new Padding(4),
                Padding = new Padding(8, 6, 8, 6),
                BackColor = DarkTheme.BgAlt,
            };

            var statusLbl = new Label
            {
                Text = "○ 已停止",
                Dock = DockStyle.Top,
                Height = 22,
                TextAlign = ContentAlignment.MiddleCenter,
                ForeColor = DarkTheme.TextDim,
                Font = new Font("Microsoft JhengHei", 8.5F, FontStyle.Bold),
            };
            _serverStatusLabels[key] = statusLbl;

            var nameLbl = new Label
            {
                Text = title,
                Dock = DockStyle.Top,
                Height = 24,
                TextAlign = ContentAlignment.MiddleCenter,
                ForeColor = DarkTheme.Text,
            };

            var btnRow = new Panel { Dock = DockStyle.Bottom, Height = 32 };
            var btnStart = new Button { Text = "啟動", Dock = DockStyle.Left, Width = 58, Height = 28 };
            btnStart.Click += (_, _) =>
            {
                SelectLogTab(key);
                onStart();
            };
            var btnStop = new Button { Text = "停止", Dock = DockStyle.Right, Width = 58, Height = 28 };
            btnStop.Click += (_, _) => onStop();
            btnRow.Controls.Add(btnStop);
            btnRow.Controls.Add(btnStart);

            card.Controls.Add(btnRow);
            card.Controls.Add(nameLbl);
            card.Controls.Add(statusLbl);
            return card;
        }

        // ===== Tab 2: 線上玩家 =====
        private ListView _lvPlayers = null!;
        private TabPage BuildPlayersTab()
        {
            var tab = new TabPage("線上玩家");
            var panel = new Panel { Dock = DockStyle.Fill, Padding = new Padding(10) };

            var topPanel = new Panel { Dock = DockStyle.Top, Height = 44, Padding = new Padding(0, 8, 0, 4) };

            var btnRefresh = new Button { Text = "重新整理", Dock = DockStyle.Left, Width = 90, Height = 30 };
            btnRefresh.Click += (s, e) => RefreshOnlinePlayers();

            var lblCount = new Label
            {
                Text = "線上人數: 0",
                Dock = DockStyle.Fill,
                TextAlign = ContentAlignment.MiddleLeft,
                Padding = new Padding(10, 0, 0, 0),
            };
            topPanel.Controls.Add(btnRefresh);
            topPanel.Controls.Add(lblCount);

            _lvPlayers = new ListView
            {
                Dock = DockStyle.Fill,
                View = View.Details,
                FullRowSelect = true,
                GridLines = true,
                MultiSelect = false,
            };
            _lvPlayers.Columns.Add("帳號", 100);
            _lvPlayers.Columns.Add("角色名", 110);
            _lvPlayers.Columns.Add("Base", 60);
            _lvPlayers.Columns.Add("Job", 60);
            _lvPlayers.Columns.Add("職業", 90);
            _lvPlayers.Columns.Add("地圖", 100);
            _lvPlayers.Columns.Add("座標", 80);
            _lvPlayers.Columns.Add("AID", 70);
            _lvPlayers.Columns.Add("CID", 70);

            panel.Controls.Add(_lvPlayers);
            panel.Controls.Add(topPanel);

            // 右鍵選單
            var ctxMenu = new ContextMenuStrip();
            ctxMenu.Items.Add("查詢道具", null, (s, e) => ShowPlayerItems());
            ctxMenu.Items.Add("踢下線", null, (s, e) => KickSelectedPlayer());
            ctxMenu.Items.Add("-");
            ctxMenu.Items.Add("給予道具", null, (s, e) => GiveItemToSelected());
            ctxMenu.Items.Add("刪除道具", null, (s, e) => DelItemFromSelected());
            ctxMenu.Items.Add("給予時效裝備", null, (s, e) => RentItemToSelected());
            _lvPlayers.ContextMenuStrip = ctxMenu;

            tab.Controls.Add(panel);
            return tab;
        }

        private void RefreshOnlinePlayers()
        {
            if (IsDisposed || _lvPlayers == null) return;
            try
            {
                Invoke((Action)(() =>
                {
                    _lvPlayers.Items.Clear();
                    try
                    {
                        var dt = _db.GetOnlinePlayers();
                        foreach (DataRow row in dt.Rows)
                        {
                            var item = new ListViewItem(row["userid"]?.ToString() ?? "");
                            item.SubItems.Add(row["name"]?.ToString() ?? "");
                            item.SubItems.Add(row["base_level"]?.ToString() ?? "");
                            item.SubItems.Add(row["job_level"]?.ToString() ?? "");
                            item.SubItems.Add(row["class"]?.ToString() ?? "");
                            item.SubItems.Add(row["last_map"]?.ToString() ?? "");
                            item.SubItems.Add($"{row["last_x"]},{row["last_y"]}");
                            item.SubItems.Add(row["account_id"]?.ToString() ?? "");
                            item.SubItems.Add(row["char_id"]?.ToString() ?? "");
                            item.Tag = row;
                            _lvPlayers.Items.Add(item);
                        }

                        var lblCount = _lvPlayers.Parent.Controls.OfType<Panel>()
                            .SelectMany(p => p.Controls.OfType<Label>())
                            .FirstOrDefault();
                        if (lblCount != null)
                            lblCount.Text = $"線上人數: {_lvPlayers.Items.Count}";
                    }
                    catch (Exception ex)
                    {
                        LogToConsole("map",$"查詢線上玩家失敗: {ex.Message}", DarkTheme.Error);
                    }
                }));
            }
            catch { }
        }

        private DataRow? GetSelectedPlayerRow()
        {
            if (_lvPlayers.SelectedItems.Count == 0)
            {
                MessageBox.Show("請先選擇一位玩家", "提示");
                return null;
            }
            return _lvPlayers.SelectedItems[0].Tag as DataRow;
        }

        private void ShowPlayerItems()
        {
            var row = GetSelectedPlayerRow();
            if (row == null) return;

            int charId = Convert.ToInt32(row["char_id"]);
            int accountId = Convert.ToInt32(row["account_id"]);
            string name = row["name"].ToString() ?? "";

            var dlg = new ItemViewForm(_db, charId, accountId, name);
            dlg.ShowDialog(this);
        }

        private void KickSelectedPlayer()
        {
            var row = GetSelectedPlayerRow();
            if (row == null) return;

            string name = row["name"].ToString() ?? "";
            if (MessageBox.Show($"確定要將玩家 [{name}] 踢下線嗎？", "確認",
                MessageBoxButtons.YesNo, MessageBoxIcon.Warning) == DialogResult.Yes)
            {
                _serverMgr.SendMapCommand($"admin:@kick {name}");
                LogToConsole("map",$"已踢除玩家: {name}", DarkTheme.Warning);
            }
        }

        private void GiveItemToSelected()
        {
            var row = GetSelectedPlayerRow();
            if (row == null) return;

            string name = row["name"].ToString() ?? "";
            var dlg = new InputDialog("給予道具",
                "輸入道具ID:", "輸入數量:", "1");
            if (dlg.ShowDialog(this) == DialogResult.OK)
            {
                uint itemId = dlg.Value1;
                int amount = (int)dlg.Value2;
                if (itemId > 0 && amount > 0)
                {
                    _serverMgr.SendMapCommand($"admin:#item {name} {itemId} {amount}");
                    LogToConsole("map",$"已給予 {name} 道具 {itemId} x{amount}", DarkTheme.Accent);
                }
            }
        }

        private void DelItemFromSelected()
        {
            var row = GetSelectedPlayerRow();
            if (row == null) return;

            string name = row["name"].ToString() ?? "";
            var dlg = new InputDialog("刪除道具",
                "輸入道具ID:", "輸入數量:", "1");
            if (dlg.ShowDialog(this) == DialogResult.OK)
            {
                uint itemId = dlg.Value1;
                int amount = (int)dlg.Value2;
                if (itemId > 0 && amount > 0)
                {
                    _serverMgr.SendMapCommand($"admin:#delitem {name} {itemId} {amount}");
                    LogToConsole("map",$"已刪除 {name} 道具 {itemId} x{amount}", DarkTheme.Warning);
                }
            }
        }

        private void RentItemToSelected()
        {
            var row = GetSelectedPlayerRow();
            if (row == null) return;

            string name = row["name"].ToString() ?? "";
            var dlg = new RentItemDialog();
            if (dlg.ShowDialog(this) == DialogResult.OK)
            {
                uint itemId = dlg.ItemId;
                int seconds = dlg.Seconds;
                if (itemId > 0 && seconds > 0)
                {
                    _serverMgr.SendMapCommand($"admin:#rentitem {name} {itemId} {seconds}");
                    LogToConsole("map",$"已給予 {name} 時效裝備 {itemId} ({seconds}秒)", DarkTheme.Accent);
                }
            }
        }

        // ===== Tab 3: 道具查詢 =====
        private TabPage BuildItemTab()
        {
            var tab = new TabPage("道具查詢");
            var panel = new Panel { Dock = DockStyle.Fill, Padding = new Padding(10) };

            var searchPanel = new Panel { Dock = DockStyle.Top, Height = 44, Padding = new Padding(0, 8, 0, 4) };
            var txtSearch = new TextBox
            {
                Dock = DockStyle.Fill,
                PlaceholderText = "輸入角色名稱搜尋...",
            };
            var btnSearch = new Button { Text = "搜尋", Dock = DockStyle.Right, Width = 80, Height = 30 };
            btnSearch.Click += (s, e) =>
            {
                var name = txtSearch.Text.Trim();
                if (string.IsNullOrEmpty(name)) return;
                try
                {
                    var dt = _db.SearchPlayer(name);
                    var resultDlg = new PlayerSearchForm(_db, dt);
                    resultDlg.ShowDialog(this);
                }
                catch (Exception ex)
                {
                    LogToConsole("map",$"搜尋失敗: {ex.Message}", DarkTheme.Error);
                }
            };
            txtSearch.KeyDown += (s, e) =>
            {
                if (e.KeyCode == Keys.Enter) btnSearch.PerformClick();
            };
            searchPanel.Controls.Add(btnSearch);
            searchPanel.Controls.Add(txtSearch);

            var lvResult = new ListView
            {
                Dock = DockStyle.Fill,
                View = View.Details,
                FullRowSelect = true,
                GridLines = true,
            };
            lvResult.Columns.Add("帳號", 100);
            lvResult.Columns.Add("角色名", 110);
            lvResult.Columns.Add("Base", 60);
            lvResult.Columns.Add("Job", 60);
            lvResult.Columns.Add("地圖", 100);
            lvResult.Columns.Add("線上", 50);

            panel.Controls.Add(lvResult);
            panel.Controls.Add(searchPanel);

            tab.Controls.Add(panel);
            return tab;
        }

        // ===== Tab 4: 帳號管理 =====
        private ListView _lvAccounts = null!;
        private TabPage BuildAccountTab()
        {
            var tab = new TabPage("帳號管理");
            var panel = new Panel { Dock = DockStyle.Fill, Padding = new Padding(10) };

            var topPanel = new Panel { Dock = DockStyle.Top, Height = 44, Padding = new Padding(0, 8, 0, 4) };
            var btnLoad = new Button { Text = "載入帳號", Dock = DockStyle.Left, Width = 90, Height = 30 };
            btnLoad.Click += (s, e) => LoadAccounts();
            var lblHint = new Label { Text = "右鍵帳號可停權/解權/修改VIP", Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft, Padding = new Padding(10,0,0,0) };
            topPanel.Controls.Add(btnLoad);
            topPanel.Controls.Add(lblHint);

            _lvAccounts = new ListView
            {
                Dock = DockStyle.Fill,
                View = View.Details,
                FullRowSelect = true,
                GridLines = true,
                MultiSelect = false,
            };
            _lvAccounts.Columns.Add("AID", 70);
            _lvAccounts.Columns.Add("帳號", 120);
            _lvAccounts.Columns.Add("狀態", 70);
            _lvAccounts.Columns.Add("VIP", 60);
            _lvAccounts.Columns.Add("登入次數", 80);
            _lvAccounts.Columns.Add("最後登入", 150);
            _lvAccounts.Columns.Add("Email", 160);

            var ctxMenu = new ContextMenuStrip();
            ctxMenu.Items.Add("停權", null, (s, e) => SetAccountState(5));
            ctxMenu.Items.Add("解權", null, (s, e) => SetAccountState(0));
            ctxMenu.Items.Add("-");
            ctxMenu.Items.Add("設VIP 1", null, (s, e) => SetVip(1));
            ctxMenu.Items.Add("設VIP 2", null, (s, e) => SetVip(2));
            ctxMenu.Items.Add("設VIP 3", null, (s, e) => SetVip(3));
            _lvAccounts.ContextMenuStrip = ctxMenu;

            panel.Controls.Add(_lvAccounts);
            panel.Controls.Add(topPanel);

            tab.Controls.Add(panel);
            return tab;
        }

        private void LoadAccounts()
        {
            try
            {
                _lvAccounts.Items.Clear();
                var dt = _db.GetAccounts(200, 0);
                foreach (DataRow row in dt.Rows)
                {
                    var item = new ListViewItem(row["account_id"]?.ToString() ?? "");
                    item.SubItems.Add(row["userid"]?.ToString() ?? "");
                    int state = Convert.ToInt32(row["state"]);
                    item.SubItems.Add(state == 0 ? "正常" : "停權");
                    item.SubItems.Add(row["vip_level"]?.ToString() ?? "1");
                    item.SubItems.Add(row["logincount"]?.ToString() ?? "0");
                    item.SubItems.Add(row["lastlogin"]?.ToString() ?? "");
                    item.SubItems.Add(row["email"]?.ToString() ?? "");
                    item.Tag = row;
                    _lvAccounts.Items.Add(item);
                }
            }
            catch (Exception ex)
            {
                LogToConsole("map",$"載入帳號失敗: {ex.Message}", DarkTheme.Error);
            }
        }

        private void SetAccountState(int state)
        {
            if (_lvAccounts.SelectedItems.Count == 0) return;
            var row = _lvAccounts.SelectedItems[0].Tag as DataRow;
            if (row == null) return;
            int aid = Convert.ToInt32(row["account_id"]);
            string userid = row["userid"].ToString() ?? "";
            string action = state == 0 ? "解權" : "停權";

            if (MessageBox.Show($"確定要對帳號 [{userid}] {action}嗎？", "確認",
                MessageBoxButtons.YesNo, MessageBoxIcon.Warning) == DialogResult.Yes)
            {
                _db.SetAccountState(aid, state);
                LogToConsole("map",$"帳號 {userid} 已{action}", DarkTheme.Warning);
                LoadAccounts();
            }
        }

        private void SetVip(int level)
        {
            if (_lvAccounts.SelectedItems.Count == 0) return;
            var row = _lvAccounts.SelectedItems[0].Tag as DataRow;
            if (row == null) return;
            int aid = Convert.ToInt32(row["account_id"]);
            string userid = row["userid"].ToString() ?? "";

            _db.SetVipLevel(aid, level);
            LogToConsole("map",$"帳號 {userid} VIP 等級已設為 {level}", DarkTheme.Accent);
            LoadAccounts();
        }

        // ===== Tab 5: 效能監控 =====
        private Label _lblCpu = null!;
        private Label _lblRam = null!;
        private Label _lblOnline = null!;
        private Label _lblMapStatus = null!;
        private ProgressBar _pbCpu = null!;
        private ProgressBar _pbRam = null!;

        private TabPage BuildPerfTab()
        {
            var tab = new TabPage("效能監控");
            var panel = new Panel { Dock = DockStyle.Fill, Padding = new Padding(20) };

            var infoPanel = new TableLayoutPanel
            {
                Dock = DockStyle.Top,
                ColumnCount = 2,
                ColumnStyles = { new ColumnStyle(SizeType.Absolute, 130), new ColumnStyle(SizeType.Percent, 100) },
                RowCount = 5,
                RowStyles = { new RowStyle(SizeType.Absolute, 36), new RowStyle(SizeType.Absolute, 36), new RowStyle(SizeType.Absolute, 50), new RowStyle(SizeType.Absolute, 50), new RowStyle(SizeType.Absolute, 36) },
                Height = 220,
            };

            infoPanel.Controls.Add(new Label { Text = "伺服器狀態:", Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft }, 0, 0);
            _lblMapStatus = new Label { Text = "檢查中...", Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft };
            infoPanel.Controls.Add(_lblMapStatus, 1, 0);

            infoPanel.Controls.Add(new Label { Text = "線上人數:", Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft }, 0, 1);
            _lblOnline = new Label { Text = "0", Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft };
            infoPanel.Controls.Add(_lblOnline, 1, 1);

            infoPanel.Controls.Add(new Label { Text = "CPU 使用率:", Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft }, 0, 2);
            var cpuPanel = new Panel { Dock = DockStyle.Fill };
            _pbCpu = new ProgressBar { Dock = DockStyle.Fill, Height = 20 };
            _lblCpu = new Label { Text = "0%", Dock = DockStyle.Bottom, TextAlign = ContentAlignment.MiddleRight };
            cpuPanel.Controls.Add(_pbCpu);
            cpuPanel.Controls.Add(_lblCpu);
            infoPanel.Controls.Add(cpuPanel, 1, 2);

            infoPanel.Controls.Add(new Label { Text = "記憶體使用:", Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft }, 0, 3);
            var ramPanel = new Panel { Dock = DockStyle.Fill };
            _pbRam = new ProgressBar { Dock = DockStyle.Fill, Height = 20 };
            _lblRam = new Label { Text = "0 MB", Dock = DockStyle.Bottom, TextAlign = ContentAlignment.MiddleRight };
            ramPanel.Controls.Add(_pbRam);
            ramPanel.Controls.Add(_lblRam);
            infoPanel.Controls.Add(ramPanel, 1, 3);

            infoPanel.Controls.Add(new Label { Text = "進程狀態:", Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft }, 0, 4);
            var lblProcs = new Label { Text = "", Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft };
            infoPanel.Controls.Add(lblProcs, 1, 4);

            panel.Controls.Add(infoPanel);

            tab.Controls.Add(panel);
            return tab;
        }

        private void UpdatePerfStats()
        {
            if (IsDisposed) return;
            try
            {
                Invoke((Action)(() =>
                {
                    _serverMgr.RefreshProcessState();
                    _rowebMgr.RefreshRunningState();

                    // CPU
                    try
                    {
                        var proc = System.Diagnostics.Process.GetCurrentProcess();
                        _lblRam.Text = $"{proc.WorkingSet64 / 1024 / 1024} MB";
                        _pbRam.Maximum = 4096;
                        _pbRam.Value = Math.Min((int)(proc.WorkingSet64 / 1024 / 1024), 4096);
                    }
                    catch { }

                    // 線上人數
                    try
                    {
                        int count = _db.GetOnlineCount();
                        _lblOnline.Text = count.ToString();
                        if (_lblOnlineStatus != null)
                            _lblOnlineStatus.Text = $"線上: {count}";
                    }
                    catch { }

                    UpdateServerStatusLabels();

                    // 進程狀態
                    var mapInfo = _serverMgr.GetServer("map");
                    _lblMapStatus.Text = mapInfo != null && mapInfo.IsRunning ? "運行中 ✓" : "已停止 ✗";
                    _lblMapStatus.ForeColor = mapInfo != null && mapInfo.IsRunning ? DarkTheme.Success : DarkTheme.Error;
                }));
            }
            catch { }
        }
    }
}
