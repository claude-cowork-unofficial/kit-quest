// Woof Quest - WebAudio chiptune synth (same recipes as the desktop versions).
"use strict";
const KQAudio = (function () {
  const RATE = 22050;
  let ctx = null, master = null, musicGain = null, sfxGain = null;
  const sfx = {}, music = {};
  let musicVol = 0, sfxVol = 0, curName = null, wanted = null, curSrc = null, built = false;

  function prng(seed) { let s = (seed >>> 0) || 1; return () => { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; }; }
  const clip = (v) => Math.max(-1, Math.min(1, v));

  function synth(dur, f0, f1 = -1, wave = "square", vol = 0.5, duty = 0.5, decay = true, vib = 0) {
    const n = Math.trunc(RATE * dur), o = new Float32Array(n);
    if (f1 < 0) f1 = f0;
    let phase = 0, nval = 0; const rnd = prng(Math.trunc(f0 * 7 + dur * 1000));
    for (let i = 0; i < n; i++) {
      const t = i / n;
      let f = f0 + (f1 - f0) * t;
      if (vib) f *= 1 + vib * Math.sin(i / RATE * 40);
      const prev = phase; phase += f / RATE;
      const ph = phase % 1; let v;
      if (wave === "square") v = ph < duty ? 1 : -1;
      else if (wave === "tri") v = ph < 0.5 ? 4 * ph - 1 : 3 - 4 * ph;
      else if (wave === "saw") v = 2 * ph - 1;
      else { if (Math.trunc(phase * 2) !== Math.trunc(prev * 2)) nval = rnd() * 2 - 1; v = nval; }
      let env = decay ? Math.pow(1 - t, 1.5) : 1;
      if (i < 40) env *= i / 40;
      o[i] = clip(v * env * vol);
    }
    return o;
  }
  function mixS(...parts) { const o = new Float32Array(Math.max(...parts.map((p) => p.length))); for (const p of parts) for (let i = 0; i < p.length; i++) o[i] = clip(o[i] + p[i]); return o; }
  function cat(...parts) { const o = new Float32Array(parts.reduce((a, p) => a + p.length, 0)); let k = 0; for (const p of parts) { o.set(p, k); k += p.length; } return o; }
  function seq(dur, wave, vol, duty, decay, ...fs) { return cat(...fs.map((f) => synth(dur, f, -1, wave, vol, duty, decay))); }

  function buildSfx() {
    const S = sfx;
    S.jump = synth(0.16, 260, 820, "square", 0.22, 0.25);
    S.bigjump = synth(0.18, 200, 640, "square", 0.24, 0.25);
    S.stomp = cat(synth(0.04, 600, 300, "square", 0.3), synth(0.08, 300, 800, "square", 0.25, 0.25));
    S.kick = mixS(synth(0.08, 900, 200, "noise", 0.3), synth(0.06, 400, 120, "square", 0.25));
    S.gem = cat(synth(0.05, 988, -1, "square", 0.2, 0.25, false), synth(0.22, 1319, -1, "square", 0.2, 0.25));
    S.oneup = seq(0.07, "square", 0.22, 0.5, false, 659, 784, 1319, 1047, 1175, 1568);
    S.sprout = synth(0.35, 200, 700, "square", 0.18, 0.5, true, 0.03);
    S.powerup = seq(0.045, "square", 0.2, 0.25, false, 523, 659, 784, 1047, 587, 740, 880, 1175, 659, 831, 988, 1319);
    S.shrink = synth(0.4, 800, 200, "square", 0.22, 0.25, true, 0.05);
    S.die = cat(synth(0.12, 988, -1, "square", 0.25, 0.5, false), new Float32Array(Math.trunc(RATE * 0.1)),
      seq(0.11, "square", 0.22, 0.5, false, 698, 698, 659, 587, 523), synth(0.3, 392, 196, "tri", 0.3));
    S.break = mixS(synth(0.25, 400, 80, "noise", 0.45), synth(0.1, 150, 60, "square", 0.3));
    S.bump = synth(0.08, 160, 90, "square", 0.3);
    S.fire = synth(0.08, 1200, 300, "square", 0.18, 0.125);
    S.thud = mixS(synth(0.3, 120, 40, "noise", 0.6), synth(0.25, 80, 40, "square", 0.4));
    S.bosshit = cat(synth(0.06, 300, 100, "square", 0.35), synth(0.2, 200, 60, "noise", 0.4));
    S.checkpoint = seq(0.06, "tri", 0.3, 0.5, false, 784, 988, 1175, 1568);
    S.goal = synth(0.9, 1600, 300, "square", 0.18, 0.25);
    S.clear = cat(seq(0.13, "square", 0.22, 0.5, false, 523, 659, 784, 1047, 784), synth(0.5, 1047, -1, "square", 0.22, 0.5, true, 0.01));
    S.pause = cat(synth(0.06, 1319, -1, "square", 0.2, 0.5, false), synth(0.06, 988, -1, "square", 0.2, 0.5));
    S.move = synth(0.04, 660, -1, "square", 0.15, 0.5);
    S.select = cat(synth(0.05, 784, -1, "square", 0.2, 0.5, false), synth(0.09, 1175, -1, "square", 0.2));
    S.back = synth(0.08, 500, 300, "square", 0.18);
    S.gameover = cat(seq(0.2, "tri", 0.35, 0.5, false, 523, 392, 330), synth(0.6, 262, 200, "tri", 0.35));
  }

  const MAJOR = [0, 2, 4, 5, 7, 9, 11], MINOR = [0, 2, 3, 5, 7, 8, 10];
  const freq = (m) => 440 * Math.pow(2, (m - 69) / 12);
  function renderTrack(seed, bpm, root, prog, scale, leadDuty, bars, drumStyle) {
    const rnd = prng(seed), rint = (n) => Math.floor(rnd() * n);
    const spb = 60 / bpm / 4, steps = bars * 16, n16 = Math.trunc(RATE * spb), total = n16 * steps;
    const buf = new Float32Array(total);
    const addNote = (start, length, midi, wave, vol, duty) => {
      const period = RATE / freq(midi), n = Math.trunc(length * n16), s0 = start * n16;
      for (let i = 0; i < n; i++) {
        const idx = s0 + i; if (idx >= total) break;
        const ph = (i % period) / period;
        const v = wave === "square" ? (ph < duty ? 1 : -1) : (ph < 0.5 ? 4 * ph - 1 : 3 - 4 * ph);
        buf[idx] += v * vol * (1 - 0.6 * (i / n));
      }
    };
    const addNoise = (start, length, vol) => {
      const n = Math.trunc(length * n16 * 0.6), s0 = start * n16, r = prng(start + 1); let val = 0;
      for (let i = 0; i < n; i++) {
        const idx = s0 + i; if (idx >= total) break;
        if (i % 3 === 0) val = r() * 2 - 1;
        buf[idx] += val * vol * Math.pow(1 - i / n, 2);
      }
    };
    const rhythms = [[4, 2, 2, 4, 2, 2], [2, 2, 2, 2, 4, 4], [3, 3, 2, 4, 4], [6, 2, 4, 2, 2], [2, 4, 2, 4, 4]];
    const degs = [0, 1, 2, 2, 3, 4, 4, 5, 6, 7], motif = [];
    let pos = 0;
    while (pos < 32) for (const r of rhythms[rint(rhythms.length)]) { if (pos >= 32) break; motif.push([pos, Math.min(r, 32 - pos), degs[rint(degs.length)]]); pos += r; }
    const md = (a, m) => ((a % m) + m) % m;
    for (let bar = 0; bar < bars; bar++) {
      const chord = prog[bar % prog.length], croot = root + scale[chord % 7] + 12 * Math.trunc(chord / 7);
      const triad = [croot, croot + md(scale[(chord + 2) % 7] - scale[chord % 7], 12), croot + md(scale[(chord + 4) % 7] - scale[chord % 7], 12)];
      const b0 = bar * 16;
      for (let k = 0; k < 16; k += 4) addNote(b0 + k, 3, croot - 24 + (k === 8 ? 12 : 0), "tri", 0.30, 0.5);
      for (let k = 0; k < 16; k++) addNote(b0 + k, 1, triad[k % 3] + 12, "square", 0.07, 0.125);
      for (let k = 0; k < 16; k++) {
        if (drumStyle === 0) { if (k % 8 === 0) addNoise(b0 + k, 2, 0.35); else if (k % 8 === 4) addNoise(b0 + k, 2, 0.22); else if (k % 2 === 0) addNoise(b0 + k, 1, 0.06); }
        else { if (k % 4 === 0) addNoise(b0 + k, 2, 0.30); else if (k % 2 === 1) addNoise(b0 + k, 1, 0.07); }
      }
    }
    for (let phrase = 0; phrase < bars / 2; phrase++) {
      const v = phrase % 4;
      for (const m of motif) {
        let d = m[2] + (v === 1 ? 2 : 0) + (v === 3 ? -1 : 0);
        if (v === 2 && rnd() < 0.3) d += rint(2) === 0 ? -1 : 1;
        const midi = root + 12 + scale[md(d, 7)] + 12 * Math.floor(d / 7);
        addNote(phrase * 32 + m[0], m[1] * 0.9, midi, "square", 0.16, leadDuty);
      }
    }
    for (let i = 0; i < total; i++) buf[i] = clip(buf[i] * 0.8);
    return buf;
  }
  const TRACKS = {
    title: [5, 120, 60, [0, 5, 3, 4], MAJOR, 0.25, 8, 1], grass: [21, 140, 62, [0, 3, 4, 0], MAJOR, 0.25, 8, 0],
    desert: [33, 130, 57, [0, 6, 5, 6], MINOR, 0.5, 8, 1], ice: [47, 118, 64, [0, 3, 5, 4], MAJOR, 0.125, 8, 1],
    lava: [59, 150, 52, [0, 5, 6, 4], MINOR, 0.5, 8, 0], castle: [63, 112, 50, [0, 1, 0, 6], MINOR, 0.25, 8, 1],
    boss: [77, 170, 55, [0, 1, 0, 6], MINOR, 0.5, 8, 0], star: [88, 190, 67, [0, 4, 0, 4], MAJOR, 0.25, 4, 0],
    ending: [91, 110, 60, [0, 3, 4, 0], MAJOR, 0.25, 8, 1],
  };
  function toBuffer(data) { const b = ctx.createBuffer(1, data.length, RATE); b.copyToChannel(data, 0); return b; }
  function getMusic(name) {
    if (!music[name] && TRACKS[name]) music[name] = toBuffer(renderTrack(...TRACKS[name]));
    return music[name];
  }
  function startWanted() {
    if (!ctx || !wanted || curName === wanted) return;
    if (curSrc) { try { curSrc.stop(); } catch (e) {} curSrc = null; }
    const b = getMusic(wanted);
    if (!b) return;
    curSrc = ctx.createBufferSource(); curSrc.buffer = b; curSrc.loop = true; curSrc.connect(musicGain); curSrc.start();
    curName = wanted;
  }
  function ensure() {
    if (ctx) { if (ctx.state === "suspended") ctx.resume(); return; }
    const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
    ctx = new AC();
    master = ctx.createGain(); master.connect(ctx.destination);
    musicGain = ctx.createGain(); musicGain.connect(master);
    sfxGain = ctx.createGain(); sfxGain.connect(master);
    applyVol();
    if (!built) { buildSfx(); built = true; }
    for (const k in sfx) if (sfx[k] instanceof Float32Array) sfx[k] = toBuffer(sfx[k]);
    startWanted();
  }
  function applyVol() { if (!ctx) return; musicGain.gain.value = musicVol * 0.55; sfxGain.gain.value = sfxVol; }

  return {
    ensure,
    suspend() { if (ctx && ctx.state === "running") ctx.suspend(); },
    resume() { if (ctx && ctx.state === "suspended") ctx.resume(); },
    setVolumes(m, s) { musicVol = m / 10; sfxVol = s / 10; if ((m > 0 || s > 0)) ensure(); applyVol(); },
    sfx(name) {
      if (!ctx || sfxVol <= 0 || !sfx[name]) return;
      const src = ctx.createBufferSource(); src.buffer = sfx[name]; src.connect(sfxGain); src.start();
    },
    playMusic(name) { wanted = name; startWanted(); },
    stopMusic() { wanted = null; curName = null; if (curSrc) { try { curSrc.stop(); } catch (e) {} curSrc = null; } },
  };
})();
