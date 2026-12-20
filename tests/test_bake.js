// Checks that the speed change lands every output frame on the right source frame. Needs ffmpeg on PATH.
const cp = require('child_process'), fs = require('fs'), os = require('os'), path = require('path'), assert = require('assert');
const H = require('../premiere/com.orbit.panel/js/handles.js');
(async () => {
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'orbitbake-'));
const F = 24000 / 1001, SRC = 30000 / 1001;
// Frame N has luma N*k, so a frame's number can be read back from its brightness.
function make(name, rate, frames, k) {
  const out = path.join(dir, name);
  const r = cp.spawnSync('ffmpeg', ['-y', '-v', 'error', '-f', 'lavfi', '-i', `color=c=gray:s=320x180:r=${rate},geq=lum='N*${k}':cb=128:cr=128,format=yuv422p10le`,
    '-frames:v', String(frames), '-c:v', 'prores_ks', '-profile:v', '3', out], { encoding: 'utf8' });
  assert.strictEqual(r.status, 0, 'source clip failed: ' + r.stderr + String(r.error));
  return out;
}
function lumas(file) {
  const out = cp.spawnSync('ffmpeg', ['-v', 'error', '-i', file, '-vf', 'signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-', '-f', 'null', '-'], { encoding: 'utf8' }).stdout;
  return [...out.matchAll(/YAVG=([\d.]+)/g)].map(m => Number(m[1]));
}
function counted(file) {
  return Number(cp.spawnSync('ffprobe', ['-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', file], { encoding: 'utf8' }).stdout.trim());
}
function rateOf(file) {
  return cp.spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=r_frame_rate', '-of', 'csv=p=0', file], { encoding: 'utf8' }).stdout.trim();
}
const cases = [
  { label: '23.976 file', name: 'COLOR_a_v01.mov', rate: '24000/1001', frames: 120, k: 1.7, fps: F, srcRate: F },
  { label: '29.97 file',  name: 'COLOR_b_v01.mov', rate: '30000/1001', frames: 150, k: 1.4, fps: F, srcRate: SRC },
];
for (const c of cases) {
  const src = make(c.name, c.rate, c.frames, c.k);
  const raw = lumas(src);
  assert.strictEqual(raw.length, c.frames);
  const frameOf = y => { let bi = 0, bd = 1e9; for (let f = 18; f < c.frames; f++) { const d = Math.abs(y - raw[f]); if (d < bd) { bd = d; bi = f; } } return bi; };
  const data = { file: path.basename(src), fps: c.fps, totalFrames: Math.round(c.frames * F / c.srcRate), disabled: '' };
  const seconds = c.frames / c.srcRate;
  for (const [speed, reversed] of [[2, false], [0.5, false], [1.25, false], [1.6, false], [2, true]]) {
    const length = Math.floor(seconds * F / speed) - 1;       // the clip uses the whole file, minus a frame of safety
    const baked = await H.retimeGraded('ffmpeg', src, data, speed, reversed, length);
    assert.strictEqual(baked.frames, length);
    assert.strictEqual(counted(baked.file), length, `${c.label} x${speed}: frame count`);
    assert.strictEqual(rateOf(baked.file), '24000/1001', 'output rate');
    const got = lumas(baked.file).map(y => y / c.k);          // brightness back to a source frame number
    const want = k => {
      const t = k * speed / F;                                 // seconds into the file, at the speed
      return reversed ? (seconds - 1 / F - t) * c.srcRate : t * c.srcRate;
    };
    // check the first and last frames, plus a spread in between (frames before 18 are too dark to read)
    for (const k of [0, Math.floor(length / 4), Math.floor(length / 2), length - 1]) {
      const w = want(k);
      if (w < 18 || got[k] < 0) continue;
      assert(Math.abs(frameOf(got[k] * c.k) - w) <= 1.6, `${c.label}, x${speed}${reversed ? ' reversed' : ''}: output frame ${k} shows file frame ${frameOf(got[k] * c.k)}, wanted about ${w.toFixed(1)}`);
    }
    // frame to frame step is the speed, in file frames (measured where the frames are bright enough to read)
    const ks = []; for (let k = 0; k < length; k++) if (want(k) >= 18) ks.push(k);
    const k0 = ks[0], k1 = ks[ks.length - 1];
    const step = (frameOf(got[k1] * c.k) - frameOf(got[k0] * c.k)) / (k1 - k0);
    assert(Math.abs(Math.abs(step) - speed * c.srcRate / F) < 0.15, `${c.label} x${speed}: step ${step}`);
    console.log(`${c.label} at ${speed}${reversed ? ' reversed' : ''}: ${length} frames, ok`);
  }
}
// prepare(): no speed change uses the graded file as it is, and warns when the length is off
const src = path.join(dir, 'COLOR_a_v01.mov');
let out = await H.prepare({ ffmpeg: 'ffmpeg' }, dir, { file: 'COLOR_a_v01.mov', fps: F, totalFrames: 120 }, 1, false, 120);
assert.strictEqual(out.color, src); assert.strictEqual(out.retimed, false); assert(!out.warn);
out = await H.prepare({ ffmpeg: 'ffmpeg' }, dir, { file: 'COLOR_a_v01.mov', fps: F, totalFrames: 120 }, 1, false, 100);
assert(/trimmed|clip is 100/i.test(out.warn || ''), 'length warning: ' + out.warn);
out = await H.prepare({ ffmpeg: 'ffmpeg' }, dir, { file: 'COLOR_a_v01.mov', fps: F, totalFrames: 120 }, 2, false, 90);
assert(out.retimed && /early/.test(out.warn || ''), 'runs-out warning: ' + out.warn);
console.log('BAKE OK');
})().catch(e => { console.error(e); process.exit(1); });
