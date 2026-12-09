using System;
using System.Collections.Generic;

namespace KitQuest
{
    public sealed class Inp
    {
        public bool left, right, up, down, jump, run, ok, back, pause;
        public bool p_left, p_right, p_up, p_down, p_jump, p_run, p_ok, p_back, p_pause;
    }

    public sealed class Session
    {
        public int lives = 5, score = 0, gems = 0, form = 0;
        public int cpWorld = -1, cpNum = -1;
        public double checkpointX = 0;
    }

    public sealed class LCG
    {
        long s;
        public LCG(int seed) { s = seed & 0x7FFFFFFF; }
        public double Random() { s = (s * 1103515245L + 12345L) & 0x7FFFFFFFL; return s / 2147483648.0; }
    }

    public static class K
    {
        public const int W = 384, H = 216, TILE = 16, ROWS = 15, S = 2;
        public static double FloorDiv(double a, double b) { return Math.Floor(a / b); }
        public static int FD(double a) { return (int)Math.Floor(a / TILE); }
        public static double CopySign(double m, double s) { return (s < 0 || (s == 0 && 1.0 / s < 0)) ? -Math.Abs(m) : Math.Abs(m); }
    }

    // ================================================================ base body
    public class Body
    {
        public double x, y, vx, vy;
        public int w, h;
        public bool onGround, alive = true, hitWall;
        public Platform groundPlat;

        public Body(double x, double y, int w, int h) { this.x = x; this.y = y; this.w = w; this.h = h; }

        public bool Overlaps(Body b) { return x < b.x + b.w && x + w > b.x && y < b.y + b.h && y + h > b.y; }

        /// <summary>Returns true and the bumped tile if the head hit a solid tile.</summary>
        public bool TileCollide(LevelMap lv, out int btx, out int bty, bool semis = true)
        {
            btx = bty = 0;
            hitWall = false;
            x += vx;
            int x0 = K.FD(x), x1 = K.FD(x + w - 0.01), y0 = K.FD(y), y1 = K.FD(y + h - 0.01);
            for (int ty = y0; ty <= y1; ty++)
            {
                for (int k = 0; k < 2; k++)
                {
                    int tx = k == 0 ? x0 : x1;
                    if (lv.Solid(tx, ty))
                    {
                        if (vx > 0 && tx == x1) { x = tx * K.TILE - w; hitWall = true; }
                        else if (vx < 0 && tx == x0) { x = (tx + 1) * K.TILE; hitWall = true; }
                    }
                }
            }
            if (x < 0) { x = 0; hitWall = true; }
            double prevBottom = y + h;
            y += vy;
            onGround = false;
            x0 = K.FD(x + 1); x1 = K.FD(x + w - 1.01);
            bool bumped = false;
            if (vy > 0)
            {
                int ty = K.FD(y + h - 0.01);
                for (int tx = x0; tx <= x1; tx++)
                {
                    bool hit = lv.Solid(tx, ty) || (semis && lv.Semi(tx, ty) && prevBottom <= ty * K.TILE + 0.5);
                    if (hit) { y = ty * K.TILE - h; vy = 0; onGround = true; break; }
                }
            }
            else if (vy < 0)
            {
                int ty = K.FD(y);
                double bestD = 0; int bestTx = 0; bool found = false;
                for (int tx = x0; tx <= x1; tx++)
                {
                    if (lv.Solid(tx, ty))
                    {
                        double cx = x + w / 2.0;
                        double d = Math.Abs((tx + 0.5) * K.TILE - cx);
                        if (!found || d < bestD) { bestD = d; bestTx = tx; found = true; }
                    }
                }
                if (found) { y = (ty + 1) * K.TILE; vy = 0.5; bumped = true; btx = bestTx; bty = ty; }
            }
            return bumped;
        }

        public bool TileCollide(LevelMap lv, bool semis = true) { int a, b; return TileCollide(lv, out a, out b, semis); }
    }

    // ================================================================ player
    public sealed class Player : Body
    {
        public int form, facing = 1, inv, star, coyote, jumpBuf, deadT, growT, fireCd, throwT, combo, goalT;
        public bool jumping, dead, crouch, skid, hasGoal;
        public double anim, goalX, goalY;

        public Player(double x, double y, int form) : base(x, y, 10, form == 0 ? 14 : 22) { this.form = form; }

