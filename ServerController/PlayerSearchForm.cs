using System;
using System.Data;
using System.Windows.Forms;

namespace FreeROController
{
    public class PlayerSearchForm : Form
    {
        public PlayerSearchForm(DatabaseManager db, DataTable searchResults)
        {
            Text = "玩家搜尋結果";
            Width = 800;
            Height = 500;
            StartPosition = FormStartPosition.CenterParent;

            var lv = new ListView
            {
                Dock = DockStyle.Fill,
                View = View.Details,
                FullRowSelect = true,
                GridLines = true,
            };
            lv.Columns.Add("帳號", 80);
            lv.Columns.Add("角色名", 90);
            lv.Columns.Add("Base", 50);
            lv.Columns.Add("Job", 50);
            lv.Columns.Add("地圖", 80);
            lv.Columns.Add("線上", 40);
            lv.Columns.Add("AID", 60);
            lv.Columns.Add("CID", 60);

            foreach (DataRow row in searchResults.Rows)
            {
                var item = new ListViewItem(row["userid"]?.ToString() ?? "");
                item.SubItems.Add(row["name"]?.ToString() ?? "");
                item.SubItems.Add(row["base_level"]?.ToString() ?? "");
                item.SubItems.Add(row["job_level"]?.ToString() ?? "");
                item.SubItems.Add(row["last_map"]?.ToString() ?? "");
                item.SubItems.Add(Convert.ToInt32(row["online"]) == 1 ? "是" : "否");
                item.SubItems.Add(row["account_id"]?.ToString() ?? "");
                item.SubItems.Add(row["char_id"]?.ToString() ?? "");
                item.Tag = row;
                lv.Items.Add(item);
            }

            lv.DoubleClick += (s, e) =>
            {
                if (lv.SelectedItems.Count == 0) return;
                var row = lv.SelectedItems[0].Tag as DataRow;
                if (row == null) return;
                int charId = Convert.ToInt32(row["char_id"]);
                int accountId = Convert.ToInt32(row["account_id"]);
                string name = row["name"].ToString() ?? "";
                var dlg = new ItemViewForm(db, charId, accountId, name);
                dlg.ShowDialog(this);
            };

            var lblHint = new Label
            {
                Text = "雙擊玩家可查看道具列表",
                Dock = DockStyle.Bottom,
                TextAlign = ContentAlignment.MiddleLeft,
                Height = 30,
                Padding = new Padding(10, 0, 0, 0),
            };

            Controls.Add(lblHint);
            Controls.Add(lv);
            DarkTheme.Apply(this);
        }
    }
}
