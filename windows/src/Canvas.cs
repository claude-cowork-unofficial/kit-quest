using System;
using System.Collections.Generic;

namespace KitQuest
{
    /// <summary>An ARGB image stored at K.S times the game's resolution. W/H are in game units.</summary>
    public sealed class Sprite
    {
        public readonly int HW, HH, W, H;
        public readonly int[] Px;
        public int Ox;
        Sprite _flip, _white, _vflip;

        public Sprite(int hw, int hh) : this(hw, hh, new int[hw * hh]) { }
        public Sprite(int hw, int hh, int[] px) { HW = hw; HH = hh; W = hw / K.S; H = hh / K.S; Px = px; }

        public int Pixel(int x, int y) { return Px[(y * K.S) * HW + x * K.S]; }

        public Sprite Flipped()
        {
            if (_flip != null) return _flip;
            var s = new Sprite(HW, HH);
            for (int y = 0; y < HH; y++)
                for (int x = 0; x < HW; x++)
                    s.Px[y * HW + x] = Px[y * HW + (HW - 1 - x)];
            return _flip = s;
        }

        public Sprite FlippedV()
        {
            if (_vflip != null) return _vflip;
            var s = new Sprite(HW, HH);
            for (int y = 0; y < HH; y++) Array.Copy(Px, (HH - 1 - y) * HW, s.Px, y * HW, HW);
            return _vflip = s;
        }

        public Sprite White()
        {
            if (_white != null) return _white;
            var s = new Sprite(HW, HH);
            for (int i = 0; i < Px.Length; i++)
                s.Px[i] = ((uint)Px[i] >> 24) > 0 ? unchecked((int)0xFFFFFFFF) : 0;
            return _white = s;
        }

        readonly Dictionary<int, Sprite> _scaled = new Dictionary<int, Sprite>();
        public Sprite Scaled(int k)
        {
            if (k <= 1) return this;
            Sprite s;
            if (_scaled.TryGetValue(k, out s)) return s;
            s = new Sprite(HW * k, HH * k);
            for (int y = 0; y < s.HH; y++)
                for (int x = 0; x < s.HW; x++)
                    s.Px[y * s.HW + x] = Px[(y / k) * HW + (x / k)];
            _scaled[k] = s;
            return s;
        }
    }

    public static class Col
    {
        public static int Rgb(int r, int g, int b) { return unchecked((int)(0xFF000000u | ((uint)r << 16) | ((uint)g << 8) | (uint)b)); }
        public static readonly int Out = Rgb(36, 22, 34);
        public static readonly int White = Rgb(255, 255, 255);
        public static readonly int UiOut = Rgb(24, 16, 32);
    }

    /// <summary>Software framebuffer. Calls take game coordinates; pixels are K.S times finer.</summary>
    public sealed class Canvas
    {
        public readonly int W, H, HW, HH;
        public readonly int[] Px;
        readonly Dictionary<string, Sprite> textCache = new Dictionary<string, Sprite>();
        const int S = K.S;

        public Canvas(int w, int h) { W = w; H = h; HW = w * S; HH = h * S; Px = new int[HW * HH]; }

        static int P(double v) { return (int)Math.Floor(v * S); }

        public void Clear(int c) { for (int i = 0; i < Px.Length; i++) Px[i] = c; }

        public void Set(double x, double y, int c) { Rect((int)Math.Floor(x), (int)Math.Floor(y), 1, 1, c); }

        public void Blit(Sprite s, int dx, int dy) { if (s != null) BlitHi(s, dx * S, dy * S, 0, 0, s.HW, s.HH); }

        public void Blit(Sprite s, int dx, int dy, int sx, int sy, int sw, int sh)
        {
            if (s == null) return;
            BlitHi(s, dx * S, dy * S, sx * S, sy * S, Math.Min(sw * S, s.HW), Math.Min(sh * S, s.HH));
        }

        public void BlitHi(Sprite s, int dx, int dy, int sx, int sy, int sw, int sh)
        {
            int y0 = Math.Max(0, -dy), y1 = Math.Min(sh, HH - dy), x0 = Math.Max(0, -dx), x1 = Math.Min(sw, HW - dx);
            for (int y = y0; y < y1; y++)
            {
                int srow = (sy + y) * s.HW + sx, drow = (dy + y) * HW + dx;
                for (int x = x0; x < x1; x++)
                {
                    int c = s.Px[srow + x];
                    uint a = (uint)c >> 24;
                    if (a == 0) continue;
                    if (a >= 250) Px[drow + x] = c;
                    else Px[drow + x] = Blend(Px[drow + x], c, (int)a);
                }
            }
        }

        public void BlitOpaque(Sprite s, int dx, int dy)
        {
            dx *= S; dy *= S;
            for (int y = 0; y < s.HH; y++)
            {
                int ty = dy + y;
                if ((uint)ty >= (uint)HH) continue;
                int x0 = Math.Max(0, -dx), x1 = Math.Min(s.HW, HW - dx);
                if (x1 <= x0) continue;
                Array.Copy(s.Px, y * s.HW + x0, Px, ty * HW + dx + x0, x1 - x0);
            }
        }

