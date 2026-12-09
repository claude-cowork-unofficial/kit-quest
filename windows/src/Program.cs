using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;

namespace KitQuest
{
    static class Program
    {
        [DllImport("winmm.dll")] static extern uint timeBeginPeriod(uint p);
        [DllImport("winmm.dll")] static extern uint timeEndPeriod(uint p);

        [STAThread]
        static void Main()
        {
            Application.EnableVisualStyles();
            Assets.Loader = LoadPng;
            Audio.Init();
            var app = new GameApp();
            using (var form = new GameForm(app))
            {
                var sound = new WaveOutPlayer();
                sound.Start();
                timeBeginPeriod(1);
                form.Show();
                var sw = Stopwatch.StartNew();
                double next = 0, step = 1000.0 / 60.0;
                while (app.running && !form.IsDisposed && form.Visible)
                {
                    Application.DoEvents();
                    if (form.IsDisposed) break;
                    double now = sw.Elapsed.TotalMilliseconds;
                    if (now >= next)
                    {
                        int steps = 0;
                        while (now >= next && steps < 4) { form.Tick(); next += step; steps++; }
                        if (now >= next) next = now + step;
                        form.Present();
                    }
                    else Thread.Sleep(1);
                }
                timeEndPeriod(1);
                sound.Stop();
                app.save.Write();
            }
        }

        static Sprite LoadPng(string name)
        {
            var asm = Assembly.GetExecutingAssembly();
            using (var st = asm.GetManifestResourceStream("assets." + name + ".png"))
            {
                if (st == null) return null;
                using (var bmp = new Bitmap(st))
                {
                    var b2 = new Bitmap(bmp.Width, bmp.Height, PixelFormat.Format32bppArgb);
                    using (var g = Graphics.FromImage(b2))
                    {
                        g.CompositingMode = CompositingMode.SourceCopy;
                        g.DrawImage(bmp, 0, 0, bmp.Width, bmp.Height);
                    }
                    var data = b2.LockBits(new Rectangle(0, 0, b2.Width, b2.Height), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
                    var px = new int[b2.Width * b2.Height];
                    for (int y = 0; y < b2.Height; y++)
                        Marshal.Copy(data.Scan0 + y * data.Stride, px, y * b2.Width, b2.Width);
                    b2.UnlockBits(data);
                    var s = new Sprite(b2.Width, b2.Height, px);
                    b2.Dispose();
                    return s;
                }
            }
        }
    }

    sealed class GameForm : Form
    {
        readonly GameApp app;
        readonly Canvas canvas = new Canvas(K.W, K.H);
        readonly Bitmap frame = new Bitmap(K.W * K.S, K.H * K.S, PixelFormat.Format32bppRgb);
        readonly HashSet<Keys> down = new HashSet<Keys>();
        readonly Inp inp = new Inp();
        bool fullscreen;
        Rectangle windowedBounds;

        public GameForm(GameApp app)
        {
            this.app = app;
            Text = "Woof Quest";
            AutoScaleMode = AutoScaleMode.None;
            BackColor = Color.Black;
            KeyPreview = true;
            DoubleBuffered = true;
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer, true);
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
            var wa = Screen.PrimaryScreen.WorkingArea;
            int scale = Math.Max(1, Math.Min((wa.Width - 40) / K.W, (wa.Height - 80) / K.H));
            ClientSize = new Size(K.W * scale, K.H * scale);
            StartPosition = FormStartPosition.CenterScreen;
            app.ToggleFullscreenHook = SetFullscreenFromSave;
            if (app.save.fullscreen) Load += (s, e) => ApplyFullscreen(true);
            Deactivate += (s, e) => down.Clear();
            FormClosed += (s, e) => app.running = false;
        }

        void SetFullscreenFromSave() { ApplyFullscreen(app.save.fullscreen); }

        void ApplyFullscreen(bool on)
        {
            if (on == fullscreen) return;
            fullscreen = on;
            if (on)
            {
                windowedBounds = Bounds;
                FormBorderStyle = FormBorderStyle.None;
                WindowState = FormWindowState.Normal;
                Bounds = Screen.FromControl(this).Bounds;
            }
            else
            {
                FormBorderStyle = FormBorderStyle.Sizable;
                Bounds = windowedBounds.Width > 0 ? windowedBounds : new Rectangle(100, 100, K.W * 3, K.H * 3);
            }
        }

