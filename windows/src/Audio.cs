using System;
using System.Collections.Generic;
using System.Threading;

namespace KitQuest
{
    /// <summary>Chiptune sound effects and music synthesized in code, plus a software mixer.</summary>
    public static class Audio
    {
        public const int Rate = 22050;
        static readonly Dictionary<string, short[]> sfx = new Dictionary<string, short[]>();
        static readonly Dictionary<string, short[]> music = new Dictionary<string, short[]>();
        static readonly object lk = new object();
        static readonly List<Voice> voices = new List<Voice>();
        static short[] cur; static int curPos; static string curName, wanted;
        static double musicVol = 0.6, sfxVol = 0.8;
        public static bool Enabled = true;

        class Voice { public short[] Data; public int Pos; public double Vol; }

        public static void Init()
        {
            BuildSfx();
            var t = new Thread(BuildMusic) { IsBackground = true };
            t.Start();
        }

        public static void SetVolumes(int m, int s)
        {
            musicVol = m / 10.0; sfxVol = s / 10.0;
        }

        public static void Sfx(string name, double vol = 1.0)
        {
            if (!Enabled || sfxVol <= 0) return;
            short[] d;
            lock (lk)
            {
                if (!sfx.TryGetValue(name, out d)) return;
                if (voices.Count > 16) voices.RemoveAt(0);
                voices.Add(new Voice { Data = d, Pos = 0, Vol = Math.Min(1.0, vol) });
            }
        }

        public static void PlayMusic(string name)
        {
            lock (lk)
            {
                wanted = name;
                if (curName == name && cur != null) return;
                short[] d;
                if (music.TryGetValue(name, out d)) { cur = d; curPos = 0; curName = name; }
                else { cur = null; curName = null; }
            }
        }

        public static void StopMusic()
        {
            lock (lk) { wanted = null; cur = null; curName = null; }
        }

        /// <summary>Fill an output buffer (called by the platform sound thread).</summary>
        public static void Mix(short[] buf, int n)
        {
            lock (lk)
            {
                if (cur == null && wanted != null)
                {
                    short[] d;
                    if (music.TryGetValue(wanted, out d)) { cur = d; curPos = 0; curName = wanted; }
                }
                double mv = musicVol * 0.55;
                for (int i = 0; i < n; i++)
                {
                    double v = 0;
                    if (cur != null && mv > 0)
                    {
                        v += cur[curPos] * mv;
                        curPos++; if (curPos >= cur.Length) curPos = 0;
                    }
                    buf[i] = 0;
                    for (int k = 0; k < voices.Count; k++)
                    {
                        var vo = voices[k];
                        if (vo.Pos < vo.Data.Length) v += vo.Data[vo.Pos++] * vo.Vol * sfxVol;
                    }
                    if (v > 32000) v = 32000; else if (v < -32000) v = -32000;
                    buf[i] = (short)v;
                }
                voices.RemoveAll(vo => vo.Pos >= vo.Data.Length);
            }
        }

        // ------------------------------------------------------------ synth
        static short Clip(double v) { if (v > 32000) return 32000; if (v < -32000) return -32000; return (short)v; }

        static short[] Synth(double dur, double f0, double f1 = -1, string wave = "square", double vol = 0.5,
                             double duty = 0.5, bool decay = true, double vib = 0.0)
        {
            int n = (int)(Rate * dur);
            var o = new short[n];
            if (f1 < 0) f1 = f0;
            double phase = 0; var rnd = new Random((int)(f0 * 7 + dur * 1000)); double nval = 0;
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / n;
                double f = f0 + (f1 - f0) * t;
                if (vib != 0) f *= 1 + vib * Math.Sin((double)i / Rate * 40);
                double prev = phase;
                phase += f / Rate;
                double ph = phase % 1.0, v;
                if (wave == "square") v = ph < duty ? 1.0 : -1.0;
                else if (wave == "tri") v = ph < 0.5 ? 4 * ph - 1 : 3 - 4 * ph;
                else if (wave == "saw") v = 2 * ph - 1;
                else
                {
                    if ((int)(phase * 2) != (int)(prev * 2)) nval = rnd.NextDouble() * 2 - 1;
                    v = nval;
                }
                double env = decay ? Math.Pow(1 - t, 1.5) : 1.0;
                if (i < 40) env *= i / 40.0;
                o[i] = Clip(v * env * vol * 32000);
            }
            return o;
        }

