"""Hand-made 16-bit style pixel sprites, built from text grids + palettes."""
import pygame

OUT = (36, 22, 34)

KIT_PAL = {
    "k": OUT, "o": (214, 150, 74), "O": (160, 98, 46), "y": (244, 200, 130),
    "w": (250, 238, 214), "W": (214, 192, 160), "e": (28, 18, 30), "p": (40, 24, 28),
    "r": (222, 46, 62), "R": (150, 26, 46), "b": (246, 228, 196), "B": (200, 172, 140),
    "E": (120, 70, 40),
}
KIT_FIRE_PAL = dict(KIT_PAL, o=(250, 246, 236), O=(206, 190, 178), y=(255, 255, 255), w=(255, 214, 120),
                    r=(70, 120, 240), R=(40, 70, 170), b=(222, 46, 62), B=(150, 26, 46), E=(230, 90, 60))

# a floppy-eared dog, facing right
HEAD = [
    "....kkkkkkk.....",
    "...koyyoooOk....",
    "..kEkoooooooOk..",
    ".kEEkooooeooOkk.",
    ".kEEkoooooowwwpk",
    ".kEEkOooowwwwwk.",
    "..kEkOOoooWWkk..",
    "...kkOOOoookk...",
    "...kkkrrrrrk....",
]

SMALL_BODY = [
    "kyk.krrrrrRk....",
    "kok.kwoooook....",
    ".kokkwooooOk....",
    "..kkkwwoooOk....",
]
SMALL_LEGS = {
    "stand": ["....koOk.koOk...",
              "....kbbk.kbbk...",
              "....kkkk.kkkk..."],
    "walk1": ["...koOk...koOk..",
              "..kbbk.....kbbk.",
              "..kkk.......kkk."],
    "walk2": [".....koOkoOk....",
              ".....kbbkbbk....",
              "....kkkkkkkkk..."],
    "walk3": ["....koOk.koOk...",
              "...kbbk...kbbk..",
              "...kkk.....kkk.."],
    "jump":  ["...koOk...koOkk.",
              "..kbbk.....kbbk.",
              "...kk.......kk.."],
}

BIG_BODY = [
    "kyk..krrrrrRk...",
    "kok..kRrrrrrk...",
    ".kok.kwoooooOk..",
    ".kook.kwooooOk..",
    "..kokkwwoooookk.",
    "...kkkwwwooookyk",
    ".....kwwwoooOkk.",
    ".....kwwooooOk..",
    "......kooooOk...",
    "......kkkkkkk...",
]
BIG_LEGS = {
    "stand": ["......koOkoOk...",
              "......koOkoOk...",
              "......kbbkbbk...",
              ".....kbbbkbbbk..",
              ".....kkkkkkkkk.."],
    "walk1": [".....koOk.koOk..",
              "....koOk...koOk.",
              "...kbbk.....kbbk",
              "...kbbk.....kbbk",
              "...kkkk.....kkkk"],
    "walk2": ["......koOkoOk...",
              "......koOkoOk...",
              "......kbbkbbk...",
              "......kbbkbbk...",
              ".....kkkkkkkkk.."],
    "walk3": [".....koOk.koOk..",
              ".....koOk..koOk.",
              "....kbbk....kbbk",
              "....kbbk....kbbk",
              "....kkkk....kkkk"],
    "jump":  [".....koOk..koOk.",
              "....koOk....koOk",
              "...kbbk.....kbbk",
              "...kkk......kkk.",
              "................"],
}

