"""Test bot: plays levels with look-ahead planning and records the winning key presses.
Usage: python3 tools/playtest_bot.py 1-1 1-2 ...   (needs: pip install pygame-ce)"""
"""Lookahead planning bot: plays a level like a careful human, to prove it can be beaten."""
import os, sys, copy, time, math
os.environ["SDL_VIDEODRIVER"]="dummy"; os.environ["SDL_AUDIODRIVER"]="dummy"; os.environ["HOME"]="/tmp/kqplan"
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0,os.path.join(ROOT,"linux"))
import random
import pygame
pygame.init(); pygame.display.set_mode((10,10))
from kq import audio
audio._ok=False
from kq.app import Session
from kq.game import LevelPlay, TILE
KEYS=("left","right","up","down","jump","run","ok","back","pause")
def mk(left=False,right=False,jump=False,pj=False,run=False):
    d={k:False for k in KEYS}; d.update(left=left,right=right,jump=jump,run=run)
    for k in KEYS: d["p_"+k]=False
    d["p_jump"]=pj; d["p_run"]=run and False
    return d
H=44
def macro(i,f):
    # returns input for frame f of macro i
    if i==0: return mk(right=True,run=True)
    if i==1: return mk(right=True,run=True,jump=f<30,pj=f==0)
    if i==2: return mk(right=True,run=True,jump=f<4,pj=f==0)
    if i==3: return mk()
    if i==4: return mk(left=True)
    if i==5: return mk(right=True,run=True,jump=8<=f<38,pj=f==8)
    if i==6: return mk(right=True,run=True,jump=16<=f<46,pj=f==16)
    if i==7: return mk(right=f>=14,jump=f<30,pj=f==0)
    if i==8: return mk(left=True,jump=f<30,pj=f==0)
    if i==9: return mk(right=True,jump=f<30,pj=f==0)
    if i==10: return mk(right=f<12, run=True)
NM=11
def clone(lp):
    memo={id(lp.tiles):lp.tiles, id(lp.bg):lp.bg}
    return copy.deepcopy(lp,memo)
def score(lp,res):
    p=lp.player
    if res=="clear" or lp.done=="goal": return 1e9
    if p.dead or res=="dead": return -1e9
    s=p.x
    if lp.boss_locked and lp.boss:
        b=lp.boss
        s+= (b.max_hp-max(0,b.hp))*2000
        if lp.orb: s+=10000-3*abs(lp.orb[0]-p.x)
        else:
            s-= abs((p.x+p.w/2)-(b.x+b.w/2))*0.5  # stay near to stomp
    s+= p.form*150 - (300 if p.inv>0 else 0)
    if not p.on_ground:
        lv=lp.lv
        safe=False
        for cx in (int(p.x//16), int((p.x+p.w)//16)):
            for ty in range(int((p.y+p.h)//16), 14):
                t=lv.tile(cx,ty)
                if t=="~": break
                if lv.solid(cx,ty) or lv.semi(cx,ty): safe=True; break
        if not safe and not any(pl.x-8<p.x<pl.x+pl.w+8 and pl.y>p.y for pl in lp.platforms):
            c=clone(lp); landed=False
            for f in range(50):
                r=c.update(mk(right=True,run=True,jump=True))
                if r=="clear" or c.done=="goal": landed=True; break
                if c.player.dead: break
                if c.player.on_ground: landed=True; break
            if not landed: s-=5000
    return s
def sim(c,i,n,start=0):
    res=None
    for f in range(start,start+n):
        res=c.update(macro(i,f))
        if res or c.player.dead: break
    return res
A=16; B=36
def plan(lp):
    best=None
    for i in range(NM):
        c=clone(lp); r=sim(c,i,A)
        if r=="clear" or c.done=="goal": return i
        if c.player.dead: 
            sc=score(c,r)
            if best is None or sc>best[0]: best=(sc,i)
            continue
        for j in range(NM):
            d=clone(c); r2=sim(d,j,B)
            sc=score(d,r2)
            if best is None or sc>best[0]: best=(sc,i)
    return best[1]
def run_level(w,n,form=0,maxframes=9000,verbose=False):
    random.seed(1)
    ss=Session(); ss.form=form
    lp=LevelPlay(ss,w,n)
    frame=0; commit=8; best_x=0; stall=0
    rec=[]
    while frame<maxframes:
        i=plan(lp)
        rec.append(i)
        res=None
        for f in range(commit):
            res=lp.update(macro(i,f)); frame+=1
            if res: break
        if res=="clear":
            import json
            json.dump({"world":w,"num":n,"commit":commit,"macros":rec,"frames":frame,"score":lp.s.score},open(os.path.join(ROOT,"tools","recordings",f"{w+1}-{n+1}.json"),"w"))
            return ("CLEAR",frame)
        if lp.player.dead or res=="dead":
            return ("DIED",frame,int(lp.player.x//TILE),lp.lv.width)
        if lp.player.x>best_x+2: best_x=lp.player.x; stall=0
        else: stall+=commit
        if stall>2400 and not lp.boss_locked: return ("STUCK",frame,int(lp.player.x//TILE),lp.lv.width)
    return ("TIMEOUT",frame,int(lp.player.x//TILE),lp.lv.width)
if __name__=="__main__":
    lv=[tuple(map(int,a.split("-"))) for a in sys.argv[1:]]
    for (w,n) in lv:
        t=time.time()
        r=run_level(w-1,n-1)
        print(f"{w}-{n}",r,"%.0fs"%(time.time()-t),flush=True)
