using System;
using System.Collections.Generic;

namespace KitQuest
{
    /// <summary>A small ARGB image.</summary>
    public sealed class Sprite
    {
        public readonly int W, H;
        public readonly int[] Px;
        Sprite _flip, _white, _vflip;

        public Sprite(int w, int h) { W = w; H = h; Px = new int[w * h]; }
        public Sprite(int w, int h, int[] px) { W = w; H = h; Px = px; }

        public Sprite Flipped()
        {
            if (_flip != null) return _flip;
            var s = new Sprite(W, H);
            for (int y = 0; y < H; y++)
                for (int x = 0; x < W; x++)
                    s.Px[y * W + x] = Px[y * W + (W - 1 - x)];
            return _flip = s;
        }

        public Sprite FlippedV()
        {
            if (_vflip != null) return _vflip;
            var s = new Sprite(W, H);
            for (int y = 0; y < H; y++)
                Array.Copy(Px, (H - 1 - y) * W, s.Px, y * W, W);
            return _vflip = s;
        }

        public Sprite White()
        {
            if (_white != null) return _white;
            var s = new Sprite(W, H);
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
            s = new Sprite(W * k, H * k);
            for (int y = 0; y < s.H; y++)
                for (int x = 0; x < s.W; x++)
                    s.Px[y * s.W + x] = Px[(y / k) * W + (x / k)];
            _scaled[k] = s;
            return s;
        }

