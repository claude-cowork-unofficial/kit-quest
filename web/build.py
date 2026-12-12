"""Builds web/WoofQuest.html: one self-contained file with the game, level data and all art inlined."""
import base64, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
src = open(os.path.join(ROOT, "windows", "src", "LevelData.cs")).read()


def block(name):
    m = re.search(name + r"\s*=\s*new[^{]*\{(.*?)\n  \};", src, re.S)
    return m.group(1)


grids = [re.findall(r'"([^"]*)"', g) for g in re.findall(r"new string\[\] \{(.*?)\}", block("Grids"), re.S)]
spawns = [[[p.split(",")[0], int(p.split(",")[1]), int(p.split(",")[2])] for p in s.split(";") if p]
          for s in re.findall(r'"([^"]*)"', block("Spawns"))]
meta = [[int(v) for v in r.split(",")] for r in re.findall(r"\{([\d,]+)\}", block("Meta"))]
bgf = [[float(v) for v in r.split(",")] for r in re.findall(r"\{([\d.,]+)\}", block("BgFactors"))]
SIZES = [int(x) for x in re.findall(r"FontW(\d+) =", src)]
fontW = {f: [int(v) for v in re.search(r"FontW%d = new int\[\] \{([\d,]+)\}" % f, src).group(1).split(",")] for f in SIZES}
fontH = {f: int(re.search(r"FontH%d = (\d+)" % f, src).group(1)) for f in SIZES}
assert len(grids) == 16 and len(spawns) == 16 and len(meta) == 16 and len(bgf) == 5, (len(grids), len(spawns), len(meta), len(bgf))
level = {"grids": grids, "spawns": spawns, "meta": meta, "bgFactors": bgf, "fontW": fontW, "fontH": fontH}

if "--data-only" in sys.argv:
    json.dump(level, open(os.path.join(WEB, "leveldata.json"), "w"))
    sys.exit(0)

adir = os.path.join(ROOT, "windows", "assets")
assets = {f[:-4]: base64.b64encode(open(os.path.join(adir, f), "rb").read()).decode() for f in sorted(os.listdir(adir)) if f.endswith(".png")}
data = "const KQ_DATA = " + json.dumps({"level": level, "assets": assets}, separators=(",", ":")) + ";"
html = open(os.path.join(WEB, "shell.html")).read()
html = html.replace("/*DATA*/", data, 1)
html = html.replace("/*GAME*/", open(os.path.join(WEB, "game.js")).read(), 1)
html = html.replace("/*AUDIO*/", open(os.path.join(WEB, "audio.js")).read(), 1)
for name, extra, title in (("WoofQuest.html", "", "Woof Quest"),
                           ("invincible.html", "const KQ_INVINCIBLE = true;", "Woof Quest - Invincible"),
                           (os.path.join("..", "android", "app", "assets", "index.html"),
                            "const KQ_TOUCH = true; const KQ_MODE_SELECT = true;", "Woof Quest")):
    page = html.replace("<title>Woof Quest</title>", "<title>%s</title>" % title, 1)
    if "KQ_TOUCH" in extra:
        page = page.replace('content="width=device-width, initial-scale=1"', 'content="width=device-width, initial-scale=1, viewport-fit=cover, user-scalable=no"', 1)
    if "KQ_INVINCIBLE" in extra:
        page = page.replace("Woof Quest is a side-scrolling", "Woof Quest Invincible is an easy-mode copy of a side-scrolling", 1).replace("castle bosses.", "castle bosses, but nothing can hurt Woof and he cannot fall into pits.", 1)
    page = page.replace("/*INV*/", extra, 1)
    assert extra in page and "/*INV*/" not in page, name   # each page must carry its own settings
    out = os.path.normpath(os.path.join(WEB, name))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w").write(page)
    print("wrote", out, len(page) // 1024, "KB,", len(assets), "assets")
