using System;
using System.Windows.Forms;

namespace FreeROController
{
    public class InputDialog : Form
    {
        public uint Value1 { get; private set; }
        public long Value2 { get; private set; }

        public InputDialog(string title, string label1, string label2, string defaultVal2)
        {
            Text = title;
            Width = 360;
            Height = 220;
            StartPosition = FormStartPosition.CenterParent;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            Font = new Font("Microsoft JhengHei", 9F);

            var lbl1 = new Label { Text = label1, Top = 15, Left = 20, Width = 300, Height = 20 };
            var txt1 = new TextBox { Top = 40, Left = 20, Width = 300, Height = 25 };

            var lbl2 = new Label { Text = label2, Top = 75, Left = 20, Width = 300, Height = 20 };
            var txt2 = new TextBox { Top = 100, Left = 20, Width = 300, Height = 25, Text = defaultVal2 };

            var btnOk = new Button { Text = "確定", Top = 140, Left = 150, Width = 80, Height = 32, DialogResult = DialogResult.OK };
            var btnCancel = new Button { Text = "取消", Top = 140, Left = 240, Width = 80, Height = 32, DialogResult = DialogResult.Cancel };

            Controls.AddRange(new Control[] { lbl1, txt1, lbl2, txt2, btnOk, btnCancel });

            AcceptButton = btnOk;
            CancelButton = btnCancel;

            FormClosing += (s, e) =>
            {
                if (DialogResult == DialogResult.OK)
                {
                    if (!uint.TryParse(txt1.Text.Trim(), out uint v1) ||
                        !long.TryParse(txt2.Text.Trim(), out long v2) || v2 <= 0)
                    {
                        MessageBox.Show("請輸入有效的數值", "錯誤");
                        e.Cancel = true;
                        return;
                    }
                    Value1 = v1;
                    Value2 = v2;
                }
            };
        }
    }
}