        public void SetForm(int f)
        {
            int oldH = h; form = f; h = f == 0 ? 14 : 22; y += oldH - h;
        }

        public void Update(LevelPlay g, Inp inp)
        {
            if (dead)
            {
                deadT++;
                if (deadT > 30) { vy = Math.Min(5, vy + 0.25); y += vy; }
                return;
            }
            if (hasGoal) { GoalUpdate(g); return; }
            if (growT > 0) { growT--; return; }
            if (inv > 0) inv--;
            if (star > 0) { star--; if (star == 0) Audio.PlayMusic(g.music); }
            if (fireCd > 0) fireCd--;
            if (throwT > 0) throwT--;
            bool ice = g.world == 2 && !g.castle;
            crouch = inp.down && form > 0 && onGround;
            int mx = (inp.right ? 1 : 0) - (inp.left ? 1 : 0);
            if (crouch) mx = 0;
            double maxv = inp.run ? 2.8 : 2.0;
            double acc = onGround ? (inp.run ? 0.11 : 0.09) : 0.08;
            double fric = ice ? 0.035 : 0.11;
            if (ice) acc *= 0.55;
            skid = false;
            if (mx != 0)
            {
                if (vx * mx < 0 && onGround) { vx += mx * (ice ? 0.09 : 0.2); skid = true; }
                else
                {
                    if (Math.Abs(vx) < maxv || vx * mx < 0) vx += mx * acc;
                    else if (onGround) vx -= K.CopySign(Math.Min(Math.Abs(vx) - maxv, 0.05), vx);
                }
                facing = mx;
            }
            else if (onGround)
            {
                if (Math.Abs(vx) <= fric) vx = 0;
                else vx -= K.CopySign(fric, vx);
            }
            if (inp.p_jump) jumpBuf = 8;
            else if (jumpBuf > 0) jumpBuf--;
            if (onGround) { coyote = 8; combo = 0; }
            else if (coyote > 0) coyote--;
            if (jumpBuf != 0 && coyote != 0)
            {
                vy = -(5.1 + Math.Abs(vx) * 0.32);
                jumping = true; jumpBuf = 0; coyote = 0;
                Audio.Sfx(form == 0 ? "jump" : "bigjump");
            }
            double grav = (inp.jump && vy < 0 && jumping) ? 0.20 : 0.55;
            if (vy >= 0) jumping = false;
            vy = Math.Min(5.5, vy + grav);
            if (inp.p_run && form == 2 && fireCd == 0)
            {
                int alive = 0; foreach (var f in g.fireballs) if (f.alive) alive++;
                if (alive < 2)
                {
                    g.fireballs.Add(new Fireball(x + (facing > 0 ? w : -6), y + 6, facing));
                    fireCd = 8; throwT = 8;
                    Audio.Sfx("fire");
                }
            }
            if (groundPlat != null) x += groundPlat.dx;
            int btx, bty;
            if (TileCollide(g.lv, out btx, out bty)) { g.BumpTile(btx, bty, this); jumping = false; }
            if (hitWall) vx = 0;
            g.RidePlatforms(this);
            int tx0 = K.FD(x), tx1 = K.FD(x + w - 1);
            int tyb = K.FD(y + h + 1);
            for (int k = 0; k < 2; k++)
            {
                int tx = k == 0 ? tx0 : tx1;
                if (g.lv.Tile(tx, tyb) == '^' && onGround) g.HurtPlayer();
                for (int ty = K.FD(y); ty <= K.FD(y + h - 1); ty++)
                {
                    if (g.lv.Tile(tx, ty) == '~' && y + h > ty * K.TILE + 6) { g.KillPlayer(); return; }
                }
            }
            for (int ty = K.FD(y); ty <= K.FD(y + h - 1); ty++)
            {
                int[] sides = { K.FD(x - 1), K.FD(x + w) };
                foreach (int tx in sides) if (g.lv.Tile(tx, ty) == '^') g.HurtPlayer();
            }
            if (y > K.ROWS * K.TILE + 8) { g.KillPlayer(); return; }
            anim += Math.Abs(vx) * 0.09 + 0.02;
        }

        void GoalUpdate(LevelPlay g)
        {
            goalT++;
            if (goalT == 1) { vx = 0; x = goalX - w + 3; }
            if (y + h < goalY) { y = Math.Min(goalY - h, y + 2.2); anim = 0; return; }
            if (goalT < 40) return;
            facing = 1; vx = 1.2; vy = Math.Min(5, vy + 0.5);
            TileCollide(g.lv);
            anim += 0.12;
        }

