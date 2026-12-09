// Node replay test: the recorded bot runs must clear all 16 levels in the browser version too.
const fs = require("fs"), path = require("path");
const KQ = require("./game.js");
const LD = JSON.parse(fs.readFileSync(path.join(__dirname, "leveldata.json")));
KQ.init(LD);
const mk = (o) => Object.assign({ left: false, right: false, jump: false, run: false, p_jump: false }, o);
function macro(i, f) {
  switch (i) {
    case 0: return mk({ right: true, run: true });
    case 1: return mk({ right: true, run: true, jump: f < 30, p_jump: f === 0 });
    case 2: return mk({ right: true, run: true, jump: f < 4, p_jump: f === 0 });
    case 3: return mk({});
    case 4: return mk({ left: true });
    case 5: return mk({ right: true, run: true, jump: f >= 8 && f < 38, p_jump: f === 8 });
    case 6: return mk({ right: true, run: true, jump: f >= 16 && f < 46, p_jump: f === 16 });
    case 7: return mk({ right: f >= 14, jump: f < 30, p_jump: f === 0 });
    case 8: return mk({ left: true, jump: f < 30, p_jump: f === 0 });
    case 9: return mk({ right: true, jump: f < 30, p_jump: f === 0 });
    default: return mk({ right: f < 12, run: true });
  }
}
const canvas = new KQ.Canvas(KQ.W, KQ.H);
const dir = path.join(__dirname, "..", "tools", "recordings");
let ok = 0, total = 0, same = 0;
for (const file of fs.readdirSync(dir).sort()) {
  const doc = JSON.parse(fs.readFileSync(path.join(dir, file)));
  const lp = new KQ.LevelPlay(new KQ.Session(), doc.world, doc.num);
  let res = null, frame = 0;
  outer: for (const i of doc.macros) for (let f = 0; f < doc.commit; f++) {
    res = lp.update(macro(i, f)); frame++;
    if (frame % 200 === 0) lp.draw(canvas);
    if (res !== null) break outer;
  }
  total++; if (res === "clear") ok++; if (lp.s.score === doc.score) same++;
  console.log(`${doc.world + 1}-${doc.num + 1}: ${res === "clear" ? "CLEAR" : "FAIL (" + res + ")"} frames=${frame} score=${lp.s.score} python_score=${doc.score}`);
}
console.log(`${ok}/${total} cleared, ${same}/${total} scores identical`);
const app = new KQ.GameApp(); const inp = {};
for (let f = 0; f < 600; f++) { inp.p_ok = f % 90 === 0; inp.ok = inp.p_ok; app.step(inp, canvas); }
console.log("menus ok: " + app.scene.constructor.name);
process.exit(ok === total && same === total ? 0 : 1);
