using System.Drawing;
using System.Windows.Forms;

namespace FreeROController
{
    public static class DarkTheme
    {
        public static readonly Color Bg = Color.FromArgb(30, 30, 38);
        public static readonly Color BgAlt = Color.FromArgb(40, 40, 50);
        public static readonly Color Panel = Color.FromArgb(45, 45, 55);
        public static readonly Color Accent = Color.FromArgb(88, 101, 242);
        public static readonly Color AccentHover = Color.FromArgb(108, 121, 255);
        public static readonly Color Text = Color.FromArgb(220, 220, 230);
        public static readonly Color TextDim = Color.FromArgb(150, 150, 160);
        public static readonly Color Error = Color.FromArgb(235, 70, 70);
        public static readonly Color Success = Color.FromArgb(60, 180, 75);
        public static readonly Color Warning = Color.FromArgb(240, 180, 40);
        public static readonly Color Border = Color.FromArgb(60, 60, 72);

        public static void Apply(Control c)
        {
            c.BackColor = Bg;
            c.ForeColor = Text;

            switch (c)
            {
                case Form f:
                    f.BackColor = Bg;
                    f.ForeColor = Text;
                    break;
                case TabPage tp:
                    tp.BackColor = Bg;
                    tp.ForeColor = Text;
                    tp.BorderStyle = BorderStyle.None;
                    break;
                case TabControl tc:
                    tc.BackColor = Bg;
                    tc.ForeColor = Text;
                    break;
                case Panel p:
                    p.BackColor = Panel;
                    p.ForeColor = Text;
                    break;
                case Button b:
                    b.FlatStyle = FlatStyle.Flat;
                    b.BackColor = Accent;
                    b.ForeColor = Color.White;
                    b.FlatAppearance.BorderSize = 0;
                    b.Cursor = Cursors.Hand;
                    b.Font = new Font("Microsoft JhengHei", 9F, FontStyle.Regular);
                    b.Padding = new Padding(12, 6, 12, 6);
                    b.MouseEnter += (s, e) => b.BackColor = AccentHover;
                    b.MouseLeave += (s, e) => b.BackColor = Accent;
                    break;
                case TextBox tb:
                    tb.BackColor = BgAlt;
                    tb.ForeColor = Text;
                    tb.BorderStyle = BorderStyle.FixedSingle;
                    tb.Font = new Font("Consolas", 9F);
                    break;
                case RichTextBox rtb:
                    rtb.BackColor = Color.FromArgb(25, 25, 30);
                    rtb.ForeColor = Color.FromArgb(200, 220, 200);
                    rtb.BorderStyle = BorderStyle.None;
                    rtb.Font = new Font("Consolas", 8.5F);
                    rtb.ReadOnly = true;
                    break;
                case ListView lv:
                    lv.BackColor = BgAlt;
                    lv.ForeColor = Text;
                    lv.BorderStyle = BorderStyle.FixedSingle;
                    lv.Font = new Font("Microsoft JhengHei", 9F);
                    lv.HeaderStyle = ColumnHeaderStyle.Nonclickable;
                    break;
                case ComboBox cb:
                    cb.BackColor = BgAlt;
                    cb.ForeColor = Text;
                    cb.FlatStyle = FlatStyle.Flat;
                    cb.Font = new Font("Microsoft JhengHei", 9F);
                    break;
                case Label lbl:
                    lbl.ForeColor = TextDim;
                    lbl.Font = new Font("Microsoft JhengHei", 9F);
                    break;
                case NumericUpDown nud:
                    nud.BackColor = BgAlt;
                    nud.ForeColor = Text;
                    break;
                case GroupBox gb:
                    gb.ForeColor = Text;
                    gb.Font = new Font("Microsoft JhengHei", 9F, FontStyle.Bold);
                    break;
                case ProgressBar pb:
                    pb.BackColor = BgAlt;
                    pb.ForeColor = Accent;
                    pb.Style = ProgressBarStyle.Continuous;
                    break;
                case StatusStrip ss:
                    ss.BackColor = Panel;
                    ss.ForeColor = Text;
                    break;
            }

            foreach (Control child in c.Controls)
                Apply(child);
        }

        public static Button CreateDangerButton(string text)
        {
            var b = new Button
            {
                Text = text,
                FlatStyle = FlatStyle.Flat,
                ForeColor = Color.White,
                BackColor = Error,
                Cursor = Cursors.Hand,
                Font = new Font("Microsoft JhengHei", 9F),
                Padding = new Padding(12, 6, 12, 6),
                FlatAppearance = { BorderSize = 0 }
            };
            b.MouseEnter += (s, e) => b.BackColor = Color.FromArgb(255, 90, 90);
            b.MouseLeave += (s, e) => b.BackColor = Error;
            return b;
        }

        public static Button CreateSuccessButton(string text)
        {
            var b = new Button
            {
                Text = text,
                FlatStyle = FlatStyle.Flat,
                ForeColor = Color.White,
                BackColor = Success,
                Cursor = Cursors.Hand,
                Font = new Font("Microsoft JhengHei", 9F),
                Padding = new Padding(12, 6, 12, 6),
                FlatAppearance = { BorderSize = 0 }
            };
            b.MouseEnter += (s, e) => b.BackColor = Color.FromArgb(80, 200, 95);
            b.MouseLeave += (s, e) => b.BackColor = Success;
            return b;
        }
    }
}