        protected override bool ProcessCmdKey(ref Message msg, Keys keyData)
        {
            // keep arrows/tab/space from moving focus around; the game reads them itself
            var k = keyData & Keys.KeyCode;
            if (k == Keys.Up || k == Keys.Down || k == Keys.Left || k == Keys.Right || k == Keys.Tab || k == Keys.Space)
            {
                const int WM_KEYDOWN = 0x100, WM_SYSKEYDOWN = 0x104;
                if (msg.Msg == WM_KEYDOWN || msg.Msg == WM_SYSKEYDOWN) down.Add(k);
                return true;
            }
            return base.ProcessCmdKey(ref msg, keyData);
        }

        protected override void OnKeyDown(KeyEventArgs e)
        {
            var k = e.KeyCode;
            if (k == Keys.F11 && !down.Contains(k)) app.ToggleFullscreen();
            if (k == Keys.M && !down.Contains(k)) app.ToggleMute();
            down.Add(k);
            e.Handled = true;
            e.SuppressKeyPress = true;
        }

        protected override void OnKeyUp(KeyEventArgs e) { down.Remove(e.KeyCode); e.Handled = true; }

        bool Any(params Keys[] ks) { foreach (var k in ks) if (down.Contains(k)) return true; return false; }

        void Read()
        {
            bool left = Any(Keys.Left, Keys.A), right = Any(Keys.Right, Keys.D), up = Any(Keys.Up, Keys.W), dn = Any(Keys.Down, Keys.S);
            bool jump = Any(Keys.Z, Keys.Space, Keys.Up), run = Any(Keys.X, Keys.ShiftKey, Keys.LShiftKey, Keys.RShiftKey);
            bool ok = Any(Keys.Z, Keys.Return, Keys.Space), back = Any(Keys.X, Keys.Escape, Keys.Back);
            bool pause = Any(Keys.Return, Keys.Escape, Keys.P);
            inp.p_left = left && !inp.left; inp.left = left;
            inp.p_right = right && !inp.right; inp.right = right;
            inp.p_up = up && !inp.up; inp.up = up;
            inp.p_down = dn && !inp.down; inp.down = dn;
            inp.p_jump = jump && !inp.jump; inp.jump = jump;
            inp.p_run = run && !inp.run; inp.run = run;
            inp.p_ok = ok && !inp.ok; inp.ok = ok;
            inp.p_back = back && !inp.back; inp.back = back;
            inp.p_pause = pause && !inp.pause; inp.pause = pause;
        }

        public void Tick()
        {
            Read();
            app.Step(inp, canvas);
            if (!app.running) Close();
        }

        public void Present()
        {
            if (IsDisposed) return;
            int fw = canvas.HW, fh = canvas.HH;
            var data = frame.LockBits(new Rectangle(0, 0, fw, fh), ImageLockMode.WriteOnly, PixelFormat.Format32bppRgb);
            for (int y = 0; y < fh; y++) Marshal.Copy(canvas.Px, y * fw, data.Scan0 + y * data.Stride, fw);
            frame.UnlockBits(data);
            Invalidate();
            Update();
        }

