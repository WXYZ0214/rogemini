using System;
using System.Data;
using System.Windows.Forms;

namespace FreeROController
{
    public class ItemViewForm : Form
    {
        public ItemViewForm(DatabaseManager db, int charId, int accountId, string playerName)
        {
            Text = $"{playerName} 的道具列表";
            Width = 900;
            Height = 560;
            StartPosition = FormStartPosition.CenterParent;

            var tabs = new TabControl { Dock = DockStyle.Fill, Padding = new Point(8, 4) };

            // 背包
            var tabInv = new TabPage("背包");
            var lvInv = CreateListView();
            tabInv.Controls.Add(lvInv);
            FillListView(lvInv, db.GetPlayerInventory(charId));

            // 裝備
            var tabEquip = new TabPage("裝備中");
            var lvEquip = CreateListView();
            tabEquip.Controls.Add(lvEquip);
            FillListView(lvEquip, db.GetPlayerEquip(charId));

            // 倉庫
            var tabStorage = new TabPage("倉庫");
            var lvStorage = CreateListView();
            tabStorage.Controls.Add(lvStorage);
            FillListView(lvStorage, db.GetPlayerStorage(accountId));

            tabs.TabPages.Add(tabInv);
            tabs.TabPages.Add(tabEquip);
            tabs.TabPages.Add(tabStorage);

            Controls.Add(tabs);
            DarkTheme.Apply(this);
        }

        private ListView CreateListView()
        {
            var lv = new ListView
            {
                Dock = DockStyle.Fill,
                View = View.Details,
                FullRowSelect = true,
                GridLines = true,
            };
            lv.Columns.Add("道具ID", 70);
            lv.Columns.Add("道具名稱", 180);
            lv.Columns.Add("數量", 55);
            lv.Columns.Add("精煉", 50);
            lv.Columns.Add("已鑑定", 60);
            lv.Columns.Add("卡片1", 70);
            lv.Columns.Add("卡片2", 70);
            lv.Columns.Add("卡片3", 70);
            lv.Columns.Add("卡片4", 70);
            lv.Columns.Add("到期時間", 140);
            lv.Columns.Add("綁定", 50);
            return lv;
        }

        private void FillListView(ListView lv, DataTable dt)
        {
            foreach (DataRow row in dt.Rows)
            {
                var item = new ListViewItem(row["nameid"]?.ToString() ?? "");
                item.SubItems.Add(row["item_name"]?.ToString() ?? "");
                item.SubItems.Add(row["amount"]?.ToString() ?? "");
                item.SubItems.Add(row["refine"]?.ToString() ?? "0");
                item.SubItems.Add(Convert.ToInt32(row["identify"]) == 1 ? "是" : "否");
                item.SubItems.Add(row["card0"]?.ToString() ?? "0");
                item.SubItems.Add(row["card1"]?.ToString() ?? "0");
                item.SubItems.Add(row["card2"]?.ToString() ?? "0");
                item.SubItems.Add(row["card3"]?.ToString() ?? "0");

                var expire = row["expire_time"];
                if (expire != null && Convert.ToUInt32(expire) > 0)
                    item.SubItems.Add(DateTime.UnixEpoch.AddSeconds(Convert.ToUInt32(expire)).ToLocalTime().ToString("yyyy/MM/dd HH:mm"));
                else
                    item.SubItems.Add("永久");

                item.SubItems.Add(Convert.ToInt32(row["bound"]) > 0 ? "是" : "否");
                lv.Items.Add(item);
            }
        }
    }
}