        static short[] MixS(params short[][] parts)
        {
            int n = 0; foreach (var p in parts) n = Math.Max(n, p.Length);
            var o = new short[n];
            foreach (var p in parts) for (int i = 0; i < p.Length; i++) o[i] = Clip(o[i] + p[i]);
            return o;
        }

        static short[] Cat(params short[][] parts)
        {
            int n = 0; foreach (var p in parts) n += p.Length;
            var o = new short[n]; int k = 0;
            foreach (var p in parts) { Array.Copy(p, 0, o, k, p.Length); k += p.Length; }
            return o;
        }

        static short[] Seq(double dur, string wave, double vol, double duty, bool decay, params double[] fs)
        {
            var parts = new short[fs.Length][];
            for (int i = 0; i < fs.Length; i++) parts[i] = Synth(dur, fs[i], -1, wave, vol, duty, decay);
            return Cat(parts);
        }

        static void BuildSfx()
        {
            var S = sfx;
            S["jump"] = Synth(0.16, 260, 820, "square", 0.22, 0.25);
            S["bigjump"] = Synth(0.18, 200, 640, "square", 0.24, 0.25);
            S["stomp"] = Cat(Synth(0.04, 600, 300, "square", 0.3), Synth(0.08, 300, 800, "square", 0.25, 0.25));
            S["kick"] = MixS(Synth(0.08, 900, 200, "noise", 0.3), Synth(0.06, 400, 120, "square", 0.25));
            S["gem"] = Cat(Synth(0.05, 988, -1, "square", 0.2, 0.25, false), Synth(0.22, 1319, -1, "square", 0.2, 0.25));
            S["oneup"] = Seq(0.07, "square", 0.22, 0.5, false, 659, 784, 1319, 1047, 1175, 1568);
            S["sprout"] = Synth(0.35, 200, 700, "square", 0.18, 0.5, true, 0.03);
            S["powerup"] = Seq(0.045, "square", 0.2, 0.25, false, 523, 659, 784, 1047, 587, 740, 880, 1175, 659, 831, 988, 1319);
            S["shrink"] = Synth(0.4, 800, 200, "square", 0.22, 0.25, true, 0.05);
            S["die"] = Cat(Synth(0.12, 988, -1, "square", 0.25, 0.5, false), new short[(int)(Rate * 0.1)],
                           Seq(0.11, "square", 0.22, 0.5, false, 698, 698, 659, 587, 523), Synth(0.3, 392, 196, "tri", 0.3));
            S["break"] = MixS(Synth(0.25, 400, 80, "noise", 0.45), Synth(0.1, 150, 60, "square", 0.3));
            S["bump"] = Synth(0.08, 160, 90, "square", 0.3);
            S["fire"] = Synth(0.08, 1200, 300, "square", 0.18, 0.125);
            S["thud"] = MixS(Synth(0.3, 120, 40, "noise", 0.6), Synth(0.25, 80, 40, "square", 0.4));
            S["bosshit"] = Cat(Synth(0.06, 300, 100, "square", 0.35), Synth(0.2, 200, 60, "noise", 0.4));
            S["checkpoint"] = Seq(0.06, "tri", 0.3, 0.5, false, 784, 988, 1175, 1568);
            S["goal"] = Synth(0.9, 1600, 300, "square", 0.18, 0.25);
            S["clear"] = Cat(Seq(0.13, "square", 0.22, 0.5, false, 523, 659, 784, 1047, 784),
                             Synth(0.5, 1047, -1, "square", 0.22, 0.5, true, 0.01));
            S["tick"] = Synth(0.03, 1760, -1, "square", 0.12, 0.5);
            S["hurry"] = Seq(0.08, "square", 0.22, 0.5, false, 1047, 1175, 1319, 1047, 1175, 1319);
            S["pause"] = Cat(Synth(0.06, 1319, -1, "square", 0.2, 0.5, false), Synth(0.06, 988, -1, "square", 0.2, 0.5));
            S["move"] = Synth(0.04, 660, -1, "square", 0.15, 0.5);
            S["select"] = Cat(Synth(0.05, 784, -1, "square", 0.2, 0.5, false), Synth(0.09, 1175, -1, "square", 0.2));
            S["back"] = Synth(0.08, 500, 300, "square", 0.18);
            S["gameover"] = Cat(Seq(0.2, "tri", 0.35, 0.5, false, 523, 392, 330), Synth(0.6, 262, 200, "tri", 0.35));
        }