# --------------------------------------------------------------- enemies
# a squirrel with a big curled tail, facing left
WALKER = [
    "..........kkkk..",
    ".........kCCCCk.",
    "..kk....kCCccCCk",
    ".kCCk...kCcCCCCk",
    "kCCCCk...kCCCCCk",
    "kCewCCk..kCCCCk.",
    "kCwwCCCk.kCCCk..",
    "keCCCCCCkkCCk...",
    ".kkBBCCCCCCCk...",
    "...kBBBCCCCk....",
    "...kBBBBCCCk....",
    "....kBBBCCk.....",
    ".....kkkkk......",
]
WALKER_FEET = [
    ["..kFFk....kFFk..", ".kFFFFk..kFFFFk.", ".kkkkkk..kkkkkk."],
    [".kFFk......kFFk.", "kFFFFk....kFFFFk", "kkkkkk....kkkkkk"],
]
WALKER_PALS = [
    {"k": OUT, "C": (190, 96, 44), "c": (232, 146, 76), "B": (250, 226, 190), "w": (250, 250, 250),
     "e": (20, 14, 20), "F": (120, 60, 30)},
    {"k": OUT, "C": (210, 150, 84), "c": (242, 204, 136), "B": (255, 240, 212), "w": (250, 250, 250),
     "e": (20, 14, 20), "F": (150, 96, 48)},
    {"k": OUT, "C": (126, 132, 150), "c": (182, 188, 204), "B": (246, 248, 255), "w": (255, 255, 255),
     "e": (20, 14, 20), "F": (78, 82, 100)},
    {"k": OUT, "C": (74, 46, 50), "c": (255, 130, 50), "B": (140, 86, 74), "w": (255, 230, 120),
     "e": (255, 70, 30), "F": (44, 28, 32)},
]

SNAIL = [
    "......kkkkk.....",
    "....kkSSSSSkk...",
    "...kSSsssssSSk..",
    "..kSSskkkkksSSk.",
    "..kSsskSSSkssSk.",
    "..kSskSsssSksSk.",
    "..kSskSskSSksSk.",
    "..kSssksSSkssSk.",
    "..kSSsskkksSSk..",
    "...kSSsssssSk...",
    "kk..kkSSSSSkk...",
    "kGk...kkkkk.....",
    "kgGk.kkkkkkkkkk.",
    "kGGGkGGGGGGGGGk.",
    ".kGGGGGGGGGGGGk.",
    "..kkkkkkkkkkkk..",
]
SHELL = [
    "................",
    "................",
    "................",
    "......kkkkk.....",
    "....kkSSSSSkk...",
    "...kSSsssssSSk..",
    "..kSSskkkkksSSk.",
    "..kSsskSSSkssSk.",
    "..kSskSsssSksSk.",
    "..kSskSskSSksSk.",
    "..kSssksSSkssSk.",
    "..kSSsskkksSSk..",
    "...kSSsssssSk...",
    "....kkSSSSSkk...",
    "....kWWWWWWWk...",
    ".....kkkkkkk....",
]
SNAIL_PAL = {"k": OUT, "S": (210, 60, 70), "s": (250, 150, 120), "G": (150, 210, 110), "g": (20, 20, 20),
             "W": (240, 220, 190)}

FLYER = [
    "................",
    "..kkk......kkk..",
    ".kAAAk....kAAAk.",
    ".kAaAAk..kAAaAk.",
    "..kAAAkkkkAAAk..",
    "...kkkVVVVkkk...",
    "....kVVvvVVk....",
    "...kVVVVVVVek...",
    "...kVvVVVVVwk...",
    "...kVVVVVVVVk...",
    "....kVVVVVVk....",
    ".....kkkkkk.....",
    "......k..k......",
]
FLYER2_TOP = [
    "................",
    "................",
    "................",
    "................",
    ".kkkkk....kkkkk.",
]
FLYER_PAL = {"k": OUT, "A": (200, 230, 255), "a": (255, 255, 255), "V": (120, 70, 200), "v": (180, 140, 250),
             "e": (20, 14, 20), "w": (250, 250, 250)}

SPIKY = [
    "....k..k..k.....",
    "...kXkkXkkXk....",
    "..kXXXXXXXXXk.k.",
    ".kXXXXXXXXXXXkXk",
    "kXXXXXXXXXXXXXk.",
    ".kXXXXXXXXXXXXk.",
    "kXXXXXXXXXXXHHk.",
    ".kXXXXXXXXXHHeHk",
    "kXXXXXXXXXXHHHHp",
    ".kXXXXXXXXXHHHk.",
    "..kkXXXXXXkkkk..",
    "...kHHk.kHHk....",
    "...kkkk.kkkk....",
]
SPIKY_PAL = {"k": OUT, "X": (90, 60, 110), "H": (240, 200, 160), "e": (20, 14, 20), "p": (40, 20, 30)}