        public Sprite Sprite()
        {
            if (dead) return Assets.Get("kit_dead");
            string f = form == 0 ? "small" : "big";
            if (growT > 0 && (growT / 4) % 2 == 1) f = f == "small" ? "big" : "small";
            string fr;
            if (!onGround && !hasGoal) fr = "jump";
            else if (Math.Abs(vx) < 0.1) fr = "stand";
            else fr = new[] { "walk1", "walk2", "walk3", "walk2" }[((int)anim) % 4];
            if (crouch) fr = "walk2";
            var spr = Assets.Kit(f, fr, form == 2);
            return facing < 0 ? spr.Flipped() : spr;
        }
    }

    // ================================================================ projectiles
    public sealed class Fireball : Body
    {
        public int t;
        public Fireball(double x, double y, int d) : base(x, y, 6, 6) { vx = 3.6 * d; vy = 1; }
        public void Update(LevelPlay g)
        {
            t++;
            vy = Math.Min(5, vy + 0.32);
            TileCollide(g.lv, true);
            if (onGround) vy = -2.8;
            if (hitWall || t > 200 || y > K.ROWS * K.TILE) { alive = false; g.Puff(x, y); }
        }
        public void Draw(Canvas s, int cx, int cy)
        {
            int px = (int)(x - cx), py = (int)(y - cy);
            s.Circle(px + 3, py + 3, 4, Col.Out);
            s.Circle(px + 3, py + 3, 3, (t / 3) % 2 == 0 ? Col.Rgb(255, 230, 120) : Col.Rgb(255, 140, 40));
            s.Set(px + 2, py + 2, Col.White);
        }
    }

    public sealed class EnemyShot : Body
    {
        public int t; double grav;
        public EnemyShot(double x, double y, double vx, double vy, double grav) : base(x, y, 8, 8) { this.vx = vx; this.vy = vy; this.grav = grav; }
        public void Update(LevelPlay g)
        {
            t++; vy += grav; x += vx; y += vy;
            if (t > 300 || y > K.ROWS * K.TILE + 20) alive = false;
        }
        public void Draw(Canvas s, int cx, int cy)
        {
            int px = (int)(x - cx), py = (int)(y - cy);
            s.Circle(px + 4, py + 4, 5, Col.Out);
            s.Circle(px + 4, py + 4, 4, (t / 3) % 2 == 1 ? Col.Rgb(255, 120, 40) : Col.Rgb(255, 220, 90));
        }
    }

    // ================================================================ enemies
    public abstract class Enemy : Body
    {
        public virtual bool Stompable { get { return true; } }
        public virtual bool Fireproof { get { return false; } }
        public virtual int Score { get { return 100; } }
        public int t, dying;
        public bool flipped, active;

        protected Enemy(double x, double y, int w, int h) : base(x, y, w, h) { vx = -0.45; }

        public virtual void KillFlip(LevelPlay g, int d = 1)
        {
            flipped = true; vy = -3.5; vx = 0.8 * d; dying = 1;
            g.AddScore(Score, x, y);
        }

        protected void UpdateDying()
        {
            vy += 0.3; x += vx; y += vy;
            if (y > K.ROWS * K.TILE + 40) alive = false;
        }

        protected void Walk(LevelPlay g, bool ledgeTurn = false)
        {
            vy = Math.Min(5, vy + 0.35);
            double oldVx = vx;
            TileCollide(g.lv);
            if (hitWall) vx = -oldVx;
            else if (ledgeTurn && onGround)
            {
                double ahead = x + (vx > 0 ? w + 1 : -1);
                int ax = K.FD(ahead), ay = K.FD(y + h + 2);
                if (!g.lv.Solid(ax, ay) && !g.lv.Semi(ax, ay)) vx = -vx;
            }
            if (y > K.ROWS * K.TILE + 20) alive = false;
        }

        public abstract void Update(LevelPlay g);
        public virtual void OnStomp(LevelPlay g, Player p) { alive = false; }
        public abstract void Draw(Canvas s, int cx, int cy);

        protected void DrawFeet(Canvas s, Sprite spr, int cx, int cy)
        {
            if (flipped) spr = spr.FlippedV();
            s.Blit(spr, (int)(x - 1 - cx), (int)(y + h - spr.H - cy));
        }
    }

