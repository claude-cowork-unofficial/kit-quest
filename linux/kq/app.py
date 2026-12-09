"""Menus, game flow and the main loop."""
import math

import pygame

from . import audio, ui
from . import sprites as S
from .config import W, H, FPS, TITLE, WORLD_NAMES, load_save, write_save
from .gfx import Background, make_tiles
from .game import LevelPlay

KEYS = {
    "left": (pygame.K_LEFT, pygame.K_a), "right": (pygame.K_RIGHT, pygame.K_d),
    "up": (pygame.K_UP, pygame.K_w), "down": (pygame.K_DOWN, pygame.K_s),
    "jump": (pygame.K_z, pygame.K_SPACE, pygame.K_UP), "run": (pygame.K_x, pygame.K_LSHIFT, pygame.K_RSHIFT),
    "ok": (pygame.K_z, pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER),
    "back": (pygame.K_x, pygame.K_ESCAPE, pygame.K_BACKSPACE),
    "pause": (pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_p),
}


class Session:
    def __init__(self):
        self.lives = 5
        self.score = 0
        self.gems = 0
        self.form = 0
        self.checkpoint = None
        self.checkpoint_x = 0


def level_index(world, num):
    return world * 4 + num


# =============================================================== scenes
class Scene:
    def __init__(self, app):
        self.app = app
        self.t = 0

    def update(self, inp):
        pass

    def draw(self, s):
        pass


