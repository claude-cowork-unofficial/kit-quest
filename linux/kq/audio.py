"""Chiptune sound effects and music, synthesized at startup (no audio files)."""
import math
import random
import threading
from array import array

import pygame

RATE = 22050
_ok = False
_channels = 1
_sfx = {}
_music = {}
_music_ready = threading.Event()
_current = None
_music_vol = 0.6
_sfx_vol = 0.8
_music_channel = None


def init():
    global _ok, _channels
    try:
        pygame.mixer.pre_init(RATE, -16, 1, 512)
        pygame.mixer.init(RATE, -16, 1, 512)
        info = pygame.mixer.get_init()
        if not info:
            return
        _channels = info[2]
        pygame.mixer.set_num_channels(24)
        _ok = True
    except Exception:
        _ok = False
        return
    _build_sfx()
    t = threading.Thread(target=_build_music, daemon=True)
    t.start()


def _to_sound(samples):
    if _channels == 2:
        st = array("h")
        for s in samples:
            st.append(s)
            st.append(s)
        samples = st
    return pygame.mixer.Sound(buffer=samples.tobytes())


def _clip(v):
    if v > 32000:
        return 32000
    if v < -32000:
        return -32000
    return int(v)


def _synth(dur, f0, f1=None, wave="square", vol=0.5, duty=0.5, decay=True, vib=0.0, noise_mix=0.0):
    n = int(RATE * dur)
    out = array("h", [0]) * n
    f1 = f0 if f1 is None else f1
    phase = 0.0
    rnd = random.Random(int(f0 * 7 + dur * 1000))
    nval = 0.0
    for i in range(n):
        t = i / n
        f = f0 + (f1 - f0) * t
        if vib:
            f *= 1 + vib * math.sin(i / RATE * 40)
        phase += f / RATE
        ph = phase % 1.0
        if wave == "square":
            v = 1.0 if ph < duty else -1.0
        elif wave == "tri":
            v = 4 * ph - 1 if ph < 0.5 else 3 - 4 * ph
        elif wave == "saw":
            v = 2 * ph - 1
        else:  # noise
            if int(phase * 2) != int((phase - f / RATE) * 2):
                nval = rnd.uniform(-1, 1)
            v = nval
        if noise_mix:
            v = v * (1 - noise_mix) + rnd.uniform(-1, 1) * noise_mix
        env = (1 - t) ** 1.5 if decay else 1.0
        if i < 40:
            env *= i / 40
        out[i] = _clip(v * env * vol * 32000)
    return out


def _mix(*parts):
    n = max(len(p) for p in parts)
    out = array("h", [0]) * n
    for p in parts:
        for i, s in enumerate(p):
            out[i] = _clip(out[i] + s)
    return out


def _concat(*parts):
    out = array("h")
    for p in parts:
        out.extend(p)
    return out


