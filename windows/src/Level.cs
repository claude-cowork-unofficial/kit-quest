using System;
using System.Collections.Generic;

namespace KitQuest
{
    /// <summary>Parallax background built from the exported layer images.</summary>
    public sealed class Background
    {
        readonly int theme; readonly bool castle;
        readonly Sprite sky; readonly List<Sprite> layers = new List<Sprite>(); readonly double[] factors;

        public Background(int theme, bool castle)
        {
            this.theme = theme; this.castle = castle;
            if (castle)
            {
                factors = LevelData.BgFactors[4];
                for (int i = 0; i < factors.Length; i++) layers.Add(Assets.Get("bg_c_l" + i));
            }
            else
            {
                sky = Assets.Get("bg_" + theme + "_sky");
                factors = LevelData.BgFactors[theme];
                for (int i = 0; i < factors.Length; i++) layers.Add(Assets.Get("bg_" + theme + "_l" + i));
            }
        }

        static int PyMod(int a, int m) { int r = a % m; return r < 0 ? r + m : r; }

        public void Draw(Canvas s, double camX, double camY, int t)
        {
            if (!castle && sky != null && sky.W > 1) s.BlitOpaque(sky, 0, 0);
            if (castle) s.Clear(Col.Rgb(30, 24, 40));
            for (int i = 0; i < layers.Count; i++)
            {
                var surf = layers[i]; double f = factors[i];
                if (surf.W <= 1) continue;
                int w = surf.W;
                int ox = PyMod(-(int)(camX * f), w);
                int oy = -(int)(camY * f * 0.5);
                if (castle) { s.BlitOpaque(surf, ox - w, oy); s.BlitOpaque(surf, ox, oy); }
                else { s.Blit(surf, ox - w, oy); s.Blit(surf, ox, oy); }
            }
            if (theme == 2 && !castle)
            {
                for (int i = 0; i < 40; i++)
                {
                    double x = PyModD(i * 97 + t * (0.4 + (i % 3) * 0.2) - camX * 0.6, K.W);
                    double y = PyModD(i * 53 + t * (0.6 + (i % 4) * 0.15), K.H);
                    s.Set((int)x, (int)y, Col.White);
                }
            }
            if (theme == 3 || castle)
            {
                for (int i = 0; i < 14; i++)
                {
                    double x = PyModD(i * 71 - camX * 0.5, K.W);
                    double y = K.H - PyModD(i * 37 + t * (0.5 + (i % 3) * 0.3), K.H);
                    s.Set((int)x, (int)y, Col.Rgb(255, 160, 60));
                }
            }
        }

        static double PyModD(double a, double m) { double r = a % m; return r < 0 ? r + m : r; }
    }

    /// <summary>One level being played.</summary>
    public sealed class LevelPlay
    {
        public readonly Session s;
        public readonly int world, num;
        public readonly bool castle;
        public readonly LevelMap lv;
        readonly Background bg;
        public int time, frame, shake;
        public List<Enemy> enemies = new List<Enemy>();
        public List<Item> items = new List<Item>();
        public List<Fireball> fireballs = new List<Fireball>();
        public List<EnemyShot> shots = new List<EnemyShot>();
        public List<Platform> platforms = new List<Platform>();
        public List<Particle> particles = new List<Particle>();
        public List<double[]> checkpoints = new List<double[]>(); // x, y, reached(0/1)
        public bool hasGoal; public double goalX, goalY;
        public Boss boss; public bool bossLocked; public bool hasRoom; public double room0, room1;
        public bool hasOrb; public double orbX, orbY; public int orbT;
        public string done; public int doneT;
        public string music;
        public Player player;
        public double camX, camY;
        public bool paused; public int pauseSel;
        bool jumpHeld;
        readonly int lvIndex;