        static readonly int[] MAJOR = { 0, 2, 4, 5, 7, 9, 11 };
        static readonly int[] MINOR = { 0, 2, 3, 5, 7, 8, 10 };
        static readonly int[] DORIAN = { 0, 2, 3, 5, 7, 9, 10 };

        static double Freq(int midi) { return 440.0 * Math.Pow(2, (midi - 69) / 12.0); }

        static short[] RenderTrack(int seed, int bpm, int root, int[] prog, int[] scale, double leadDuty, int bars, int drumStyle)
        {
            var rnd = new Random(seed);
            double spb = 60.0 / bpm / 4;
            int steps = bars * 16, n16 = (int)(Rate * spb), total = n16 * steps;
            var buf = new double[total];
            Action<int, double, int, string, double, double> addNote = (start, length, midi, wave, vol, duty) =>
            {
                double f = Freq(midi);
                int n = (int)(length * n16), s0 = start * n16;
                double period = Rate / f;
                for (int i = 0; i < n; i++)
                {
                    int idx = s0 + i; if (idx >= total) break;
                    double ph = (i % period) / period, v;
                    if (wave == "square") v = ph < duty ? 1.0 : -1.0; else v = ph < 0.5 ? 4 * ph - 1 : 3 - 4 * ph;
                    double env = 1.0 - 0.6 * ((double)i / n);
                    buf[idx] += v * vol * env;
                }
            };
            Action<int, double, double> addNoise = (start, length, vol) =>
            {
                int n = (int)(length * n16 * 0.6), s0 = start * n16;
                var r = new Random(start); double val = 0;
                for (int i = 0; i < n; i++)
                {
                    int idx = s0 + i; if (idx >= total) break;
                    if (i % 3 == 0) val = r.NextDouble() * 2 - 1;
                    buf[idx] += val * vol * Math.Pow(1 - (double)i / n, 2);
                }
            };
            var motif = new List<int[]>();
            int pos = 0;
            int[][] rhythms = { new[] { 4, 2, 2, 4, 2, 2 }, new[] { 2, 2, 2, 2, 4, 4 }, new[] { 3, 3, 2, 4, 4 }, new[] { 6, 2, 4, 2, 2 }, new[] { 2, 4, 2, 4, 4 } };
            int[] degs = { 0, 1, 2, 2, 3, 4, 4, 5, 6, 7 };
            while (pos < 32)
            {
                foreach (int r in rhythms[rnd.Next(rhythms.Length)])
                {
                    if (pos >= 32) break;
                    motif.Add(new[] { pos, Math.Min(r, 32 - pos), degs[rnd.Next(degs.Length)] });
                    pos += r;
                }
            }
            for (int bar = 0; bar < bars; bar++)
            {
                int chord = prog[bar % prog.Length];
                int croot = root + scale[chord % 7] + 12 * (chord / 7);
                int[] triad = { croot, croot + ((scale[(chord + 2) % 7] - scale[chord % 7]) % 12 + 12) % 12,
                                croot + ((scale[(chord + 4) % 7] - scale[chord % 7]) % 12 + 12) % 12 };
                int b0 = bar * 16;
                for (int k = 0; k < 16; k += 4) addNote(b0 + k, 3, croot - 24 + (k == 8 ? 12 : 0), "tri", 0.30, 0.5);
                for (int k = 0; k < 16; k++) addNote(b0 + k, 1, triad[k % 3] + 12, "square", 0.07, 0.125);
                for (int k = 0; k < 16; k++)
                {
                    if (drumStyle == 0)
                    {
                        if (k % 8 == 0) addNoise(b0 + k, 2, 0.35);
                        else if (k % 8 == 4) addNoise(b0 + k, 2, 0.22);
                        else if (k % 2 == 0) addNoise(b0 + k, 1, 0.06);
                    }
                    else
                    {
                        if (k % 4 == 0) addNoise(b0 + k, 2, 0.30);
                        else if (k % 2 == 1) addNoise(b0 + k, 1, 0.07);
                    }
                }
            }
            for (int phrase = 0; phrase < bars / 2; phrase++)
            {
                int var = phrase % 4;
                foreach (var m in motif)
                {
                    int d = m[2] + (var == 1 ? 2 : 0) + (var == 3 ? -1 : 0);
                    if (var == 2 && rnd.NextDouble() < 0.3) d += rnd.Next(2) == 0 ? -1 : 1;
                    int oct = (int)Math.Floor(d / 7.0);
                    int midi = root + 12 + scale[((d % 7) + 7) % 7] + 12 * oct;
                    addNote(phrase * 32 + m[0], m[1] * 0.9, midi, "square", 0.16, leadDuty);
                }
            }
            var o = new short[total];
            for (int i = 0; i < total; i++) o[i] = Clip(buf[i] * 26000);
            return o;
        }

