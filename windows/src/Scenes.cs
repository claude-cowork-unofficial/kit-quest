using System;
using System.Collections.Generic;
using System.IO;

namespace KitQuest
{
    public sealed class SaveData
    {
        public int unlocked = 1, music = 6, sfx = 8;
        public bool fullscreen;
        public List<int> cleared = new List<int>();

        public static string PathName
        {
            get
            {
                string dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "KitQuest");
                return Path.Combine(dir, "save.txt");
            }
        }

        public static SaveData Load()
        {
            var s = new SaveData();
            try
            {
                foreach (var line in File.ReadAllLines(PathName))
                {
                    var kv = line.Split('=');
                    if (kv.Length != 2) continue;
                    string k = kv[0].Trim(), v = kv[1].Trim();
                    if (k == "unlocked") s.unlocked = Math.Max(1, Math.Min(16, int.Parse(v)));
                    else if (k == "music") s.music = int.Parse(v);
                    else if (k == "sfx") s.sfx = int.Parse(v);
                    else if (k == "fullscreen") s.fullscreen = v == "1";
                    else if (k == "cleared" && v.Length > 0) foreach (var c in v.Split(',')) s.cleared.Add(int.Parse(c));
                }
            }
            catch { }
            return s;
        }

        public void Write()
        {
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(PathName));
                File.WriteAllLines(PathName, new[] {
                    "unlocked=" + unlocked, "music=" + music, "sfx=" + sfx,
                    "fullscreen=" + (fullscreen ? 1 : 0), "cleared=" + string.Join(",", cleared) });
            }
            catch { }
        }
    }

    public abstract class Scene
    {
        protected readonly GameApp app;
        protected int t;
        protected Scene(GameApp app) { this.app = app; }
        public abstract void Update(Inp inp);
        public abstract void Draw(Canvas c);
    }

    public static class WorldInfo
    {
        public static readonly string[] Names = { "GREEN MEADOWS", "SUNSCORCH DUNES", "FROSTPEAK", "MOLTEN DEPTHS" };
    }

    /// <summary>The whole game, independent of the window it runs in.</summary>
    public sealed class GameApp
    {
        public SaveData save;
        public Session session = new Session();
        public Scene scene;
        public bool running = true, muted = true;
        public Action ToggleFullscreenHook;
        readonly Dictionary<int, Background> bgs = new Dictionary<int, Background>();

        public GameApp()
        {
            save = SaveData.Load();
            Audio.SetVolumes(0, 0);   // always start muted; M turns sound on
            scene = new Title(this);
        }

        public void Goto(Scene s) { scene = s; }
        public void NewSession() { session = new Session(); }

        public void Furthest(out int w, out int n)
        {
            int u = Math.Min(16, save.unlocked) - 1;
            w = u / 4 + 1; n = u % 4 + 1;
        }

        public void ToggleMute()
        {
            muted = !muted;
            if (muted) Audio.SetVolumes(0, 0);
            else { Audio.SetVolumes(save.music, save.sfx); Audio.Sfx("select"); }
        }

        public void ToggleFullscreen()
        {
            save.fullscreen = !save.fullscreen;
            if (ToggleFullscreenHook != null) ToggleFullscreenHook();
            save.Write();
        }

        public void Step(Inp inp, Canvas c)
        {
            scene.Update(inp);
            scene.Draw(c);
        }

        public void ScenicBg(Canvas c, int t, int theme)
        {
            Background bg;
            if (!bgs.TryGetValue(theme, out bg)) { bg = new Background(theme, false); bgs[theme] = bg; }
            bg.Draw(c, t * 0.6, 24, t);
            var top = Assets.Tile(theme, false, "top");
            var fill = Assets.Tile(theme, false, "fill");
            int off = ((int)(t * 0.6)) % 16;
            for (int x = 0; x < K.W + 16; x += 16)
            {
                c.Blit(top, x - off, K.H - 32);
                c.Blit(fill, x - off, K.H - 16);
            }
        }
    }

    // ================================================================ menus
    public abstract class Menu : Scene
    {
        protected int sel;
        protected Menu(GameApp app) : base(app) { }
        protected abstract string[] Options();
        protected virtual void Change(int i, int d) { }
        protected abstract void Choose(int i);
        protected virtual void Back() { }

        public override void Update(Inp inp)
        {
            t++;
            int n = Options().Length;
            if (inp.p_up) { sel = (sel - 1 + n) % n; Audio.Sfx("move"); }
            if (inp.p_down) { sel = (sel + 1) % n; Audio.Sfx("move"); }
            if (inp.p_left || inp.p_right) Change(sel, inp.p_left ? -1 : 1);
            if (inp.p_ok) Choose(sel);
            else if (inp.p_back) Back();
        }

        protected void DrawMenu(Canvas c, int y0)
        {
            var opts = Options();
            for (int i = 0; i < opts.Length; i++)
            {
                bool s = i == sel;
                int y = y0 + i * 18;
                if (s)
                {
                    int w, h; Canvas.TextSize(opts[i], 16, out w, out h);
                    c.Rect(K.W / 2 - w / 2 - 22, y - 3, w + 44, 19, Col.UiOut);
                    c.Rect(K.W / 2 - w / 2 - 21, y - 2, w + 42, 17, Col.Rgb(230, 120, 50));
                    int bob = (int)(Math.Sin(t * 0.2) * 2);
                    c.Blit(Assets.Gem(t / 8), K.W / 2 - w / 2 - 16 + bob, y + 2);
                }
                c.Text(opts[i], K.W / 2, y, 16, s ? Col.White : Col.Rgb(220, 220, 235), "center");
            }
        }
    }

    public sealed class Title : Menu
    {
        public Title(GameApp app) : base(app) { Audio.PlayMusic("title"); }
        protected override string[] Options()
        {
            int w, n; app.Furthest(out w, out n);
            string first = app.save.unlocked > 1 ? "CONTINUE  (WORLD " + w + "-" + n + ")" : "START GAME";
            return new[] { first, "LEVEL SELECT", "HOW TO PLAY", "SETTINGS", "QUIT" };
        }
        protected override void Choose(int i)
        {
            Audio.Sfx("select");
            if (i == 0) { int w, n; app.Furthest(out w, out n); app.NewSession(); app.Goto(new LevelIntro(app, w - 1, n - 1)); }
            else if (i == 1) app.Goto(new LevelSelect(app));
            else if (i == 2) app.Goto(new HowTo(app));
            else if (i == 3) app.Goto(new Settings(app));
            else app.running = false;
        }
        public override void Draw(Canvas c)
        {
            app.ScenicBg(c, t, 0);
            c.BigText("KIT QUEST", K.W / 2, 40 + (int)(Math.Sin(t * 0.05) * 3), 56, Col.Rgb(255, 196, 70), 3);
            c.Text("A 16-BIT PLATFORM ADVENTURE", K.W / 2, 64, 13, Col.White, "center");
            string[] fr = { "walk1", "walk2", "walk3", "walk2" };
            c.Blit(Assets.Kit("big", fr[(t / 8) % 4], false).Scaled(2), 40, K.H - 32 - 48);
            c.Blit(Assets.Get("walker_0_" + ((t / 10) % 2)).Flipped().Scaled(2), K.W - 72, K.H - 32 - 32);
            DrawMenu(c, 86);
            c.Text("ARROWS: CHOOSE    Z / ENTER: OK    M: SOUND " + (app.muted ? "ON" : "OFF"), K.W / 2, K.H - 12, 11, Col.White, "center");
        }
    }

    public sealed class LevelSelect : Scene
    {
        int cx, cy;
        public LevelSelect(GameApp app) : base(app)
        {
            int u = app.save.unlocked - 1; cx = u % 4; cy = u / 4;
        }
        public override void Update(Inp inp)
        {
            t++;
            if (inp.p_left) { cx = (cx + 3) % 4; Audio.Sfx("move"); }
            if (inp.p_right) { cx = (cx + 1) % 4; Audio.Sfx("move"); }
            if (inp.p_up) { cy = (cy + 3) % 4; Audio.Sfx("move"); }
            if (inp.p_down) { cy = (cy + 1) % 4; Audio.Sfx("move"); }
            if (inp.p_back) { Audio.Sfx("back"); app.Goto(new Title(app)); }
            else if (inp.p_ok)
            {
                int idx = cy * 4 + cx;
                if (idx < app.save.unlocked) { Audio.Sfx("select"); app.NewSession(); app.Goto(new LevelIntro(app, cy, cx)); }
                else Audio.Sfx("bump");
            }
        }
        public override void Draw(Canvas c)
        {
            app.ScenicBg(c, t, cy);
            c.BigText("LEVEL SELECT", K.W / 2, 16, 30, Col.Rgb(255, 196, 70));
            for (int wy = 0; wy < 4; wy++)
            {
                c.Text((wy + 1) + "  " + WorldInfo.Names[wy], 30, 38 + wy * 36, 12, Col.White);
                for (int lx = 0; lx < 4; lx++)
                {
                    int idx = wy * 4 + lx, x = 200 + lx * 42, y = 36 + wy * 36;
                    bool s = lx == cx && wy == cy;
                    c.Rect(x - 1, y - 1, 36, 30, Col.UiOut);
                    bool unlocked = idx < app.save.unlocked;
                    int col = unlocked ? Col.Rgb(240, 170, 60) : Col.Rgb(90, 90, 110);
                    if (s) col = unlocked ? Col.Rgb(255, 240, 140) : Col.Rgb(150, 150, 170);
                    c.Rect(x, y, 34, 28, col);
                    string label = lx < 3 ? (wy + 1) + "-" + (lx + 1) : "CASTLE";
                    if (unlocked)
                    {
                        c.Text(label, x + 17, y + 4, lx == 3 ? 11 : 13, Col.Rgb(40, 24, 30), "center", false);
                        if (app.save.cleared.Contains(idx)) c.Blit(Assets.Gem(0), x + 13, y + 17);
                    }
                    else
                    {
                        c.Rect(x + 11, y + 12, 12, 10, Col.Rgb(60, 60, 76));
                        c.RectOutline(x + 13, y + 6, 8, 8, Col.Rgb(60, 60, 76), 2);
                    }
                }
            }
            c.Text("ARROWS: PICK    Z: PLAY    X: BACK", K.W / 2, K.H - 12, 11, Col.White, "center");
        }
    }

    public sealed class LevelIntro : Scene
    {
        readonly int world, num;
        public LevelIntro(GameApp app, int world, int num) : base(app) { this.world = world; this.num = num; Audio.StopMusic(); }
        public override void Update(Inp inp)
        {
            t++;
            if (t > 150 || (t > 30 && inp.p_ok)) app.Goto(new Playing(app, world, num));
        }
        public override void Draw(Canvas c)
        {
            c.Clear(Col.Rgb(14, 10, 22));
            c.BigText("WORLD " + (world + 1) + "-" + (num + 1), K.W / 2, 66, 40, Col.Rgb(255, 196, 70));
            c.Text(WorldInfo.Names[world] + (num == 3 ? " - CASTLE" : ""), K.W / 2, 92, 14, Col.White, "center");
            c.Blit(Assets.Kit("small", "stand", false).Scaled(2), K.W / 2 - 40, 120);
            c.Text("x  " + app.session.lives, K.W / 2 + 4, 130, 18, Col.White);
        }
    }

    public sealed class Playing : Scene
    {
        readonly int world, num;
        public readonly LevelPlay play;
        public Playing(GameApp app, int world, int num) : base(app)
        {
            this.world = world; this.num = num;
            play = new LevelPlay(app.session, world, num);
        }
        public override void Update(Inp inp)
        {
            string r = play.Update(inp);
            var ss = app.session;
            if (r == "clear")
            {
                ss.form = play.player.form;
                ss.cpWorld = -1; ss.cpNum = -1;
                int idx = world * 4 + num;
                if (!app.save.cleared.Contains(idx)) app.save.cleared.Add(idx);
                app.save.unlocked = Math.Max(app.save.unlocked, Math.Min(16, idx + 2));
                app.save.Write();
                if (idx >= 15) app.Goto(new Ending(app));
                else { int nx = idx + 1; app.Goto(new LevelIntro(app, nx / 4, nx % 4)); }
            }
            else if (r == "dead")
            {
                ss.lives--; ss.form = 0;
                if (ss.lives <= 0) app.Goto(new GameOver(app));
                else app.Goto(new LevelIntro(app, world, num));
            }
            else if (r == "restart") { ss.form = 0; app.Goto(new LevelIntro(app, world, num)); }
            else if (r == "quit") app.Goto(new Title(app));
        }
        public override void Draw(Canvas c) { play.Draw(c); }
    }

    public sealed class GameOver : Scene
    {
        public GameOver(GameApp app) : base(app) { Audio.StopMusic(); Audio.Sfx("gameover"); }
        public override void Update(Inp inp) { t++; if (t > 60 && (inp.p_ok || t > 300)) app.Goto(new Title(app)); }
        public override void Draw(Canvas c)
        {
            c.Clear(Col.Rgb(10, 6, 14));
            c.BigText("GAME OVER", K.W / 2, 80, 48, Col.Rgb(230, 70, 70));
            c.Text("SCORE " + app.session.score, K.W / 2, 116, 14, Col.White, "center");
            c.Text("Your unlocked levels are saved.", K.W / 2, 140, 12, Col.Rgb(200, 200, 220), "center");
            if (t > 60) c.Text("PRESS Z", K.W / 2, 170, 13, Col.Rgb(255, 230, 120), "center");
        }
    }

    public sealed class Ending : Scene
    {
        public Ending(GameApp app) : base(app) { Audio.PlayMusic("ending"); }
        public override void Update(Inp inp) { t++; if (t > 120 && inp.p_ok) app.Goto(new Title(app)); }
        public override void Draw(Canvas c)
        {
            app.ScenicBg(c, t, 0);
            c.BigText("YOU SAVED THE KINGDOM!", K.W / 2, 40, 30, Col.Rgb(255, 196, 70));
            string[] lines = { "King Cinderhog is defeated and the four lands are free.", "Thanks for playing KIT QUEST!", "",
                               "FINAL SCORE  " + app.session.score };
            for (int i = 0; i < lines.Length; i++) c.Text(lines[i], K.W / 2, 70 + i * 16, 13, Col.White, "center");
            bool up = (t / 20) % 2 == 1;
            c.Blit(Assets.Kit("big", up ? "jump" : "stand", false).Scaled(2), K.W / 2 - 16, K.H - 32 - 48 - (up ? 8 : 0));
            if (t > 120) c.Text("PRESS Z", K.W / 2, 150, 13, Col.Rgb(255, 230, 120), "center");
        }
    }

    public sealed class HowTo : Scene
    {
        public HowTo(GameApp app) : base(app) { }
        public override void Update(Inp inp)
        {
            t++;
            if (inp.p_ok || inp.p_back) { Audio.Sfx("back"); app.Goto(new Title(app)); }
        }
        public override void Draw(Canvas c)
        {
            app.ScenicBg(c, t, 2);
            c.RectAlpha(20, 12, K.W - 40, K.H - 30, Col.Rgb(20, 14, 30), 210);
            c.BigText("HOW TO PLAY", K.W / 2, 26, 28, Col.Rgb(255, 196, 70));
            string[,] rows = { { "MOVE", "LEFT / RIGHT ARROWS" }, { "JUMP", "Z  or  SPACE  or  UP  (hold = higher)" },
                               { "RUN / THROW FIRE", "HOLD X" }, { "CROUCH", "DOWN (when big)" }, { "PAUSE", "ENTER or ESC" },
                               { "SOUND ON/OFF", "M" } };
            for (int i = 0; i < rows.GetLength(0); i++)
            {
                c.Text(rows[i, 0], 40, 46 + i * 15, 13, Col.Rgb(255, 220, 150));
                c.Text(rows[i, 1], 170, 46 + i * 15, 13, Col.White);
            }
            string[] kinds = { "berry", "flower", "star", "leaf" };
            string[] tips = { "Berry: grow big", "Fire flower: throw fire", "Star: invincible", "Green leaf: extra life" };
            for (int i = 0; i < 4; i++)
            {
                int x = 40 + (i % 2) * 170, y = 134 + (i / 2) * 20;
                c.Blit(Assets.Item(kinds[i]), x, y);
                c.Text(tips[i], x + 20, y + 2, 12, Col.White);
            }
            c.Text("Jump on enemies. Hit gold blocks from below. Reach the flag!", K.W / 2, 176, 12, Col.Rgb(200, 230, 255), "center");
            c.Text("PRESS Z TO GO BACK", K.W / 2, K.H - 14, 11, Col.Rgb(255, 230, 120), "center");
        }
    }

    public sealed class Settings : Menu
    {
        public Settings(GameApp app) : base(app) { }
        protected override string[] Options()
        {
            var sv = app.save;
            return new[] { "SOUND ON/OFF (M KEY):  " + (app.muted ? "OFF" : "ON"), "MUSIC  < " + sv.music + " >",
                           "SOUND  < " + sv.sfx + " >", "FULLSCREEN  " + (sv.fullscreen ? "ON" : "OFF"), "ERASE SAVE", "BACK" };
        }
        protected override void Change(int i, int d)
        {
            var sv = app.save;
            if (i == 0) { app.ToggleMute(); return; }
            if (i == 1) sv.music = Math.Max(0, Math.Min(10, sv.music + d));
            else if (i == 2) sv.sfx = Math.Max(0, Math.Min(10, sv.sfx + d));
            else if (i == 3) app.ToggleFullscreen();
            if (!app.muted) Audio.SetVolumes(sv.music, sv.sfx);
            Audio.Sfx("move");
            sv.Write();
        }
        protected override void Choose(int i)
        {
            if (i <= 3) Change(i, 1);
            else if (i == 4) { app.save.unlocked = 1; app.save.cleared.Clear(); app.save.Write(); Audio.Sfx("break"); }
            else Back();
        }
        protected override void Back() { Audio.Sfx("back"); app.save.Write(); app.Goto(new Title(app)); }
        public override void Draw(Canvas c)
        {
            app.ScenicBg(c, t, 1);
            c.BigText("SETTINGS", K.W / 2, 40, 34, Col.Rgb(255, 196, 70));
            DrawMenu(c, 80);
            c.Text("UP/DOWN: CHOOSE   LEFT/RIGHT: CHANGE   X: BACK", K.W / 2, K.H - 12, 11, Col.White, "center");
        }
    }
}