        public LevelPlay(Session session, int world, int num)
        {
            s = session; this.world = world; this.num = num;
            lvIndex = world * 4 + num;
            var meta = LevelData.Meta[lvIndex];
            castle = meta[1] == 1;
            lv = new LevelMap(LevelData.Grids[lvIndex], meta[0]);
            bg = new Background(world, castle);
            time = meta[2];
            music = castle ? "castle" : new[] { "grass", "desert", "ice", "lava" }[world];
            double sx = 2 * K.TILE, sy = 13 * K.TILE;
            if (session.cpWorld == world && session.cpNum == num) sx = session.checkpointX;
            player = new Player(sx, sy - (session.form == 0 ? 14 : 22), session.form);
            SpawnEntities();
            camX = Math.Max(0, player.x - K.W * 0.4);
            camY = K.ROWS * K.TILE - K.H;
            Audio.PlayMusic(music);
        }

        void SpawnEntities()
        {
            var raw = LevelData.Spawns[lvIndex];
            var spawns = new List<Tuple<char, int, int>>();
            if (raw.Length > 0)
                foreach (var part in raw.Split(';'))
                {
                    var f = part.Split(',');
                    spawns.Add(Tuple.Create(f[0][0], int.Parse(f[1]), int.Parse(f[2])));
                }
            var used = new HashSet<Tuple<char, int, int>>();
            foreach (var sp in spawns)
            {
                char ch = sp.Item1; int x = sp.Item2, y = sp.Item3;
                int px = x * K.TILE, py = y * K.TILE;
                switch (ch)
                {
                    case 'e': enemies.Add(new Walker(px + 1, py + 2, world)); break;
                    case 'k': enemies.Add(new Snail(px + 1, py + 2)); break;
                    case 'f': enemies.Add(new Flyer(px + 1, py + 2)); break;
                    case 's': enemies.Add(new Spiky(px + 1, py + 3)); break;
                    case 'p': enemies.Add(new Plant(px, py)); break;
                    case 'c': enemies.Add(new Crusher(px, py)); break;
                    case 'r': enemies.Add(new FireBar(px, py, x % 2 == 1 ? 1 : -1)); break;
                    case 'v': enemies.Add(new Bubble(px, py)); break;
                    case 'm':
                    case 'n':
                        {
                            if (used.Contains(sp)) break;
                            int n = 0;
                            while (spawns.Contains(Tuple.Create(ch, x + n, y))) { used.Add(Tuple.Create(ch, x + n, y)); n++; }
                            platforms.Add(new Platform(px, py, Math.Max(2, n), ch == 'n'));
                            break;
                        }
                    case 'K': checkpoints.Add(new double[] { px, py, 0 }); break;
                    case 'F': hasGoal = true; goalX = px + 8; goalY = py + K.TILE; break;
                    case 'Z':
                        boss = new Boss(px, py, world); enemies.Add(boss);
                        hasRoom = true; room0 = px - 20 * K.TILE; room1 = px + 8 * K.TILE; break;
                }
            }
        }

        // ------------------------------------------------------------ events
        public void AddScore(int n, double x, double y)
        {
            s.score += n;
            particles.Add(new Particle(x, y, 0, -0.6, "score", 40, n.ToString()));
        }

        public void AddGem(int n = 1)
        {
            s.gems += n; s.score += 200 * n;
            if (s.gems >= 100) { s.gems -= 100; OneUp(); }
            Audio.Sfx("gem");
        }

        public void OneUp()
        {
            s.lives++; Audio.Sfx("oneup");
            particles.Add(new Particle(player.x, player.y - 8, 0, -0.6, "score", 50, "1UP"));
        }

        public void Puff(double x, double y)
        {
            for (int i = 0; i < 4; i++)
            {
                double a = i * Math.PI / 2 + 0.6;
                particles.Add(new Particle(x + 3, y + 3, Math.Cos(a) * 1.2, Math.Sin(a) * 1.2, "puff", 12));
            }
        }

