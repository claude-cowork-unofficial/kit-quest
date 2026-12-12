// Woof Quest - browser version. Game logic is shared with the Windows (C#) and Linux (Python) versions
// and must stay frame-for-frame identical: tools/replay-test checks the recorded bot runs against it.
"use strict";
const KQ = (function () {
  const W = 384, H = 216, TILE = 16, ROWS = 15;
  let LD = null; // level data (set by init)
  // invincible edition: nothing can hurt Woof and there is an invisible floor under every pit
  let INV = typeof KQ_INVINCIBLE !== "undefined" && KQ_INVINCIBLE === true;
  // builds that offer both modes (the Android app) pick one on the title screen and remember it
  const MODE_SELECT = typeof KQ_MODE_SELECT !== "undefined" && KQ_MODE_SELECT === true;
  if (MODE_SELECT) { try { INV = localStorage.getItem("woofquest-mode") === "invincible"; } catch (e) {} }
  const FD = (a) => Math.floor(a / TILE);
  const idiv = (a, b) => Math.trunc(a / b);
  const copySign = (m, s) => (s < 0 || (s === 0 && 1 / s < 0)) ? -Math.abs(m) : Math.abs(m);

  // ------------------------------------------------------------------ colors & sprites
  // Pixels are stored like ImageData's Uint32 view on little-endian machines: 0xAABBGGRR.
  const rgb = (r, g, b) => ((0xFF << 24) | (b << 16) | (g << 8) | r) >>> 0;
  const A = (c) => c >>> 24;
  const OUT = rgb(36, 22, 34), WHITE = rgb(255, 255, 255), UIOUT = rgb(24, 16, 32);

  // Art is stored at S times the game's resolution (32-bit style detail); game logic stays in 16 px tiles.
  const S = 2;
  class Sprite {
    // hw/hh: real pixel size; w/h: size in game units
    constructor(hw, hh, px) { this.hw = hw; this.hh = hh; this.w = hw / S; this.h = hh / S; this.px = px || new Uint32Array(hw * hh); this._c = {}; }
    pixel(x, y) { return this.px[(y * S) * this.hw + x * S]; }
    flipped() {
      if (this._c.f) return this._c.f;
      const s = new Sprite(this.hw, this.hh), w = this.hw;
      for (let y = 0; y < this.hh; y++) for (let x = 0; x < w; x++) s.px[y * w + x] = this.px[y * w + (w - 1 - x)];
      return (this._c.f = s);
    }
    flippedV() {
      if (this._c.v) return this._c.v;
      const s = new Sprite(this.hw, this.hh), w = this.hw;
      for (let y = 0; y < this.hh; y++) s.px.set(this.px.subarray((this.hh - 1 - y) * w, (this.hh - y) * w), y * w);
      return (this._c.v = s);
    }
    white() {
      if (this._c.w) return this._c.w;
      const s = new Sprite(this.hw, this.hh);
      for (let i = 0; i < this.px.length; i++) s.px[i] = A(this.px[i]) > 0 ? 0xFFFFFFFF : 0;
      return (this._c.w = s);
    }
    scaled(k) {
      if (k <= 1) return this;
      const key = "s" + k;
      if (this._c[key]) return this._c[key];
      const s = new Sprite(this.hw * k, this.hh * k);
      for (let y = 0; y < s.hh; y++) for (let x = 0; x < s.hw; x++) s.px[y * s.hw + x] = this.px[((y / k) | 0) * this.hw + ((x / k) | 0)];
      return (this._c[key] = s);
    }
  }

  const Assets = {
    loader: (name) => null, cache: new Map(), blank: new Sprite(1, 1),
    get(name) {
      let s = this.cache.get(name);
      if (s) return s;
      s = this.loader(name) || this.blank;
      this.cache.set(name, s);
      return s;
    },
    kit(form, frame, fire) { return this.get("kit_" + form + "_" + frame + "_" + (fire ? 1 : 0)); },
    tile(theme, castle, name) { return this.get("tile_" + theme + "_" + (castle ? 1 : 0) + "_" + name); },
    gem(f) { return this.get("gem_" + (((f % 4) + 4) % 4)); },
    item(kind) { return this.get("item_" + kind); },
  };

  // ------------------------------------------------------------------ canvas
  // All drawing calls take game coordinates; the pixel buffer is S times larger.
  const P = (v) => Math.floor(v * S);
  class Canvas {
    constructor(w, h, px) { this.w = w; this.h = h; this.hw = w * S; this.hh = h * S; this.px = px || new Uint32Array(this.hw * this.hh); this.tc = new Map(); }
    clear(c) { this.px.fill(c); }
    set(x, y, c) { this.rect(Math.floor(x), Math.floor(y), 1, 1, c); }
    blit(s, dx, dy, sx = 0, sy = 0, sw = s.w, sh = s.h) {
      if (!s) return;
      this.blitHi(s, P(dx), P(dy), P(sx), P(sy), P(sw), P(sh));
    }
    blitHi(s, dx, dy, sx, sy, sw, sh) {
      const W2 = this.hw, H2 = this.hh, PX = this.px, SP = s.px;
      const y0 = Math.max(0, -dy), y1 = Math.min(sh, H2 - dy), x0 = Math.max(0, -dx), x1 = Math.min(sw, W2 - dx);
      for (let y = y0; y < y1; y++) {
        const srow = (sy + y) * s.hw + sx, drow = (dy + y) * W2 + dx;
        for (let x = x0; x < x1; x++) {
          const c = SP[srow + x], a = c >>> 24;
          if (a === 0) continue;
          if (a >= 250) PX[drow + x] = c; else PX[drow + x] = blend(PX[drow + x], c, a);
        }
      }
    }
    blitOpaque(s, dx, dy) {
      dx = P(dx); dy = P(dy);
      for (let y = 0; y < s.hh; y++) {
        const ty = dy + y;
        if (ty < 0 || ty >= this.hh) continue;
        const x0 = Math.max(0, -dx), x1 = Math.min(s.hw, this.hw - dx);
        if (x1 <= x0) continue;
        this.px.set(s.px.subarray(y * s.hw + x0, y * s.hw + x1), ty * this.hw + dx + x0);
      }
    }
    blitAdd(s, dx, dy, ar, ag, ab) {
      dx = P(dx); dy = P(dy);
      for (let y = 0; y < s.hh; y++) {
        const ty = dy + y; if (ty < 0 || ty >= this.hh) continue;
        for (let x = 0; x < s.hw; x++) {
          const tx = dx + x; if (tx < 0 || tx >= this.hw) continue;
          const c = s.px[y * s.hw + x]; if (A(c) === 0) continue;
          this.px[ty * this.hw + tx] = rgb(Math.min(255, (c & 255) + ar), Math.min(255, ((c >> 8) & 255) + ag), Math.min(255, ((c >> 16) & 255) + ab));
        }
      }
    }
    rectHi(x0, y0, x1, y1, c) {
      x0 = Math.max(0, x0); y0 = Math.max(0, y0); x1 = Math.min(this.hw, x1); y1 = Math.min(this.hh, y1);
      if (x1 <= x0) return;
      for (let yy = y0; yy < y1; yy++) this.px.fill(c, yy * this.hw + x0, yy * this.hw + x1);
    }
    rect(x, y, w, h, c) { this.rectHi(P(x), P(y), P(x + w), P(y + h), c); }
    rectAlpha(x, y, w, h, c, a) {
      const x0 = Math.max(0, P(x)), y0 = Math.max(0, P(y)), x1 = Math.min(this.hw, P(x + w)), y1 = Math.min(this.hh, P(y + h));
      for (let yy = y0; yy < y1; yy++) for (let xx = x0; xx < x1; xx++) this.px[yy * this.hw + xx] = blend(this.px[yy * this.hw + xx], c, a);
    }
    rectOutline(x, y, w, h, c, t = 1) { this.rect(x, y, w, t, c); this.rect(x, y + h - t, w, t, c); this.rect(x, y, t, h, c); this.rect(x + w - t, y, t, h, c); }
    circle(cx, cy, r, c) {
      // smooth circle at full resolution, centred on the game pixel (cx, cy)
      const X = (Math.floor(cx) + 0.5) * S, Y = (Math.floor(cy) + 0.5) * S, R = (r + 0.5) * S, R2 = R * R;
      const y0 = Math.max(0, Math.floor(Y - R)), y1 = Math.min(this.hh - 1, Math.ceil(Y + R));
      for (let yy = y0; yy <= y1; yy++) {
        const dy = yy + 0.5 - Y, span = R2 - dy * dy;
        if (span < 0) continue;
        const hw = Math.sqrt(span);
        this.rectHi(Math.round(X - hw), yy, Math.round(X + hw), yy + 1, c);
      }
    }
    line(x0, y0, x1, y1, c, width = 1) {
      let ix0 = Math.round((x0 + 0.5) * S - 0.5), iy0 = Math.round((y0 + 0.5) * S - 0.5);
      const ix1 = Math.round((x1 + 0.5) * S - 0.5), iy1 = Math.round((y1 + 0.5) * S - 0.5);
      const dx = Math.abs(ix1 - ix0), dy = -Math.abs(iy1 - iy0), sx = ix0 < ix1 ? 1 : -1, sy = iy0 < iy1 ? 1 : -1;
      let err = dx + dy; const wd = Math.max(1, Math.round(width * S * 0.75)), h = (wd / 2) | 0;
      for (;;) {
        this.rectHi(ix0 - h, iy0 - h, ix0 - h + wd, iy0 - h + wd, c);
        if (ix0 === ix1 && iy0 === iy1) break;
        const e2 = 2 * err;
        if (e2 >= dy) { err += dy; ix0 += sx; }
        if (e2 <= dx) { err += dx; iy0 += sy; }
      }
    }
    polygon(pts, c) {
      const n = pts.length / 2, Q = [];
      for (let i = 0; i < n; i++) { Q.push((pts[i * 2] + 0.5) * S, (pts[i * 2 + 1] + 0.5) * S); }
      let miny = Infinity, maxy = -Infinity;
      for (let i = 0; i < n; i++) { miny = Math.min(miny, Q[i * 2 + 1]); maxy = Math.max(maxy, Q[i * 2 + 1]); }
      for (let y = Math.max(0, Math.floor(miny)); y <= Math.min(this.hh - 1, Math.ceil(maxy)); y++) {
        const xs = [], py = y + 0.5;
        for (let i = 0; i < n; i++) {
          const ax = Q[i * 2], ay = Q[i * 2 + 1], bx = Q[((i + 1) % n) * 2], by = Q[((i + 1) % n) * 2 + 1];
          if ((ay <= py && by > py) || (by <= py && ay > py)) xs.push(ax + (py - ay) / (by - ay) * (bx - ax));
        }
        xs.sort((a, b) => a - b);
        for (let k = 0; k + 1 < xs.length; k += 2) this.rectHi(Math.round(xs[k]), y, Math.round(xs[k + 1]), y + 1, c);
      }
    }
    // ---- text (fonts are stored at full resolution; sizes are in game units)
    static fontFor(size) {
      size = Math.max(size, 11);
      if (size <= 11) return [11, 1];
      if (size <= 14) return [13, 1];
      if (size <= 22) return [16, 1];
      for (const f of [28, 30, 32, 34, 36, 40, 48, 56]) if (size <= f) return [f, 1];
      return [56, 1];
    }
    static textSizeHi(msg, size) {
      const [f, sc] = Canvas.fontFor(size), ws = LD.fontW[f];
      let w = 0;
      for (const ch of msg) { let i = ch.charCodeAt(0) - 32; if (i < 0 || i >= ws.length) i = 0; w += ws[i] + (ch === " " ? 2 * S : 0); }
      return [w * sc, LD.fontH[f] * sc];
    }
    static textSize(msg, size) { const [w, h] = Canvas.textSizeHi(msg, size); return [w / S, h / S]; }
    // renders text (with its outline) once into a sprite, then reuses it
    textSprite(msg, size, color, outline, thick) {
      const key = msg + "\u0001" + size + "\u0001" + color + "\u0001" + outline + "\u0001" + thick;
      let spr = this.tc.get(key);
      if (spr) return spr;
      const [f, sc] = Canvas.fontFor(size), [tw, th] = Canvas.textSizeHi(msg, size), pad = thick * S + 1;
      spr = new Sprite(tw + pad * 2, th + pad * 2);
      spr.ox = pad;
      const mask = new Uint8Array(spr.hw * spr.hh);
      const sheet = Assets.get("font_" + f), ws = LD.fontW[f], fh = LD.fontH[f], offs = LD.fontX[f];
      let x = pad;
      for (const ch of msg) {
        let i = ch.charCodeAt(0) - 32; if (i < 0 || i >= ws.length) i = 0;
        if (sheet.hw > 1)
          for (let yy = 0; yy < fh * sc; yy++) for (let xx = 0; xx < ws[i] * sc; xx++) {
            const a = A(sheet.px[((yy / sc) | 0) * sheet.hw + offs[i] + ((xx / sc) | 0)]);
            if (a) mask[(pad + yy) * spr.hw + x + xx] = a;
          }
        x += (ws[i] + (ch === " " ? 2 * S : 0)) * sc;
      }
      if (outline) {
        const r = thick * S;
        for (let y = 0; y < spr.hh; y++) for (let x2 = 0; x2 < spr.hw; x2++) {
          let m = 0;
          for (let dy = -r; dy <= r && m < 255; dy++) for (let dx = -r; dx <= r; dx++) {
            if (thick === 1 && dx * dy !== 0 && !(dx > 0 && dy > 0)) continue;
            const yy = y - dy, xx = x2 - dx;
            if (yy >= 0 && xx >= 0 && yy < spr.hh && xx < spr.hw && mask[yy * spr.hw + xx] > m) m = mask[yy * spr.hw + xx];
          }
          if (m) spr.px[y * spr.hw + x2] = ((Math.min(255, m * 2) << 24) | (outline & 0xFFFFFF)) >>> 0;
        }
      }
      for (let i = 0; i < mask.length; i++) if (mask[i]) {
        const a = mask[i], base = spr.px[i];
        spr.px[i] = A(base) ? ((blend(base, color, a) & 0xFFFFFF) | 0xFF000000) >>> 0 : (((a << 24) | (color & 0xFFFFFF)) >>> 0);
      }
      if (this.tc.size > 600) this.tc.clear();
      this.tc.set(key, spr);
      return spr;
    }
    text(msg, x, y, size, color, align = "left", outline = true, shadow = UIOUT) {
      msg = String(msg);
      const spr = this.textSprite(msg, size, color, outline ? shadow : 0, 1);
      let X = P(x);
      const tw = spr.hw - spr.ox * 2;
      if (align === "center") X -= (tw / 2) | 0; else if (align === "right") X -= tw;
      this.blitHi(spr, X - spr.ox, P(y) - spr.ox, 0, 0, spr.hw, spr.hh);
    }
    bigText(msg, x, y, size, color, thick = 2) {
      const spr = this.textSprite(msg, size, color, UIOUT, thick);
      const tw = spr.hw - spr.ox * 2, th = spr.hh - spr.ox * 2;
      this.blitHi(spr, P(x) - ((tw / 2) | 0) - spr.ox, P(y) - ((th / 2) | 0) - spr.ox, 0, 0, spr.hw, spr.hh);
    }
  }
  function blend(dst, src, a) {
    const ia = 255 - a;
    const r = (((src & 255) * a + (dst & 255) * ia) / 255) | 0;
    const g = ((((src >> 8) & 255) * a + ((dst >> 8) & 255) * ia) / 255) | 0;
    const b = ((((src >> 16) & 255) * a + ((dst >> 16) & 255) * ia) / 255) | 0;
    return rgb(r, g, b);
  }

  // ------------------------------------------------------------------ audio (set by the page)
  const Audio = { sfx() {}, playMusic() {}, stopMusic() {}, setVolumes() {} };

  // ------------------------------------------------------------------ game objects
  class LCG {
    constructor(seed) { this.s = seed & 0x7FFFFFFF; }
    random() { this.s = (Math.imul(this.s, 1103515245) + 12345) & 0x7FFFFFFF; return this.s / 2147483648.0; }
  }

  class Session { constructor() { this.lives = 5; this.score = 0; this.gems = 0; this.form = 0; this.cpWorld = -1; this.cpNum = -1; this.checkpointX = 0; } }

  class Body {
    constructor(x, y, w, h) { this.x = x; this.y = y; this.w = w; this.h = h; this.vx = 0; this.vy = 0; this.onGround = false; this.alive = true; this.hitWall = false; this.groundPlat = null; }
    overlaps(b) { return this.x < b.x + b.w && this.x + this.w > b.x && this.y < b.y + b.h && this.y + this.h > b.y; }
    tileCollide(lv, semis = true) {
      this.hitWall = false;
      this.x += this.vx;
      let x0 = FD(this.x), x1 = FD(this.x + this.w - 0.01);
      const y0 = FD(this.y), y1 = FD(this.y + this.h - 0.01);
      for (let ty = y0; ty <= y1; ty++) {
        for (const tx of [x0, x1]) {
          if (lv.solid(tx, ty)) {
            if (this.vx > 0 && tx === x1) { this.x = tx * TILE - this.w; this.hitWall = true; }
            else if (this.vx < 0 && tx === x0) { this.x = (tx + 1) * TILE; this.hitWall = true; }
          }
        }
      }
      if (this.x < 0) { this.x = 0; this.hitWall = true; }
      const prevBottom = this.y + this.h;
      this.y += this.vy;
      this.onGround = false;
      x0 = FD(this.x + 1); x1 = FD(this.x + this.w - 1.01);
      let bumped = null;
      if (this.vy > 0) {
        const ty = FD(this.y + this.h - 0.01);
        for (let tx = x0; tx <= x1; tx++) {
          const hit = lv.solid(tx, ty) || (semis && lv.semi(tx, ty) && prevBottom <= ty * TILE + 0.5);
          if (hit) { this.y = ty * TILE - this.h; this.vy = 0; this.onGround = true; break; }
        }
      } else if (this.vy < 0) {
        const ty = FD(this.y);
        let bestD = 0, bestTx = 0, found = false;
        for (let tx = x0; tx <= x1; tx++) {
          if (lv.solid(tx, ty)) {
            const cx = this.x + this.w / 2, d = Math.abs((tx + 0.5) * TILE - cx);
            if (!found || d < bestD) { bestD = d; bestTx = tx; found = true; }
          }
        }
        if (found) { this.y = (ty + 1) * TILE; this.vy = 0.5; bumped = [bestTx, ty]; }
      }
      return bumped;
    }
  }

  const WALKF = ["walk1", "walk2", "walk3", "walk2"];
  class Player extends Body {
    constructor(x, y, form) {
      super(x, y, 10, form === 0 ? 14 : 22);
      Object.assign(this, { form, facing: 1, inv: 0, star: 0, coyote: 0, jumpBuf: 0, jumping: false, anim: 0, dead: false, deadT: 0,
        crouch: false, growT: 0, fireCd: 0, skid: false, hasGoal: false, goalX: 0, goalY: 0, goalT: 0, throwT: 0, combo: 0 });
    }
    setForm(f) { const oh = this.h; this.form = f; this.h = f === 0 ? 14 : 22; this.y += oh - this.h; }
    update(g, inp) {
      if (this.dead) { this.deadT++; if (this.deadT > 30) { this.vy = Math.min(5, this.vy + 0.25); this.y += this.vy; } return; }
      if (this.hasGoal) { this.goalUpdate(g); return; }
      if (this.growT > 0) { this.growT--; return; }
      if (this.inv > 0) this.inv--;
      if (this.star > 0) { this.star--; if (this.star === 0) Audio.playMusic(g.music); }
      if (this.fireCd > 0) this.fireCd--;
      if (this.throwT > 0) this.throwT--;
      const ice = g.world === 2 && !g.castle;
      this.crouch = inp.down && this.form > 0 && this.onGround;
      let mx = (inp.right ? 1 : 0) - (inp.left ? 1 : 0);
      if (this.crouch) mx = 0;
      const maxv = inp.run ? 2.8 : 2.0;
      let acc = this.onGround ? (inp.run ? 0.11 : 0.09) : 0.08;
      const fric = ice ? 0.035 : 0.11;
      if (ice) acc *= 0.55;
      this.skid = false;
      if (mx !== 0) {
        if (this.vx * mx < 0 && this.onGround) { this.vx += mx * (ice ? 0.09 : 0.2); this.skid = true; }
        else {
          if (Math.abs(this.vx) < maxv || this.vx * mx < 0) this.vx += mx * acc;
          else if (this.onGround) this.vx -= copySign(Math.min(Math.abs(this.vx) - maxv, 0.05), this.vx);
        }
        this.facing = mx;
      } else if (this.onGround) {
        if (Math.abs(this.vx) <= fric) this.vx = 0; else this.vx -= copySign(fric, this.vx);
      }
      if (inp.p_jump) this.jumpBuf = 8; else if (this.jumpBuf > 0) this.jumpBuf--;
      if (this.onGround) { this.coyote = 8; this.combo = 0; } else if (this.coyote > 0) this.coyote--;
      if (this.jumpBuf !== 0 && this.coyote !== 0) {
        this.vy = -(5.1 + Math.abs(this.vx) * 0.32);
        if (INV && this.onNet) this.vy = -9.5;   // super jump out of any pit
        this.jumping = true; this.jumpBuf = 0; this.coyote = 0;
        Audio.sfx(this.form === 0 ? "jump" : "bigjump");
      }
      const grav = (inp.jump && this.vy < 0 && this.jumping) ? 0.20 : 0.55;
      if (this.vy >= 0) this.jumping = false;
      this.vy = Math.min(5.5, this.vy + grav);
      if (inp.p_run && this.form === 2 && this.fireCd === 0) {
        let alive = 0; for (const f of g.fireballs) if (f.alive) alive++;
        if (alive < 2) {
          g.fireballs.push(new Fireball(this.x + (this.facing > 0 ? this.w : -6), this.y + 6, this.facing));
          this.fireCd = 8; this.throwT = 8; Audio.sfx("fire");
        }
      }
      if (this.groundPlat) this.x += this.groundPlat.dx;
      const b = this.tileCollide(g.lv);
      if (b) { g.bumpTile(b[0], b[1], this); this.jumping = false; }
      if (this.hitWall) this.vx = 0;
      g.ridePlatforms(this);
      if (INV) {
        const under = g.lv.tile(FD(this.x + this.w / 2), ROWS - 1) === "~";
        const floorY = under ? 13 * TILE + 4 : ROWS * TILE;
        this.onNet = false;
        if (this.y + this.h >= floorY) { this.y = floorY - this.h; this.vy = 0; this.onGround = true; this.jumping = false; this.onNet = true; }
      }
      const tx0 = FD(this.x), tx1 = FD(this.x + this.w - 1), tyb = FD(this.y + this.h + 1);
      for (const tx of [tx0, tx1]) {
        if (g.lv.tile(tx, tyb) === "^" && this.onGround) g.hurtPlayer();
        for (let ty = FD(this.y); ty <= FD(this.y + this.h - 1); ty++)
          if (g.lv.tile(tx, ty) === "~" && this.y + this.h > ty * TILE + 6) { g.killPlayer(); return; }
      }
      for (let ty = FD(this.y); ty <= FD(this.y + this.h - 1); ty++)
        for (const tx of [FD(this.x - 1), FD(this.x + this.w)]) if (g.lv.tile(tx, ty) === "^") g.hurtPlayer();
      if (this.y > ROWS * TILE + 8) { g.killPlayer(); return; }
      this.anim += Math.abs(this.vx) * 0.09 + 0.02;
    }
    goalUpdate(g) {
      this.goalT++;
      if (this.goalT === 1) { this.vx = 0; this.x = this.goalX - this.w + 3; }
      if (this.y + this.h < this.goalY) { this.y = Math.min(this.goalY - this.h, this.y + 2.2); this.anim = 0; return; }
      if (this.goalT < 40) return;
      this.facing = 1; this.vx = 1.2; this.vy = Math.min(5, this.vy + 0.5);
      this.tileCollide(g.lv);
      this.anim += 0.12;
    }
    sprite() {
      if (this.dead) return Assets.get("kit_dead");
      let f = this.form === 0 ? "small" : "big";
      if (this.growT > 0 && idiv(this.growT, 4) % 2 === 1) f = f === "small" ? "big" : "small";
      let fr;
      if (!this.onGround && !this.hasGoal) fr = "jump";
      else if (Math.abs(this.vx) < 0.1) fr = "stand";
      else fr = WALKF[Math.trunc(this.anim) % 4];
      if (this.crouch) fr = "walk2";
      const s = Assets.kit(f, fr, this.form === 2);
      return this.facing < 0 ? s.flipped() : s;
    }
  }

  class Fireball extends Body {
    constructor(x, y, d) { super(x, y, 6, 6); this.vx = 3.6 * d; this.vy = 1; this.t = 0; }
    update(g) {
      this.t++; this.vy = Math.min(5, this.vy + 0.32);
      this.tileCollide(g.lv, true);
      if (this.onGround) this.vy = -2.8;
      if (this.hitWall || this.t > 200 || this.y > ROWS * TILE) { this.alive = false; g.puff(this.x, this.y); }
    }
    draw(c, cx, cy) {
      const px = Math.trunc(this.x - cx), py = Math.trunc(this.y - cy);
      c.circle(px + 3, py + 3, 4, OUT);
      c.circle(px + 3, py + 3, 3, idiv(this.t, 3) % 2 === 0 ? rgb(255, 230, 120) : rgb(255, 140, 40));
      c.set(px + 2, py + 2, WHITE);
    }
  }

  class EnemyShot extends Body {
    constructor(x, y, vx, vy, grav) { super(x, y, 8, 8); this.vx = vx; this.vy = vy; this.grav = grav; this.t = 0; }
    update() { this.t++; this.vy += this.grav; this.x += this.vx; this.y += this.vy; if (this.t > 300 || this.y > ROWS * TILE + 20) this.alive = false; }
    draw(c, cx, cy) {
      const px = Math.trunc(this.x - cx), py = Math.trunc(this.y - cy);
      c.circle(px + 4, py + 4, 5, OUT);
      c.circle(px + 4, py + 4, 4, idiv(this.t, 3) % 2 === 1 ? rgb(255, 120, 40) : rgb(255, 220, 90));
    }
  }

  class Enemy extends Body {
    constructor(x, y, w, h) { super(x, y, w, h); this.vx = -0.45; this.t = 0; this.dying = 0; this.flipped = false; this.active = false; }
    get stompable() { return true; }
    get fireproof() { return false; }
    get score() { return 100; }
    killFlip(g, d = 1) { this.flipped = true; this.vy = -3.5; this.vx = 0.8 * d; this.dying = 1; g.addScore(this.score, this.x, this.y); }
    updateDying() { this.vy += 0.3; this.x += this.vx; this.y += this.vy; if (this.y > ROWS * TILE + 40) this.alive = false; }
    walk(g, ledgeTurn = false) {
      this.vy = Math.min(5, this.vy + 0.35);
      const oldVx = this.vx;
      this.tileCollide(g.lv);
      if (this.hitWall) this.vx = -oldVx;
      else if (ledgeTurn && this.onGround) {
        const ahead = this.x + (this.vx > 0 ? this.w + 1 : -1);
        const ax = FD(ahead), ay = FD(this.y + this.h + 2);
        if (!g.lv.solid(ax, ay) && !g.lv.semi(ax, ay)) this.vx = -this.vx;
      }
      if (this.y > ROWS * TILE + 20) this.alive = false;
    }
    onStomp() { this.alive = false; }
    drawFeet(c, spr, cx, cy) {
      if (this.flipped) spr = spr.flippedV();
      c.blit(spr, Math.trunc(this.x - 1 - cx), Math.trunc(this.y + this.h - spr.h - cy));
    }
  }

  class Walker extends Enemy {
    constructor(x, y, theme) { super(x, y, 14, 14); this.theme = theme; this.flat = 0; if (theme === 2) this.vx = -0.6; }
    update(g) {
      this.t++;
      if (this.dying) { this.updateDying(); return; }
      if (this.flat) { this.flat++; if (this.flat > 30) this.alive = false; return; }
      this.walk(g);
    }
    onStomp() { this.flat = 1; this.vx = 0; Audio.sfx("stomp"); }
    draw(c, cx, cy) {
      let spr = this.flat ? Assets.get("walkerflat_" + this.theme) : Assets.get("walker_" + this.theme + "_" + (idiv(this.t, 10) % 2));
      if (this.vx > 0) spr = spr.flipped();
      this.drawFeet(c, spr, cx, cy);
    }
  }

  class Snail extends Enemy {
    constructor(x, y) { super(x, y, 14, 14); this.vx = -0.4; this.shell = false; this.kickT = 0; this.idleT = 0; }
    update(g) {
      this.t++;
      if (this.dying) { this.updateDying(); return; }
      if (this.kickT > 0) this.kickT--;
      if (this.shell && this.vx === 0) { this.idleT++; if (this.idleT > 420) { this.shell = false; this.vx = -0.4; } }
      this.walk(g, !this.shell);
      if (this.shell && this.vx !== 0) {
        for (const e of g.enemies) {
          if (e !== this && e.alive && !e.dying && this.overlaps(e) && !(e instanceof Boss || e instanceof Crusher || e instanceof FireBar || e instanceof Bubble)) {
            e.killFlip(g, this.vx > 0 ? 1 : -1); Audio.sfx("kick");
          }
        }
      }
    }
    onStomp(g, p) {
      Audio.sfx("stomp");
      if (!this.shell) { this.shell = true; this.vx = 0; this.idleT = 0; }
      else if (this.vx !== 0) { this.vx = 0; this.idleT = 0; }
      else this.kick(g, p.x + p.w / 2 < this.x + this.w / 2 ? 1 : -1);
    }
    kick(g, d) { this.vx = 4.0 * d; this.kickT = 12; Audio.sfx("kick"); g.addScore(200, this.x, this.y); }
    draw(c, cx, cy) {
      let spr = this.shell ? Assets.get("shell") : Assets.get("snail_" + (idiv(this.t, 12) % 2));
      if (!this.shell && this.vx > 0) spr = spr.flipped();
      this.drawFeet(c, spr, cx, cy);
    }
  }

  class Flyer extends Enemy {
    constructor(x, y) { super(x, y, 14, 12); this.baseY = y; this.vx = -0.5; }
    get score() { return 200; }
    update() {
      this.t++;
      if (this.dying) { this.updateDying(); return; }
      this.x += this.vx;
      this.y = this.baseY + Math.sin(this.t * 0.04) * 28;
      if (this.x < -32) this.alive = false;
    }
    onStomp(g) { Audio.sfx("stomp"); this.killFlip(g); }
    draw(c, cx, cy) {
      let spr = Assets.get("flyer_" + (idiv(this.t, 5) % 2));
      if (this.vx > 0) spr = spr.flipped();
      if (this.flipped) spr = spr.flippedV();
      c.blit(spr, Math.trunc(this.x - 1 - cx), Math.trunc(this.y - 1 - cy));
    }
  }

  class Spiky extends Enemy {
    constructor(x, y) { super(x, y, 14, 13); this.vx = -0.4; }
    get stompable() { return false; }
    get score() { return 200; }
    update(g) { this.t++; if (this.dying) { this.updateDying(); return; } this.walk(g); }
    draw(c, cx, cy) {
      let spr = Assets.get("spiky_" + (idiv(this.t, 10) % 2));
      if (this.vx > 0) spr = spr.flipped();
      this.drawFeet(c, spr, cx, cy);
    }
  }

  class Plant extends Enemy {
    constructor(px, py) { super(px + 8 - 6, py + TILE, 12, 16); this.top = py + TILE - 17; this.hiddenY = py + TILE + 2; this.y = this.hiddenY; this.vx = 0; }
    get stompable() { return false; }
    get score() { return 200; }
    update(g) {
      this.t++;
      if (this.dying) { this.updateDying(); return; }
      const cyc = this.t % 240, p = g.player;
      const near = Math.abs((p.x + p.w / 2) - (this.x + this.w / 2)) < 40;
      if (cyc < 30) {
        if (this.y >= this.hiddenY - 0.5 && near) { this.t--; return; }
        this.y = Math.max(this.top, this.y - 0.6);
      } else if (cyc < 90) this.y = this.top;
      else if (cyc < 120) this.y = Math.min(this.hiddenY, this.y + 0.6);
      else this.y = this.hiddenY;
    }
    draw(c, cx, cy) {
      let spr = Assets.get("plant_" + (idiv(this.t, 14) % 2));
      if (this.flipped) spr = spr.flippedV();
      const visible = Math.trunc(this.hiddenY - 2 - this.y + 1);
      if (visible <= 0 && !this.dying) return;
      const hh = this.dying ? spr.h : Math.max(0, Math.min(spr.h, visible));
      c.blit(spr, Math.trunc(this.x - 1 - cx), Math.trunc(this.y - cy), 0, 0, spr.w, hh);
    }
  }

  class Crusher extends Enemy {
    constructor(px, py) { super(px - 4, py, 24, 16); this.home = py; this.vx = 0; this.state = 0; this.wait = 0; }
    get stompable() { return false; }
    get fireproof() { return true; }
    killFlip() {}
    update(g) {
      this.t++;
      const p = g.player;
      if (this.state === 0) { if (Math.abs((p.x + p.w / 2) - (this.x + this.w / 2)) < 30 && p.y > this.y) this.state = 1; }
      else if (this.state === 1) {
        this.vy = Math.min(6, this.vy + 0.5); this.y += this.vy;
        const ty = FD(this.y + this.h);
        if (g.lv.solid(FD(this.x + 4), ty) || g.lv.solid(FD(this.x + this.w - 4), ty)) {
          this.y = ty * TILE - this.h; this.vy = 0; this.state = 2; this.wait = 50; g.shake = 8; Audio.sfx("thud");
        }
      } else if (this.state === 2) { this.wait--; if (this.wait <= 0) this.state = 3; }
      else { this.y -= 0.8; if (this.y <= this.home) { this.y = this.home; this.state = 0; } }
    }
    draw(c, cx, cy) { c.blit(Assets.get("crusher"), Math.trunc(this.x - cx), Math.trunc(this.y - cy)); }
  }

  class FireBar extends Enemy {
    constructor(px, py, d) { super(px + 5, py + 5, 6, 6); this.cx0 = px + 8; this.cy0 = py + 8; this.vx = 0; this.d = d; this.parts = []; }
    get stompable() { return false; }
    get fireproof() { return true; }
    killFlip() {}
    update() {
      this.t++;
      const a = this.t * 0.035 * this.d;
      this.parts = [];
      for (let i = 0; i < 6; i++) this.parts.push([this.cx0 + Math.cos(a) * i * 7, this.cy0 + Math.sin(a) * i * 7]);
    }
    touches(p) {
      for (const [px, py] of this.parts) if (p.x < px + 3 && p.x + p.w > px - 3 && p.y < py + 3 && p.y + p.h > py - 3) return true;
      return false;
    }
    draw(c, cx, cy) {
      this.parts.forEach(([x, y], i) => {
        const px = Math.trunc(x - cx), py = Math.trunc(y - cy);
        c.circle(px, py, 4, OUT);
        c.circle(px, py, 3, (idiv(this.t, 4) + i) % 2 === 1 ? rgb(255, 200, 80) : rgb(255, 120, 40));
      });
    }
  }

  class Bubble extends Enemy {
    constructor(px, py) { super(px + 3, py + 8, 10, 10); this.baseY = py + 8; this.vx = 0; this.t = (idiv(px, 16) * 37) % 120; }
    get stompable() { return false; }
    get fireproof() { return true; }
    killFlip() {}
    update() {
      this.t++;
      const c = this.t % 150;
      if (c === 0) this.vy = -6.4;
      if (c < 100) { this.vy += 0.15; this.y += this.vy; if (this.y > this.baseY) { this.y = this.baseY; this.vy = 0; } }
      else this.y = this.baseY;
    }
    draw(c, cx, cy) {
      if (this.y >= this.baseY - 1) return;
      const px = Math.trunc(this.x - cx + 5), py = Math.trunc(this.y - cy + 5);
      c.circle(px, py, 6, OUT); c.circle(px, py, 5, rgb(255, 120, 40)); c.circle(px - 1, py - 2, 2, rgb(255, 220, 100));
      c.set(px - 2, py, OUT); c.set(px + 2, py, OUT);
    }
  }

  class Boss extends Enemy {
    constructor(px, py, world) {
      super(px, py - 13, 30, 28);
      Object.assign(this, { world, hp: 3 + world, maxHp: 3 + world, hurt: 0, fireHits: 0, timer: 60, mode: "walk", awake: false, rng: new LCG(world * 7 + 1) });
      this.vx = -0.6;
    }
    get score() { return 5000; }
    update(g) {
      this.t++;
      if (this.dying) { this.updateDying(); return; }
      if (!this.awake) { if (g.bossLocked) { this.awake = true; this.timer = 90; } return; }
      const p = g.player;
      this.vy = Math.min(6, this.vy + 0.3);
      if (this.hurt > 0) {
        this.hurt--; this.vx = 0; this.tileCollide(g.lv);
        if (this.hurt === 0) { this.mode = "walk"; this.timer = 70; }
        return;
      }
      this.timer--;
      const spd = 0.45 + this.world * 0.12;
      if (this.mode === "walk") {
        this.vx = p.x > this.x ? spd : -spd;
        if (this.timer <= 0) {
          const r = this.rng.random();
          if (r < 0.45) { this.mode = "jump"; this.vy = -5.6; }
          else if (r < 0.75 && this.world >= 1) { this.mode = "shoot"; this.timer = 36; }
          else if (this.world >= 2) { this.mode = "windup"; this.timer = 36; }
          else { this.mode = "jump"; this.vy = -5.0; }
          if (this.mode === "walk") this.timer = 100;
        }
      } else if (this.mode === "shoot") {
        this.vx = 0;
        if (this.timer % 18 === 0) {
          const d = p.x > this.x ? 1 : -1;
          g.shots.push(new EnemyShot(this.x + this.w / 2, this.y + 8, 1.8 * d, -2.4, 0.12));
          Audio.sfx("fire");
        }
        if (this.timer <= 0) { this.mode = "walk"; this.timer = 110 - this.world * 10; }
      } else if (this.mode === "windup") {
        this.vx = 0;
        if (this.timer <= 0) { this.mode = "charge"; this.timer = 60; this.vx = p.x > this.x ? 2.6 : -2.6; }
      } else if (this.mode === "charge") {
        if (this.timer <= 0 || this.hitWall) { this.mode = "walk"; this.timer = 100; this.vx = 0; }
      }
      const wasAir = !this.onGround;
      this.tileCollide(g.lv);
      if (this.mode === "jump" && this.onGround && wasAir) { g.shake = 10; Audio.sfx("thud"); this.mode = "walk"; this.timer = 110 - this.world * 8; }
      if (this.hitWall && this.mode === "walk") this.vx = -this.vx;
    }
    onStomp(g) { if (this.hurt > 0) return; this.damage(g); }
    damage(g) {
      this.hp--; this.hurt = 80; Audio.sfx("bosshit"); g.shake = 6;
      if (this.hp <= 0) { this.killFlip(g); g.bossDefeated(); }
    }
    fireHit(g) {
      if (this.hurt > 0) return;
      this.fireHits++; Audio.sfx("bump");
      if (this.fireHits >= 4) { this.fireHits = 0; this.damage(g); }
    }
    draw(c, cx, cy) {
      let spr = Assets.get("boss_" + this.world);
      if (this.vx > 0) spr = spr.flipped();
      if ((this.hurt && idiv(this.hurt, 3) % 2 === 1) || (this.mode === "windup" && idiv(this.timer, 4) % 2 === 1)) spr = spr.white();
      this.drawFeet(c, spr, cx, cy);
    }
  }

  class Platform {
    constructor(px, py, n, vertical) { Object.assign(this, { bx: px, by: py, x: px, y: py, w: n * TILE, h: 6, vertical, t: Math.trunc(px) % 100, dx: 0, dy: 0 }); }
    update() {
      this.t++;
      const ox = this.x, oy = this.y;
      if (this.vertical) this.y = this.by + Math.sin(this.t * 0.02) * 40;
      else this.x = this.bx + Math.sin(this.t * 0.018) * 48;
      this.dx = this.x - ox; this.dy = this.y - oy;
    }
    draw(c, cx, cy, theme) {
      const px = Math.trunc(this.x - cx), py = Math.trunc(this.y - cy);
      c.rect(px, py, this.w, 7, OUT);
      c.rect(px + 1, py + 1, this.w - 2, 4, [rgb(230, 180, 90), rgb(230, 200, 130), rgb(170, 210, 250), rgb(160, 120, 130)][theme]);
      c.line(px + 1, py + 1, px + this.w - 2, py + 1, WHITE);
      for (let i = px + 6; i < px + this.w - 2; i += 10) c.set(i, py + 3, OUT);
    }
  }

  class Item extends Body {
    constructor(kind, x, y) {
      super(x, y, 14, 14);
      this.kind = kind; this.rise = 16; this.t = 0;
      this.vx = (kind === "berry" || kind === "leaf") ? 1.0 : (kind === "star" ? 1.4 : 0);
    }
    update(g) {
      this.t++;
      if (this.rise > 0) { this.y -= 1; this.rise--; return; }
      if (this.kind === "flower") return;
      this.vy = Math.min(5, this.vy + (this.kind === "star" ? 0.25 : 0.35));
      const old = this.vx;
      this.tileCollide(g.lv);
      if (this.hitWall) this.vx = -old;
      if (this.kind === "star" && this.onGround) this.vy = -4.5;
      if (this.y > ROWS * TILE) this.alive = false;
    }
    draw(c, cx, cy) {
      let spr = Assets.item(this.kind);
      if (this.kind === "star" && idiv(this.t, 4) % 2 === 1 && idiv(this.t, 8) % 3 === 0) spr = spr.white();
      c.blit(spr, Math.trunc(this.x - 1 - cx), Math.trunc(this.y - cy));
    }
  }

  class Particle {
    constructor(x, y, vx, vy, kind, life = 40, data = null) { Object.assign(this, { x, y, vx, vy, kind, life, data }); }
    update() {
      this.x += this.vx; this.y += this.vy;
      if (this.kind === "debris" || this.kind === "gem") this.vy += 0.3;
      else if (this.kind === "score") this.vy = -0.6;
      this.life--;
    }
  }

  const SOLID = "#BX?PLSUu^";
  class LevelMap {
    constructor(rows, width) { this.grid = rows.map((r) => r.split("")); this.width = width; this.bump = new Map(); }
    tile(tx, ty) {
      if (tx < 0 || tx >= this.width) return tx < 0 ? "X" : ".";
      if (ty < 0 || ty >= ROWS) return ".";
      return this.grid[ty][tx];
    }
    solid(tx, ty) { return SOLID.indexOf(this.tile(tx, ty)) >= 0; }
    semi(tx, ty) { return this.tile(tx, ty) === "="; }
    set(tx, ty, c) { if (tx >= 0 && tx < this.width && ty >= 0 && ty < ROWS) this.grid[ty][tx] = c; }
  }
  const key = (tx, ty) => tx * 65536 + ty;

  // ------------------------------------------------------------------ background
  const pymod = (a, m) => { const r = a % m; return r < 0 ? r + m : r; };
  class Background {
    constructor(theme, castle) {
      this.theme = theme; this.castle = castle; this.layers = [];
      if (castle) { this.factors = LD.bgFactors[4]; this.factors.forEach((_, i) => this.layers.push(Assets.get("bg_c_l" + i))); }
      else {
        this.sky = Assets.get("bg_" + theme + "_sky");
        this.factors = LD.bgFactors[theme];
        this.factors.forEach((_, i) => this.layers.push(Assets.get("bg_" + theme + "_l" + i)));
      }
    }
    draw(c, camX, camY, t) {
      if (!this.castle && this.sky && this.sky.hw > 1) c.blitOpaque(this.sky, 0, 0);
      if (this.castle) c.clear(rgb(30, 24, 40));
      this.layers.forEach((surf, i) => {
        if (surf.hw <= 1) return;
        const f = this.factors[i], w = surf.w;
        const ox = pymod(-Math.trunc(camX * f), w), oy = -Math.trunc(camY * f * 0.5);
        if (this.castle) { c.blitOpaque(surf, ox - w, oy); c.blitOpaque(surf, ox, oy); }
        else { c.blit(surf, ox - w, oy); c.blit(surf, ox, oy); }
      });
      if (this.theme === 2 && !this.castle)
        for (let i = 0; i < 40; i++) c.set(pymod(i * 97 + t * (0.4 + (i % 3) * 0.2) - camX * 0.6, W), pymod(i * 53 + t * (0.6 + (i % 4) * 0.15), H), WHITE);
      if (this.theme === 3 || this.castle)
        for (let i = 0; i < 14; i++) c.set(pymod(i * 71 - camX * 0.5, W), H - pymod(i * 37 + t * (0.5 + (i % 3) * 0.3), H), rgb(255, 160, 60));
    }
  }

  // ------------------------------------------------------------------ level play
  class LevelPlay {
    constructor(session, world, num) {
      this.s = session; this.world = world; this.num = num;
      const idx = world * 4 + num, meta = LD.meta[idx];
      this.castle = meta[1] === 1;
      this.lv = new LevelMap(LD.grids[idx], meta[0]);
      this.bg = new Background(world, this.castle);
      Object.assign(this, { frame: 0, shake: 0, enemies: [], items: [], fireballs: [], shots: [], platforms: [], particles: [], checkpoints: [],
        hasGoal: false, goalX: 0, goalY: 0, boss: null, bossLocked: false, hasRoom: false, room0: 0, room1: 0,
        hasOrb: false, orbX: 0, orbY: 0, orbT: 0, done: null, doneT: 0, paused: false, pauseSel: 0, jumpHeld: false });
      this.music = this.castle ? "castle" : ["grass", "desert", "ice", "lava"][world];
      let sx = 2 * TILE; const sy = 13 * TILE;
      if (session.cpWorld === world && session.cpNum === num) sx = session.checkpointX;
      this.player = new Player(sx, sy - (session.form === 0 ? 14 : 22), session.form);
      this.spawnEntities(LD.spawns[idx]);
      this.camX = Math.max(0, this.player.x - W * 0.4);
      this.camY = ROWS * TILE - H;
      Audio.playMusic(this.music);
    }
    spawnEntities(list) {
      const set = new Set(list.map((s) => s.join(",")));
      const used = new Set();
      for (const [ch, x, y] of list) {
        const px = x * TILE, py = y * TILE;
        switch (ch) {
          case "e": this.enemies.push(new Walker(px + 1, py + 2, this.world)); break;
          case "k": this.enemies.push(new Snail(px + 1, py + 2)); break;
          case "f": this.enemies.push(new Flyer(px + 1, py + 2)); break;
          case "s": this.enemies.push(new Spiky(px + 1, py + 3)); break;
          case "p": this.enemies.push(new Plant(px, py)); break;
          case "c": this.enemies.push(new Crusher(px, py)); break;
          case "r": this.enemies.push(new FireBar(px, py, x % 2 === 1 ? 1 : -1)); break;
          case "v": this.enemies.push(new Bubble(px, py)); break;
          case "m": case "n": {
            if (used.has([ch, x, y].join(","))) break;
            let n = 0;
            while (set.has([ch, x + n, y].join(","))) { used.add([ch, x + n, y].join(",")); n++; }
            this.platforms.push(new Platform(px, py, Math.max(2, n), ch === "n"));
            break;
          }
          case "K": this.checkpoints.push([px, py, 0]); break;
          case "F": this.hasGoal = true; this.goalX = px + 8; this.goalY = py + TILE; break;
          case "Z":
            this.boss = new Boss(px, py, this.world); this.enemies.push(this.boss);
            this.hasRoom = true; this.room0 = px - 20 * TILE; this.room1 = px + 8 * TILE; break;
        }
      }
    }
    addScore(n, x, y) { this.s.score += n; this.particles.push(new Particle(x, y, 0, -0.6, "score", 40, String(n))); }
    addGem(n = 1) { this.s.gems += n; this.s.score += 200 * n; if (this.s.gems >= 100) { this.s.gems -= 100; this.oneUp(); } Audio.sfx("gem"); }
    oneUp() { this.s.lives++; Audio.sfx("oneup"); this.particles.push(new Particle(this.player.x, this.player.y - 8, 0, -0.6, "score", 50, "1UP")); }
    puff(x, y) { for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2 + 0.6; this.particles.push(new Particle(x + 3, y + 3, Math.cos(a) * 1.2, Math.sin(a) * 1.2, "puff", 12)); } }
    bumpTile(tx, ty, p) {
      const ch = this.lv.tile(tx, ty), x = tx * TILE, y = ty * TILE;
      for (const e of this.enemies)
        if (e.alive && !e.dying && Math.abs((e.x + e.w / 2) - (x + 8)) < 14 && Math.abs((e.y + e.h) - y) < 4) e.killFlip(this, e.x > x ? 1 : -1);
      if ("?PLS".indexOf(ch) >= 0) {
        this.lv.set(tx, ty, "u"); this.lv.bump.set(key(tx, ty), 8);
        if (ch === "?") { this.addGem(); this.particles.push(new Particle(x + 4, y - 10, 0, -4, "gem", 22)); }
        else {
          const kind = ch === "P" ? (p.form === 0 ? "berry" : "flower") : ch === "L" ? "leaf" : "star";
          this.items.push(new Item(kind, x + 1, y)); Audio.sfx("sprout");
        }
      } else if (ch === "B") {
        if (p.form > 0) {
          this.lv.set(tx, ty, "."); Audio.sfx("break"); this.s.score += 50;
          for (const [dx, dy] of [[-1, -4], [1, -4], [-1.5, -2.5], [1.5, -2.5]]) this.particles.push(new Particle(x + 8, y + 8, dx, dy, "debris", 60));
        } else { this.lv.bump.set(key(tx, ty), 8); Audio.sfx("bump"); }
      } else Audio.sfx("bump");
    }
    hurtPlayer() {
      if (INV) return;
      const p = this.player;
      if (p.inv > 0 || p.star > 0 || p.dead || p.hasGoal) return;
      if (p.form > 0) { p.setForm(p.form === 2 ? p.form - 1 : 0); p.inv = 120; p.growT = 30; Audio.sfx("shrink"); }
      else this.killPlayer();
    }
    killPlayer() {
      if (INV) return;
      const p = this.player;
      if (p.dead) return;
      p.dead = true; p.deadT = 0; p.vy = -5.5; p.form = 0;
      Audio.stopMusic(); Audio.sfx("die");
      this.done = "dead"; this.doneT = 0;
    }
    bossDefeated() { Audio.stopMusic(); this.hasOrb = true; this.orbX = this.room0 + 14 * TILE; this.orbY = 12 * TILE; this.orbT = 0; }
    ridePlatforms(b) {
      b.groundPlat = null;
      if (b.vy < 0) return;
      for (const pl of this.platforms) {
        if (b.x + b.w > pl.x && b.x < pl.x + pl.w) {
          const bottom = b.y + b.h;
          if (pl.y - 1 <= bottom && bottom <= pl.y + 6 + Math.max(0, b.vy)) { b.y = pl.y - b.h; b.vy = 0; b.onGround = true; b.groundPlat = pl; return; }
        }
      }
    }
    update(inp) {
      if (this.paused) return this.updatePause(inp);
      if (inp.p_pause && this.done === null) { this.paused = true; this.pauseSel = 0; Audio.sfx("pause"); return null; }
      this.frame++;
      this.jumpHeld = inp.jump;
      const p = this.player;
      if (this.shake > 0) this.shake--;
      for (const [k, v] of Array.from(this.lv.bump)) { if (v - 1 <= 0) this.lv.bump.delete(k); else this.lv.bump.set(k, v - 1); }
      for (const pl of this.platforms) pl.update();
      p.update(this, inp);
      if (this.done === "dead") {
        this.doneT++;
        if (this.doneT > 170) return "dead";
        this.updateParticles();
        return null;
      }
      for (const e of this.enemies.slice()) {
        if (!e.active && e.x < this.camX + W + 32) e.active = true;
        if (e.active && e.alive) e.update(this);
      }
      for (const f of this.fireballs.slice()) if (f.alive) f.update(this);
      for (const sh of this.shots.slice()) if (sh.alive) sh.update(this);
      for (const it of this.items.slice()) if (it.alive) it.update(this);
      this.interactions();
      this.enemies = this.enemies.filter((e) => e.alive && (e.x > this.camX - 200 || !e.active));
      this.fireballs = this.fireballs.filter((f) => f.alive && Math.abs(f.x - p.x) < W);
      this.shots = this.shots.filter((s) => s.alive);
      this.items = this.items.filter((i) => i.alive);
      this.updateParticles();
      for (let ty = FD(p.y); ty <= FD(p.y + p.h - 1); ty++)
        for (let tx = FD(p.x); tx <= FD(p.x + p.w - 1); tx++)
          if (this.lv.tile(tx, ty) === "g") { this.lv.set(tx, ty, "."); this.addGem(); }
      for (const cp of this.checkpoints)
        if (cp[2] === 0 && p.x > cp[0]) { cp[2] = 1; this.s.cpWorld = this.world; this.s.cpNum = this.num; this.s.checkpointX = cp[0]; Audio.sfx("checkpoint"); }
      if (this.hasGoal && !p.hasGoal && !p.dead && p.x + p.w >= this.goalX) {
        p.hasGoal = true; p.goalX = this.goalX; p.goalY = this.goalY;
        const height = Math.max(0, this.goalY - (p.y + p.h));
        this.addScore([100, 400, 800, 2000, 5000][Math.min(4, Math.floor(height / 24))], p.x, p.y);
        Audio.stopMusic(); Audio.sfx("goal");
        this.done = "goal"; this.doneT = 0;
      }
      if (this.done === "goal") {
        this.doneT++;
        if (this.doneT === 60) Audio.sfx("clear");
        if (this.doneT > 230) return "clear";
      }
      if (this.hasRoom && !this.bossLocked && p.x > this.room0 + TILE * 2) {
        this.bossLocked = true;
        const x0 = Math.floor(this.room0 / TILE);
        for (let ty = 0; ty < ROWS - 2; ty++) this.lv.set(x0, ty, "X");
        Audio.playMusic("boss");
      }
      if (this.hasOrb) {
        this.orbT++;
        const tx = p.x + p.w / 2;
        if (this.orbT > 40 && Math.abs(tx - this.orbX) > 4) this.orbX += tx > this.orbX ? 0.9 : -0.9;
        const ox = this.orbX, oy = this.orbY + Math.sin(this.orbT * 0.08) * 4;
        if (Math.abs(p.x + p.w / 2 - ox) < 16 && Math.abs(p.y + p.h / 2 - oy) < 26 && this.done === null) {
          this.done = "goal"; this.doneT = 0; Audio.sfx("clear");
          this.addScore(5000, ox, oy);
          p.hasGoal = true; p.goalX = p.x + p.w; p.goalY = p.y + p.h; p.goalT = 999;
        }
      }
      this.updateCamera();
      return null;
    }
    updateParticles() { for (const pa of this.particles) pa.update(); this.particles = this.particles.filter((pa) => pa.life > 0); }
    updatePause(inp) {
      if (inp.p_up || inp.p_down) { this.pauseSel = (((this.pauseSel + (inp.p_down ? 1 : -1)) % 3) + 3) % 3; Audio.sfx("move"); }
      if (inp.p_ok) {
        Audio.sfx("select");
        if (this.pauseSel === 0) this.paused = false;
        else if (this.pauseSel === 1) return "restart";
        else return "quit";
      } else if (inp.p_pause || inp.p_back) this.paused = false;
      return null;
    }
    updateCamera() {
      const p = this.player;
      const target = p.x + p.w / 2 - W * 0.42;
      let maxx = this.lv.width * TILE - W, minx = 0;
      if (this.bossLocked) { minx = this.room0; maxx = Math.min(maxx, this.room0 + 29 * TILE - W); }
      this.camX += (target - this.camX) * 0.18;
      this.camX = Math.max(minx, Math.min(maxx, this.camX));
      const ty = p.y - 96;
      this.camY += (ty - this.camY) * 0.1;
      this.camY = Math.max(0, Math.min(ROWS * TILE - H, this.camY));
    }
    interactions() {
      const p = this.player;
      if (p.dead || p.hasGoal) return;
      for (const it of this.items) {
        if (it.alive && it.rise <= 0 && p.overlaps(it)) {
          it.alive = false;
          if (it.kind === "berry") { if (p.form === 0) { p.setForm(1); p.growT = 40; } Audio.sfx("powerup"); this.addScore(1000, it.x, it.y); }
          else if (it.kind === "flower") { if (p.form === 0) p.setForm(1); else p.setForm(2); p.growT = 40; Audio.sfx("powerup"); this.addScore(1000, it.x, it.y); }
          else if (it.kind === "star") { p.star = 600; Audio.playMusic("star"); this.addScore(1000, it.x, it.y); }
          else if (it.kind === "leaf") this.oneUp();
        }
      }
      for (const f of this.fireballs) {
        if (!f.alive) continue;
        for (const e of this.enemies) {
          if (e.alive && !e.dying && e.active && f.overlaps(e)) {
            f.alive = false; this.puff(f.x, f.y);
            if (e instanceof Boss) e.fireHit(this);
            else if (!e.fireproof) { e.killFlip(this, f.vx > 0 ? 1 : -1); Audio.sfx("kick"); }
            break;
          }
        }
      }
      for (const sh of this.shots) if (sh.alive && p.overlaps(sh)) this.hurtPlayer();
      for (const e of this.enemies.slice()) {
        if (!e.alive || e.dying || !e.active) continue;
        if (e instanceof FireBar) { if (e.touches(p)) this.hurtPlayer(); continue; }
        if (e instanceof Walker && e.flat) continue;
        if (e instanceof Plant && e.y >= e.hiddenY - 2) continue;
        if (!p.overlaps(e)) continue;
        if (e instanceof Boss && e.hurt > 0) continue;
        if (p.star > 0 && !(e instanceof Boss || e instanceof Crusher || e instanceof Bubble)) { e.killFlip(this, e.x > p.x ? 1 : -1); Audio.sfx("kick"); continue; }
        const fallingOnto = p.vy > 0 && (p.y + p.h) < e.y + e.h * 0.6;
        if (e instanceof Snail && e.shell && e.vx === 0 && !fallingOnto) { e.kick(this, p.x + p.w / 2 < e.x + e.w / 2 ? 1 : -1); p.inv = Math.max(p.inv, 8); continue; }
        if (e instanceof Snail && e.shell && e.kickT > 0) continue;
        if (fallingOnto && e.stompable) {
          e.onStomp(this, p);
          p.vy = this.jumpHeld ? -5.6 : -3.8;
          if (e instanceof Boss) p.vy = -6.0;
          p.jumping = true; p.combo++;
          this.addScore(100 * Math.min(8, p.combo), e.x, e.y);
          continue;
        }
        this.hurtPlayer();
      }
    }
    // ---- drawing
    T(name) { return Assets.tile(this.world, this.castle, name); }
    draw(c) {
      const cx = Math.trunc(this.camX) + (this.shake > 0 ? Math.floor(Math.random() * 5) - 2 : 0);
      const cy = Math.trunc(this.camY) + (this.shake > 0 ? Math.floor(Math.random() * 3) - 1 : 0);
      this.bg.draw(c, cx, cy, this.frame);
      this.drawTiles(c, cx, cy);
      if (this.hasGoal) {
        const gx = Math.trunc(this.goalX) - cx, top = Math.trunc(this.goalY) - 8 * TILE - cy, bottom = Math.trunc(this.goalY) - cy;
        c.rect(gx - 2, top, 4, bottom - top, OUT); c.rect(gx - 1, top, 2, bottom - top, rgb(230, 230, 240));
        c.circle(gx, top, 4, OUT); c.circle(gx, top, 3, rgb(255, 210, 60));
        let fy = top + 6;
        if (this.player.hasGoal) fy = Math.min(bottom - 16, this.player.y - cy);
        c.polygon([gx - 1, fy - 1, gx - 18, fy + 6, gx - 1, fy + 13], OUT);
        c.polygon([gx - 2, fy + 1, gx - 15, fy + 6, gx - 2, fy + 11], rgb(230, 60, 70));
        const hx = Math.trunc(this.goalX) + 6 * TILE - cx, hy = bottom;
        c.rect(hx - 1, hy - 41, 50, 42, OUT); c.rect(hx, hy - 40, 48, 40, rgb(200, 140, 90));
        c.polygon([hx - 6, hy - 39, hx + 24, hy - 62, hx + 54, hy - 39], OUT);
        c.polygon([hx - 3, hy - 40, hx + 24, hy - 59, hx + 51, hy - 40], rgb(210, 70, 60));
        c.rect(hx + 17, hy - 22, 14, 22, OUT); c.rect(hx + 18, hy - 21, 12, 21, rgb(110, 64, 40));
      }
      for (const cp of this.checkpoints) {
        const x = Math.trunc(cp[0]) - cx + 8, y = Math.trunc(cp[1]) - cy + TILE;
        c.rect(x - 1, y - 30, 3, 30, OUT);
        c.polygon([x + 1, y - 31, x + 14, y - 25, x + 1, y - 19], OUT);
        c.polygon([x + 2, y - 29, x + 11, y - 25, x + 2, y - 21], cp[2] ? rgb(80, 220, 100) : rgb(200, 200, 210));
      }
      for (const pl of this.platforms) pl.draw(c, cx, cy, this.world);
      for (const it of this.items) {
        if (it.rise > 0) {
          const spr = Assets.item(it.kind), vis = 16 - it.rise;
          c.blit(spr, Math.trunc(it.x - 1 - cx), Math.trunc(it.y - cy), 0, 0, spr.w, Math.max(0, Math.min(spr.h, vis)));
        } else it.draw(c, cx, cy);
      }
      for (const e of this.enemies) if (e.active) e.draw(c, cx, cy);
      this.drawPlayer(c, cx, cy);
      for (const f of this.fireballs) f.draw(c, cx, cy);
      for (const sh of this.shots) sh.draw(c, cx, cy);
      if (this.hasOrb) {
        const ox = Math.trunc(this.orbX - cx), oy = Math.trunc(this.orbY + Math.sin(this.orbT * 0.08) * 4 - cy);
        c.circle(ox, oy, 9, OUT); c.circle(ox, oy, 8, rgb(120, 230, 255)); c.circle(ox - 3, oy - 3, 3, WHITE);
        for (let i = 0; i < 4; i++) { const a = this.orbT * 0.05 + i * Math.PI / 2; c.set(ox + Math.cos(a) * 14, oy + Math.sin(a) * 14, rgb(255, 255, 200)); }
      }
      this.drawParticles(c, cx, cy);
      if (this.boss && this.bossLocked && this.boss.alive && !this.boss.dying) this.drawBossBar(c);
      this.drawHud(c);
      if (this.world === 0 && this.num === 0 && this.frame < 420 && !this.paused)
        c.text(KQ.touch ? "PAD: MOVE    A: JUMP    HOLD B: RUN (JUMP FARTHER)" : "ARROWS: MOVE    Z: JUMP    HOLD X: RUN (JUMP FARTHER)", W / 2, 24, 12, rgb(255, 255, 160), "center");
      if (this.paused) this.drawPause(c);
      if (this.done === "goal" && this.doneT > 60) c.bigText(this.castle ? "CASTLE CLEAR!" : "COURSE CLEAR!", W / 2, 80, 32, rgb(255, 230, 80));
    }
    drawTiles(c, cx, cy) {
      const x0 = Math.max(0, Math.floor(cx / TILE)), x1 = Math.min(this.lv.width - 1, Math.floor((cx + W) / TILE) + 1);
      const y0 = Math.max(0, Math.floor(cy / TILE)), y1 = Math.min(ROWS - 1, Math.floor((cy + H) / TILE) + 1);
      const lf = idiv(this.frame, 8) % 4, luckyF = [0, 1, 2, 1][idiv(this.frame, 10) % 4], g = this.lv.grid;
      for (let ty = y0; ty <= y1; ty++) {
        const row = g[ty];
        for (let tx = x0; tx <= x1; tx++) {
          const ch = row[tx];
          if (ch === ".") continue;
          const px = tx * TILE - cx;
          let py = ty * TILE - cy;
          const b = this.lv.bump.get(key(tx, ty));
          if (b) py -= Math.trunc(Math.sin(b / 8 * Math.PI) * 5);
          switch (ch) {
            case "#": c.blit(this.T((ty > 0 ? g[ty - 1][tx] : ".") !== "#" ? "top" : "fill"), px, py); break;
            case "B": c.blit(this.T("brick"), px, py); break;
            case "?": case "P": case "L": case "S": c.blit(this.T("lucky" + luckyF), px, py); break;
            case "u": c.blit(this.T("used"), px, py); break;
            case "X": c.blit(this.T(this.castle ? "fill" : "hard"), px, py); break;
            case "=": c.blit(this.T("semi"), px, py); break;
            case "U": {
              let start = tx; while (start > 0 && row[start - 1] === "U") start--;
              const right = (tx - start) % 2 === 1, top = ty === 0 || g[ty - 1][tx] !== "U";
              c.blit(this.T("pil_" + (right ? "r" : "l") + (top ? "t" : "")), px, py); break;
            }
            case "^": c.blit(this.T("spike"), px, py); break;
            case "~": c.blit((ty > 0 ? g[ty - 1][tx] : ".") !== "~" ? this.T("liq" + lf) : this.T("liqfill"), px, py); break;
            case "g": c.blit(Assets.gem(idiv(this.frame, 8) + tx), px + 4, py + 4); break;
          }
        }
      }
    }
    drawPlayer(c, cx, cy) {
      const p = this.player;
      if (p.inv > 0 && idiv(p.inv, 3) % 2 === 1 && !p.dead) return;
      let spr = p.sprite();
      const sx = Math.trunc(p.x - 3 - cx), sy = Math.trunc(p.y + p.h - spr.h - cy);
      if (p.star > 0 && idiv(p.star, 2) % 2 === 1) {
        const k = idiv(p.star, 4) % 3;
        if (k === 0) spr = spr.white();
        if (k === 0) c.blitAdd(spr, sx, sy, 60, 40, 0); else if (k === 1) c.blitAdd(spr, sx, sy, 60, 0, 50); else c.blitAdd(spr, sx, sy, 0, 50, 60);
        return;
      }
      c.blit(spr, sx, sy);
    }
    drawParticles(c, cx, cy) {
      const brick = this.T("brick"), brickCol = brick.w >= 6 ? brick.pixel(5, 5) : rgb(200, 96, 56);
      for (const pa of this.particles) {
        const x = Math.trunc(pa.x - cx), y = Math.trunc(pa.y - cy);
        if (pa.kind === "debris") { c.rect(x - 1, y - 1, 6, 6, OUT); c.rect(x, y, 4, 4, brickCol); }
        else if (pa.kind === "gem") c.blit(Assets.gem(idiv(pa.life, 3)), x, y);
        else if (pa.kind === "score") c.text(pa.data, x, y, 11, WHITE);
        else if (pa.kind === "puff") c.circle(x, y, Math.max(1, idiv(pa.life, 4)), WHITE);
      }
    }
    drawBossBar(c) {
      const b = this.boss, x0 = W / 2 - 60;
      c.rect(x0 - 2, 30, 124, 9, OUT); c.rect(x0, 32, 120, 5, rgb(80, 20, 30)); c.rect(x0, 32, Math.trunc(120 * b.hp / b.maxHp), 5, rgb(240, 60, 60));
      c.text(this.world < 3 ? "BARON BRUTE" : "KING CINDERHOG", W / 2, 40, 11, rgb(255, 220, 200), "center");
    }
    drawHud(c) {
      const s = this.s;
      c.rectAlpha(0, 0, W, 18, rgb(20, 14, 30), 150);
      c.text("WOOF x" + s.lives, 6, 3, 13, rgb(255, 220, 160));
      c.blit(Assets.gem(idiv(this.frame, 8)), 74, 5);
      c.text("x" + String(s.gems).padStart(2, "0"), 84, 3, 13, rgb(180, 240, 255));
      c.text(String(s.score).padStart(7, "0"), 150, 3, 13, WHITE);
      c.text("WORLD " + (this.world + 1) + "-" + (this.num + 1), 236, 3, 13, WHITE);
      if (INV) c.text("INVINCIBLE", W - 6, 3, 13, rgb(255, 230, 90), "right");
    }
    drawPause(c) {
      c.rectAlpha(0, 0, W, H, rgb(0, 0, 0), 150);
      c.bigText("PAUSED", W / 2, 60, 36, rgb(255, 230, 80));
      ["RESUME", "RESTART LEVEL", "QUIT TO MENU"].forEach((lab, i) => {
        const sel = i === this.pauseSel;
        c.text(sel ? "> " + lab + " <" : lab, W / 2, 100 + i * 20, 16, sel ? rgb(255, 240, 120) : rgb(200, 200, 220), "center");
      });
    }
  }

  // ------------------------------------------------------------------ save
  const SaveData = {
    load() {
      const s = { unlocked: 1, music: 6, sfx: 8, fullscreen: false, cleared: [] };
      try { const d = JSON.parse(localStorage.getItem(INV ? "woofquest-invincible-save" : "woofquest-save") || "{}"); Object.assign(s, d); } catch (e) {}
      s.unlocked = Math.max(1, Math.min(16, s.unlocked | 0));
      return s;
    },
    write(s) { try { localStorage.setItem(INV ? "woofquest-invincible-save" : "woofquest-save", JSON.stringify(s)); } catch (e) {} },
  };

  // ------------------------------------------------------------------ scenes
  const NAMES = ["GREEN MEADOWS", "SUNSCORCH DUNES", "FROSTPEAK", "MOLTEN DEPTHS"];

  class GameApp {
    constructor() {
      this.save = SaveData.load();
      this.session = new Session();
      this.running = true; this.muted = true;
      this.bgs = {};
      this.toggleFullscreenHook = null;
      Audio.setVolumes(0, 0);
      this.scene = MODE_SELECT ? new ModeSelect(this) : new Title(this);
    }
    goto(s) { this.scene = s; }
    newSession() { this.session = new Session(); }
    furthest() { const u = Math.min(16, this.save.unlocked) - 1; return [idiv(u, 4) + 1, (u % 4) + 1]; }
    toggleMute() {
      this.muted = !this.muted;
      if (this.muted) Audio.setVolumes(0, 0); else { Audio.setVolumes(this.save.music, this.save.sfx); Audio.sfx("select"); }
    }
    toggleFullscreen() { if (this.toggleFullscreenHook) this.toggleFullscreenHook(); }
    step(inp, c) { this.scene.update(inp); this.scene.draw(c); }
    scenicBg(c, t, theme) {
      if (!this.bgs[theme]) this.bgs[theme] = new Background(theme, false);
      this.bgs[theme].draw(c, t * 0.6, 24, t);
      const top = Assets.tile(theme, false, "top"), fill = Assets.tile(theme, false, "fill"), off = Math.trunc(t * 0.6) % 16;
      for (let x = 0; x < W + 16; x += 16) { c.blit(top, x - off, H - 32); c.blit(fill, x - off, H - 16); }
    }
  }

  class Scene { constructor(app) { this.app = app; this.t = 0; } }

  class Menu extends Scene {
    constructor(app) { super(app); this.sel = 0; }
    change() {}
    back() {}
    update(inp) {
      this.t++;
      const n = this.options().length;
      if (inp.p_up) { this.sel = (this.sel - 1 + n) % n; Audio.sfx("move"); }
      if (inp.p_down) { this.sel = (this.sel + 1) % n; Audio.sfx("move"); }
      if (inp.p_left || inp.p_right) this.change(this.sel, inp.p_left ? -1 : 1);
      if (inp.p_ok) this.choose(this.sel); else if (inp.p_back) this.back();
    }
    tap(x, y) {
      if (this.menuY0 === undefined) return;
      const i = Math.floor((y - this.menuY0 + 3) / 18), n = this.options().length;
      if (i < 0 || i >= n) return;
      this.sel = i; this.choose(i);
    }
    drawMenu(c, y0) {
      this.menuY0 = y0;
      this.options().forEach((o, i) => {
        const s = i === this.sel, y = y0 + i * 18;
        if (s) {
          const [w] = Canvas.textSize(o, 16);
          c.rect(W / 2 - ((w / 2) | 0) - 22, y - 3, w + 44, 19, UIOUT);
          c.rect(W / 2 - ((w / 2) | 0) - 21, y - 2, w + 42, 17, rgb(230, 120, 50));
          c.blit(Assets.gem(idiv(this.t, 8)), W / 2 - ((w / 2) | 0) - 16 + Math.trunc(Math.sin(this.t * 0.2) * 2), y + 2);
        }
        c.text(o, W / 2, y, 16, s ? WHITE : rgb(220, 220, 235), "center");
      });
    }
  }

  // first screen of the Android app: pick Normal or Invincible
  class ModeSelect extends Scene {
    constructor(app) { super(app); this.sel = INV ? 1 : 0; Audio.playMusic("title"); }
    pick(i) {
      INV = i === 1;
      try { localStorage.setItem("woofquest-mode", INV ? "invincible" : "normal"); } catch (e) {}
      this.app.save = SaveData.load();
      Audio.sfx("select");
      this.app.goto(new Title(this.app));
    }
    update(inp) {
      this.t++;
      if (inp.p_left || inp.p_right || inp.p_up || inp.p_down) { this.sel = 1 - this.sel; Audio.sfx("move"); }
      if (inp.p_ok) this.pick(this.sel);
    }
    tap(x, y) { if (y > 70 && y < 190) this.pick(x < W / 2 ? 0 : 1); }
    draw(c) {
      this.app.scenicBg(c, this.t, 0);
      c.bigText("WOOF QUEST", W / 2, 28, 40, rgb(255, 196, 70), 3);
      c.text("PICK A MODE", W / 2, 50, 16, WHITE, "center");
      [["NORMAL", "The real game.", "Enemies and pits", "can stop you."], ["INVINCIBLE", "Nothing can hurt you", "and you can never", "fall or lose a life."]].forEach(([t, a, b, d], i) => {
        const x = 34 + i * 166, y = 74, w = 150, h = 110, on = i === this.sel;
        c.rect(x - 2, y - 2, w + 4, h + 4, UIOUT);
        c.rectAlpha(x, y, w, h, on ? rgb(230, 120, 50) : rgb(20, 14, 30), on ? 235 : 190);
        if (on) c.rectOutline(x, y, w, h, rgb(255, 240, 150), 2);
        c.text(t, x + w / 2, y + 10, 18, on ? WHITE : rgb(255, 220, 150), "center");
        [a, b, d].forEach((l, k) => c.text(l, x + w / 2, y + 40 + k * 14, 12, WHITE, "center"));
        c.blit(i === 0 ? Assets.kit("small", "stand", false) : Assets.kit("small", "stand", true), x + w / 2 - 8, y + h - 24);
      });
      c.text("TAP ONE, OR USE THE PAD AND A", W / 2, H - 16, 12, rgb(255, 230, 120), "center");
    }
  }

  class Title extends Menu {
    constructor(app) { super(app); if (MODE_SELECT) this.sel = 1; Audio.playMusic("title"); }
    options() {
      const [w, n] = this.app.furthest();
      const o = [this.app.save.unlocked > 1 ? "CONTINUE  (WORLD " + w + "-" + n + ")" : "START GAME", "LEVEL SELECT", "HOW TO PLAY", "SETTINGS"];
      if (MODE_SELECT) o.unshift("MODE:  < " + (INV ? "INVINCIBLE" : "NORMAL") + " >");
      return o;
    }
    change(i, d) { if (MODE_SELECT && i === 0) this.toggleMode(); }
    toggleMode() {
      INV = !INV;
      try { localStorage.setItem("woofquest-mode", INV ? "invincible" : "normal"); } catch (e) {}
      this.app.save = SaveData.load();   // each mode keeps its own progress
      Audio.sfx("move");
    }
    choose(i) {
      if (MODE_SELECT) { if (i === 0) { this.toggleMode(); return; } i--; }
      Audio.sfx("select");
      const a = this.app;
      if (i === 0) { const [w, n] = a.furthest(); a.newSession(); a.goto(new LevelIntro(a, w - 1, n - 1)); }
      else if (i === 1) a.goto(new LevelSelect(a));
      else if (i === 2) a.goto(new HowTo(a));
      else a.goto(new Settings(a));
    }
    draw(c) {
      this.app.scenicBg(c, this.t, 0);
      c.bigText("WOOF QUEST", W / 2, 40 + Math.trunc(Math.sin(this.t * 0.05) * 3), 56, rgb(255, 196, 70), 3);
      c.text(INV ? "INVINCIBLE EDITION" : "A 32-BIT PLATFORM ADVENTURE", W / 2, 64, 13, WHITE, "center");
      c.blit(Assets.kit("big", WALKF[idiv(this.t, 8) % 4], false).scaled(2), 40, H - 32 - 48);
      c.blit(Assets.get("walker_0_" + (idiv(this.t, 10) % 2)).scaled(2), W - 72, H - 32 - 32);
      this.drawMenu(c, MODE_SELECT ? 82 : 90);
      if (!KQ.touch) c.text("ARROWS: CHOOSE    Z / ENTER: OK    M: SOUND " + (this.app.muted ? "ON" : "OFF"), W / 2, H - 12, 11, WHITE, "center");
    }
  }

  class LevelSelect extends Scene {
    constructor(app) { super(app); const u = app.save.unlocked - 1; this.cx = u % 4; this.cy = idiv(u, 4); }
    update(inp) {
      this.t++;
      if (inp.p_left) { this.cx = (this.cx + 3) % 4; Audio.sfx("move"); }
      if (inp.p_right) { this.cx = (this.cx + 1) % 4; Audio.sfx("move"); }
      if (inp.p_up) { this.cy = (this.cy + 3) % 4; Audio.sfx("move"); }
      if (inp.p_down) { this.cy = (this.cy + 1) % 4; Audio.sfx("move"); }
      if (inp.p_back) { Audio.sfx("back"); this.app.goto(new Title(this.app)); }
      else if (inp.p_ok) {
        const idx = this.cy * 4 + this.cx;
        if (idx < this.app.save.unlocked) { Audio.sfx("select"); this.app.newSession(); this.app.goto(new LevelIntro(this.app, this.cy, this.cx)); }
        else Audio.sfx("bump");
      }
    }
    draw(c) {
      const sv = this.app.save;
      this.app.scenicBg(c, this.t, this.cy);
      c.bigText("LEVEL SELECT", W / 2, 16, 30, rgb(255, 196, 70));
      for (let wy = 0; wy < 4; wy++) {
        c.text((wy + 1) + "  " + NAMES[wy], 30, 38 + wy * 36, 12, WHITE);
        for (let lx = 0; lx < 4; lx++) {
          const idx = wy * 4 + lx, x = 200 + lx * 42, y = 36 + wy * 36, s = lx === this.cx && wy === this.cy, unlocked = idx < sv.unlocked;
          c.rect(x - 1, y - 1, 36, 30, UIOUT);
          let col = unlocked ? rgb(240, 170, 60) : rgb(90, 90, 110);
          if (s) col = unlocked ? rgb(255, 240, 140) : rgb(150, 150, 170);
          c.rect(x, y, 34, 28, col);
          if (unlocked) {
            c.text(lx < 3 ? (wy + 1) + "-" + (lx + 1) : "CASTLE", x + 17, y + 4, lx === 3 ? 11 : 13, rgb(40, 24, 30), "center", false);
            if (sv.cleared.indexOf(idx) >= 0) c.blit(Assets.gem(0), x + 13, y + 17);
          } else { c.rect(x + 11, y + 12, 12, 10, rgb(60, 60, 76)); c.rectOutline(x + 13, y + 6, 8, 8, rgb(60, 60, 76), 2); }
        }
      }
      c.text(KQ.touch ? "PAD: PICK    A: PLAY    B: BACK" : "ARROWS: PICK    Z: PLAY    X: BACK", W / 2, H - 12, 11, WHITE, "center");
    }
  }

  class LevelIntro extends Scene {
    constructor(app, world, num) { super(app); this.world = world; this.num = num; Audio.stopMusic(); }
    update(inp) { this.t++; if (this.t > 150 || (this.t > 30 && inp.p_ok)) this.app.goto(new Playing(this.app, this.world, this.num)); }
    draw(c) {
      c.clear(rgb(14, 10, 22));
      c.bigText("WORLD " + (this.world + 1) + "-" + (this.num + 1), W / 2, 66, 40, rgb(255, 196, 70));
      c.text(NAMES[this.world] + (this.num === 3 ? " - CASTLE" : ""), W / 2, 92, 14, WHITE, "center");
      c.blit(Assets.kit("small", "stand", false).scaled(2), W / 2 - 40, 120);
      c.text("x  " + this.app.session.lives, W / 2 + 4, 130, 18, WHITE);
    }
  }

  class Playing extends Scene {
    constructor(app, world, num) { super(app); this.world = world; this.num = num; this.play = new LevelPlay(app.session, world, num); }
    update(inp) {
      const r = this.play.update(inp), a = this.app, ss = a.session;
      if (r === "clear") {
        ss.form = this.play.player.form; ss.cpWorld = -1; ss.cpNum = -1;
        const idx = this.world * 4 + this.num;
        if (a.save.cleared.indexOf(idx) < 0) a.save.cleared.push(idx);
        a.save.unlocked = Math.max(a.save.unlocked, Math.min(16, idx + 2));
        SaveData.write(a.save);
        if (idx >= 15) a.goto(new Ending(a)); else a.goto(new LevelIntro(a, idiv(idx + 1, 4), (idx + 1) % 4));
      } else if (r === "dead") {
        ss.lives--; ss.form = 0;
        if (ss.lives <= 0) a.goto(new GameOver(a)); else a.goto(new LevelIntro(a, this.world, this.num));
      } else if (r === "restart") { ss.form = 0; a.goto(new LevelIntro(a, this.world, this.num)); }
      else if (r === "quit") a.goto(new Title(a));
    }
    draw(c) { this.play.draw(c); }
  }

  class GameOver extends Scene {
    constructor(app) { super(app); Audio.stopMusic(); Audio.sfx("gameover"); }
    update(inp) { this.t++; if (this.t > 60 && (inp.p_ok || this.t > 300)) this.app.goto(new Title(this.app)); }
    draw(c) {
      c.clear(rgb(10, 6, 14));
      c.bigText("GAME OVER", W / 2, 80, 48, rgb(230, 70, 70));
      c.text("SCORE " + this.app.session.score, W / 2, 116, 14, WHITE, "center");
      c.text("Your unlocked levels are saved.", W / 2, 140, 12, rgb(200, 200, 220), "center");
      if (this.t > 60) c.text(KQ.touch ? "PRESS A" : "PRESS Z", W / 2, 170, 13, rgb(255, 230, 120), "center");
    }
  }

  class Ending extends Scene {
    constructor(app) { super(app); Audio.playMusic("ending"); }
    update(inp) { this.t++; if (this.t > 120 && inp.p_ok) this.app.goto(new Title(this.app)); }
    draw(c) {
      this.app.scenicBg(c, this.t, 0);
      c.bigText("YOU SAVED THE KINGDOM!", W / 2, 40, 30, rgb(255, 196, 70));
      ["King Cinderhog is defeated and the four lands are free.", "Thanks for playing WOOF QUEST!", "", "FINAL SCORE  " + this.app.session.score]
        .forEach((l, i) => c.text(l, W / 2, 70 + i * 16, 13, WHITE, "center"));
      const up = idiv(this.t, 20) % 2 === 1;
      c.blit(Assets.kit("big", up ? "jump" : "stand", false).scaled(2), W / 2 - 16, H - 32 - 48 - (up ? 8 : 0));
      if (this.t > 120) c.text(KQ.touch ? "PRESS A" : "PRESS Z", W / 2, 150, 13, rgb(255, 230, 120), "center");
    }
  }

  class HowTo extends Scene {
    update(inp) { this.t++; if (inp.p_ok || inp.p_back) { Audio.sfx("back"); this.app.goto(new Title(this.app)); } }
    draw(c) {
      this.app.scenicBg(c, this.t, 2);
      c.rectAlpha(20, 12, W - 40, H - 30, rgb(20, 14, 30), 210);
      c.bigText("HOW TO PLAY", W / 2, 26, 28, rgb(255, 196, 70));
      (KQ.touch ? [["MOVE", "LEFT / RIGHT ON THE PAD"], ["JUMP", "A  (hold = higher)"], ["RUN / THROW FIRE", "HOLD B"],
       ["CROUCH", "DOWN ON THE PAD (when big)"], ["PAUSE", "PAUSE BUTTON or PHONE BACK"], ["SOUND ON/OFF", "SOUND BUTTON"]]
      : [["MOVE", "LEFT / RIGHT ARROWS"], ["JUMP", "Z  or  SPACE  or  UP  (hold = higher)"], ["RUN / THROW FIRE", "HOLD X"],
       ["CROUCH", "DOWN (when big)"], ["PAUSE", "ENTER or ESC"], ["SOUND ON/OFF", "M"]]).forEach(([a, b], i) => {
        c.text(a, 40, 46 + i * 15, 13, rgb(255, 220, 150)); c.text(b, 170, 46 + i * 15, 13, WHITE);
      });
      const kinds = ["berry", "flower", "star", "leaf"], tips = ["Berry: grow big", "Fire flower: throw fire", "Star: invincible", "Green leaf: extra life"];
      for (let i = 0; i < 4; i++) { const x = 40 + (i % 2) * 170, y = 134 + idiv(i, 2) * 20; c.blit(Assets.item(kinds[i]), x, y); c.text(tips[i], x + 20, y + 2, 12, WHITE); }
      c.text("Jump on enemies. Hit gold blocks from below. Reach the flag!", W / 2, 176, 12, rgb(200, 230, 255), "center");
      c.text(KQ.touch ? "PRESS A TO GO BACK" : "PRESS Z TO GO BACK", W / 2, H - 14, 11, rgb(255, 230, 120), "center");
    }
  }

  class Settings extends Menu {
    options() {
      const sv = this.app.save;
      return [(KQ.touch ? "SOUND ON/OFF:  " : "SOUND ON/OFF (M KEY):  ") + (this.app.muted ? "OFF" : "ON"), "MUSIC  < " + sv.music + " >", "SOUND  < " + sv.sfx + " >", (KQ.touch ? "FULLSCREEN" : "FULLSCREEN (F11)"), "ERASE SAVE", "BACK"];
    }
    change(i, d) {
      const sv = this.app.save;
      if (i === 0) { this.app.toggleMute(); return; }
      if (i === 1) sv.music = Math.max(0, Math.min(10, sv.music + d));
      else if (i === 2) sv.sfx = Math.max(0, Math.min(10, sv.sfx + d));
      else if (i === 3) this.app.toggleFullscreen();
      if (!this.app.muted) Audio.setVolumes(sv.music, sv.sfx);
      Audio.sfx("move");
      SaveData.write(sv);
    }
    choose(i) {
      if (i <= 3) this.change(i, 1);
      else if (i === 4) { this.app.save.unlocked = 1; this.app.save.cleared = []; SaveData.write(this.app.save); Audio.sfx("break"); }
      else this.back();
    }
    back() { Audio.sfx("back"); SaveData.write(this.app.save); this.app.goto(new Title(this.app)); }
    draw(c) {
      this.app.scenicBg(c, this.t, 1);
      c.bigText("SETTINGS", W / 2, 40, 34, rgb(255, 196, 70));
      this.drawMenu(c, 80);
      c.text(KQ.touch ? "UP/DOWN: CHOOSE   LEFT/RIGHT: CHANGE   B: BACK" : "UP/DOWN: CHOOSE   LEFT/RIGHT: CHANGE   X: BACK", W / 2, H - 12, 11, WHITE, "center");
    }
  }

  function init(levelData) {
    LD = levelData;
    // glyph x offsets inside each font sheet
    LD.fontX = {};
    for (const f in LD.fontW) { let x = 0; LD.fontX[f] = LD.fontW[f].map((w) => { const o = x; x += w; return o; }); }
  }

  const KQ = { touch: false, W, H, S, init, Assets, Audio, Canvas, Sprite, GameApp, LevelPlay, Session, rgb, get invincible() { return INV; } };
  return KQ;
})();
if (typeof module !== "undefined") module.exports = KQ;