        public void BlitAdd(Sprite s, int dx, int dy, int addR, int addG, int addB)
        {
            dx *= S; dy *= S;
            for (int y = 0; y < s.HH; y++)
            {
                int ty = dy + y;
                if ((uint)ty >= (uint)HH) continue;
                for (int x = 0; x < s.HW; x++)
                {
                    int tx = dx + x;
                    if ((uint)tx >= (uint)HW) continue;
                    int c = s.Px[y * s.HW + x];
                    if (((uint)c >> 24) == 0) continue;
                    Px[ty * HW + tx] = Col.Rgb(Math.Min(255, ((c >> 16) & 255) + addR), Math.Min(255, ((c >> 8) & 255) + addG), Math.Min(255, (c & 255) + addB));
                }
            }
        }

        static int Blend(int dst, int src, int a)
        {
            int ia = 255 - a;
            int r = (((src >> 16) & 255) * a + ((dst >> 16) & 255) * ia) / 255;
            int g = (((src >> 8) & 255) * a + ((dst >> 8) & 255) * ia) / 255;
            int b = ((src & 255) * a + (dst & 255) * ia) / 255;
            return Col.Rgb(r, g, b);
        }

        void RectHi(int x0, int y0, int x1, int y1, int c)
        {
            x0 = Math.Max(0, x0); y0 = Math.Max(0, y0); x1 = Math.Min(HW, x1); y1 = Math.Min(HH, y1);
            for (int yy = y0; yy < y1; yy++)
                for (int xx = x0; xx < x1; xx++) Px[yy * HW + xx] = c;
        }

        public void Rect(double x, double y, double w, double h, int c) { RectHi(P(x), P(y), P(x + w), P(y + h), c); }

        public void RectAlpha(int x, int y, int w, int h, int c, int a)
        {
            int x0 = Math.Max(0, x * S), y0 = Math.Max(0, y * S), x1 = Math.Min(HW, (x + w) * S), y1 = Math.Min(HH, (y + h) * S);
            for (int yy = y0; yy < y1; yy++)
                for (int xx = x0; xx < x1; xx++) Px[yy * HW + xx] = Blend(Px[yy * HW + xx], c, a);
        }

        public void RectOutline(int x, int y, int w, int h, int c, int t = 1)
        {
            Rect(x, y, w, t, c); Rect(x, y + h - t, w, t, c);
            Rect(x, y, t, h, c); Rect(x + w - t, y, t, h, c);
        }

        public void Circle(double cx, double cy, int r, int c)
        {
            double X = (Math.Floor(cx) + 0.5) * S, Y = (Math.Floor(cy) + 0.5) * S, R = (r + 0.5) * S, R2 = R * R;
            int y0 = Math.Max(0, (int)Math.Floor(Y - R)), y1 = Math.Min(HH - 1, (int)Math.Ceiling(Y + R));
            for (int yy = y0; yy <= y1; yy++)
            {
                double dy = yy + 0.5 - Y, span = R2 - dy * dy;
                if (span < 0) continue;
                double hw = Math.Sqrt(span);
                RectHi((int)Math.Round(X - hw), yy, (int)Math.Round(X + hw), yy + 1, c);
            }
        }

        public void Line(double x0, double y0, double x1, double y1, int c, int width = 1)
        {
            int ix0 = (int)Math.Round((x0 + 0.5) * S - 0.5), iy0 = (int)Math.Round((y0 + 0.5) * S - 0.5);
            int ix1 = (int)Math.Round((x1 + 0.5) * S - 0.5), iy1 = (int)Math.Round((y1 + 0.5) * S - 0.5);
            int dx = Math.Abs(ix1 - ix0), dy = -Math.Abs(iy1 - iy0);
            int sx = ix0 < ix1 ? 1 : -1, sy = iy0 < iy1 ? 1 : -1, err = dx + dy;
            int wd = Math.Max(1, (int)Math.Round(width * S * 0.75)), h = wd / 2;
            while (true)
            {
                RectHi(ix0 - h, iy0 - h, ix0 - h + wd, iy0 - h + wd, c);
                if (ix0 == ix1 && iy0 == iy1) break;
                int e2 = 2 * err;
                if (e2 >= dy) { err += dy; ix0 += sx; }
                if (e2 <= dx) { err += dx; iy0 += sy; }
            }
        }

        public void Polygon(double[] pts, int c)
        {
            int n = pts.Length / 2;
            var q = new double[pts.Length];
            for (int i = 0; i < pts.Length; i++) q[i] = (pts[i] + 0.5) * S;
            double miny = double.MaxValue, maxy = double.MinValue;
            for (int i = 0; i < n; i++) { miny = Math.Min(miny, q[i * 2 + 1]); maxy = Math.Max(maxy, q[i * 2 + 1]); }
            var xs = new List<double>();
            for (int y = Math.Max(0, (int)Math.Floor(miny)); y <= Math.Min(HH - 1, (int)Math.Ceiling(maxy)); y++)
            {
                xs.Clear();
                double py = y + 0.5;
                for (int i = 0; i < n; i++)
                {
                    double ax = q[i * 2], ay = q[i * 2 + 1], bx = q[((i + 1) % n) * 2], by = q[((i + 1) % n) * 2 + 1];
                    if ((ay <= py && by > py) || (by <= py && ay > py)) xs.Add(ax + (py - ay) / (by - ay) * (bx - ax));
                }
                xs.Sort();
                for (int k = 0; k + 1 < xs.Count; k += 2) RectHi((int)Math.Round(xs[k]), y, (int)Math.Round(xs[k + 1]), y + 1, c);
            }
        }