        public void BumpTile(int tx, int ty, Player p)
        {
            char ch = lv.Tile(tx, ty);
            int x = tx * K.TILE, y = ty * K.TILE;
            foreach (var e in enemies)
                if (e.alive && e.dying == 0 && Math.Abs((e.x + e.w / 2.0) - (x + 8)) < 14 && Math.Abs((e.y + e.h) - y) < 4)
                    e.KillFlip(this, e.x > x ? 1 : -1);
            if ("?PLS".IndexOf(ch) >= 0)
            {
                lv.Set(tx, ty, 'u');
                lv.bump[LevelMap.Key(tx, ty)] = 8;
                if (ch == '?')
                {
                    AddGem();
                    particles.Add(new Particle(x + 4, y - 10, 0, -4, "gem", 22));
                }
                else
                {
                    string kind = ch == 'P' ? (p.form == 0 ? "berry" : "flower") : ch == 'L' ? "leaf" : "star";
                    items.Add(new Item(kind, x + 1, y));
                    Audio.Sfx("sprout");
                }
            }
            else if (ch == 'B')
            {
                if (p.form > 0)
                {
                    lv.Set(tx, ty, '.');
                    Audio.Sfx("break");
                    s.score += 50;
                    double[] d = { -1, -4, 1, -4, -1.5, -2.5, 1.5, -2.5 };
                    for (int i = 0; i < 4; i++) particles.Add(new Particle(x + 8, y + 8, d[i * 2], d[i * 2 + 1], "debris", 60));
                }
                else { lv.bump[LevelMap.Key(tx, ty)] = 8; Audio.Sfx("bump"); }
            }
            else Audio.Sfx("bump");
        }

        public void HurtPlayer()
        {
            var p = player;
            if (p.inv > 0 || p.star > 0 || p.dead || p.hasGoal) return;
            if (p.form > 0)
            {
                p.SetForm(p.form == 2 ? p.form - 1 : 0);
                p.inv = 120; p.growT = 30; Audio.Sfx("shrink");
            }
            else KillPlayer();
        }

        public void KillPlayer()
        {
            var p = player;
            if (p.dead) return;
            p.dead = true; p.deadT = 0; p.vy = -5.5; p.form = 0;
            Audio.StopMusic(); Audio.Sfx("die");
            done = "dead"; doneT = 0;
        }

        public void BossDefeated()
        {
            Audio.StopMusic();
            hasOrb = true; orbX = room0 + 14 * K.TILE; orbY = 12 * K.TILE; orbT = 0;
        }

        public void RidePlatforms(Body b)
        {
            b.groundPlat = null;
            if (b.vy < 0) return;
            foreach (var pl in platforms)
            {
                if (b.x + b.w > pl.x && b.x < pl.x + pl.w)
                {
                    double bottom = b.y + b.h;
                    if (pl.y - 1 <= bottom && bottom <= pl.y + 6 + Math.Max(0, b.vy))
                    {
                        b.y = pl.y - b.h; b.vy = 0; b.onGround = true; b.groundPlat = pl;
                        return;
                    }
                }
            }
        }