    public sealed class Walker : Enemy
    {
        public int theme, flat;
        public Walker(double x, double y, int theme) : base(x, y, 14, 14) { this.theme = theme; if (theme == 2) vx = -0.6; }
        public override void Update(LevelPlay g)
        {
            t++;
            if (dying != 0) { UpdateDying(); return; }
            if (flat != 0) { flat++; if (flat > 30) alive = false; return; }
            Walk(g);
        }
        public override void OnStomp(LevelPlay g, Player p) { flat = 1; vx = 0; Audio.Sfx("stomp"); }
        public override void Draw(Canvas s, int cx, int cy)
        {
            var spr = flat != 0 ? Assets.Get("walkerflat_" + theme) : Assets.Get("walker_" + theme + "_" + ((t / 10) % 2));
            if (vx > 0) spr = spr.Flipped();
            DrawFeet(s, spr, cx, cy);
        }
    }

    public sealed class Snail : Enemy
    {
        public bool shell; public int kickT, idleT;
        public Snail(double x, double y) : base(x, y, 14, 14) { vx = -0.4; }
        public override void Update(LevelPlay g)
        {
            t++;
            if (dying != 0) { UpdateDying(); return; }
            if (kickT > 0) kickT--;
            if (shell && vx == 0) { idleT++; if (idleT > 420) { shell = false; vx = -0.4; } }
            Walk(g, !shell);
            if (shell && vx != 0)
            {
                foreach (var e in g.enemies)
                {
                    if (e != this && e.alive && e.dying == 0 && Overlaps(e) && !(e is Boss || e is Crusher || e is FireBar || e is Bubble))
                    {
                        e.KillFlip(g, vx > 0 ? 1 : -1);
                        Audio.Sfx("kick");
                    }
                }
            }
        }
        public override void OnStomp(LevelPlay g, Player p)
        {
            Audio.Sfx("stomp");
            if (!shell) { shell = true; vx = 0; idleT = 0; }
            else if (vx != 0) { vx = 0; idleT = 0; }
            else Kick(g, p.x + p.w / 2.0 < x + w / 2.0 ? 1 : -1);
        }
        public void Kick(LevelPlay g, int d)
        {
            vx = 4.0 * d; kickT = 12; Audio.Sfx("kick"); g.AddScore(200, x, y);
        }
        public override void Draw(Canvas s, int cx, int cy)
        {
            var spr = shell ? Assets.Get("shell") : Assets.Get("snail_" + ((t / 12) % 2));
            if (!shell && vx > 0) spr = spr.Flipped();
            DrawFeet(s, spr, cx, cy);
        }
    }

    public sealed class Flyer : Enemy
    {
        public override int Score { get { return 200; } }
        double baseY;
        public Flyer(double x, double y) : base(x, y, 14, 12) { baseY = y; vx = -0.5; }
        public override void Update(LevelPlay g)
        {
            t++;
            if (dying != 0) { UpdateDying(); return; }
            x += vx;
            y = baseY + Math.Sin(t * 0.04) * 28;
            if (x < -32) alive = false;
        }
        public override void OnStomp(LevelPlay g, Player p) { Audio.Sfx("stomp"); KillFlip(g); }
        public override void Draw(Canvas s, int cx, int cy)
        {
            var spr = Assets.Get("flyer_" + ((t / 5) % 2));
            if (vx > 0) spr = spr.Flipped();
            if (flipped) spr = spr.FlippedV();
            s.Blit(spr, (int)(x - 1 - cx), (int)(y - 1 - cy));
        }
    }

    public sealed class Spiky : Enemy
    {
        public override bool Stompable { get { return false; } }
        public override int Score { get { return 200; } }
        public Spiky(double x, double y) : base(x, y, 14, 13) { vx = -0.4; }
        public override void Update(LevelPlay g)
        {
            t++;
            if (dying != 0) { UpdateDying(); return; }
            Walk(g);
        }
        public override void Draw(Canvas s, int cx, int cy)
        {
            var spr = Assets.Get("spiky_" + ((t / 10) % 2));
            if (vx > 0) spr = spr.Flipped();
            DrawFeet(s, spr, cx, cy);
        }
    }