        // ---------------------------------------------------------------- text
        public static int FontFor(int size)
        {
            size = Math.Max(size, 11);
            if (size <= 11) return 11;
            if (size <= 14) return 13;
            if (size <= 22) return 16;
            foreach (int f in LevelData.FontSizes) if (f > 16 && size <= f) return f;
            return 56;
        }

        static void TextSizeHi(string msg, int size, out int w, out int h)
        {
            int f = FontFor(size);
            var ws = LevelData.FontW(f);
            w = 0;
            foreach (char ch in msg) { int i = ch - 32; if (i < 0 || i >= ws.Length) i = 0; w += ws[i] + (ch == ' ' ? 2 * S : 0); }
            h = LevelData.FontH(f);
        }

        public static void TextSize(string msg, int size, out int w, out int h)
        {
            TextSizeHi(msg, size, out w, out h);
            w /= S; h /= S;
        }

        Sprite TextSprite(string msg, int size, int color, int outline, int thick)
        {
            string key = msg + "\u0001" + size + "\u0001" + color + "\u0001" + outline + "\u0001" + thick;
            Sprite spr;
            if (textCache.TryGetValue(key, out spr)) return spr;
            int f = FontFor(size), tw, th;
            TextSizeHi(msg, size, out tw, out th);
            int pad = thick * S + 1;
            spr = new Sprite(tw + pad * 2, th + pad * 2) { Ox = pad };
            var mask = new byte[spr.HW * spr.HH];
            var sheet = Assets.Get("font_" + f);
            var ws = LevelData.FontW(f);
            int fh = LevelData.FontH(f), x = pad;
            foreach (char ch in msg)
            {
                int i = ch - 32; if (i < 0 || i >= ws.Length) i = 0;
                int sx = 0; for (int k = 0; k < i; k++) sx += ws[k];
                if (sheet.HW > 1)
                    for (int yy = 0; yy < fh && yy < sheet.HH; yy++)
                        for (int xx = 0; xx < ws[i]; xx++)
                        {
                            int a = (int)((uint)sheet.Px[yy * sheet.HW + sx + xx] >> 24);
                            if (a > 0) mask[(pad + yy) * spr.HW + x + xx] = (byte)a;
                        }
                x += ws[i] + (ch == ' ' ? 2 * S : 0);
            }
            if (outline != 0)
            {
                int r = thick * S;
                for (int y = 0; y < spr.HH; y++)
                    for (int x2 = 0; x2 < spr.HW; x2++)
                    {
                        int m = 0;
                        for (int dy = -r; dy <= r && m < 255; dy++)
                            for (int dx = -r; dx <= r; dx++)
                            {
                                if (thick == 1 && dx * dy != 0 && !(dx > 0 && dy > 0)) continue;
                                int yy = y - dy, xx = x2 - dx;
                                if (yy >= 0 && xx >= 0 && yy < spr.HH && xx < spr.HW && mask[yy * spr.HW + xx] > m) m = mask[yy * spr.HW + xx];
                            }
                        if (m > 0) spr.Px[y * spr.HW + x2] = (Math.Min(255, m * 2) << 24) | (outline & 0xFFFFFF);
                    }
            }
            for (int i = 0; i < mask.Length; i++)
            {
                if (mask[i] == 0) continue;
                int a = mask[i], b = spr.Px[i];
                spr.Px[i] = ((uint)b >> 24) > 0 ? (Blend(b, color, a) | unchecked((int)0xFF000000)) : ((a << 24) | (color & 0xFFFFFF));
            }
            if (textCache.Count > 600) textCache.Clear();
            textCache[key] = spr;
            return spr;
        }

        public void Text(string msg, int x, int y, int size, int color, string align = "left", bool outline = true, int shadow = 0)
        {
            if (shadow == 0) shadow = Col.UiOut;
            var spr = TextSprite(msg, size, color, outline ? shadow : 0, 1);
            int X = x * S, tw = spr.HW - spr.Ox * 2;
            if (align == "center") X -= tw / 2;
            else if (align == "right") X -= tw;
            BlitHi(spr, X - spr.Ox, y * S - spr.Ox, 0, 0, spr.HW, spr.HH);
        }

        public void BigText(string msg, int x, int y, int size, int color, int thick = 2)
        {
            var spr = TextSprite(msg, size, color, Col.UiOut, thick);
            int tw = spr.HW - spr.Ox * 2, th = spr.HH - spr.Ox * 2;
            BlitHi(spr, x * S - tw / 2 - spr.Ox, y * S - th / 2 - spr.Ox, 0, 0, spr.HW, spr.HH);
        }
    }
}