        // ------------------------------------------------------------ update
        /// <summary>Returns null, "clear", "dead", "quit" or "restart".</summary>
        public string Update(Inp inp)
        {
            if (paused) return UpdatePause(inp);
            if (inp.p_pause && done == null) { paused = true; pauseSel = 0; Audio.Sfx("pause"); return null; }
            frame++;
            jumpHeld = inp.jump;
            var p = player;
            if (shake > 0) shake--;
            var keys = new List<long>(lv.bump.Keys);
            foreach (var k in keys) { lv.bump[k]--; if (lv.bump[k] <= 0) lv.bump.Remove(k); }
            foreach (var pl in platforms) pl.Update();
            if (done == null && !p.hasGoal && !p.dead && frame % 24 == 0)
            {
                time--;
                if (time == 100) Audio.Sfx("hurry");
                if (time <= 0) KillPlayer();
            }
            p.Update(this, inp);
            if (done == "dead")
            {
                doneT++;
                if (doneT > 170) return "dead";
                UpdateParticles();
                return null;
            }
            foreach (var e in enemies.ToArray())
            {
                if (!e.active && e.x < camX + K.W + 32) e.active = true;
                if (e.active && e.alive) e.Update(this);
            }
            foreach (var f in fireballs.ToArray()) if (f.alive) f.Update(this);
            foreach (var sh in shots.ToArray()) if (sh.alive) sh.Update(this);
            foreach (var it in items.ToArray()) if (it.alive) it.Update(this);
            Interactions();
            enemies = enemies.FindAll(e => e.alive && (e.x > camX - 200 || !e.active));
            fireballs = fireballs.FindAll(f => f.alive && Math.Abs(f.x - p.x) < K.W);
            shots = shots.FindAll(sh => sh.alive);
            items = items.FindAll(i => i.alive);
            UpdateParticles();
            for (int ty = K.FD(p.y); ty <= K.FD(p.y + p.h - 1); ty++)
                for (int tx = K.FD(p.x); tx <= K.FD(p.x + p.w - 1); tx++)
                    if (lv.Tile(tx, ty) == 'g') { lv.Set(tx, ty, '.'); AddGem(); }
            foreach (var cp in checkpoints)
            {
                if (cp[2] == 0 && p.x > cp[0])
                {
                    cp[2] = 1; s.cpWorld = world; s.cpNum = num; s.checkpointX = cp[0];
                    Audio.Sfx("checkpoint");
                }
            }
            if (hasGoal && !p.hasGoal && !p.dead && p.x + p.w >= goalX)
            {
                p.hasGoal = true; p.goalX = goalX; p.goalY = goalY;
                double height = Math.Max(0, goalY - (p.y + p.h));
                int[] pts = { 100, 400, 800, 2000, 5000 };
                AddScore(pts[Math.Min(4, (int)Math.Floor(height / 24))], p.x, p.y);
                Audio.StopMusic(); Audio.Sfx("goal");
                done = "goal"; doneT = 0;
            }
            if (done == "goal")
            {
                doneT++;
                if (doneT > 60 && time > 0)
                {
                    int n = Math.Min(time, 4);
                    time -= n; s.score += 50 * n;
                    if (doneT % 4 == 0) Audio.Sfx("tick", 0.4);
                }
                if (doneT == 60) Audio.Sfx("clear");
                if (time <= 0 && doneT > 230) return "clear";
            }
            if (hasRoom && !bossLocked && p.x > room0 + K.TILE * 2)
            {
                bossLocked = true;
                int x0 = (int)Math.Floor(room0 / K.TILE);
                for (int ty = 0; ty < K.ROWS - 2; ty++) lv.Set(x0, ty, 'X');
                Audio.PlayMusic("boss");
            }
            if (hasOrb)
            {
                orbT++;
                double tx = p.x + p.w / 2.0;
                if (orbT > 40 && Math.Abs(tx - orbX) > 4) orbX += tx > orbX ? 0.9 : -0.9;
                double ox = orbX, oy = orbY + Math.Sin(orbT * 0.08) * 4;
                if (Math.Abs(p.x + p.w / 2.0 - ox) < 16 && Math.Abs(p.y + p.h / 2.0 - oy) < 26 && done == null)
                {
                    done = "goal"; doneT = 0; Audio.Sfx("clear");
                    AddScore(5000, ox, oy);
                    p.hasGoal = true; p.goalX = p.x + p.w; p.goalY = p.y + p.h; p.goalT = 999;
                }
            }
            UpdateCamera();
            return null;
        }

        void UpdateParticles()
        {
            foreach (var pa in particles) pa.Update();
            particles = particles.FindAll(pa => pa.life > 0);
        }