        static void BuildMusic()
        {
            var tracks = new List<Tuple<string, Func<short[]>>>
            {
                Tuple.Create("title", (Func<short[]>)(() => RenderTrack(5, 120, 60, new[] { 0, 5, 3, 4 }, MAJOR, 0.25, 8, 1))),
                Tuple.Create("grass", (Func<short[]>)(() => RenderTrack(21, 140, 62, new[] { 0, 3, 4, 0 }, MAJOR, 0.25, 8, 0))),
                Tuple.Create("desert", (Func<short[]>)(() => RenderTrack(33, 130, 57, new[] { 0, 6, 5, 6 }, MINOR, 0.5, 8, 1))),
                Tuple.Create("ice", (Func<short[]>)(() => RenderTrack(47, 118, 64, new[] { 0, 3, 5, 4 }, MAJOR, 0.125, 8, 1))),
                Tuple.Create("lava", (Func<short[]>)(() => RenderTrack(59, 150, 52, new[] { 0, 5, 6, 4 }, MINOR, 0.5, 8, 0))),
                Tuple.Create("castle", (Func<short[]>)(() => RenderTrack(63, 112, 50, new[] { 0, 1, 0, 6 }, MINOR, 0.25, 8, 1))),
                Tuple.Create("boss", (Func<short[]>)(() => RenderTrack(77, 170, 55, new[] { 0, 1, 0, 6 }, MINOR, 0.5, 8, 0))),
                Tuple.Create("star", (Func<short[]>)(() => RenderTrack(88, 190, 67, new[] { 0, 4, 0, 4 }, MAJOR, 0.25, 4, 0))),
                Tuple.Create("ending", (Func<short[]>)(() => RenderTrack(91, 110, 60, new[] { 0, 3, 4, 0 }, MAJOR, 0.25, 8, 1))),
            };
            foreach (var t in tracks)
            {
                short[] d;
                try { d = t.Item2(); } catch { continue; }
                lock (lk) music[t.Item1] = d;
            }
        }
    }
}