        protected override void OnPaintBackground(PaintEventArgs e) { }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            var cs = ClientSize;
            int FW = K.W * K.S, FH = K.H * K.S;
            int scale = Math.Max(1, Math.Min(cs.Width / FW, cs.Height / FH));
            int w = FW * scale, h = FH * scale;
            if (fullscreen || cs.Width < w || cs.Height < h)
            {
                double f = Math.Min(cs.Width / (double)FW, cs.Height / (double)FH);
                w = (int)(FW * f); h = (int)(FH * f);
            }
            int x = (cs.Width - w) / 2, y = (cs.Height - h) / 2;
            using (var black = new SolidBrush(Color.Black))
            {
                if (x > 0) { g.FillRectangle(black, 0, 0, x, cs.Height); g.FillRectangle(black, x + w, 0, cs.Width - x - w, cs.Height); }
                if (y > 0) { g.FillRectangle(black, 0, 0, cs.Width, y); g.FillRectangle(black, 0, y + h, cs.Width, cs.Height - y - h); }
            }
            g.InterpolationMode = InterpolationMode.NearestNeighbor;
            g.PixelOffsetMode = PixelOffsetMode.Half;
            g.CompositingMode = CompositingMode.SourceCopy;
            g.DrawImage(frame, new Rectangle(x, y, w, h));
        }
    }

    /// <summary>Streams the software mixer to the default sound device with the classic waveOut API.</summary>
    sealed class WaveOutPlayer
    {
        [StructLayout(LayoutKind.Sequential)]
        struct WAVEFORMATEX { public ushort wFormatTag, nChannels; public uint nSamplesPerSec, nAvgBytesPerSec; public ushort nBlockAlign, wBitsPerSample, cbSize; }

        [StructLayout(LayoutKind.Sequential)]
        struct WAVEHDR { public IntPtr lpData; public uint dwBufferLength, dwBytesRecorded; public IntPtr dwUser; public uint dwFlags, dwLoops; public IntPtr lpNext, reserved; }

        [DllImport("winmm.dll")] static extern int waveOutOpen(out IntPtr h, uint dev, ref WAVEFORMATEX fmt, IntPtr cb, IntPtr inst, uint flags);
        [DllImport("winmm.dll")] static extern int waveOutPrepareHeader(IntPtr h, IntPtr hdr, int size);
        [DllImport("winmm.dll")] static extern int waveOutUnprepareHeader(IntPtr h, IntPtr hdr, int size);
        [DllImport("winmm.dll")] static extern int waveOutWrite(IntPtr h, IntPtr hdr, int size);
        [DllImport("winmm.dll")] static extern int waveOutReset(IntPtr h);
        [DllImport("winmm.dll")] static extern int waveOutClose(IntPtr h);

        const uint WAVE_MAPPER = 0xFFFFFFFF, WHDR_DONE = 1;
        const int NBUF = 4, SAMPLES = 1024;
        IntPtr dev;
        readonly IntPtr[] hdrs = new IntPtr[NBUF];
        readonly IntPtr[] bufs = new IntPtr[NBUF];
        Thread thread;
        volatile bool run;

        public void Start()
        {
            var fmt = new WAVEFORMATEX { wFormatTag = 1, nChannels = 1, nSamplesPerSec = Audio.Rate, wBitsPerSample = 16, nBlockAlign = 2, nAvgBytesPerSec = Audio.Rate * 2, cbSize = 0 };
            if (waveOutOpen(out dev, WAVE_MAPPER, ref fmt, IntPtr.Zero, IntPtr.Zero, 0) != 0) { dev = IntPtr.Zero; return; }
            int hs = Marshal.SizeOf(typeof(WAVEHDR));
            var tmp = new short[SAMPLES];
            for (int i = 0; i < NBUF; i++)
            {
                bufs[i] = Marshal.AllocHGlobal(SAMPLES * 2);
                hdrs[i] = Marshal.AllocHGlobal(hs);
                Marshal.Copy(tmp, 0, bufs[i], SAMPLES);
                var h = new WAVEHDR { lpData = bufs[i], dwBufferLength = SAMPLES * 2 };
                Marshal.StructureToPtr(h, hdrs[i], false);
                waveOutPrepareHeader(dev, hdrs[i], hs);
                waveOutWrite(dev, hdrs[i], hs);
            }
            run = true;
            thread = new Thread(Loop) { IsBackground = true, Priority = ThreadPriority.AboveNormal };
            thread.Start();
        }

        void Loop()
        {
            int hs = Marshal.SizeOf(typeof(WAVEHDR));
            var mix = new short[SAMPLES];
            while (run)
            {
                bool any = false;
                for (int i = 0; i < NBUF; i++)
                {
                    var h = (WAVEHDR)Marshal.PtrToStructure(hdrs[i], typeof(WAVEHDR));
                    if ((h.dwFlags & WHDR_DONE) == 0) continue;
                    any = true;
                    Audio.Mix(mix, SAMPLES);
                    Marshal.Copy(mix, 0, bufs[i], SAMPLES);
                    h.dwFlags &= ~WHDR_DONE;
                    Marshal.StructureToPtr(h, hdrs[i], false);
                    waveOutWrite(dev, hdrs[i], hs);
                }
                if (!any) Thread.Sleep(2);
            }
        }

        public void Stop()
        {
            if (dev == IntPtr.Zero) return;
            run = false;
            if (thread != null) thread.Join(200);
            waveOutReset(dev);
            int hs = Marshal.SizeOf(typeof(WAVEHDR));
            for (int i = 0; i < NBUF; i++) { waveOutUnprepareHeader(dev, hdrs[i], hs); Marshal.FreeHGlobal(hdrs[i]); Marshal.FreeHGlobal(bufs[i]); }
            waveOutClose(dev);
        }
    }
}