        string UpdatePause(Inp inp)
        {
            if (inp.p_up || inp.p_down)
            {
                pauseSel = ((pauseSel + (inp.p_down ? 1 : -1)) % 3 + 3) % 3;
                Audio.Sfx("move");
            }
            if (inp.p_ok)
            {
                Audio.Sfx("select");
                if (pauseSel == 0) paused = false;
                else if (pauseSel == 1) return "restart";
                else return "quit";
            }
            else if (inp.p_pause || inp.p_back) paused = false;
            return null;
        }

        void UpdateCamera()
        {
            var p = player;
            double target = p.x + p.w / 2.0 - K.W * 0.42;
            double maxx = lv.width * K.TILE - K.W, minx = 0;
            if (bossLocked) { minx = room0; maxx = Math.Min(maxx, room0 + 29 * K.TILE - K.W); }
            camX += (target - camX) * 0.18;
            camX = Math.Max(minx, Math.Min(maxx, camX));
            double ty = p.y - 96;
            camY += (ty - camY) * 0.1;
            camY = Math.Max(0, Math.Min(K.ROWS * K.TILE - K.H, camY));
        }

        void Interactions()
        {
            var p = player;
            if (p.dead || p.hasGoal) return;
            foreach (var it in items)
            {
                if (it.alive && it.rise <= 0 && p.Overlaps(it))
                {
                    it.alive = false;
                    if (it.kind == "berry")
                    {
                        if (p.form == 0) { p.SetForm(1); p.growT = 40; }
                        Audio.Sfx("powerup"); AddScore(1000, it.x, it.y);
                    }
                    else if (it.kind == "flower")
                    {
                        if (p.form == 0) p.SetForm(1); else p.SetForm(2);
                        p.growT = 40; Audio.Sfx("powerup"); AddScore(1000, it.x, it.y);
                    }
                    else if (it.kind == "star") { p.star = 600; Audio.PlayMusic("star"); AddScore(1000, it.x, it.y); }
                    else if (it.kind == "leaf") OneUp();
                }
            }
            foreach (var f in fireballs)
            {
                if (!f.alive) continue;
                foreach (var e in enemies)
                {
                    if (e.alive && e.dying == 0 && e.active && f.Overlaps(e))
                    {
                        f.alive = false; Puff(f.x, f.y);
                        if (e is Boss) ((Boss)e).FireHit(this);
                        else if (!e.Fireproof) { e.KillFlip(this, f.vx > 0 ? 1 : -1); Audio.Sfx("kick"); }
                        break;
                    }
                }
            }
            foreach (var sh in shots) if (sh.alive && p.Overlaps(sh)) HurtPlayer();
            foreach (var e in enemies.ToArray())
            {
                if (!e.alive || e.dying != 0 || !e.active) continue;
                if (e is FireBar) { if (((FireBar)e).Touches(p)) HurtPlayer(); continue; }
                if (e is Walker && ((Walker)e).flat != 0) continue;
                if (e is Plant && e.y >= ((Plant)e).hiddenY - 2) continue;
                if (!p.Overlaps(e)) continue;
                if (e is Boss && ((Boss)e).hurt > 0) continue;
                if (p.star > 0 && !(e is Boss || e is Crusher || e is Bubble))
                {
                    e.KillFlip(this, e.x > p.x ? 1 : -1); Audio.Sfx("kick"); continue;
                }
                bool fallingOnto = p.vy > 0 && (p.y + p.h) < e.y + e.h * 0.6;
                var sn = e as Snail;
                if (sn != null && sn.shell && sn.vx == 0 && !fallingOnto)
                {
                    sn.Kick(this, p.x + p.w / 2.0 < sn.x + sn.w / 2.0 ? 1 : -1);
                    p.inv = Math.Max(p.inv, 8);
                    continue;
                }
                if (sn != null && sn.shell && sn.kickT > 0) continue;
                if (fallingOnto && e.Stompable)
                {
                    e.OnStomp(this, p);
                    p.vy = jumpHeld ? -5.6 : -3.8;
                    if (e is Boss) p.vy = -6.0;
                    p.jumping = true; p.combo++;
                    AddScore(100 * Math.Min(8, p.combo), e.x, e.y);
                    continue;
                }
                HurtPlayer();
            }
        }