PLANT = [
    "..kkkkkk........",
    ".kPPPPPPkk......",
    "kPPpPPPPPPk.....",
    "kPPPPPPPPPPk....",
    "kPpPPPPPPwwk....",
    "kPPPPPPwkwk.....",
    "kPPPPPPkk.......",
    "kPPPPPPwkwk.....",
    "kPpPPPPPPwwk....",
    "kPPPPPPPPPPk....",
    ".kPPPPPPPPk.....",
    "..kkkLLkkk......",
    ".....kLk........",
    "..kk.kLk.kk.....",
    ".kLLkkLkkLLk....",
    "..kLLLLLLLk.....",
    "....kLLLk.......",
]
PLANT_PAL = {"k": OUT, "P": (140, 70, 200), "p": (140, 70, 200), "w": (255, 240, 200), "L": (40, 150, 130)}

# --------------------------------------------------------------- items
BERRY = [
    ".......kk.......",
    "......kLLk......",
    "....kkkLkkk.....",
    "...kLLLkLLLk....",
    "..kkkkkkkkkkk...",
    ".kRRRRRRRRRRRk..",
    "kRRrRRRRRRRRRRk.",
    "kRrrRRRRRRRRRRk.",
    "kRRRRRRRwkRwkRk.",
    "kRRRRRRRekRekRk.",
    "kRRRRRRRRRRRRRk.",
    ".kRRRRRRRRRRRk..",
    "..kRRRRRRRRRk...",
    "...kkkkkkkkk....",
]
BERRY_PAL = {"k": OUT, "R": (130, 60, 200), "r": (210, 170, 255), "L": (70, 180, 80), "w": (255, 255, 255),
             "e": (20, 14, 20)}

FLOWER = [
    "....kk..kk......",
    "...kFFkkFFk.....",
    "..kFFFFFFFFk....",
    ".kFFfYYYYfFFk...",
    ".kFfYYYYYYfFk...",
    "..kFYYeYeYFk....",
    "..kFYYYYYYFk....",
    "...kFFFFFFk.....",
    "....kkLLkk......",
    ".kk..kLLk..kk...",
    "kLLk.kLLk.kLLk..",
    ".kLLkkLLkkLLk...",
    "..kLLLLLLLLk....",
    "....kkkkkk......",
]
FLOWER_PAL = {"k": OUT, "F": (240, 90, 40), "f": (255, 200, 60), "Y": (255, 240, 150), "e": (20, 14, 20),
              "L": (60, 170, 70)}

STAR = [
    ".......kk.......",
    "......kYYk......",
    "......kYYk......",
    ".....kYYYYk.....",
    "kkkkkkYYYYkkkkkk",
    "kYYYYYYYYYYYYYYk",
    ".kYYYYekkeYYYYk.",
    "..kYYYekkeYYYk..",
    "...kYYYYYYYYk...",
    "...kYYYYYYYYk...",
    "..kYYYYkkYYYYk..",
    "..kYYYk..kYYYk..",
    ".kYYkk....kkYYk.",
    ".kkk........kkk.",
]
STAR_PAL = {"k": OUT, "Y": (255, 226, 60), "e": (20, 14, 20)}

LEAF = [
    ".........kkk....",
    ".......kkLLk....",
    ".....kkLLLLk....",
    "....kLLlLLLk....",
    "...kLLlLLLLk....",
    "..kLLlLLLLk.....",
    "..kLlLLLLLk.....",
    ".kLlLLLLLk......",
    ".kLlLLLLk.......",
    ".klLLLkk........",
    "kkkkkk..........",
    "kk..............",
]
LEAF_PAL = {"k": OUT, "L": (70, 200, 90), "l": (200, 255, 170)}

GEM_FRAMES = [
    ["..kkkk..", ".kGGggk.", "kGGGGggk", "kGGGGGgk", "kGGGGGGk", ".kGGGGk.", "..kGGk..", "...kk..."],
    ["...kk...", "..kGgk..", ".kGGGgk.", ".kGGGGk.", ".kGGGGk.", "..kGGk..", "..kGGk..", "...kk..."],
    ["...kk...", "...kk...", "..kGGk..", "..kGGk..", "..kGGk..", "..kGGk..", "...kk...", "...kk..."],
    ["...kk...", "..kgGk..", ".kgGGGk.", ".kGGGGk.", ".kGGGGk.", "..kGGk..", "..kGGk..", "...kk..."],
]
GEM_PAL = {"k": OUT, "G": (60, 210, 240), "g": (220, 255, 255)}