def _build_sfx():
    S = {}
    sq = lambda *a, **k: _synth(*a, **k)
    S["jump"] = _synth(0.16, 260, 820, "square", 0.22, 0.25)
    S["bigjump"] = _synth(0.18, 200, 640, "square", 0.24, 0.25)
    S["stomp"] = _concat(_synth(0.04, 600, 300, "square", 0.3), _synth(0.08, 300, 800, "square", 0.25, 0.25))
    S["kick"] = _mix(_synth(0.08, 900, 200, "noise", 0.3), _synth(0.06, 400, 120, "square", 0.25))
    S["gem"] = _concat(_synth(0.05, 988, None, "square", 0.2, 0.25, False), _synth(0.22, 1319, None, "square", 0.2, 0.25))
    S["oneup"] = _concat(*[_synth(0.07, f, None, "square", 0.22, 0.5, False) for f in (659, 784, 1319, 1047, 1175, 1568)])
    S["sprout"] = _synth(0.35, 200, 700, "square", 0.18, 0.5, vib=0.03)
    S["powerup"] = _concat(*[_synth(0.045, f, None, "square", 0.2, 0.25, False) for f in
                             (523, 659, 784, 1047, 587, 740, 880, 1175, 659, 831, 988, 1319)])
    S["shrink"] = _synth(0.4, 800, 200, "square", 0.22, 0.25, vib=0.05)
    S["die"] = _concat(_synth(0.12, 988, None, "square", 0.25, 0.5, False), _synth(0.1, 1, None, "square", 0.0),
                       *[_synth(0.11, f, None, "square", 0.22, 0.5, False) for f in (698, 698, 659, 587, 523)],
                       _synth(0.3, 392, 196, "tri", 0.3))
    S["break"] = _mix(_synth(0.25, 400, 80, "noise", 0.45), _synth(0.1, 150, 60, "square", 0.3))
    S["bump"] = _synth(0.08, 160, 90, "square", 0.3)
    S["fire"] = _synth(0.08, 1200, 300, "square", 0.18, 0.125)
    S["thud"] = _mix(_synth(0.3, 120, 40, "noise", 0.6), _synth(0.25, 80, 40, "square", 0.4))
    S["bosshit"] = _concat(_synth(0.06, 300, 100, "square", 0.35), _synth(0.2, 200, 60, "noise", 0.4))
    S["checkpoint"] = _concat(*[_synth(0.06, f, None, "tri", 0.3, decay=False) for f in (784, 988, 1175, 1568)])
    S["goal"] = _synth(0.9, 1600, 300, "square", 0.18, 0.25)
    S["clear"] = _concat(*[_synth(0.13, f, None, "square", 0.22, 0.5, False) for f in (523, 659, 784, 1047, 784)],
                         _synth(0.5, 1047, None, "square", 0.22, 0.5, vib=0.01))
    S["tick"] = _synth(0.03, 1760, None, "square", 0.12, 0.5)
    S["hurry"] = _concat(*[_synth(0.08, f, None, "square", 0.22, 0.5, False) for f in (1047, 1175, 1319) * 2])
    S["pause"] = _concat(_synth(0.06, 1319, None, "square", 0.2, 0.5, False), _synth(0.06, 988, None, "square", 0.2, 0.5))
    S["move"] = _synth(0.04, 660, None, "square", 0.15, 0.5)
    S["select"] = _concat(_synth(0.05, 784, None, "square", 0.2, 0.5, False), _synth(0.09, 1175, None, "square", 0.2))
    S["back"] = _synth(0.08, 500, 300, "square", 0.18)
    S["gameover"] = _concat(*[_synth(0.2, f, None, "tri", 0.35, decay=False) for f in (523, 392, 330)],
                            _synth(0.6, 262, 200, "tri", 0.35))
    for k, v in S.items():
        _sfx[k] = _to_sound(v)


NOTE = {n: i for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}