        // ------------------------------------------------------------ drawing
        static readonly Random shakeRnd = new Random();

        public void Draw(Canvas c)
        {
            int cx = (int)camX + (shake > 0 ? shakeRnd.Next(-2, 3) : 0);
            int cy = (int)camY + (shake > 0 ? shakeRnd.Next(-1, 2) : 0);
            bg.Draw(c, cx, cy, frame);
            DrawTiles(c, cx, cy);
            if (hasGoal)
            {
                int gx = (int)goalX - cx;
                int top = (int)goalY - 8 * K.TILE - cy;
                int bottom = (int)goalY - cy;
                c.Rect(gx - 2, top, 4, bottom - top, Col.Out);
                c.Rect(gx - 1, top, 2, bottom - top, Col.Rgb(230, 230, 240));
                c.Circle(gx, top, 4, Col.Out);
                c.Circle(gx, top, 3, Col.Rgb(255, 210, 60));
                double fy = top + 6;
                if (player.hasGoal) fy = Math.Min(bottom - 16, player.y - cy);
                c.Polygon(new double[] { gx - 1, fy - 1, gx - 18, fy + 6, gx - 1, fy + 13 }, Col.Out);
                c.Polygon(new double[] { gx - 2, fy + 1, gx - 15, fy + 6, gx - 2, fy + 11 }, Col.Rgb(230, 60, 70));
                int hx = (int)goalX + 6 * K.TILE - cx, hy = bottom;
                c.Rect(hx - 1, hy - 41, 50, 42, Col.Out);
                c.Rect(hx, hy - 40, 48, 40, Col.Rgb(200, 140, 90));
                c.Polygon(new double[] { hx - 6, hy - 39, hx + 24, hy - 62, hx + 54, hy - 39 }, Col.Out);
                c.Polygon(new double[] { hx - 3, hy - 40, hx + 24, hy - 59, hx + 51, hy - 40 }, Col.Rgb(210, 70, 60));
                c.Rect(hx + 17, hy - 22, 14, 22, Col.Out);
                c.Rect(hx + 18, hy - 21, 12, 21, Col.Rgb(110, 64, 40));
            }
            foreach (var cp in checkpoints)
            {
                int x = (int)cp[0] - cx + 8, y = (int)cp[1] - cy + K.TILE;
                c.Rect(x - 1, y - 30, 3, 30, Col.Out);
                int col = cp[2] != 0 ? Col.Rgb(80, 220, 100) : Col.Rgb(200, 200, 210);
                c.Polygon(new double[] { x + 1, y - 31, x + 14, y - 25, x + 1, y - 19 }, Col.Out);
                c.Polygon(new double[] { x + 2, y - 29, x + 11, y - 25, x + 2, y - 21 }, col);
            }
            foreach (var pl in platforms) pl.Draw(c, cx, cy, world);
            foreach (var it in items)
            {
                if (it.rise > 0)
                {
                    var spr = Assets.Item(it.kind);
                    int vis = 16 - it.rise;
                    c.Blit(spr, (int)(it.x - 1 - cx), (int)(it.y - cy), 0, 0, spr.W, Math.Max(0, Math.Min(spr.H, vis)));
                }
                else it.Draw(c, cx, cy);
            }
            foreach (var e in enemies) if (e.active) e.Draw(c, cx, cy);
            DrawPlayer(c, cx, cy);
            foreach (var f in fireballs) f.Draw(c, cx, cy);
            foreach (var sh in shots) sh.Draw(c, cx, cy);
            if (hasOrb)
            {
                int ox = (int)(orbX - cx), oy = (int)(orbY + Math.Sin(orbT * 0.08) * 4 - cy);
                c.Circle(ox, oy, 9, Col.Out);
                c.Circle(ox, oy, 8, Col.Rgb(120, 230, 255));
                c.Circle(ox - 3, oy - 3, 3, Col.White);
                for (int i = 0; i < 4; i++)
                {
                    double a = orbT * 0.05 + i * Math.PI / 2;
                    c.Set((int)(ox + Math.Cos(a) * 14), (int)(oy + Math.Sin(a) * 14), Col.Rgb(255, 255, 200));
                }
            }
            DrawParticles(c, cx, cy);
            if (boss != null && bossLocked && boss.alive && boss.dying == 0) DrawBossBar(c);
            DrawHud(c);
            if (world == 0 && num == 0 && frame < 420 && !paused)
                c.Text("ARROWS: MOVE    Z: JUMP    HOLD X: RUN (JUMP FARTHER)", K.W / 2, 24, 12, Col.Rgb(255, 255, 160), "center");
            if (paused) DrawPause(c);
            if (done == "goal" && doneT > 60)
                c.BigText(castle ? "CASTLE CLEAR!" : "COURSE CLEAR!", K.W / 2, 80, 32, Col.Rgb(255, 230, 80));
        }