    public sealed class Plant : Enemy
    {
        public override bool Stompable { get { return false; } }
        public override int Score { get { return 200; } }
        public double top, hiddenY;
        public Plant(double px, double py) : base(px + 8 - 6, py + K.TILE, 12, 16)
        {
            top = py + K.TILE - 17; hiddenY = py + K.TILE + 2; y = hiddenY; vx = 0;
        }
        public override void Update(LevelPlay g)
        {
            t++;
            if (dying != 0) { UpdateDying(); return; }
            int cyc = t % 240;
            var p = g.player;
            bool near = Math.Abs((p.x + p.w / 2.0) - (x + w / 2.0)) < 40;
            if (cyc < 30)
            {
                if (y >= hiddenY - 0.5 && near) { t--; return; }
                y = Math.Max(top, y - 0.6);
            }
            else if (cyc < 90) y = top;
            else if (cyc < 120) y = Math.Min(hiddenY, y + 0.6);
            else y = hiddenY;
        }
        public override void Draw(Canvas s, int cx, int cy)
        {
            var spr = Assets.Get("plant_" + ((t / 14) % 2));
            if (flipped) spr = spr.FlippedV();
            int visible = (int)(hiddenY - 2 - y + 1);
            if (visible <= 0 && dying == 0) return;
            int hh = dying != 0 ? spr.H : Math.Max(0, Math.Min(spr.H, visible));
            s.Blit(spr, (int)(x - 1 - cx), (int)(y - cy), 0, 0, spr.W, hh);
        }
    }

    public sealed class Crusher : Enemy
    {
        public override bool Stompable { get { return false; } }
        public override bool Fireproof { get { return true; } }
        double home; int state, wait;
        public Crusher(double px, double py) : base(px - 4, py, 24, 16) { home = py; vx = 0; }
        public override void KillFlip(LevelPlay g, int d = 1) { }
        public override void Update(LevelPlay g)
        {
            t++;
            var p = g.player;
            if (state == 0)
            {
                if (Math.Abs((p.x + p.w / 2.0) - (x + w / 2.0)) < 30 && p.y > y) state = 1;
            }
            else if (state == 1)
            {
                vy = Math.Min(6, vy + 0.5);
                y += vy;
                int ty = K.FD(y + h);
                if (g.lv.Solid(K.FD(x + 4), ty) || g.lv.Solid(K.FD(x + w - 4), ty))
                {
                    y = ty * K.TILE - h; vy = 0; state = 2; wait = 50; g.shake = 8; Audio.Sfx("thud");
                }
            }
            else if (state == 2) { wait--; if (wait <= 0) state = 3; }
            else { y -= 0.8; if (y <= home) { y = home; state = 0; } }
        }
        public override void Draw(Canvas s, int cx, int cy) { s.Blit(Assets.Get("crusher"), (int)(x - cx), (int)(y - cy)); }
    }

    public sealed class FireBar : Enemy
    {
        public override bool Stompable { get { return false; } }
        public override bool Fireproof { get { return true; } }
        double cx0, cy0; int d;
        public double[] parts = new double[0];
        public FireBar(double px, double py, int d) : base(px + 5, py + 5, 6, 6) { cx0 = px + 8; cy0 = py + 8; vx = 0; this.d = d; }
        public override void KillFlip(LevelPlay g, int dd = 1) { }
        public override void Update(LevelPlay g)
        {
            t++;
            double a = t * 0.035 * d;
            parts = new double[12];
            for (int i = 0; i < 6; i++) { parts[i * 2] = cx0 + Math.Cos(a) * i * 7; parts[i * 2 + 1] = cy0 + Math.Sin(a) * i * 7; }
        }
        public bool Touches(Player p)
        {
            for (int i = 0; i < parts.Length / 2; i++)
            {
                double px = parts[i * 2], py = parts[i * 2 + 1];
                if (p.x < px + 3 && p.x + p.w > px - 3 && p.y < py + 3 && p.y + p.h > py - 3) return true;
            }
            return false;
        }
        public override void Draw(Canvas s, int cx, int cy)
        {
            for (int i = 0; i < parts.Length / 2; i++)
            {
                int px = (int)(parts[i * 2] - cx), py = (int)(parts[i * 2 + 1] - cy);
                s.Circle(px, py, 4, Col.Out);
                s.Circle(px, py, 3, (t / 4 + i) % 2 == 1 ? Col.Rgb(255, 200, 80) : Col.Rgb(255, 120, 40));
            }
        }
    }