def _freq(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def _render_track(seed, bpm, root, prog, scale, lead_duty=0.25, bars=8, drum_style=0):
    """Algorithmic chiptune: arpeggio + bass + melody + noise drums."""
    rnd = random.Random(seed)
    spb = 60.0 / bpm / 4  # seconds per 16th
    steps = bars * 16
    n16 = int(RATE * spb)
    total = n16 * steps
    buf = [0.0] * total

    def add_note(start, length, midi, wave, vol, duty=0.5):
        f = _freq(midi)
        n = int(length * n16)
        s0 = start * n16
        period = RATE / f
        for i in range(n):
            idx = s0 + i
            if idx >= total:
                break
            ph = (i % period) / period
            if wave == "square":
                v = 1.0 if ph < duty else -1.0
            else:
                v = 4 * ph - 1 if ph < 0.5 else 3 - 4 * ph
            env = 1.0 - 0.6 * (i / n)
            buf[idx] += v * vol * env

    def add_noise(start, length, vol):
        n = int(length * n16 * 0.6)
        s0 = start * n16
        r = random.Random(start)
        val = 0
        for i in range(n):
            idx = s0 + i
            if idx >= total:
                break
            if i % 3 == 0:
                val = r.uniform(-1, 1)
            buf[idx] += val * vol * (1 - i / n) ** 2

    # build melody motif (2 bars) reused with variation
    motif = []
    pos = 0
    rhythms = [[4, 2, 2, 4, 2, 2], [2, 2, 2, 2, 4, 4], [3, 3, 2, 4, 4], [6, 2, 4, 2, 2], [2, 4, 2, 4, 4]]
    while pos < 32:
        for r in rnd.choice(rhythms):
            if pos >= 32:
                break
            motif.append((pos, min(r, 32 - pos), rnd.choice([0, 1, 2, 2, 3, 4, 4, 5, 6, 7])))
            pos += r
    for bar in range(bars):
        chord = prog[bar % len(prog)]
        croot = root + scale[chord % len(scale)] + 12 * (chord // len(scale))
        triad = [croot, croot + (scale[(chord + 2) % 7] - scale[chord % 7]) % 12,
                 croot + (scale[(chord + 4) % 7] - scale[chord % 7]) % 12]
        b0 = bar * 16
        # bass
        for k in range(0, 16, 4):
            add_note(b0 + k, 3, croot - 24 + (12 if k == 8 else 0), "tri", 0.30)
        # arpeggio
        for k in range(16):
            add_note(b0 + k, 1, triad[k % 3] + 12, "square", 0.07, 0.125)
        # drums
        for k in range(16):
            if drum_style == 0:
                if k % 8 == 0:
                    add_noise(b0 + k, 2, 0.35)
                elif k % 8 == 4:
                    add_noise(b0 + k, 2, 0.22)
                elif k % 2 == 0:
                    add_noise(b0 + k, 1, 0.06)
            else:
                if k % 4 == 0:
                    add_noise(b0 + k, 2, 0.30)
                elif k % 2 == 1:
                    add_noise(b0 + k, 1, 0.07)
    # melody over 2-bar phrases
    for phrase in range(bars // 2):
        var = phrase % 4
        for (p, length, deg) in motif:
            d = deg + (2 if var == 1 else 0) + (-1 if var == 3 else 0)
            if var == 2 and rnd.random() < 0.3:
                d += rnd.choice([-1, 1])
            midi = root + 12 + scale[d % 7] + 12 * (d // 7)
            add_note(phrase * 32 + p, length * 0.9, midi, "square", 0.16, lead_duty)
    out = array("h", [0]) * total
    for i, v in enumerate(buf):
        out[i] = _clip(v * 26000)
    return out


MAJOR = [0, 2, 4, 5, 7, 9, 11]
MINOR = [0, 2, 3, 5, 7, 8, 10]
DORIAN = [0, 2, 3, 5, 7, 9, 10]

TRACKS = {
    "title": (5, 120, 60, [0, 5, 3, 4], MAJOR, 0.25, 8, 1),
    "grass": (21, 140, 62, [0, 3, 4, 0], MAJOR, 0.25, 8, 0),
    "desert": (33, 130, 57, [0, 6, 5, 6], MINOR, 0.5, 8, 1),
    "ice": (47, 118, 64, [0, 3, 5, 4], MAJOR, 0.125, 8, 1),
    "lava": (59, 150, 52, [0, 5, 6, 4], MINOR, 0.5, 8, 0),
    "castle": (63, 112, 50, [0, 1, 0, 6], MINOR, 0.25, 8, 1),
    "boss": (77, 170, 55, [0, 1, 0, 6], MINOR, 0.5, 8, 0),
    "star": (88, 190, 67, [0, 4, 0, 4], MAJOR, 0.25, 4, 0),
    "ending": (91, 110, 60, [0, 3, 4, 0], MAJOR, 0.25, 8, 1),
}


def _build_music():
    for name, args in TRACKS.items():
        try:
            _music[name] = _to_sound(_render_track(*args))
        except Exception:
            pass
        if name == "title":
            _music_ready.set()
            if _current == "title":
                _start("title")
    _music_ready.set()


def _start(name):
    global _music_channel
    snd = _music.get(name)
    if not snd:
        return
    if _music_channel:
        _music_channel.stop()
    _music_channel = snd.play(loops=-1)
    if _music_channel:
        _music_channel.set_volume(_music_vol * 0.55)


def play_music(name):
    global _current
    if not _ok:
        return
    if _current == name and _music_channel and _music_channel.get_busy():
        return
    _current = name
    if name in _music:
        _start(name)
    else:
        # will start when generated
        def waiter():
            import time
            for _ in range(200):
                if name in _music:
                    if _current == name:
                        _start(name)
                    return
                time.sleep(0.05)
        threading.Thread(target=waiter, daemon=True).start()


def stop_music():
    global _current
    _current = None
    if _music_channel:
        _music_channel.stop()


def set_volumes(music, sfx):
    global _music_vol, _sfx_vol
    _music_vol = music / 10.0
    _sfx_vol = sfx / 10.0
    if _music_channel:
        _music_channel.set_volume(_music_vol * 0.55)


def sfx(name, vol=1.0):
    if not _ok or _sfx_vol <= 0:
        return
    s = _sfx.get(name)
    if s:
        ch = s.play()
        if ch:
            ch.set_volume(min(1.0, _sfx_vol * vol))
