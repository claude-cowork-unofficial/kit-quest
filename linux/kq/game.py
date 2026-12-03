"""Level play: the hero, enemies, items, bosses, camera and HUD."""
import math
import random

import pygame

from . import audio, ui
from . import sprites as S
from .config import W, H, TILE, ROWS, WORLD_NAMES
from .gfx import make_tiles, Background
from .levels import build_level

SOLID = set("#BX?PLSUu^")
LUCKY = set("?PLS")


class Rect:
    __slots__ = ("x", "y", "w", "h")


def overlap(a, b):
    return a.x < b.x + b.w and a.x + a.w > b.x and a.y < b.y + b.h and a.y + a.h > b.y


class LCG:
    """Tiny deterministic random generator (same results in every port)."""

    def __init__(self, seed):
        self.s = seed & 0x7FFFFFFF

    def random(self):
        self.s = (self.s * 1103515245 + 12345) & 0x7FFFFFFF
        return self.s / 2147483648.0


# =============================================================== base body
class Body:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = float(x), float(y), w, h
        self.vx = self.vy = 0.0
        self.on_ground = False
        self.alive = True
        self.hit_wall = False
        self.ground_plat = None

    def tile_collide(self, lv, semis=True):
        """Move by velocity with tile collisions."""
        self.hit_wall = False
        # horizontal
        self.x += self.vx
        x0 = int(self.x // TILE)
        x1 = int((self.x + self.w - 0.01) // TILE)
        y0 = int(self.y // TILE)
        y1 = int((self.y + self.h - 0.01) // TILE)
        for ty in range(y0, y1 + 1):
            for tx in (x0, x1):
                if lv.solid(tx, ty):
                    if self.vx > 0 and tx == x1:
                        self.x = tx * TILE - self.w
                        self.hit_wall = True
                    elif self.vx < 0 and tx == x0:
                        self.x = (tx + 1) * TILE
                        self.hit_wall = True
        if self.x < 0:
            self.x = 0
            self.hit_wall = True
        # vertical
        prev_bottom = self.y + self.h
        self.y += self.vy
        self.on_ground = False
        x0 = int((self.x + 1) // TILE)
        x1 = int((self.x + self.w - 1.01) // TILE)
        bumped = None
        if self.vy > 0:
            ty = int((self.y + self.h - 0.01) // TILE)
            for tx in range(x0, x1 + 1):
                hit = lv.solid(tx, ty) or (semis and lv.semi(tx, ty) and prev_bottom <= ty * TILE + 0.5)
                if hit:
                    self.y = ty * TILE - self.h
                    self.vy = 0
                    self.on_ground = True
                    break
        elif self.vy < 0:
            ty = int(self.y // TILE)
            best = None
            for tx in range(x0, x1 + 1):
                if lv.solid(tx, ty):
                    cx = self.x + self.w / 2
                    d = abs((tx + 0.5) * TILE - cx)
                    if best is None or d < best[0]:
                        best = (d, tx)
            if best:
                self.y = (ty + 1) * TILE
                self.vy = 0.5
                bumped = (best[1], ty)
        return bumped

    def rect(self):
        r = Rect()
        r.x, r.y, r.w, r.h = self.x, self.y, self.w, self.h
        return r


# =============================================================== player
class Player(Body):
    def __init__(self, x, y, form):
        super().__init__(x, y, 10, 14 if form == 0 else 22)
        self.form = form
        self.facing = 1
        self.inv = 0
        self.star = 0
        self.coyote = 0
        self.jump_buf = 0
        self.jumping = False
        self.anim = 0.0
        self.dead = False
        self.dead_t = 0
        self.crouch = False
        self.grow_t = 0
        self.fire_cd = 0
        self.skid = False
        self.goal = None
        self.goal_t = 0
        self.throw_t = 0
        self.combo = 0

    def set_form(self, form):
        old_h = self.h
        self.form = form
        self.h = 14 if form == 0 else 22
        self.y += old_h - self.h

    def update(self, g, inp):
        if self.dead:
            self.dead_t += 1
            if self.dead_t > 30:
                self.vy = min(5, self.vy + 0.25)
                self.y += self.vy
            return
        if self.goal is not None:
            self.goal_update(g)
            return
        if self.grow_t > 0:
            self.grow_t -= 1
            return
        if self.inv > 0:
            self.inv -= 1
        if self.star > 0:
            self.star -= 1
            if self.star == 0:
                audio.play_music(g.music)
        if self.fire_cd > 0:
            self.fire_cd -= 1
        if self.throw_t > 0:
            self.throw_t -= 1
        left, right = inp["left"], inp["right"]
        run = inp["run"]
        ice = g.world == 2 and not g.castle
        self.crouch = inp["down"] and self.form > 0 and self.on_ground
        mx = (1 if right else 0) - (1 if left else 0)
        if self.crouch:
            mx = 0
        maxv = 2.8 if run else 2.0
        acc = (0.11 if run else 0.09) if self.on_ground else 0.08
        fric = 0.035 if ice else 0.11
        if ice:
            acc *= 0.55
        self.skid = False
        if mx:
            if self.vx * mx < 0 and self.on_ground:
                self.vx += mx * (0.09 if ice else 0.2)
                self.skid = True
            else:
                if abs(self.vx) < maxv or self.vx * mx < 0:
                    self.vx += mx * acc
                elif self.on_ground:
                    self.vx -= math.copysign(min(abs(self.vx) - maxv, 0.05), self.vx)
            self.facing = mx
        elif self.on_ground:
            if abs(self.vx) <= fric:
                self.vx = 0
            else:
                self.vx -= math.copysign(fric, self.vx)
        # jumping
        if inp["p_jump"]:
            self.jump_buf = 8
        elif self.jump_buf > 0:
            self.jump_buf -= 1
        if self.on_ground:
            self.coyote = 8
            self.combo = 0
        elif self.coyote > 0:
            self.coyote -= 1
        if self.jump_buf and self.coyote:
            self.vy = -(5.1 + abs(self.vx) * 0.32)
            self.jumping = True
            self.jump_buf = 0
            self.coyote = 0
            audio.sfx("jump" if self.form == 0 else "bigjump")
        grav = 0.20 if (inp["jump"] and self.vy < 0 and self.jumping) else 0.55
        if self.vy >= 0:
            self.jumping = False
        self.vy = min(5.5, self.vy + grav)
        # fire
        if inp["p_run"] and self.form == 2 and self.fire_cd == 0:
            if sum(1 for f in g.fireballs if f.alive) < 2:
                g.fireballs.append(Fireball(self.x + (self.w if self.facing > 0 else -6), self.y + 6, self.facing))
                self.fire_cd = 8
                self.throw_t = 8
                audio.sfx("fire")
        # move with tiles
        if self.ground_plat is not None:
            self.x += self.ground_plat.dx
        bumped = self.tile_collide(g.lv)
        if bumped:
            g.bump_tile(*bumped, self)
            self.jumping = False
        if self.hit_wall:
            self.vx = 0
        g.ride_platforms(self)
        # spikes and lava
        tx0, tx1 = int(self.x // TILE), int((self.x + self.w - 1) // TILE)
        tyb = int((self.y + self.h + 1) // TILE)
        for tx in (tx0, tx1):
            if g.lv.tile(tx, tyb) == "^" and self.on_ground:
                g.hurt_player()
            for ty in range(int(self.y // TILE), int((self.y + self.h - 1) // TILE) + 1):
                if g.lv.tile(tx, ty) == "~" and self.y + self.h > ty * TILE + 6:
                    g.kill_player()
                    return
        # side spikes
        for ty in range(int(self.y // TILE), int((self.y + self.h - 1) // TILE) + 1):
            for tx in (int((self.x - 1) // TILE), int((self.x + self.w) // TILE)):
                if g.lv.tile(tx, ty) == "^":
                    g.hurt_player()
        if self.y > ROWS * TILE + 8:
            g.kill_player()
            return
        self.anim += abs(self.vx) * 0.09 + 0.02

    def goal_update(self, g):
        self.goal_t += 1
        gx, gy = self.goal
        if self.goal_t == 1:
            self.vx = 0
            self.x = gx - self.w + 3
        if self.y + self.h < gy:
            self.y = min(gy - self.h, self.y + 2.2)
            self.anim = 0
            return
        if self.goal_t < 40:
            return
        self.facing = 1
        self.vx = 1.2
        self.vy = min(5, self.vy + 0.5)
        self.tile_collide(g.lv)
        self.anim += 0.12

    def sprite(self):
        if self.dead:
            return S.kit_dead()
        form = "small" if self.form == 0 else "big"
        if self.grow_t > 0 and (self.grow_t // 4) % 2:
            form = "big" if form == "small" else "small"
        if not self.on_ground and self.goal is None:
            fr = "jump"
        elif abs(self.vx) < 0.1:
            fr = "stand"
        else:
            fr = ["walk1", "walk2", "walk3", "walk2"][int(self.anim) % 4]
        if self.crouch:
            fr = "walk2"
        spr = S.kit(form, fr, self.form == 2)
        if self.facing < 0:
            spr = S.flipped(spr)
        return spr


# =============================================================== projectiles
class Fireball(Body):
    def __init__(self, x, y, d):
        super().__init__(x, y, 6, 6)
        self.vx = 3.6 * d
        self.vy = 1
        self.t = 0

    def update(self, g):
        self.t += 1
        self.vy = min(5, self.vy + 0.32)
        self.tile_collide(g.lv, semis=True)
        if self.on_ground:
            self.vy = -2.8
        if self.hit_wall or self.t > 200 or self.y > ROWS * TILE:
            self.alive = False
            g.puff(self.x, self.y)

    def draw(self, s, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy)
        c = [(255, 230, 120), (255, 140, 40)][(self.t // 3) % 2]
        pygame.draw.circle(s, S.OUT, (x + 3, y + 3), 4)
        pygame.draw.circle(s, c, (x + 3, y + 3), 3)
        s.set_at((x + 2, y + 2), (255, 255, 255))


class EnemyShot(Body):
    def __init__(self, x, y, vx, vy, grav=0.0):
        super().__init__(x, y, 8, 8)
        self.vx, self.vy, self.grav = vx, vy, grav
        self.t = 0

    def update(self, g):
        self.t += 1
        self.vy += self.grav
        self.x += self.vx
        self.y += self.vy
        if self.t > 300 or self.y > ROWS * TILE + 20:
            self.alive = False

    def draw(self, s, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy)
        pygame.draw.circle(s, S.OUT, (x + 4, y + 4), 5)
        pygame.draw.circle(s, (255, 120, 40) if (self.t // 3) % 2 else (255, 220, 90), (x + 4, y + 4), 4)


# =============================================================== enemies
class Enemy(Body):
    stompable = True
    fireproof = False
    score = 100

    def __init__(self, x, y, w, h):
        super().__init__(x, y, w, h)
        self.vx = -0.45
        self.t = 0
        self.dying = 0
        self.flipped = False
        self.active = False

    def kill_flip(self, g, d=1):
        self.flipped = True
        self.vy = -3.5
        self.vx = 0.8 * d
        self.dying = 1
        g.add_score(self.score, self.x, self.y)

    def update_dying(self, g):
        self.vy += 0.3
        self.x += self.vx
        self.y += self.vy
        if self.y > ROWS * TILE + 40:
            self.alive = False

    def walk(self, g, ledge_turn=False):
        self.vy = min(5, self.vy + 0.35)
        old_vx = self.vx
        self.tile_collide(g.lv)
        if self.hit_wall:
            self.vx = -old_vx
        elif ledge_turn and self.on_ground:
            ahead = self.x + (self.w + 1 if self.vx > 0 else -1)
            if not g.lv.solid(int(ahead // TILE), int((self.y + self.h + 2) // TILE)) and \
                    not g.lv.semi(int(ahead // TILE), int((self.y + self.h + 2) // TILE)):
                self.vx = -self.vx
        if self.y > ROWS * TILE + 20:
            self.alive = False

    def on_stomp(self, g, p):
        self.alive = False

    def draw(self, s, cx, cy):
        pass


class Walker(Enemy):
    def __init__(self, x, y, theme):
        super().__init__(x, y, 14, 14)
        self.theme = theme
        self.flat = 0
        if theme == 2:
            self.vx = -0.6

    def update(self, g):
        self.t += 1
        if self.dying:
            return self.update_dying(g)
        if self.flat:
            self.flat += 1
            if self.flat > 30:
                self.alive = False
            return
        self.walk(g)

    def on_stomp(self, g, p):
        self.flat = 1
        self.vx = 0
        audio.sfx("stomp")

    def draw(self, s, cx, cy):
        if self.flat:
            spr = S.walker_flat(self.theme)
        else:
            spr = S.walker(self.theme, (self.t // 10) % 2)
        if self.flipped:
            spr = pygame.transform.flip(spr, False, True)
        s.blit(spr, (int(self.x - 1 - cx), int(self.y + self.h - spr.get_height() - cy)))


class Snail(Enemy):
    score = 100

    def __init__(self, x, y):
        super().__init__(x, y, 14, 14)
        self.vx = -0.4
        self.shell = False
        self.kick_t = 0
        self.idle_t = 0

    def update(self, g):
        self.t += 1
        if self.dying:
            return self.update_dying(g)
        if self.kick_t > 0:
            self.kick_t -= 1
        if self.shell and self.vx == 0:
            self.idle_t += 1
            if self.idle_t > 420:
                self.shell = False
                self.vx = -0.4
        self.walk(g, ledge_turn=not self.shell)
        if self.shell and self.vx != 0:
            # moving shell knocks out other enemies
            for e in g.enemies:
                if e is not self and e.alive and not e.dying and overlap(self, e) and not isinstance(e, (Boss, Crusher, FireBar, Bubble)):
                    e.kill_flip(g, 1 if self.vx > 0 else -1)
                    audio.sfx("kick")

    def on_stomp(self, g, p):
        audio.sfx("stomp")
        if not self.shell:
            self.shell = True
            self.vx = 0
            self.idle_t = 0
        elif self.vx != 0:
            self.vx = 0
            self.idle_t = 0
        else:
            self.kick(g, 1 if p.x + p.w / 2 < self.x + self.w / 2 else -1)

    def kick(self, g, d):
        self.vx = 4.0 * d
        self.kick_t = 12
        audio.sfx("kick")
        g.add_score(200, self.x, self.y)

    def draw(self, s, cx, cy):
        spr = S.shell() if self.shell else S.snail((self.t // 12) % 2)
        if not self.shell and self.vx > 0:
            spr = S.flipped(spr)
        if self.flipped:
            spr = pygame.transform.flip(spr, False, True)
        s.blit(spr, (int(self.x - 1 - cx), int(self.y + self.h - spr.get_height() - cy)))


class Flyer(Enemy):
    score = 200

    def __init__(self, x, y):
        super().__init__(x, y, 14, 12)
        self.base_y = y
        self.vx = -0.5

    def update(self, g):
        self.t += 1
        if self.dying:
            return self.update_dying(g)
        self.x += self.vx
        self.y = self.base_y + math.sin(self.t * 0.04) * 28
        if self.x < -32:
            self.alive = False

    def on_stomp(self, g, p):
        audio.sfx("stomp")
        self.kill_flip(g)

    def draw(self, s, cx, cy):
        spr = S.flyer((self.t // 5) % 2)
        if self.vx > 0:
            spr = S.flipped(spr)
        if self.flipped:
            spr = pygame.transform.flip(spr, False, True)
        s.blit(spr, (int(self.x - 1 - cx), int(self.y - 1 - cy)))


class Spiky(Enemy):
    stompable = False
    score = 200

    def __init__(self, x, y):
        super().__init__(x, y, 14, 13)
        self.vx = -0.4

    def update(self, g):
        self.t += 1
        if self.dying:
            return self.update_dying(g)
        self.walk(g)

    def draw(self, s, cx, cy):
        spr = S.spiky((self.t // 10) % 2)
        if self.vx > 0:
            spr = S.flipped(spr)
        if self.flipped:
            spr = pygame.transform.flip(spr, False, True)
        s.blit(spr, (int(self.x - 1 - cx), int(self.y + self.h - spr.get_height() - cy)))


class Plant(Enemy):
    stompable = False
    score = 200

    def __init__(self, x, y):
        # x,y = top-left of the pillar top tile; plant hides inside
        super().__init__(x + 8 - 6, y + TILE, 12, 16)
        self.top = y + TILE - 17
        self.hidden_y = y + TILE + 2
        self.y = self.hidden_y
        self.phase = 0
        self.vx = 0

    def update(self, g):
        self.t += 1
        if self.dying:
            return self.update_dying(g)
        cyc = self.t % 240
        p = g.player
        near = abs((p.x + p.w / 2) - (self.x + self.w / 2)) < 40
        if cyc < 30:
            if self.y >= self.hidden_y - 0.5 and near:
                self.t -= 1
                return
            self.y = max(self.top, self.y - 0.6)
        elif cyc < 90:
            self.y = self.top
        elif cyc < 120:
            self.y = min(self.hidden_y, self.y + 0.6)
        else:
            self.y = self.hidden_y

    def draw(self, s, cx, cy, lv=None):
        spr = S.plant((self.t // 14) % 2)
        if self.flipped:
            spr = pygame.transform.flip(spr, False, True)
        clip = s.get_clip()
        visible_h = int(self.hidden_y - 2 - self.y + 1)
        if visible_h <= 0 and not self.dying:
            return
        area = pygame.Rect(0, 0, spr.get_width(), max(0, min(spr.get_height(), visible_h)) if not self.dying else spr.get_height())
        s.blit(spr, (int(self.x - 1 - cx), int(self.y - cy)), area)


class Crusher(Enemy):
    stompable = False
    fireproof = True

    def __init__(self, x, y):
        super().__init__(x - 4, y, 24, 16)
        self.home = y
        self.state = 0
        self.vx = 0
        self.wait = 0

    def kill_flip(self, g, d=1):
        pass

    def update(self, g):
        self.t += 1
        p = g.player
        if self.state == 0:
            if abs((p.x + p.w / 2) - (self.x + self.w / 2)) < 30 and p.y > self.y:
                self.state = 1
        elif self.state == 1:
            self.vy = min(6, self.vy + 0.5)
            self.y += self.vy
            ty = int((self.y + self.h) // TILE)
            if g.lv.solid(int((self.x + 4) // TILE), ty) or g.lv.solid(int((self.x + self.w - 4) // TILE), ty):
                self.y = ty * TILE - self.h
                self.vy = 0
                self.state = 2
                self.wait = 50
                g.shake = 8
                audio.sfx("thud")
        elif self.state == 2:
            self.wait -= 1
            if self.wait <= 0:
                self.state = 3
        else:
            self.y -= 0.8
            if self.y <= self.home:
                self.y = self.home
                self.state = 0

    def draw(self, s, cx, cy):
        s.blit(S.crusher(), (int(self.x - cx), int(self.y - cy)))


class FireBar(Enemy):
    stompable = False
    fireproof = True

    def __init__(self, x, y, d=1):
        super().__init__(x + 5, y + 5, 6, 6)
        self.cx0, self.cy0 = x + 8, y + 8
        self.vx = 0
        self.d = d
        self.parts = []

    def kill_flip(self, g, d=1):
        pass

    def update(self, g):
        self.t += 1
        a = self.t * 0.035 * self.d
        self.parts = [(self.cx0 + math.cos(a) * i * 7, self.cy0 + math.sin(a) * i * 7) for i in range(6)]

    def touches(self, p):
        for (x, y) in self.parts:
            if p.x < x + 3 and p.x + p.w > x - 3 and p.y < y + 3 and p.y + p.h > y - 3:
                return True
        return False

    def draw(self, s, cx, cy):
        for i, (x, y) in enumerate(self.parts):
            pygame.draw.circle(s, S.OUT, (int(x - cx), int(y - cy)), 4)
            pygame.draw.circle(s, (255, 200, 80) if (self.t // 4 + i) % 2 else (255, 120, 40), (int(x - cx), int(y - cy)), 3)


class Bubble(Enemy):
    stompable = False
    fireproof = True

    def __init__(self, x, y):
        super().__init__(x + 3, y + 8, 10, 10)
        self.base = y + 8
        self.vx = 0
        self.t = (int(x) // 16 * 37) % 120

    def kill_flip(self, g, d=1):
        pass

    def update(self, g):
        self.t += 1
        c = self.t % 150
        if c == 0:
            self.vy = -6.4
        if c < 100:
            self.vy += 0.15
            self.y += self.vy
            if self.y > self.base:
                self.y = self.base
                self.vy = 0
        else:
            self.y = self.base

    def draw(self, s, cx, cy):
        if self.y >= self.base - 1:
            return
        x, y = int(self.x - cx + 5), int(self.y - cy + 5)
        pygame.draw.circle(s, S.OUT, (x, y), 6)
        pygame.draw.circle(s, (255, 120, 40), (x, y), 5)
        pygame.draw.circle(s, (255, 220, 100), (x - 1, y - 2), 2)
        s.set_at((x - 2, y), S.OUT)
        s.set_at((x + 2, y), S.OUT)


class Boss(Enemy):
    stompable = True
    score = 5000

    def __init__(self, x, y, world):
        super().__init__(x, y - 13, 30, 28)
        self.world = world
        self.hp = 3 + world
        self.max_hp = self.hp
        self.hurt = 0
        self.vx = -0.6
        self.fire_hits = 0
        self.timer = 60
        self.mode = "walk"
        self.awake = False
        self.rng = LCG(world * 7 + 1)

    def update(self, g):
        self.t += 1
        if self.dying:
            return self.update_dying(g)
        if not self.awake:
            if g.boss_locked:
                self.awake = True
                self.timer = 90
            return
        p = g.player
        self.vy = min(6, self.vy + 0.3)
        if self.hurt > 0:
            # stunned after a hit: stands still and can't hurt Kit
            self.hurt -= 1
            self.vx = 0
            self.tile_collide(g.lv)
            if self.hurt == 0:
                self.mode = "walk"
                self.timer = 70
            return
        self.timer -= 1
        spd = 0.45 + self.world * 0.12
        if self.mode == "walk":
            self.vx = spd if p.x > self.x else -spd
            if self.timer <= 0:
                r = self.rng.random()
                if r < 0.45:
                    self.mode = "jump"
                    self.vy = -5.6
                elif r < 0.75 and self.world >= 1:
                    self.mode = "shoot"
                    self.timer = 36
                elif self.world >= 2:
                    self.mode = "windup"
                    self.timer = 36
                else:
                    self.mode = "jump"
                    self.vy = -5.0
                if self.mode == "walk":
                    self.timer = 100
        elif self.mode == "shoot":
            self.vx = 0
            if self.timer % 18 == 0:
                d = 1 if p.x > self.x else -1
                g.shots.append(EnemyShot(self.x + self.w / 2, self.y + 8, 1.8 * d, -2.4, 0.12))
                audio.sfx("fire")
            if self.timer <= 0:
                self.mode = "walk"
                self.timer = 110 - self.world * 10
        elif self.mode == "windup":
            self.vx = 0
            if self.timer <= 0:
                self.mode = "charge"
                self.timer = 60
                self.vx = 2.6 if p.x > self.x else -2.6
        elif self.mode == "charge":
            if self.timer <= 0 or self.hit_wall:
                self.mode = "walk"
                self.timer = 100
                self.vx = 0
        was_air = not self.on_ground
        self.tile_collide(g.lv)
        if self.mode == "jump" and self.on_ground and was_air:
            g.shake = 10
            audio.sfx("thud")
            self.mode = "walk"
            self.timer = 110 - self.world * 8
        if self.hit_wall and self.mode == "walk":
            self.vx = -self.vx

    def on_stomp(self, g, p):
        if self.hurt > 0:
            return
        self.damage(g)

    def damage(self, g):
        self.hp -= 1
        self.hurt = 80
        audio.sfx("bosshit")
        g.shake = 6
        if self.hp <= 0:
            self.kill_flip(g)
            g.boss_defeated()

    def fire_hit(self, g):
        if self.hurt > 0:
            return
        self.fire_hits += 1
        audio.sfx("bump")
        if self.fire_hits >= 4:
            self.fire_hits = 0
            self.damage(g)

    def draw(self, s, cx, cy):
        spr = S.boss(self.world)
        if self.vx > 0:
            spr = S.flipped(spr)
        if (self.hurt and (self.hurt // 3) % 2) or (self.mode == "windup" and (self.timer // 4) % 2):
            spr = S.white(spr)
        if self.flipped:
            spr = pygame.transform.flip(spr, False, True)
        s.blit(spr, (int(self.x - 1 - cx), int(self.y + self.h - spr.get_height() - cy)))


# =============================================================== platforms & items
class Platform:
    def __init__(self, x, y, n, vertical):
        self.bx, self.by = x, y
        self.x, self.y = x, y
        self.w = n * TILE
        self.h = 6
        self.vertical = vertical
        self.t = int(x) % 100
        self.dx = self.dy = 0

    def update(self):
        self.t += 1
        ox, oy = self.x, self.y
        if self.vertical:
            self.y = self.by + math.sin(self.t * 0.02) * 40
        else:
            self.x = self.bx + math.sin(self.t * 0.018) * 48
        self.dx, self.dy = self.x - ox, self.y - oy

    def draw(self, s, cx, cy, theme):
        x, y = int(self.x - cx), int(self.y - cy)
        pygame.draw.rect(s, S.OUT, (x, y, self.w, 7))
        c = [(230, 180, 90), (230, 200, 130), (170, 210, 250), (160, 120, 130)][theme]
        pygame.draw.rect(s, c, (x + 1, y + 1, self.w - 2, 4))
        pygame.draw.line(s, (255, 255, 255), (x + 1, y + 1), (x + self.w - 2, y + 1))
        for i in range(x + 6, x + self.w - 2, 10):
            s.set_at((i, y + 3), S.OUT)


class Item(Body):
    def __init__(self, kind, x, y):
        super().__init__(x, y, 14, 14)
        self.kind = kind
        self.rise = 16
        self.vx = 1.0 if kind in ("berry", "leaf") else (1.4 if kind == "star" else 0)
        self.t = 0

    def update(self, g):
        self.t += 1
        if self.rise > 0:
            self.y -= 1
            self.rise -= 1
            return
        if self.kind == "flower":
            return
        self.vy = min(5, self.vy + (0.25 if self.kind == "star" else 0.35))
        old = self.vx
        self.tile_collide(g.lv)
        if self.hit_wall:
            self.vx = -old
        if self.kind == "star" and self.on_ground:
            self.vy = -4.5
        if self.y > ROWS * TILE:
            self.alive = False

    def draw(self, s, cx, cy):
        spr = S.item(self.kind)
        if self.kind == "star" and (self.t // 4) % 2:
            spr = S.white(spr) if (self.t // 8) % 3 == 0 else spr
        s.blit(spr, (int(self.x - 1 - cx), int(self.y - cy)))


class Particle:
    def __init__(self, x, y, vx, vy, kind, life=40, data=None):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.kind = kind
        self.life = life
        self.data = data

    def update(self):
        self.x += self.vx
        self.y += self.vy
        if self.kind in ("debris", "gem"):
            self.vy += 0.3
        elif self.kind == "score":
            self.vy = -0.6
        self.life -= 1


# =============================================================== level wrapper
class LevelMap:
    def __init__(self, data):
        self.grid = data["grid"]
        self.width = data["width"]
        self.bump = {}

    def tile(self, tx, ty):
        if tx < 0 or tx >= self.width:
            return "X" if tx < 0 else "."
        if ty < 0:
            return "."
        if ty >= ROWS:
            return "."
        return self.grid[ty][tx]

    def solid(self, tx, ty):
        return self.tile(tx, ty) in SOLID

    def semi(self, tx, ty):
        return self.tile(tx, ty) == "="

    def set(self, tx, ty, ch):
        if 0 <= tx < self.width and 0 <= ty < ROWS:
            self.grid[ty][tx] = ch


# =============================================================== the level scene
class LevelPlay:
    def __init__(self, session, world, num):
        self.s = session
        self.world = world
        self.num = num
        data = build_level(world, num)
        self.data = data
        self.castle = data["castle"]
        self.lv = LevelMap(data)
        self.tiles = make_tiles(world, self.castle)
        self.bg = Background(world, self.castle)
        self.time = data["time"]
        self.frame = 0
        self.enemies = []
        self.items = []
        self.fireballs = []
        self.shots = []
        self.platforms = []
        self.particles = []
        self.checkpoints = []
        self.goal_x = None
        self.goal_y = None
        self.shake = 0
        self.boss = None
        self.boss_locked = False
        self.boss_room = None
        self.orb = None
        self.done = None
        self.done_t = 0
        self.tally = False
        self.music = "castle" if self.castle else ["grass", "desert", "ice", "lava"][world]
        sx, sy = 2 * TILE, 13 * TILE
        if session.checkpoint == (world, num):
            sx = session.checkpoint_x
        self.player = Player(sx, sy - (14 if session.form == 0 else 22), session.form)
        self.spawn_entities()
        self.cam_x = max(0, self.player.x - W * 0.4)
        self.cam_y = (ROWS * TILE - H)
        self.paused = False
        self.pause_sel = 0
        audio.play_music(self.music)

    def spawn_entities(self):
        spawns = self.data["spawns"]
        used = set()
        for (ch, x, y) in spawns:
            px, py = x * TILE, y * TILE
            if ch == "e":
                self.enemies.append(Walker(px + 1, py + 2, self.world))
            elif ch == "k":
                self.enemies.append(Snail(px + 1, py + 2))
            elif ch == "f":
                self.enemies.append(Flyer(px + 1, py + 2))
            elif ch == "s":
                self.enemies.append(Spiky(px + 1, py + 3))
            elif ch == "p":
                self.enemies.append(Plant(px, py))
            elif ch == "c":
                self.enemies.append(Crusher(px, py))
            elif ch == "r":
                self.enemies.append(FireBar(px, py, 1 if x % 2 else -1))
            elif ch == "v":
                self.enemies.append(Bubble(px, py))
            elif ch in "mn":
                if (ch, x, y) in used:
                    continue
                n = 0
                while (ch, x + n, y) in [(c, a, b) for (c, a, b) in spawns]:
                    used.add((ch, x + n, y))
                    n += 1
                self.platforms.append(Platform(px, py, max(2, n), ch == "n"))
            elif ch == "K":
                self.checkpoints.append([px, py, False])
            elif ch == "F":
                self.goal_x = px + 8
                self.goal_y = py + TILE
            elif ch == "Z":
                self.boss = Boss(px, py, self.world)
                self.enemies.append(self.boss)
                self.boss_room = (px - 20 * TILE, px + 8 * TILE)

    # ------------------------------------------------ events
    def add_score(self, n, x, y):
        self.s.score += n
        self.particles.append(Particle(x, y, 0, -0.6, "score", 40, str(n)))

    def add_gem(self, n=1):
        self.s.gems += n
        self.s.score += 200 * n
        if self.s.gems >= 100:
            self.s.gems -= 100
            self.one_up()
        audio.sfx("gem")

    def one_up(self):
        self.s.lives += 1
        audio.sfx("oneup")
        p = self.player
        self.particles.append(Particle(p.x, p.y - 8, 0, -0.6, "score", 50, "1UP"))

    def puff(self, x, y):
        for i in range(4):
            a = i * math.pi / 2 + 0.6
            self.particles.append(Particle(x + 3, y + 3, math.cos(a) * 1.2, math.sin(a) * 1.2, "puff", 12))

    def bump_tile(self, tx, ty, p):
        ch = self.lv.tile(tx, ty)
        x, y = tx * TILE, ty * TILE
        # knock out enemies standing on it
        for e in self.enemies:
            if e.alive and not e.dying and abs((e.x + e.w / 2) - (x + 8)) < 14 and abs((e.y + e.h) - y) < 4:
                e.kill_flip(self, 1 if e.x > x else -1)
        if ch in LUCKY:
            self.lv.set(tx, ty, "u")
            self.lv.bump[(tx, ty)] = 8
            if ch == "?":
                self.add_gem()
                self.particles.append(Particle(x + 4, y - 10, 0, -4, "gem", 22))
            else:
                kind = {"P": "berry" if p.form == 0 else "flower", "L": "leaf", "S": "star"}[ch]
                self.items.append(Item(kind, x + 1, y))
                audio.sfx("sprout")
        elif ch == "B":
            if p.form > 0:
                self.lv.set(tx, ty, ".")
                audio.sfx("break")
                self.s.score += 50
                for dx, dy in ((-1, -4), (1, -4), (-1.5, -2.5), (1.5, -2.5)):
                    self.particles.append(Particle(x + 8, y + 8, dx, dy, "debris", 60))
            else:
                self.lv.bump[(tx, ty)] = 8
                audio.sfx("bump")
        else:
            audio.sfx("bump")

    def hurt_player(self):
        p = self.player
        if p.inv > 0 or p.star > 0 or p.dead or p.goal is not None:
            return
        if p.form > 0:
            p.set_form(p.form - 1 if p.form == 2 else 0)
            p.inv = 120
            p.grow_t = 30
            audio.sfx("shrink")
        else:
            self.kill_player()

    def kill_player(self):
        p = self.player
        if p.dead:
            return
        p.dead = True
        p.dead_t = 0
        p.vy = -5.5
        p.form = 0
        audio.stop_music()
        audio.sfx("die")
        self.done = "dead"
        self.done_t = 0

    def boss_defeated(self):
        audio.stop_music()
        rx0, rx1 = self.boss_room
        self.orb = [rx0 + 14 * TILE, 12 * TILE, 0]

    def ride_platforms(self, b):
        b.ground_plat = None
        if b.vy < 0:
            return
        for pl in self.platforms:
            if b.x + b.w > pl.x and b.x < pl.x + pl.w:
                bottom = b.y + b.h
                if pl.y - 1 <= bottom <= pl.y + 6 + max(0, b.vy):
                    b.y = pl.y - b.h
                    b.vy = 0
                    b.on_ground = True
                    b.ground_plat = pl
                    return

    # ------------------------------------------------ update
    def update(self, inp):
        """Returns None, 'clear', 'dead', 'quit', 'restart'."""
        if self.paused:
            return self.update_pause(inp)
        if inp["p_pause"] and not self.done:
            self.paused = True
            self.pause_sel = 0
            audio.sfx("pause")
            return None
        self.frame += 1
        self._jump_held = inp["jump"]
        p = self.player
        if self.shake > 0:
            self.shake -= 1
        for k in list(self.lv.bump):
            self.lv.bump[k] -= 1
            if self.lv.bump[k] <= 0:
                del self.lv.bump[k]
        for pl in self.platforms:
            pl.update()
        # timer
        if not self.done and p.goal is None and not p.dead and self.frame % 24 == 0:
            self.time -= 1
            if self.time == 100:
                audio.sfx("hurry")
            if self.time <= 0:
                self.kill_player()
        p.update(self, inp)
        if self.done == "dead":
            self.done_t += 1
            if self.done_t > 170:
                return "dead"
            self.update_particles()
            return None
        # active enemies only near camera
        for e in self.enemies:
            if not e.active and e.x < self.cam_x + W + 32:
                e.active = True
            if e.active and e.alive:
                e.update(self)
        for f in self.fireballs:
            if f.alive:
                f.update(self)
        for sh in self.shots:
            if sh.alive:
                sh.update(self)
        for it in self.items:
            if it.alive:
                it.update(self)
        self.interactions()
        self.enemies = [e for e in self.enemies if e.alive and (e.x > self.cam_x - 200 or not e.active)]
        self.fireballs = [f for f in self.fireballs if f.alive and abs(f.x - p.x) < W]
        self.shots = [sh for sh in self.shots if sh.alive]
        self.items = [i for i in self.items if i.alive]
        self.update_particles()
        # gems in grid
        for ty in range(int(p.y // TILE), int((p.y + p.h - 1) // TILE) + 1):
            for tx in range(int(p.x // TILE), int((p.x + p.w - 1) // TILE) + 1):
                if self.lv.tile(tx, ty) == "g":
                    self.lv.set(tx, ty, ".")
                    self.add_gem()
        # checkpoints
        for cp in self.checkpoints:
            if not cp[2] and p.x > cp[0]:
                cp[2] = True
                self.s.checkpoint = (self.world, self.num)
                self.s.checkpoint_x = cp[0]
                audio.sfx("checkpoint")
        # goal
        if self.goal_x is not None and p.goal is None and not p.dead and p.x + p.w >= self.goal_x:
            p.goal = (self.goal_x, self.goal_y)
            height = max(0, self.goal_y - (p.y + p.h))
            pts = [100, 400, 800, 2000, 5000][min(4, int(height // 24))]
            self.add_score(pts, p.x, p.y)
            audio.stop_music()
            audio.sfx("goal")
            self.done = "goal"
            self.done_t = 0
        if self.done == "goal":
            self.done_t += 1
            if self.done_t > 60 and self.time > 0:
                n = min(self.time, 4)
                self.time -= n
                self.s.score += 50 * n
                if self.done_t % 4 == 0:
                    audio.sfx("tick", 0.4)
            if self.done_t == 60:
                audio.sfx("clear")
            if self.time <= 0 and self.done_t > 230:
                return "clear"
        # boss room lock
        if self.boss_room and not self.boss_locked and p.x > self.boss_room[0] + TILE * 2:
            self.boss_locked = True
            x0 = int(self.boss_room[0] // TILE)
            for ty in range(ROWS - 2):
                self.lv.set(x0, ty, "X")
            audio.play_music("boss")
        if self.orb:
            self.orb[2] += 1
            # the orb drifts toward Kit so it is easy to grab
            tx = p.x + p.w / 2
            if self.orb[2] > 40 and abs(tx - self.orb[0]) > 4:
                self.orb[0] += 0.9 if tx > self.orb[0] else -0.9
            ox, oy = self.orb[0], self.orb[1] + math.sin(self.orb[2] * 0.08) * 4
            if abs(p.x + p.w / 2 - ox) < 16 and abs(p.y + p.h / 2 - oy) < 26 and self.done is None:
                self.done = "goal"
                self.done_t = 0
                audio.sfx("clear")
                self.add_score(5000, ox, oy)
                p.goal = (p.x + p.w, p.y + p.h)
                p.goal_t = 999
        self.update_camera()
        return None

    def update_particles(self):
        for pa in self.particles:
            pa.update()
        self.particles = [pa for pa in self.particles if pa.life > 0]

    def update_pause(self, inp):
        if inp["p_up"] or inp["p_down"]:
            self.pause_sel = (self.pause_sel + (1 if inp["p_down"] else -1)) % 3
            audio.sfx("move")
        if inp["p_ok"]:
            audio.sfx("select")
            if self.pause_sel == 0:
                self.paused = False
            elif self.pause_sel == 1:
                return "restart"
            else:
                return "quit"
        elif inp["p_pause"] or inp["p_back"]:
            self.paused = False
        return None

    def update_camera(self):
        p = self.player
        target = p.x + p.w / 2 - W * 0.42
        maxx = self.lv.width * TILE - W
        minx = 0
        if self.boss_locked:
            minx = self.boss_room[0]
            maxx = min(maxx, self.boss_room[0] + 29 * TILE - W)
        self.cam_x += (target - self.cam_x) * 0.18
        self.cam_x = max(minx, min(maxx, self.cam_x))
        ty = p.y - 96
        self.cam_y += (ty - self.cam_y) * 0.1
        self.cam_y = max(0, min(ROWS * TILE - H, self.cam_y))

    def interactions(self):
        p = self.player
        if p.dead or p.goal is not None:
            return
        pr = p.rect()
        # items
        for it in self.items:
            if it.alive and it.rise <= 0 and overlap(pr, it):
                it.alive = False
                if it.kind == "berry":
                    if p.form == 0:
                        p.set_form(1)
                        p.grow_t = 40
                    audio.sfx("powerup")
                    self.add_score(1000, it.x, it.y)
                elif it.kind == "flower":
                    if p.form == 0:
                        p.set_form(1)
                    else:
                        p.set_form(2)
                    p.grow_t = 40
                    audio.sfx("powerup")
                    self.add_score(1000, it.x, it.y)
                elif it.kind == "star":
                    p.star = 600
                    audio.play_music("star")
                    self.add_score(1000, it.x, it.y)
                elif it.kind == "leaf":
                    self.one_up()
        # fireballs vs enemies
        for f in self.fireballs:
            if not f.alive:
                continue
            for e in self.enemies:
                if e.alive and not e.dying and e.active and overlap(f, e):
                    f.alive = False
                    self.puff(f.x, f.y)
                    if isinstance(e, Boss):
                        e.fire_hit(self)
                    elif not e.fireproof:
                        e.kill_flip(self, 1 if f.vx > 0 else -1)
                        audio.sfx("kick")
                    break
        # enemy shots
        for sh in self.shots:
            if sh.alive and overlap(pr, sh):
                self.hurt_player()
        # enemies vs player
        for e in self.enemies:
            if not e.alive or e.dying or not e.active:
                continue
            if isinstance(e, FireBar):
                if e.touches(p):
                    self.hurt_player()
                continue
            if isinstance(e, Walker) and e.flat:
                continue
            if isinstance(e, Plant) and e.y >= e.hidden_y - 2:
                continue
            if not overlap(pr, e):
                continue
            if isinstance(e, Boss) and e.hurt > 0:
                continue
            if p.star > 0 and not isinstance(e, (Boss, Crusher, Bubble)):
                e.kill_flip(self, 1 if e.x > p.x else -1)
                audio.sfx("kick")
                continue
            falling_onto = p.vy > 0 and (p.y + p.h) < e.y + e.h * 0.6
            if isinstance(e, Snail) and e.shell and e.vx == 0 and not falling_onto:
                e.kick(self, 1 if p.x + p.w / 2 < e.x + e.w / 2 else -1)
                p.inv = max(p.inv, 8)
                continue
            if isinstance(e, Snail) and e.shell and e.kick_t > 0:
                continue
            if falling_onto and e.stompable:
                e.on_stomp(self, p)
                p.vy = -5.6 if p_jump_held(self) else -3.8
                if isinstance(e, Boss):
                    p.vy = -6.0
                p.jumping = True
                p.combo += 1
                self.add_score(100 * min(8, p.combo), e.x, e.y)
                continue
            self.hurt_player()

    # ------------------------------------------------ drawing
    def draw(self, s):
        cx = int(self.cam_x) + (random.randint(-2, 2) if self.shake else 0)
        cy = int(self.cam_y) + (random.randint(-1, 1) if self.shake else 0)
        self.bg.draw(s, cx, cy, self.frame)
        self.draw_tiles(s, cx, cy)
        # goal pole
        if self.goal_x is not None:
            gx = self.goal_x - cx
            top = self.goal_y - 8 * TILE - cy
            pygame.draw.rect(s, S.OUT, (gx - 2, top, 4, self.goal_y - cy - top))
            pygame.draw.rect(s, (230, 230, 240), (gx - 1, top, 2, self.goal_y - cy - top))
            pygame.draw.circle(s, S.OUT, (gx, top), 4)
            pygame.draw.circle(s, (255, 210, 60), (gx, top), 3)
            fy = top + 6
            p = self.player
            if p.goal is not None:
                fy = min(self.goal_y - cy - 16, p.y - cy)
            pygame.draw.polygon(s, S.OUT, [(gx - 1, fy - 1), (gx - 18, fy + 6), (gx - 1, fy + 13)])
            pygame.draw.polygon(s, (230, 60, 70), [(gx - 2, fy + 1), (gx - 15, fy + 6), (gx - 2, fy + 11)])
            # little goal house
            hx = self.goal_x + 6 * TILE - cx
            hy = self.goal_y - cy
            pygame.draw.rect(s, S.OUT, (hx - 1, hy - 41, 50, 42))
            pygame.draw.rect(s, (200, 140, 90), (hx, hy - 40, 48, 40))
            pygame.draw.polygon(s, S.OUT, [(hx - 6, hy - 39), (hx + 24, hy - 62), (hx + 54, hy - 39)])
            pygame.draw.polygon(s, (210, 70, 60), [(hx - 3, hy - 40), (hx + 24, hy - 59), (hx + 51, hy - 40)])
            pygame.draw.rect(s, S.OUT, (hx + 17, hy - 22, 14, 22))
            pygame.draw.rect(s, (110, 64, 40), (hx + 18, hy - 21, 12, 21))
        for cp in self.checkpoints:
            x, y = cp[0] - cx + 8, cp[1] - cy + TILE
            pygame.draw.rect(s, S.OUT, (x - 1, y - 30, 3, 30))
            col = (80, 220, 100) if cp[2] else (200, 200, 210)
            pygame.draw.polygon(s, S.OUT, [(x + 1, y - 31), (x + 14, y - 25), (x + 1, y - 19)])
            pygame.draw.polygon(s, col, [(x + 2, y - 29), (x + 11, y - 25), (x + 2, y - 21)])
        for pl in self.platforms:
            pl.draw(s, cx, cy, self.world)
        for it in self.items:
            if it.rise > 0:
                # emerge from behind the block
                spr = S.item(it.kind)
                vis = 16 - it.rise
                s.blit(spr, (int(it.x - 1 - cx), int(it.y - cy)), pygame.Rect(0, 0, 16, max(0, vis)))
            else:
                it.draw(s, cx, cy)
        for e in self.enemies:
            if e.active:
                e.draw(s, cx, cy)
        self.draw_player(s, cx, cy)
        for f in self.fireballs:
            f.draw(s, cx, cy)
        for sh in self.shots:
            sh.draw(s, cx, cy)
        if self.orb:
            ox, oy = self.orb[0] - cx, self.orb[1] + math.sin(self.orb[2] * 0.08) * 4 - cy
            pygame.draw.circle(s, S.OUT, (int(ox), int(oy)), 9)
            pygame.draw.circle(s, (120, 230, 255), (int(ox), int(oy)), 8)
            pygame.draw.circle(s, (255, 255, 255), (int(ox) - 3, int(oy) - 3), 3)
            for i in range(4):
                a = self.orb[2] * 0.05 + i * math.pi / 2
                s.set_at((int(ox + math.cos(a) * 14), int(oy + math.sin(a) * 14)), (255, 255, 200))
        self.draw_particles(s, cx, cy)
        if self.boss and self.boss_locked and self.boss.alive and not self.boss.dying:
            self.draw_boss_bar(s)
        self.draw_hud(s)
        if self.world == 0 and self.num == 0 and self.frame < 420 and not self.paused:
            ui.text(s, "ARROWS: MOVE    Z: JUMP    HOLD X: RUN (JUMP FARTHER)", W // 2, 24, 12, (255, 255, 160), "center")
        if self.paused:
            self.draw_pause(s)
        if self.done == "goal" and self.done_t > 60:
            ui.big_text(s, "COURSE CLEAR!" if not self.castle else "CASTLE CLEAR!", W // 2, 80, 32, (255, 230, 80))

    def draw_tiles(self, s, cx, cy):
        T = self.tiles
        x0 = max(0, cx // TILE)
        x1 = min(self.lv.width - 1, (cx + W) // TILE + 1)
        y0 = max(0, cy // TILE)
        y1 = min(ROWS - 1, (cy + H) // TILE + 1)
        lf = (self.frame // 8) % 4
        lucky_f = [0, 1, 2, 1][(self.frame // 10) % 4]
        grid = self.lv.grid
        for ty in range(y0, y1 + 1):
            row = grid[ty]
            for tx in range(x0, x1 + 1):
                ch = row[tx]
                if ch == ".":
                    continue
                px, py = tx * TILE - cx, ty * TILE - cy
                b = self.lv.bump.get((tx, ty))
                if b:
                    py -= int(math.sin(b / 8 * math.pi) * 5)
                if ch == "#":
                    above = grid[ty - 1][tx] if ty > 0 else "."
                    s.blit(T["top"] if above not in "#" else T["fill"], (px, py))
                elif ch == "B":
                    s.blit(T["brick"], (px, py))
                elif ch in LUCKY:
                    s.blit(T["lucky%d" % lucky_f], (px, py))
                elif ch == "u":
                    s.blit(T["used"], (px, py))
                elif ch == "X":
                    s.blit(T["hard"] if not self.castle else T["fill"], (px, py))
                elif ch == "=":
                    s.blit(T["semi"], (px, py))
                elif ch == "U":
                    left = tx > 0 and row[tx - 1] == "U" and (tx - 1 - self.u_start(row, tx)) % 2 == 0
                    side = "r" if left else "l"
                    top = ty == 0 or grid[ty - 1][tx] != "U"
                    s.blit(T["pil_%s%s" % (side, "t" if top else "")], (px, py))
                elif ch == "^":
                    s.blit(T["spike"], (px, py))
                elif ch == "~":
                    above = grid[ty - 1][tx] if ty > 0 else "."
                    s.blit(T["liq%d" % lf] if above != "~" else T["liqfill"], (px, py))
                elif ch == "g":
                    spr = S.gem(self.frame // 8 + tx)
                    s.blit(spr, (px + 4, py + 4))

    def u_start(self, row, tx):
        i = tx
        while i > 0 and row[i - 1] == "U":
            i -= 1
        return i

    def draw_player(self, s, cx, cy):
        p = self.player
        if p.inv > 0 and (p.inv // 3) % 2 and not p.dead:
            return
        spr = p.sprite()
        if p.star > 0 and (p.star // 2) % 2:
            spr = S.white(spr) if (p.star // 4) % 3 == 0 else spr
            tint = pygame.Surface(spr.get_size(), pygame.SRCALPHA)
            tint.fill([(255, 230, 60, 0), (255, 80, 200, 0), (80, 230, 255, 0)][(p.star // 4) % 3])
            spr = spr.copy()
            spr.fill([(60, 40, 0), (60, 0, 50), (0, 50, 60)][(p.star // 4) % 3], special_flags=pygame.BLEND_RGB_ADD)
        sx = int(p.x - 3 - cx)
        sy = int(p.y + p.h - spr.get_height() - cy)
        s.blit(spr, (sx, sy))

    def draw_particles(self, s, cx, cy):
        for pa in self.particles:
            x, y = int(pa.x - cx), int(pa.y - cy)
            if pa.kind == "debris":
                c = self.tiles["brick"].get_at((5, 5))
                pygame.draw.rect(s, S.OUT, (x - 1, y - 1, 6, 6))
                pygame.draw.rect(s, c, (x, y, 4, 4))
            elif pa.kind == "gem":
                s.blit(S.gem(pa.life // 3), (x, y))
            elif pa.kind == "score":
                ui.text(s, pa.data, x, y, 11, (255, 255, 255))
            elif pa.kind == "puff":
                pygame.draw.circle(s, (255, 255, 255), (x, y), max(1, pa.life // 4))

    def draw_boss_bar(self, s):
        b = self.boss
        x0 = W // 2 - 60
        pygame.draw.rect(s, S.OUT, (x0 - 2, 30, 124, 9))
        pygame.draw.rect(s, (80, 20, 30), (x0, 32, 120, 5))
        pygame.draw.rect(s, (240, 60, 60), (x0, 32, int(120 * b.hp / b.max_hp), 5))
        ui.text(s, "BARON BRUTE" if self.world < 3 else "KING CINDERHOG", W // 2, 40, 11, (255, 220, 200), "center")

    def draw_hud(self, s):
        ss = self.s
        bar = pygame.Surface((W, 18), pygame.SRCALPHA)
        bar.fill((20, 14, 30, 150))
        s.blit(bar, (0, 0))
        ui.text(s, "KIT x%d" % ss.lives, 6, 3, 13, (255, 220, 160))
        s.blit(S.gem(self.frame // 8), (74, 5))
        ui.text(s, "x%02d" % ss.gems, 84, 3, 13, (180, 240, 255))
        ui.text(s, "%07d" % ss.score, 150, 3, 13, (255, 255, 255))
        ui.text(s, "WORLD %d-%d" % (self.world + 1, self.num + 1), 236, 3, 13, (255, 255, 255))
        col = (255, 255, 255) if self.time > 100 else (255, 100, 100)
        ui.text(s, "TIME %d" % max(0, self.time), W - 6, 3, 13, col, "right")

    def draw_pause(self, s):
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 150))
        s.blit(ov, (0, 0))
        ui.big_text(s, "PAUSED", W // 2, 60, 36, (255, 230, 80))
        for i, lab in enumerate(["RESUME", "RESTART LEVEL", "QUIT TO MENU"]):
            sel = i == self.pause_sel
            col = (255, 240, 120) if sel else (200, 200, 220)
            ui.text(s, ("> " + lab + " <") if sel else lab, W // 2, 100 + i * 20, 16, col, "center")


def p_jump_held(g):
    return g._jump_held


LevelPlay._jump_held = False