    public sealed class Bubble : Enemy
    {
        public override bool Stompable { get { return false; } }
        public override bool Fireproof { get { return true; } }
        double baseY;
        public Bubble(double px, double py) : base(px + 3, py + 8, 10, 10)
        {
            baseY = py + 8; vx = 0; t = (((int)px) / 16 * 37) % 120;
        }
        public override void KillFlip(LevelPlay g, int d = 1) { }
        public override void Update(LevelPlay g)
        {
            t++;
            int c = t % 150;
            if (c == 0) vy = -6.4;
            if (c < 100)
            {
                vy += 0.15; y += vy;
                if (y > baseY) { y = baseY; vy = 0; }
            }
            else y = baseY;
        }
        public override void Draw(Canvas s, int cx, int cy)
        {
            if (y >= baseY - 1) return;
            int px = (int)(x - cx + 5), py = (int)(y - cy + 5);
            s.Circle(px, py, 6, Col.Out);
            s.Circle(px, py, 5, Col.Rgb(255, 120, 40));
            s.Circle(px - 1, py - 2, 2, Col.Rgb(255, 220, 100));
            s.Set(px - 2, py, Col.Out); s.Set(px + 2, py, Col.Out);
        }
    }

    public sealed class Boss : Enemy
    {
        public override int Score { get { return 5000; } }
        public int world, hp, maxHp, hurt, fireHits, timer = 60;
        public string mode = "walk";
        bool awake;
        LCG rng;
        public Boss(double px, double py, int world) : base(px, py - 13, 30, 28)
        {
            this.world = world; hp = 3 + world; maxHp = hp; vx = -0.6; rng = new LCG(world * 7 + 1);
        }
        public override void Update(LevelPlay g)
        {
            t++;
            if (dying != 0) { UpdateDying(); return; }
            if (!awake)
            {
                if (g.bossLocked) { awake = true; timer = 90; }
                return;
            }
            var p = g.player;
            vy = Math.Min(6, vy + 0.3);
            if (hurt > 0)
            {
                hurt--; vx = 0; TileCollide(g.lv);
                if (hurt == 0) { mode = "walk"; timer = 70; }
                return;
            }
            timer--;
            double spd = 0.45 + world * 0.12;
            if (mode == "walk")
            {
                vx = p.x > x ? spd : -spd;
                if (timer <= 0)
                {
                    double r = rng.Random();
                    if (r < 0.45) { mode = "jump"; vy = -5.6; }
                    else if (r < 0.75 && world >= 1) { mode = "shoot"; timer = 36; }
                    else if (world >= 2) { mode = "windup"; timer = 36; }
                    else { mode = "jump"; vy = -5.0; }
                    if (mode == "walk") timer = 100;
                }
            }
            else if (mode == "shoot")
            {
                vx = 0;
                if (timer % 18 == 0)
                {
                    int d = p.x > x ? 1 : -1;
                    g.shots.Add(new EnemyShot(x + w / 2.0, y + 8, 1.8 * d, -2.4, 0.12));
                    Audio.Sfx("fire");
                }
                if (timer <= 0) { mode = "walk"; timer = 110 - world * 10; }
            }
            else if (mode == "windup")
            {
                vx = 0;
                if (timer <= 0) { mode = "charge"; timer = 60; vx = p.x > x ? 2.6 : -2.6; }
            }
            else if (mode == "charge")
            {
                if (timer <= 0 || hitWall) { mode = "walk"; timer = 100; vx = 0; }
            }
            bool wasAir = !onGround;
            TileCollide(g.lv);
            if (mode == "jump" && onGround && wasAir)
            {
                g.shake = 10; Audio.Sfx("thud"); mode = "walk"; timer = 110 - world * 8;
            }
            if (hitWall && mode == "walk") vx = -vx;
        }
        public override void OnStomp(LevelPlay g, Player p) { if (hurt > 0) return; Damage(g); }
        public void Damage(LevelPlay g)
        {
            hp--; hurt = 80; Audio.Sfx("bosshit"); g.shake = 6;
            if (hp <= 0) { KillFlip(g); g.BossDefeated(); }
        }
        public void FireHit(LevelPlay g)
        {
            if (hurt > 0) return;
            fireHits++; Audio.Sfx("bump");
            if (fireHits >= 4) { fireHits = 0; Damage(g); }
        }
        public override void Draw(Canvas s, int cx, int cy)
        {
            var spr = Assets.Get("boss_" + world);
            if (vx > 0) spr = spr.Flipped();
            if ((hurt != 0 && (hurt / 3) % 2 == 1) || (mode == "windup" && (timer / 4) % 2 == 1)) spr = spr.White();
            DrawFeet(s, spr, cx, cy);
        }
    }