BOSS = [
    "......kk......kk......kk........",
    ".....kAAk....kAAk....kAAk.......",
    "....kAAAAkkkkAAAAkkkkAAAAk......",
    "....kMMMMMMMMMMMMMMMMMMMMk......",
    "...kMMmmmmmmmmmmmmmmmmmMMMk.....",
    "..kMMMMMMMMMMMMMMMMMMMMMMMMk....",
    "..kHHHHHHHHHHHHHHHHHHHHHHHHHk...",
    ".kHHHHHHHHHHHHHHHHHHHHHHHHHHHk..",
    ".kHHHHHHHHHHHHHHHkkkHHHHHkkkHk..",
    ".kHHHHHHHHHHHHHHkwwekHHHkwwekk..",
    ".kHHHHHHHHHHHHHHkwwekHHHkwwekk..",
    ".kHHHHHHHHHHHHHHHkkkHHHHHkkkHk..",
    ".kHHHHHHHHHHHHHHHHHHHHHHHHHHHk..",
    ".kHHHHHHHHHHHHHHHHHSSSSSSSSHHk..",
    ".kHHHHHHHHHHHHHHHHSSnSSSSnSSHk..",
    "..kHHHHHHHHHHHHHHHSSSSSSSSSSk...",
    "..kHHHHHHHHHHHHHHHHSSSSSSSSk....",
    "..kTTHHHHHHHHHHHHHHHwkHHwkHk....",
    "...kTTTHHHHHHHHHHHHHHHHHHHk.....",
    "...kTTTTTTTTTTTTTTTTTTTTTk......",
    "..kTTTTTGGTTTTTTTTTGGTTTTTk.....",
    "..kTTTTTGGTTTTTTTTTGGTTTTTk.....",
    "..kTTTTTTTTTTTTTTTTTTTTTTTk.....",
    "...kTTTTTTTTTTTTTTTTTTTTTk......",
    "....kkTTTTTTTTTTTTTTTTTkk.......",
    "......kHHHk.......kHHHk.........",
    "......kHHHk.......kHHHk.........",
    ".....kBBBBBk.....kBBBBBk........",
    ".....kkkkkkk.....kkkkkkk........",
]
BOSS_PALS = [
    {"k": OUT, "A": (250, 210, 60), "M": (220, 180, 40), "m": (255, 240, 150), "H": (150, 100, 70),
     "w": (255, 255, 255), "e": (200, 20, 20), "S": (230, 150, 140), "n": (60, 30, 30), "T": (120, 120, 140),
     "G": (250, 210, 60), "B": (70, 50, 40)},
    {"k": OUT, "A": (250, 210, 60), "M": (220, 180, 40), "m": (255, 240, 150), "H": (200, 140, 80),
     "w": (255, 255, 255), "e": (200, 20, 20), "S": (240, 180, 150), "n": (60, 30, 30), "T": (190, 60, 50),
     "G": (250, 210, 60), "B": (90, 60, 40)},
    {"k": OUT, "A": (200, 240, 255), "M": (140, 200, 240), "m": (230, 250, 255), "H": (120, 130, 170),
     "w": (255, 255, 255), "e": (40, 120, 255), "S": (200, 200, 230), "n": (40, 40, 70), "T": (70, 90, 150),
     "G": (200, 240, 255), "B": (50, 50, 80)},
    {"k": OUT, "A": (255, 120, 40), "M": (40, 30, 40), "m": (120, 90, 110), "H": (90, 40, 50),
     "w": (255, 230, 120), "e": (255, 60, 20), "S": (160, 80, 80), "n": (30, 10, 10), "T": (50, 40, 50),
     "G": (255, 120, 40), "B": (30, 20, 30)},
]

CRUSHER = [
    "kkkkkkkkkkkkkkkkkkkkkkkk",
    "kQQQQQQQQQQQQQQQQQQQQQQk",
    "kQqqqqqqqqqqqqqqqqqqqQQk",
    "kQqQQQQQQQQQQQQQQQQQqQQk",
    "kQqQkkkkkQQQQQQkkkkkqQQk",
    "kQqQkwwekQQQQQQkewwkqQQk",
    "kQqQkwwekQQQQQQkewwkqQQk",
    "kQqQkkkkkQQQQQQkkkkkqQQk",
    "kQqQQQQQQQQQQQQQQQQQqQQk",
    "kQqQQQQQQQQQQQQQQQQQqQQk",
    "kQqQQQkkkkkkkkkkkQQQqQQk",
    "kQqQQkwkwkwkwkwkwkQQqQQk",
    "kQqQQkkkkkkkkkkkkkQQqQQk",
    "kQqQQQQQQQQQQQQQQQQQqQQk",
    "kQQQQQQQQQQQQQQQQQQQQQQk",
    "kkkkkkkkkkkkkkkkkkkkkkkk",
]
CRUSHER_PAL = {"k": OUT, "Q": (120, 130, 160), "q": (180, 190, 220), "w": (255, 255, 255), "e": (20, 14, 20)}


