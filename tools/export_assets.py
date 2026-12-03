"""Regenerates windows/assets/*.png and windows/src/LevelData.cs from the Python version.
Run after changing linux/kq/levels.py, sprites.py or gfx.py:  python3 tools/export_assets.py"""
import os, sys, json
os.environ["SDL_VIDEODRIVER"]="dummy"; os.environ["SDL_AUDIODRIVER"]="dummy"
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0,os.path.join(ROOT,"linux"))
import pygame
pygame.init(); pygame.display.set_mode((10,10))
from kq import sprites as S, gfx
from kq.levels import build_level
A=os.path.join(ROOT,"windows","assets")+os.sep
def save(surf,name):
    pygame.image.save(surf, A+name+".png")
for form in ("small","big"):
    for fr in ("stand","walk1","walk2","walk3","jump"):
        for fire in (0,1):
            save(S.kit(form,fr,bool(fire)),f"kit_{form}_{fr}_{fire}")
save(S.kit_dead(),"kit_dead")
for t in range(4):
    for f in range(2): save(S.walker(t,f),f"walker_{t}_{f}")
    save(S.walker_flat(t),f"walkerflat_{t}")
for f in range(2):
    save(S.snail(f),f"snail_{f}"); save(S.flyer(f),f"flyer_{f}"); save(S.spiky(f),f"spiky_{f}"); save(S.plant(f),f"plant_{f}")
save(S.shell(),"shell")
for k in ("berry","flower","star","leaf"): save(S.item(k),f"item_{k}")
for i in range(4): save(S.gem(i),f"gem_{i}")
for w in range(4): save(S.boss(w),f"boss_{w}")
save(S.crusher(),"crusher")
tile_names=None
for th in range(4):
    for castle in (0,1):
        T=gfx.make_tiles(th,bool(castle))
        tile_names=sorted(T.keys())
        for k,v in T.items(): save(v,f"tile_{th}_{castle}_{k}")
bginfo={}
for th in range(4):
    bg=gfx.Background(th,False)
    save(bg.sky,f"bg_{th}_sky")
    bginfo[th]=[]
    for i,(surf,fct,y) in enumerate(bg.layers):
        save(surf,f"bg_{th}_l{i}"); bginfo[th].append(fct)
bg=gfx.Background(0,True)
for i,(surf,fct,y) in enumerate(bg.layers):
    save(surf,f"bg_c_l{i}"); bginfo["c"]=[fct]
# fonts
fonts={}
for size in (11,13,16):
    f=pygame.font.Font(None,size)
    widths=[]; imgs=[]
    for c in range(32,127):
        img=f.render(chr(c),False,(255,255,255)); imgs.append(img); widths.append(img.get_width())
    h=max(i.get_height() for i in imgs)
    sheet=pygame.Surface((sum(widths),h),pygame.SRCALPHA)
    x=0
    for img in imgs: sheet.blit(img,(x,0)); x+=img.get_width()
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
out.append("  public static readonly string[] TileNames = new string[] {"+",".join('"%s"'%t for t in tile_names)+"};")
out.append("}}")
open(os.path.join(ROOT,"windows","src","LevelData.cs"),"w").write("\n".join(out))
print(len(os.listdir(A)),"assets", tile_names)
