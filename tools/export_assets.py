"""Regenerates windows/assets/*.png (2x high-detail art) and windows/src/LevelData.cs from the Python version.
Run after changing linux/kq/levels.py, sprites.py or tools/hd_art.py:  python3 tools/export_assets.py"""
import os, sys, json
os.environ["SDL_VIDEODRIVER"]="dummy"; os.environ["SDL_AUDIODRIVER"]="dummy"
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0,os.path.join(ROOT,"linux")); sys.path.insert(0,os.path.join(ROOT,"tools"))
import pygame
pygame.init(); pygame.display.set_mode((10,10))
from kq import sprites as S, gfx
from kq.levels import build_level
import hd_art as HD
A=os.path.join(ROOT,"windows","assets")+os.sep
for f in os.listdir(A):
    if f.endswith(".png"): os.remove(A+f)
def save(surf,name):
    pygame.image.save(surf, A+name+".png")
def sprite(surf,name):
    save(HD.hd_sprite(surf),name)
for form in ("small","big"):
    for fr in ("stand","walk1","walk2","walk3","jump"):
        for fire in (0,1):
            sprite(S.kit(form,fr,bool(fire)),f"kit_{form}_{fr}_{fire}")
sprite(S.kit_dead(),"kit_dead")
import hd_dog
for name,surf in hd_dog.all_frames().items(): save(surf,name)   # the hero is drawn natively at 2x
for t in range(4):
    for f in range(2): sprite(S.walker(t,f),f"walker_{t}_{f}")
    sprite(S.walker_flat(t),f"walkerflat_{t}")
for f in range(2):
    sprite(S.snail(f),f"snail_{f}"); sprite(S.flyer(f),f"flyer_{f}"); sprite(S.spiky(f),f"spiky_{f}"); sprite(S.plant(f),f"plant_{f}")
sprite(S.shell(),"shell")
for k in ("berry","flower","star","leaf"): sprite(S.item(k),f"item_{k}")
for i in range(4): sprite(S.gem(i),f"gem_{i}")
for w in range(4): sprite(S.boss(w),f"boss_{w}")
sprite(S.crusher(),"crusher")
tile_names=None
for th in range(4):
    for castle in (0,1):
        T=HD.make_tiles(th,castle,gfx.THEMES,gfx.CASTLE)
        tile_names=sorted(T.keys())
        for k,v in T.items(): save(v,f"tile_{th}_{castle}_{k}")
bginfo={}
for th in range(4):
    sky,layers=HD.backgrounds(th,False,gfx.THEMES)
    save(sky,f"bg_{th}_sky")
    bginfo[th]=[f for (_,f,_) in gfx.Background(th,False).layers]
    assert len(layers)==len(bginfo[th])
    for i,surf in enumerate(layers): save(surf,f"bg_{th}_l{i}")
_,layers=HD.backgrounds(0,True,gfx.THEMES)
for i,surf in enumerate(layers): save(surf,f"bg_c_l{i}")
bginfo["c"]=[f for (_,f,_) in gfx.Background(0,True).layers]
fonts={}
for size in (11,13,16,28,30,32,34,36,40,48,56):
    sheet,widths,h=HD.font_sheet(size)
    save(sheet,f"font_{size}")
    fonts[size]=(widths,h)
# level data
out=[]
out.append("// Generated from the Python version: the exact level layouts the test bot beat.")
out.append("namespace KitQuest {")
out.append("public static class LevelData {")
out.append("  public static readonly string[][] Grids = new string[][] {")
spawn_lines=[]
meta=[]
for w in range(4):
    for n in range(4):
        d=build_level(w,n)
        rows=["".join(r) for r in d["grid"]]
        out.append("    new string[] {"+",".join('"%s"'%r for r in rows)+"},")
        spawn_lines.append('    "'+";".join(f"{c},{x},{y}" for (c,x,y) in d["spawns"])+'",')
        meta.append(f"    new int[] {{{d['width']},{1 if d['castle'] else 0},{d['time']}}},")
out.append("  };")
out.append("  public static readonly string[] Spawns = new string[] {"); out+=spawn_lines; out.append("  };")
out.append("  public static readonly int[][] Meta = new int[][] {"); out+=meta; out.append("  };")
out.append("  public static readonly double[][] BgFactors = new double[][] {")
for th in range(4): out.append("    new double[] {"+",".join(repr(x) for x in bginfo[th])+"},")
out.append("    new double[] {"+",".join(repr(x) for x in bginfo["c"])+"},")
out.append("  };")
for size,(widths,h) in fonts.items():
    out.append(f"  public static readonly int[] FontW{size} = new int[] {{{','.join(map(str,widths))}}};")
    out.append(f"  public const int FontH{size} = {h};")
out.append("  public static readonly int[] FontSizes = new int[] {"+",".join(str(k) for k in fonts)+"};")
out.append("  public static int[] FontW(int s) { switch (s) { "+" ".join(f"case {k}: return FontW{k};" for k in fonts)+" default: return FontW16; } }")
out.append("  public static int FontH(int s) { switch (s) { "+" ".join(f"case {k}: return FontH{k};" for k in fonts)+" default: return FontH16; } }")
out.append("  public static readonly string[] TileNames = new string[] {"+",".join('"%s"'%t for t in tile_names)+"};")
out.append("}}")
open(os.path.join(ROOT,"windows","src","LevelData.cs"),"w").write("\n".join(out))
print(len(os.listdir(A)),"assets", tile_names)