class Menu(Scene):
    """Simple vertical menu used by every screen."""
    title = ""

    def __init__(self, app):
        super().__init__(app)
        self.sel = 0

    def options(self):
        return []

    def update(self, inp):
        self.t += 1
        opts = self.options()
        if inp["p_up"]:
            self.sel = (self.sel - 1) % len(opts)
            audio.sfx("move")
        if inp["p_down"]:
            self.sel = (self.sel + 1) % len(opts)
            audio.sfx("move")
        if inp["p_left"] or inp["p_right"]:
            self.change(self.sel, -1 if inp["p_left"] else 1)
        if inp["p_ok"]:
            self.choose(self.sel)
        elif inp["p_back"]:
            self.back()

    def change(self, i, d):
        pass

    def choose(self, i):
        pass

    def back(self):
        pass

    def draw_menu(self, s, y0=104):
        for i, lab in enumerate(self.options()):
            sel = i == self.sel
            y = y0 + i * 18
            if sel:
                w, h = ui.text_size(lab, 16)
                pygame.draw.rect(s, (24, 16, 32), (W // 2 - w // 2 - 22, y - 3, w + 44, 19))
                pygame.draw.rect(s, (230, 120, 50), (W // 2 - w // 2 - 21, y - 2, w + 42, 17))
                bob = int(math.sin(self.t * 0.2) * 2)
                spr = S.gem(self.t // 8)
                s.blit(spr, (W // 2 - w // 2 - 16 + bob, y + 2))
            ui.text(s, lab, W // 2, y, 16, (255, 255, 255) if sel else (220, 220, 235), "center")


def scenic_bg(app, s, t, theme=0):
    bg = app.bgs.setdefault(theme, Background(theme))
    bg.draw(s, t * 0.6, 24, t)
    tiles = app.tile_sets.setdefault(theme, make_tiles(theme))
    for x in range(0, W + 16, 16):
        ox = x - int(t * 0.6) % 16
        s.blit(tiles["top"], (ox, H - 32))
        s.blit(tiles["fill"], (ox, H - 16))


class Title(Menu):
    def __init__(self, app):
        super().__init__(app)
        audio.play_music("title")

    def options(self):
        sv = self.app.save
        first = "CONTINUE  (WORLD %d-%d)" % self.app.furthest() if sv["unlocked"] > 1 else "START GAME"
        return [first, "LEVEL SELECT", "HOW TO PLAY", "SETTINGS", "QUIT"]

    def choose(self, i):
        audio.sfx("select")
        a = self.app
        if i == 0:
            w, n = a.furthest()
            a.new_session()
            a.goto(LevelIntro(a, w - 1, n - 1))
        elif i == 1:
            a.goto(LevelSelect(a))
        elif i == 2:
            a.goto(HowTo(a))
        elif i == 3:
            a.goto(Settings(a))
        else:
            a.running = False

    def draw(self, s):
        scenic_bg(self.app, s, self.t)
        ui.big_text(s, "WOOF QUEST", W // 2, 40 + int(math.sin(self.t * 0.05) * 3), 56, (255, 196, 70), thick=3)
        ui.text(s, "A 16-BIT PLATFORM ADVENTURE", W // 2, 64, 13, (255, 255, 255), "center")
        kit = S.kit("big", ["walk1", "walk2", "walk3", "walk2"][(self.t // 8) % 4])
        big = pygame.transform.scale(kit, (32, 48))
        s.blit(big, (40, H - 32 - 48))
        w = S.walker(0, (self.t // 10) % 2)
        s.blit(pygame.transform.scale(S.flipped(w), (32, 30)), (W - 72, H - 32 - 30))
        self.draw_menu(s, 86)
        ui.text(s, "ARROWS: CHOOSE    Z / ENTER: OK    M: SOUND " + ("ON" if self.app.muted else "OFF"), W // 2, H - 12, 11, (255, 255, 255), "center")


class LevelSelect(Scene):
    def __init__(self, app):
        super().__init__(app)
        u = app.save["unlocked"] - 1
        self.cx, self.cy = u % 4, u // 4

    def update(self, inp):
        self.t += 1
        for k, (dx, dy) in (("p_left", (-1, 0)), ("p_right", (1, 0)), ("p_up", (0, -1)), ("p_down", (0, 1))):
            if inp[k]:
                self.cx = (self.cx + dx) % 4
                self.cy = (self.cy + dy) % 4
                audio.sfx("move")
        if inp["p_back"]:
            audio.sfx("back")
            self.app.goto(Title(self.app))
        elif inp["p_ok"]:
            idx = self.cy * 4 + self.cx
            if idx < self.app.save["unlocked"]:
                audio.sfx("select")
                self.app.new_session()
                self.app.goto(LevelIntro(self.app, self.cy, self.cx))
            else:
                audio.sfx("bump")

    def draw(self, s):
        scenic_bg(self.app, s, self.t, self.cy)
        ui.big_text(s, "LEVEL SELECT", W // 2, 16, 30, (255, 196, 70))
        sv = self.app.save
        for wy in range(4):
            ui.text(s, "%d  %s" % (wy + 1, WORLD_NAMES[wy]), 30, 38 + wy * 36, 12, (255, 255, 255))
            for lx in range(4):
                idx = wy * 4 + lx
                x = 200 + lx * 42
                y = 36 + wy * 36
                sel = (lx, wy) == (self.cx, self.cy)
                pygame.draw.rect(s, (24, 16, 32), (x - 1, y - 1, 36, 30))
                unlocked = idx < sv["unlocked"]
                col = (240, 170, 60) if unlocked else (90, 90, 110)
                if sel:
                    col = (255, 240, 140) if unlocked else (150, 150, 170)
                pygame.draw.rect(s, col, (x, y, 34, 28))
                label = "%d-%d" % (wy + 1, lx + 1) if lx < 3 else "CASTLE"
                if unlocked:
                    ui.text(s, label, x + 17, y + 4, 11 if lx == 3 else 13, (40, 24, 30), "center", outline=False)
                    if idx in sv["cleared"]:
                        s.blit(S.gem(0), (x + 13, y + 17))
                else:
                    pygame.draw.rect(s, (60, 60, 76), (x + 11, y + 12, 12, 10))
                    pygame.draw.arc(s, (60, 60, 76), (x + 12, y + 5, 10, 12), 0, math.pi, 2)
        ui.text(s, "ARROWS: PICK    Z: PLAY    X: BACK", W // 2, H - 12, 11, (255, 255, 255), "center")


class LevelIntro(Scene):
    def __init__(self, app, world, num):
        super().__init__(app)
        self.world, self.num = world, num
        audio.stop_music()

    def update(self, inp):
        self.t += 1
        if self.t > 150 or (self.t > 30 and inp["p_ok"]):
            self.app.goto(Playing(self.app, self.world, self.num))

    def draw(self, s):
        s.fill((14, 10, 22))
        ui.big_text(s, "WORLD %d-%d" % (self.world + 1, self.num + 1), W // 2, 66, 40, (255, 196, 70))
        name = WORLD_NAMES[self.world] + (" - CASTLE" if self.num == 3 else "")
        ui.text(s, name, W // 2, 92, 14, (255, 255, 255), "center")
        kit = S.kit("small", "stand")
        s.blit(pygame.transform.scale(kit, (32, 32)), (W // 2 - 40, 120))
        ui.text(s, "x  %d" % self.app.session.lives, W // 2 + 4, 130, 18, (255, 255, 255))


class Playing(Scene):
    def __init__(self, app, world, num):
        super().__init__(app)
        self.world, self.num = world, num
        self.play = LevelPlay(app.session, world, num)

    def update(self, inp):
        r = self.play.update(inp)
        a = self.app
        ss = a.session
        if r == "clear":
            ss.form = self.play.player.form
            ss.checkpoint = None
            idx = level_index(self.world, self.num)
            sv = a.save
            if idx not in sv["cleared"]:
                sv["cleared"].append(idx)
            sv["unlocked"] = max(sv["unlocked"], min(16, idx + 2))
            write_save(sv)
            if idx >= 15:
                a.goto(Ending(a))
            else:
                nxt = idx + 1
                a.goto(LevelIntro(a, nxt // 4, nxt % 4))
        elif r == "dead":
            ss.lives -= 1
            ss.form = 0
            if ss.lives <= 0:
                a.goto(GameOver(a))
            else:
                a.goto(LevelIntro(a, self.world, self.num))
        elif r == "restart":
            ss.form = 0
            a.goto(LevelIntro(a, self.world, self.num))
        elif r == "quit":
            a.goto(Title(a))

    def draw(self, s):
        self.play.draw(s)


class GameOver(Scene):
    def __init__(self, app):
        super().__init__(app)
        audio.stop_music()
        audio.sfx("gameover")

    def update(self, inp):
        self.t += 1
        if self.t > 60 and (inp["p_ok"] or self.t > 300):
            self.app.goto(Title(self.app))

    def draw(self, s):
        s.fill((10, 6, 14))
        ui.big_text(s, "GAME OVER", W // 2, 80, 48, (230, 70, 70))
        ui.text(s, "SCORE %d" % self.app.session.score, W // 2, 116, 14, (255, 255, 255), "center")
        ui.text(s, "Your unlocked levels are saved.", W // 2, 140, 12, (200, 200, 220), "center")
        if self.t > 60:
            ui.text(s, "PRESS Z", W // 2, 170, 13, (255, 230, 120), "center")


class Ending(Scene):
    def __init__(self, app):
        super().__init__(app)
        audio.play_music("ending")

    def update(self, inp):
        self.t += 1
        if self.t > 120 and inp["p_ok"]:
            self.app.goto(Title(self.app))

    def draw(self, s):
        scenic_bg(self.app, s, self.t, 0)
        ui.big_text(s, "YOU SAVED THE KINGDOM!", W // 2, 40, 30, (255, 196, 70))
        lines = ["King Cinderhog is defeated and the four lands are free.",
                 "Thanks for playing WOOF QUEST!", "",
                 "FINAL SCORE  %d" % self.app.session.score]
        for i, l in enumerate(lines):
            ui.text(s, l, W // 2, 70 + i * 16, 13, (255, 255, 255), "center")
        kit = S.kit("big", "jump" if (self.t // 20) % 2 else "stand")
        s.blit(pygame.transform.scale(kit, (32, 48)), (W // 2 - 16, H - 32 - 48 - (8 if (self.t // 20) % 2 else 0)))
        if self.t > 120:
            ui.text(s, "PRESS Z", W // 2, 150, 13, (255, 230, 120), "center")


class HowTo(Scene):
    def update(self, inp):
        self.t += 1
        if inp["p_ok"] or inp["p_back"]:
            audio.sfx("back")
            self.app.goto(Title(self.app))

    def draw(self, s):
        scenic_bg(self.app, s, self.t, 2)
        panel = pygame.Surface((W - 40, H - 30), pygame.SRCALPHA)
        panel.fill((20, 14, 30, 210))
        s.blit(panel, (20, 12))
        ui.big_text(s, "HOW TO PLAY", W // 2, 26, 28, (255, 196, 70))
        rows = [("MOVE", "LEFT / RIGHT ARROWS"), ("JUMP", "Z  or  SPACE  or  UP  (hold = higher)"),
                ("RUN / THROW FIRE", "HOLD X"), ("CROUCH", "DOWN (when big)"), ("PAUSE", "ENTER or ESC"), ("SOUND ON/OFF", "M")]
        for i, (a, b) in enumerate(rows):
            ui.text(s, a, 40, 46 + i * 15, 13, (255, 220, 150))
            ui.text(s, b, 170, 46 + i * 15, 13, (255, 255, 255))
        tips = [(S.item("berry"), "Berry: grow big"), (S.item("flower"), "Fire flower: throw fire"),
                (S.item("star"), "Star: invincible"), (S.item("leaf"), "Green leaf: extra life")]
        for i, (spr, t) in enumerate(tips):
            x = 40 + (i % 2) * 170
            y = 134 + (i // 2) * 20
            s.blit(spr, (x, y))
            ui.text(s, t, x + 20, y + 2, 12, (255, 255, 255))
        ui.text(s, "Jump on enemies. Hit gold blocks from below. Reach the flag!", W // 2, 176, 12, (200, 230, 255), "center")
        ui.text(s, "PRESS Z TO GO BACK", W // 2, H - 14, 11, (255, 230, 120), "center")


class Settings(Menu):
    def options(self):
        sv = self.app.save
        return ["SOUND ON/OFF (M KEY):  " + ("OFF" if self.app.muted else "ON"),
                "MUSIC  < %d >" % sv["music"], "SOUND  < %d >" % sv["sfx"],
                "FULLSCREEN  " + ("ON" if sv["fullscreen"] else "OFF"), "ERASE SAVE", "BACK"]

    def change(self, i, d):
        sv = self.app.save
        if i == 0:
            self.app.toggle_mute()
            return
        if i == 1:
            sv["music"] = max(0, min(10, sv["music"] + d))
        elif i == 2:
            sv["sfx"] = max(0, min(10, sv["sfx"] + d))
        elif i == 3:
            self.app.toggle_fullscreen()
        if not self.app.muted:
            audio.set_volumes(sv["music"], sv["sfx"])
        audio.sfx("move")
        write_save(sv)

    def choose(self, i):
        if i in (0, 1, 2, 3):
            self.change(i, 1)
        elif i == 4:
            sv = self.app.save
            sv["unlocked"] = 1
            sv["cleared"] = []
            write_save(sv)
            audio.sfx("break")
        else:
            self.back()

    def back(self):
        audio.sfx("back")
        write_save(self.app.save)
        self.app.goto(Title(self.app))

    def draw(self, s):
        scenic_bg(self.app, s, self.t, 1)
        ui.big_text(s, "SETTINGS", W // 2, 40, 34, (255, 196, 70))
        self.draw_menu(s, 80)
        ui.text(s, "UP/DOWN: CHOOSE   LEFT/RIGHT: CHANGE   X: BACK", W // 2, H - 12, 11, (255, 255, 255), "center")


# =============================================================== app
class App:
    def __init__(self, headless=False):
        self.save = load_save()
        pygame.init()
        audio.init()
        self.muted = True  # always start muted; press M to turn sound on
        audio.set_volumes(0, 0)
        pygame.display.set_caption(TITLE)
        flags = pygame.SCALED
        if self.save["fullscreen"] and not headless:
            flags |= pygame.FULLSCREEN
        self.screen = pygame.display.set_mode((W, H), flags)
        self.canvas = pygame.Surface((W, H))
        self.clock = pygame.time.Clock()
        self.prev = {k: False for k in KEYS}
        self.bgs = {}
        self.tile_sets = {}
        self.session = Session()
        self.running = True
        self.scene = Title(self)

    def furthest(self):
        u = min(16, self.save["unlocked"]) - 1
        return u // 4 + 1, u % 4 + 1

    def new_session(self):
        self.session = Session()

    def goto(self, scene):
        self.scene = scene

    def toggle_mute(self):
        self.muted = not self.muted
        if self.muted:
            audio.set_volumes(0, 0)
        else:
            audio.set_volumes(self.save["music"], self.save["sfx"])
            audio.sfx("select")

    def toggle_fullscreen(self):
        self.save["fullscreen"] = not self.save["fullscreen"]
        try:
            pygame.display.toggle_fullscreen()
        except Exception:
            pass
        write_save(self.save)

    def read_input(self, keys):
        inp = {}
        for name, ks in KEYS.items():
            held = any(keys[k] for k in ks)
            inp[name] = held
            inp["p_" + name] = held and not self.prev[name]
            self.prev[name] = held
        return inp

    def step(self, events, keys):
        for e in events:
            if e.type == pygame.QUIT:
                self.running = False
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
                self.toggle_fullscreen()
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_m:
                self.toggle_mute()
        inp = self.read_input(keys)
        self.scene.update(inp)
        self.scene.draw(self.canvas)

    def run(self):
        while self.running:
            events = pygame.event.get()
            self.step(events, pygame.key.get_pressed())
            self.screen.blit(self.canvas, (0, 0))
            pygame.display.flip()
            self.clock.tick(FPS)
        write_save(self.save)
        pygame.quit()


def main():
    App().run()