        void DrawTiles(Canvas c, int cx, int cy)
        {
            int x0 = Math.Max(0, (int)Math.Floor(cx / (double)K.TILE));
            int x1 = Math.Min(lv.width - 1, (int)Math.Floor((cx + K.W) / (double)K.TILE) + 1);
            int y0 = Math.Max(0, (int)Math.Floor(cy / (double)K.TILE));
            int y1 = Math.Min(K.ROWS - 1, (int)Math.Floor((cy + K.H) / (double)K.TILE) + 1);
            int lf = (frame / 8) % 4;
            int luckyF = new[] { 0, 1, 2, 1 }[(frame / 10) % 4];
            var g = lv.grid;
            for (int ty = y0; ty <= y1; ty++)
            {
                var row = g[ty];
                for (int tx = x0; tx <= x1; tx++)
                {
                    char ch = row[tx];
                    if (ch == '.') continue;
                    int px = tx * K.TILE - cx, py = ty * K.TILE - cy;
                    int b;
                    if (lv.bump.TryGetValue(LevelMap.Key(tx, ty), out b)) py -= (int)(Math.Sin(b / 8.0 * Math.PI) * 5);
                    switch (ch)
                    {
                        case '#':
                            {
                                char above = ty > 0 ? g[ty - 1][tx] : '.';
                                c.Blit(T(above != '#' ? "top" : "fill"), px, py); break;
                            }
                        case 'B': c.Blit(T("brick"), px, py); break;
                        case '?': case 'P': case 'L': case 'S': c.Blit(T("lucky" + luckyF), px, py); break;
                        case 'u': c.Blit(T("used"), px, py); break;
                        case 'X': c.Blit(T(castle ? "fill" : "hard"), px, py); break;
                        case '=': c.Blit(T("semi"), px, py); break;
                        case 'U':
                            {
                                int start = tx; while (start > 0 && row[start - 1] == 'U') start--;
                                bool right = (tx - start) % 2 == 1;
                                bool top = ty == 0 || g[ty - 1][tx] != 'U';
                                c.Blit(T("pil_" + (right ? "r" : "l") + (top ? "t" : "")), px, py); break;
                            }
                        case '^': c.Blit(T("spike"), px, py); break;
                        case '~':
                            {
                                char above = ty > 0 ? g[ty - 1][tx] : '.';
                                c.Blit(above != '~' ? T("liq" + lf) : T("liqfill"), px, py); break;
                            }
                        case 'g': c.Blit(Assets.Gem(frame / 8 + tx), px + 4, py + 4); break;
                    }
                }
            }
        }

