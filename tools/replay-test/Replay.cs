using System;
using System.IO;
using System.Text.Json;
using KitQuest;

static class Replay
{
    static Inp Mk(bool left = false, bool right = false, bool jump = false, bool pj = false, bool run = false)
    {
        return new Inp { left = left, right = right, jump = jump, run = run, p_jump = pj };
    }
    static Inp Macro(int i, int f)
    {
        switch (i)
        {
            case 0: return Mk(right: true, run: true);
            case 1: return Mk(right: true, run: true, jump: f < 30, pj: f == 0);
            case 2: return Mk(right: true, run: true, jump: f < 4, pj: f == 0);
            case 3: return Mk();
            case 4: return Mk(left: true);
            case 5: return Mk(right: true, run: true, jump: 8 <= f && f < 38, pj: f == 8);
            case 6: return Mk(right: true, run: true, jump: 16 <= f && f < 46, pj: f == 16);
            case 7: return Mk(right: f >= 14, jump: f < 30, pj: f == 0);
            case 8: return Mk(left: true, jump: f < 30, pj: f == 0);
            case 9: return Mk(right: true, jump: f < 30, pj: f == 0);
            default: return Mk(right: f < 12, run: true);
        }
    }
    static int Main()
    {
        Audio.Enabled = false;
        var canvas = new Canvas(K.W, K.H);
        int ok = 0, total = 0;
        foreach (var file in Directory.GetFiles(Path.Combine(AppContext.BaseDirectory, "../../../../recordings"), "*.json"))
        {
            var doc = JsonDocument.Parse(File.ReadAllText(file)).RootElement;
            int w = doc.GetProperty("world").GetInt32(), n = doc.GetProperty("num").GetInt32();
            int commit = doc.GetProperty("commit").GetInt32();
            int pyScore = doc.GetProperty("score").GetInt32();
            var lp = new LevelPlay(new Session(), w, n);
            string res = null; int frame = 0;
            foreach (var m in doc.GetProperty("macros").EnumerateArray())
            {
                int i = m.GetInt32();
                for (int f = 0; f < commit; f++)
                {
                    res = lp.Update(Macro(i, f)); frame++;
                    if (frame % 200 == 0) lp.Draw(canvas);
                    if (res != null) break;
                }
                if (res != null) break;
            }
            bool pass = res == "clear"; total++;
            if (pass) ok++;
            Console.WriteLine($"{w + 1}-{n + 1}: {(pass ? "CLEAR" : "FAIL (" + (res ?? "unfinished") + ")")} frames={frame} score={lp.s.score} python_score={pyScore} x={(int)(lp.player.x / 16)} dead={lp.player.dead}");
        }
        Console.WriteLine($"{ok} levels cleared by replay");
        // menus smoke test
        var app = new GameApp();
        var inp = new Inp();
        for (int f = 0; f < 600; f++) { inp.p_ok = f % 90 == 0; inp.ok = inp.p_ok; app.Step(inp, canvas); }
        Console.WriteLine("menus ok: " + app.scene.GetType().Name);
        return ok == total && total > 0 ? 0 : 1;
    }
}