# --------------------------------------------------------------- builder
_cache = {}


def grid_surface(rows, pal, scale=1):
    key = (tuple(rows), tuple(sorted(pal.items())), scale)
    s = _cache.get(key)
    if s:
        return s
    h = len(rows)
    w = max(len(r) for r in rows)
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != "." and ch in pal:
                s.set_at((x, y), pal[ch])
    if scale != 1:
        s = pygame.transform.scale(s, (w * scale, h * scale))
    _cache[key] = s
    return s


def flipped(s):
    key = ("flip", id(s))
    f = _cache.get(key)
    if f is None:
        f = pygame.transform.flip(s, True, False)
        _cache[key] = f
    return f


def white(s):
    key = ("white", id(s))
    f = _cache.get(key)
    if f is None:
        m = pygame.mask.from_surface(s)
        f = m.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
        _cache[key] = f
    return f


def kit(form, frame, fire=False):
    pal = KIT_FIRE_PAL if fire else KIT_PAL
    if form == "small":
        rows = HEAD[:8] + SMALL_BODY[:] + SMALL_LEGS[frame]
        # 8 + 4 + 3 = 15 -> pad top
        rows = ["................"] + rows
    else:
        rows = HEAD + BIG_BODY + BIG_LEGS[frame]
    return grid_surface(rows, pal)


def kit_dead():
    rows = ["................"] + HEAD[:8] + SMALL_BODY + SMALL_LEGS["jump"]
    rows[4] = ".kEEkoooxoxoOkk."
    rows[5] = ".kEEkooooxowwwpk"
    return grid_surface(rows, dict(KIT_PAL, x=OUT))


def walker(theme, frame):
    rows = WALKER + WALKER_FEET[frame]
    return grid_surface(rows, WALKER_PALS[theme])


def walker_flat(theme):
    rows = ["................"] * 11 + ["..........kkkk..", ".kk.....kkCCCCk.", "kCCkkkkkCCcCCk..",
                                      "kCekBBBBCCCCk...", ".kkkkkkkkkkk...."]
    return grid_surface(rows, WALKER_PALS[theme])


def snail(frame):
    rows = list(SNAIL)
    if frame:
        rows[13] = "kGGGkGGGGGGGGGGk"
        rows[14] = ".kGGGGGGGGGGGGGk"
    return grid_surface(rows, SNAIL_PAL)


def shell():
    return grid_surface(SHELL, SNAIL_PAL)


def flyer(frame):
    rows = list(FLYER)
    if frame:
        rows = FLYER2_TOP + FLYER[5:]
    return grid_surface(rows, FLYER_PAL)


def spiky(frame):
    rows = list(SPIKY)
    if frame:
        rows[11] = "..kHHk...kHHk..."
        rows[12] = "..kkkk...kkkk..."
    return grid_surface(rows, SPIKY_PAL)


def plant(frame):
    rows = list(PLANT)
    if frame:
        rows[4] = "kPpPPPPPPPPk...."
        rows[5] = "kPPPPPPPkkkk...."
        rows[6] = "kPPPPPPPwwwk...."
        rows[7] = "kPPPPPPPkkkk...."
        rows[8] = "kPpPPPPPPPPk...."
    return grid_surface(rows, PLANT_PAL)


def item(kind):
    if kind == "berry":
        return grid_surface(BERRY, BERRY_PAL)
    if kind == "flower":
        return grid_surface(FLOWER, FLOWER_PAL)
    if kind == "star":
        return grid_surface(STAR, STAR_PAL)
    if kind == "leaf":
        return grid_surface(LEAF, LEAF_PAL)


def gem(frame):
    return grid_surface(GEM_FRAMES[frame % 4], GEM_PAL)


def boss(world):
    return grid_surface(BOSS, BOSS_PALS[world % 4])


def crusher():
    return grid_surface(CRUSHER, CRUSHER_PAL)