        Sprite T(string name) { return Assets.Tile(world, castle, name); }

        void DrawPlayer(Canvas c, int cx, int cy)
        {
            var p = player;
            if (p.inv > 0 && (p.inv / 3) % 2 == 1 && !p.dead) return;
            var spr = p.Sprite();
            int sx = (int)(p.x - 3 - cx), sy = (int)(p.y + p.h - spr.H - cy);
            if (p.star > 0 && (p.star / 2) % 2 == 1)
            {
                if ((p.star / 4) % 3 == 0) spr = spr.White();
                int k = (p.star / 4) % 3;
                if (k == 0) c.BlitAdd(spr, sx, sy, 60, 40, 0);
                else if (k == 1) c.BlitAdd(spr, sx, sy, 60, 0, 50);
                else c.BlitAdd(spr, sx, sy, 0, 50, 60);
                return;
            }
            c.Blit(spr, sx, sy);
        }

        void DrawParticles(Canvas c, int cx, int cy)
        {
            var brick = T("brick");
            int brickCol = brick.W >= 6 ? brick.Px[5 * brick.W + 5] : Col.Rgb(200, 96, 56);
            foreach (var pa in particles)
            {
                int x = (int)(pa.x - cx), y = (int)(pa.y - cy);
                if (pa.kind == "debris") { c.Rect(x - 1, y - 1, 6, 6, Col.Out); c.Rect(x, y, 4, 4, brickCol); }
                else if (pa.kind == "gem") c.Blit(Assets.Gem(pa.life / 3), x, y);
                else if (pa.kind == "score") c.Text(pa.data, x, y, 11, Col.White);
                else if (pa.kind == "puff") c.Circle(x, y, Math.Max(1, pa.life / 4), Col.White);
            }
        }

        void DrawBossBar(Canvas c)
        {
            int x0 = K.W / 2 - 60;
            c.Rect(x0 - 2, 30, 124, 9, Col.Out);
            c.Rect(x0, 32, 120, 5, Col.Rgb(80, 20, 30));
            c.Rect(x0, 32, (int)(120.0 * boss.hp / boss.maxHp), 5, Col.Rgb(240, 60, 60));
            c.Text(world < 3 ? "BARON BRUTE" : "KING CINDERHOG", K.W / 2, 40, 11, Col.Rgb(255, 220, 200), "center");
        }

        void DrawHud(Canvas c)
        {
            c.RectAlpha(0, 0, K.W, 18, Col.Rgb(20, 14, 30), 150);
            c.Text("KIT x" + s.lives, 6, 3, 13, Col.Rgb(255, 220, 160));
            c.Blit(Assets.Gem(frame / 8), 74, 5);
            c.Text("x" + s.gems.ToString("00"), 84, 3, 13, Col.Rgb(180, 240, 255));
            c.Text(s.score.ToString("0000000"), 150, 3, 13, Col.White);
            c.Text("WORLD " + (world + 1) + "-" + (num + 1), 236, 3, 13, Col.White);
            c.Text("TIME " + Math.Max(0, time), K.W - 6, 3, 13, time > 100 ? Col.White : Col.Rgb(255, 100, 100), "right");
        }

        void DrawPause(Canvas c)
        {
            c.RectAlpha(0, 0, K.W, K.H, Col.Rgb(0, 0, 0), 150);
            c.BigText("PAUSED", K.W / 2, 60, 36, Col.Rgb(255, 230, 80));
            string[] labs = { "RESUME", "RESTART LEVEL", "QUIT TO MENU" };
            for (int i = 0; i < 3; i++)
            {
                bool sel = i == pauseSel;
                c.Text(sel ? "> " + labs[i] + " <" : labs[i], K.W / 2, 100 + i * 20, 16,
                       sel ? Col.Rgb(255, 240, 120) : Col.Rgb(200, 200, 220), "center");
            }
        }
    }
}