    // ================================================================ platforms & items
    public sealed class Platform
    {
        public double bx, by, x, y, dx, dy; public int w, h = 6, t; public bool vertical;
        public Platform(double px, double py, int n, bool vertical)
        {
            bx = px; by = py; x = px; y = py; w = n * K.TILE; this.vertical = vertical; t = ((int)px) % 100;
        }
        public void Update()
        {
            t++;
            double ox = x, oy = y;
            if (vertical) y = by + Math.Sin(t * 0.02) * 40;
            else x = bx + Math.Sin(t * 0.018) * 48;
            dx = x - ox; dy = y - oy;
        }
        public void Draw(Canvas s, int cx, int cy, int theme)
        {
            int px = (int)(x - cx), py = (int)(y - cy);
            s.Rect(px, py, w, 7, Col.Out);
            int[] cs = { Col.Rgb(230, 180, 90), Col.Rgb(230, 200, 130), Col.Rgb(170, 210, 250), Col.Rgb(160, 120, 130) };
            s.Rect(px + 1, py + 1, w - 2, 4, cs[theme]);
            s.Line(px + 1, py + 1, px + w - 2, py + 1, Col.White);
            for (int i = px + 6; i < px + w - 2; i += 10) s.Set(i, py + 3, Col.Out);
        }
    }

    public sealed class Item : Body
    {
        public string kind; public int rise = 16, t;
        public Item(string kind, double x, double y) : base(x, y, 14, 14)
        {
            this.kind = kind;
            vx = (kind == "berry" || kind == "leaf") ? 1.0 : (kind == "star" ? 1.4 : 0);
        }
        public void Update(LevelPlay g)
        {
            t++;
            if (rise > 0) { y -= 1; rise--; return; }
            if (kind == "flower") return;
            vy = Math.Min(5, vy + (kind == "star" ? 0.25 : 0.35));
            double old = vx;
            TileCollide(g.lv);
            if (hitWall) vx = -old;
            if (kind == "star" && onGround) vy = -4.5;
            if (y > K.ROWS * K.TILE) alive = false;
        }
        public void Draw(Canvas s, int cx, int cy)
        {
            var spr = Assets.Item(kind);
            if (kind == "star" && (t / 4) % 2 == 1 && (t / 8) % 3 == 0) spr = spr.White();
            s.Blit(spr, (int)(x - 1 - cx), (int)(y - cy));
        }
    }

    public sealed class Particle
    {
        public double x, y, vx, vy; public string kind, data; public int life;
        public Particle(double x, double y, double vx, double vy, string kind, int life = 40, string data = null)
        { this.x = x; this.y = y; this.vx = vx; this.vy = vy; this.kind = kind; this.life = life; this.data = data; }
        public void Update()
        {
            x += vx; y += vy;
            if (kind == "debris" || kind == "gem") vy += 0.3;
            else if (kind == "score") vy = -0.6;
            life--;
        }
    }

    // ================================================================ level map
    public sealed class LevelMap
    {
        public char[][] grid; public int width;
        public Dictionary<long, int> bump = new Dictionary<long, int>();
        const string SOLID = "#BX?PLSUu^";
        public LevelMap(string[] rows, int width)
        {
            grid = new char[rows.Length][];
            for (int i = 0; i < rows.Length; i++) grid[i] = rows[i].ToCharArray();
            this.width = width;
        }
        public char Tile(int tx, int ty)
        {
            if (tx < 0 || tx >= width) return tx < 0 ? 'X' : '.';
            if (ty < 0 || ty >= K.ROWS) return '.';
            return grid[ty][tx];
        }
        public bool Solid(int tx, int ty) { return SOLID.IndexOf(Tile(tx, ty)) >= 0; }
        public bool Semi(int tx, int ty) { return Tile(tx, ty) == '='; }
        public void Set(int tx, int ty, char c) { if (tx >= 0 && tx < width && ty >= 0 && ty < K.ROWS) grid[ty][tx] = c; }
        public static long Key(int tx, int ty) { return ((long)tx << 16) | (uint)ty; }
    }
}
