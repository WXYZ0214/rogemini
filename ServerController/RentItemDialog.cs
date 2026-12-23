using System;
using System.Windows.Forms;

namespace FreeROController
{
    public class RentItemDialog : Form
    {
        public uint ItemId { get; private set; }
        public int Seconds { get; private set; }

        public RentItemDialog()
        {
            Text = "給予時效裝備";
            Width = 400;
            Height = 260;
            StartPosition = FormStartPosition.CenterParent;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            Font = new Font("Microsoft JhengHei", 9F);

            var lblItem = new Label { Text = "道具ID:", Top = 15, Left = 20, Width = 100, Height = 20 };
            var txtItem = new TextBox { Top = 40, Left = 20, Width = 340, Height = 25 };

            var lblTime = new Label { Text = "持續時間:", Top = 75, Left = 20, Width = 100, Height = 20 };
            var cmbTime = new ComboBox { Top = 100, Left = 20, Width = 340, Height = 25, DropDownStyle = ComboBoxStyle.DropDownList };
            cmbTime.Items.AddRange(new object[]
            {
                "1 小時 (3600秒)",
                "1 天 (86400秒)",
                "7 天 (604800秒)",
                "30 天 (2592000秒)",
                "90 天 (7776000秒)",
                "永久 (99999999秒)",
            });
            cmbTime.SelectedIndex = 1;

            var btnOk = new Button { Text = "確定", Top = 150, Left = 230, Width = 80, Height = 32, DialogResult = DialogResult.OK };
            var btnCancel = new Button { Text = "取消", Top = 150, Left = 320, Width = 80, Height = 32, DialogResult = DialogResult.Cancel };

            Controls.AddRange(new Control[] { lblItem, txtItem, lblTime, cmbTime, btnOk, btnCancel });

            AcceptButton = btnOk;
            CancelButton = btnCancel;

            FormClosing += (s, e) =>
            {
                if (DialogResult == DialogResult.OK)
                {
                    if (!uint.TryParse(txtItem.Text.Trim(), out uint itemId) || itemId == 0)
                    {
                        MessageBox.Show("請輸入有效的道具ID", "錯誤");
                        e.Cancel = true;
                        return;
                    }
                    int[] seconds = { 3600, 86400, 604800, 2592000, 7776000, 99999999 };
                    ItemId = itemId;
                    Seconds = seconds[cmbTime.SelectedIndex];
                }
            };
        }
    }
}