        public Sprite Resized(int nw, int nh)
        {
            var s = new Sprite(nw, nh);
            for (int y = 0; y < nh; y++)
                for (int x = 0; x < nw; x++)
                    s.Px[y * nw + x] = Px[(y * H / nh) * W + (x * W / nw)];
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

    /// <summary>Software framebuffer with the drawing calls the game needs.</summary>
    public sealed class Canvas
    {
        public readonly int W, H;
        public readonly int[] Px;

        public Canvas(int w, int h) { W = w; H = h; Px = new int[w * h]; }

        public void Clear(int c) { for (int i = 0; i < Px.Length; i++) Px[i] = c; }

        public void Set(int x, int y, int c)
        {
            if ((uint)x < (uint)W && (uint)y < (uint)H) Px[y * W + x] = c;
        }

        public void Blit(Sprite s, int dx, int dy) { Blit(s, dx, dy, 0, 0, s.W, s.H); }

        public void Blit(Sprite s, int dx, int dy, int sx, int sy, int sw, int sh)
        {
            if (s == null) return;
            for (int y = 0; y < sh; y++)
            {
                int ty = dy + y;
                if ((uint)ty >= (uint)H) continue;
                int srow = (sy + y) * s.W;
                for (int x = 0; x < sw; x++)
                {
                    int tx = dx + x;
                    if ((uint)tx >= (uint)W) continue;
                    int c = s.Px[srow + sx + x];
                    uint a = (uint)c >> 24;
                    if (a == 0) continue;
                    if (a >= 250) Px[ty * W + tx] = c;
                    else Px[ty * W + tx] = Blend(Px[ty * W + tx], c, (int)a);
                }
            }
        }

        /// <summary>Opaque blit (fast) for backgrounds.</summary>
        public void BlitOpaque(Sprite s, int dx, int dy)
        {
            for (int y = 0; y < s.H; y++)
            {
                int ty = dy + y;
                if ((uint)ty >= (uint)H) continue;
                int x0 = Math.Max(0, -dx), x1 = Math.Min(s.W, W - dx);
                if (x1 <= x0) continue;
                Array.Copy(s.Px, y * s.W + x0, Px, ty * W + dx + x0, x1 - x0);
            }
        }

        public void BlitTinted(Sprite s, int dx, int dy, int color)
        {
            for (int y = 0; y < s.H; y++)
            {
                int ty = dy + y;
                if ((uint)ty >= (uint)H) continue;
                for (int x = 0; x < s.W; x++)
                {
                    int tx = dx + x;
                    if ((uint)tx >= (uint)W) continue;
                    if (((uint)s.Px[y * s.W + x] >> 24) > 127) Px[ty * W + tx] = color;
                }
            }
        }

        public void BlitAdd(Sprite s, int dx, int dy, int addR, int addG, int addB)
        {
            for (int y = 0; y < s.H; y++)
            {
                int ty = dy + y;
                if ((uint)ty >= (uint)H) continue;
                for (int x = 0; x < s.W; x++)
                {
                    int tx = dx + x;
                    if ((uint)tx >= (uint)W) continue;
                    int c = s.Px[y * s.W + x];
                    if (((uint)c >> 24) == 0) continue;
                    int r = Math.Min(255, ((c >> 16) & 255) + addR);
                    int g = Math.Min(255, ((c >> 8) & 255) + addG);
                    int b = Math.Min(255, (c & 255) + addB);
                    Px[ty * W + tx] = Col.Rgb(r, g, b);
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

        public void Rect(int x, int y, int w, int h, int c)
        {
            int x0 = Math.Max(0, x), y0 = Math.Max(0, y), x1 = Math.Min(W, x + w), y1 = Math.Min(H, y + h);
            for (int yy = y0; yy < y1; yy++)
                for (int xx = x0; xx < x1; xx++) Px[yy * W + xx] = c;
        }

        public void RectAlpha(int x, int y, int w, int h, int c, int a)
        {
            int x0 = Math.Max(0, x), y0 = Math.Max(0, y), x1 = Math.Min(W, x + w), y1 = Math.Min(H, y + h);
            for (int yy = y0; yy < y1; yy++)
                for (int xx = x0; xx < x1; xx++) Px[yy * W + xx] = Blend(Px[yy * W + xx], c, a);
        }

        public void RectOutline(int x, int y, int w, int h, int c, int t = 1)
        {
            Rect(x, y, w, t, c); Rect(x, y + h - t, w, t, c);
            Rect(x, y, t, h, c); Rect(x + w - t, y, t, h, c);
        }

        public void Circle(int cx, int cy, int r, int c)
        {
            if (r < 1) { Set(cx, cy, c); return; }
            for (int dy = -r; dy <= r; dy++)
                for (int dx = -r; dx <= r; dx++)
                    if (dx * dx + dy * dy <= r * r + r * 0.8) Set(cx + dx, cy + dy, c);
        }

        public void Line(double x0, double y0, double x1, double y1, int c, int width = 1)
        {
            int ix0 = (int)Math.Round(x0), iy0 = (int)Math.Round(y0), ix1 = (int)Math.Round(x1), iy1 = (int)Math.Round(y1);
            int dx = Math.Abs(ix1 - ix0), dy = -Math.Abs(iy1 - iy0);
            int sx = ix0 < ix1 ? 1 : -1, sy = iy0 < iy1 ? 1 : -1, err = dx + dy;
            int h = width / 2;
            while (true)
            {
                if (width <= 1) Set(ix0, iy0, c);
                else Rect(ix0 - h, iy0 - h, width, width, c);
                if (ix0 == ix1 && iy0 == iy1) break;
                int e2 = 2 * err;
                if (e2 >= dy) { err += dy; ix0 += sx; }
                if (e2 <= dx) { err += dx; iy0 += sy; }
            }
        }

        public void Polygon(double[] pts, int c)
        {
            int n = pts.Length / 2;
            double miny = double.MaxValue, maxy = double.MinValue;
            for (int i = 0; i < n; i++) { miny = Math.Min(miny, pts[i * 2 + 1]); maxy = Math.Max(maxy, pts[i * 2 + 1]); }
            var xs = new List<double>();
            for (int y = (int)Math.Floor(miny); y <= (int)Math.Ceiling(maxy); y++)
            {
                xs.Clear();
                double py = y + 0.5;
                for (int i = 0; i < n; i++)
                {
                    double ax = pts[i * 2], ay = pts[i * 2 + 1];
                    double bx = pts[((i + 1) % n) * 2], by = pts[((i + 1) % n) * 2 + 1];
                    if ((ay <= py && by > py) || (by <= py && ay > py))
                        xs.Add(ax + (py - ay) / (by - ay) * (bx - ax));
                }
                xs.Sort();
                for (int k = 0; k + 1 < xs.Count; k += 2)
                {
                    int xa = (int)Math.Round(xs[k]), xb = (int)Math.Round(xs[k + 1]);
                    for (int x = xa; x <= xb; x++) Set(x, y, c);
                }
            }
            for (int i = 0; i < n; i++)
                Line(pts[i * 2], pts[i * 2 + 1], pts[((i + 1) % n) * 2], pts[((i + 1) % n) * 2 + 1], c);
        }

        // ---------------------------------------------------------------- text
        public static int FontFor(int size, out int scale)
        {
            size = Math.Max(size, 11);
            scale = 1;
            if (size <= 11) return 11;
            if (size <= 14) return 13;
            if (size <= 22) return 16;
            scale = Math.Max(2, (int)Math.Floor(size / 16.0 + 0.5));
            return 16;
        }

        public static int[] Widths(int f) { return f == 11 ? LevelData.FontW11 : f == 13 ? LevelData.FontW13 : LevelData.FontW16; }
        public static int FontH(int f) { return f == 11 ? LevelData.FontH11 : f == 13 ? LevelData.FontH13 : LevelData.FontH16; }

        public static void TextSize(string msg, int size, out int w, out int h)
        {
            int sc; int f = FontFor(size, out sc);
            var ws = Widths(f);
            w = 0;
            foreach (char ch in msg) { int i = ch - 32; if (i < 0 || i >= ws.Length) i = 0; w += ws[i] + (ch == ' ' ? 2 : 0); }
            w *= sc; h = FontH(f) * sc;
        }

        void Glyphs(string msg, int x, int y, int f, int sc, int color)
        {
            var sheet = Assets.Get("font_" + f);
            var ws = Widths(f);
            int fh = FontH(f);
            foreach (char ch in msg)
            {
                int i = ch - 32; if (i < 0 || i >= ws.Length) i = 0;
                int sx = 0; for (int k = 0; k < i; k++) sx += ws[k];
                if (sheet != null && sheet.W > 1)
                {
                    for (int yy = 0; yy < fh; yy++)
                        for (int xx = 0; xx < ws[i]; xx++)
                            if (((uint)sheet.Px[yy * sheet.W + sx + xx] >> 24) > 127)
                            {
                                if (sc == 1) Set(x + xx, y + yy, color);
                                else Rect(x + xx * sc, y + yy * sc, sc, sc, color);
                            }
                }
                x += (ws[i] + (ch == ' ' ? 2 : 0)) * sc;
            }
        }

        public void Text(string msg, int x, int y, int size, int color, string align = "left", bool outline = true, int shadow = 0)
        {
            if (shadow == 0) shadow = Col.UiOut;
            int w, h; TextSize(msg, size, out w, out h);
            if (align == "center") x -= w / 2;
            else if (align == "right") x -= w;
            int sc; int f = FontFor(size, out sc);
            if (outline)
            {
                int[,] offs = { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 }, { 1, 1 } };
                for (int k = 0; k < 5; k++) Glyphs(msg, x + offs[k, 0], y + offs[k, 1], f, sc, shadow);
            }
            Glyphs(msg, x, y, f, sc, color);
        }

        public void BigText(string msg, int x, int y, int size, int color, int thick = 2)
        {
            int w, h; TextSize(msg, size, out w, out h);
            int sc; int f = FontFor(size, out sc);
            x -= w / 2; y -= h / 2;
            for (int dx = -thick; dx <= thick; dx++)
                for (int dy = -thick; dy <= thick; dy++)
                    if (dx != 0 || dy != 0) Glyphs(msg, x + dx, y + dy, f, sc, Col.UiOut);
            Glyphs(msg, x, y, f, sc, color);
        }
    }
}
