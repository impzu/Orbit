// Checks that the speed bake lands every output frame on the right source frame. Needs ffmpeg and ffprobe on PATH.
const cp = require('child_process'), fs = require('fs'), os = require('os'), path = require('path'), assert = require('assert');
const H = require('../premiere/com.orbit.panel/js/handles.js');
(async () => {
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'orbitbake-'));
const src = path.join(dir, 'COLOR_test_v01.mov');
// Frame N has luma N*1.7, so a frame's number can be read back from its brightness.
let r = cp.spawnSync('ffmpeg', ['-y', '-v', 'error', '-f', 'lavfi', '-i', "color=c=gray:s=320x180:r=24000/1001,geq=lum='N*1.7':cb=128:cr=128,format=yuv422p10le",
  '-f', 'lavfi', '-i', 'sine=f=440:r=48000', '-frames:v', '120', '-t', '5.005', '-c:v', 'prores_ks', '-profile:v', '3', '-c:a', 'pcm_s24le', src], { encoding: 'utf8' });
assert.strictEqual(r.status, 0, 'source clip failed: ' + r.stderr + String(r.error));
function lumas(file, n) {
  const out = cp.spawnSync('ffmpeg', ['-v', 'error', '-i', file, '-vf', 'signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-', '-f', 'null', '-'], { encoding: 'utf8' }).stdout;
  return [...out.matchAll(/YAVG=([\d.]+)/g)].map(m => Number(m[1])).slice(0, n);
}
const raw = lumas(src, 120);
// Which source frame does a brightness belong to? The nearest frame of the untouched source (frames 20 and up; darker ones clip).
const frameOf = y => { let bi = 20, bd = 1e9; for (let f = 20; f < 120; f++) { const d = Math.abs(y - raw[f]); if (d < bd) { bd = d; bi = f; } } return bi; };
const data = { file: path.basename(src), fps: 24000 / 1001, headFrames: 30, bodyFrames: 60, tailFrames: 30, handleFrames: 30, totalFrames: 120, hasAudio: true, disabled: '' };
for (const [speed, reversed] of [[2, false], [0.5, false], [1.25, false], [2, true]]) {
  const length = Math.round(60 / speed);
  const baked = await H.retimeGraded('ffmpeg', src, data, speed, reversed, length);
  const got = lumas(baked.file, baked.plan.frames).map(frameOf);
  assert.strictEqual(got.length, baked.plan.frames, 'frame count at ' + speed);
  const p = baked.plan;
  // The first frame of the clip's own picture is output frame p.before and must show source frame `head`.
  const first = reversed ? 89 : 30;
  assert(got[p.before] === first, `speed ${speed}${reversed ? ' reversed' : ''}: clip starts on source frame ${got[p.before]}, wanted ${first}`);
  const lastWant = reversed ? first - speed * (length - 1) : first + speed * (length - 1);
  assert(Math.abs(got[p.before + length - 1] - lastWant) <= 1, `speed ${speed}: last frame of the clip is source ${got[p.before + length - 1]}, wanted about ${lastWant}`);
  const step = got[p.before + 1] - got[p.before];
  assert(Math.abs(Math.abs(step) - speed) <= 1.01, `speed ${speed}: step ${step}`);
  assert.strictEqual(baked.data.bodyFrames, length);
  assert.strictEqual(baked.data.headFrames + baked.data.bodyFrames + baked.data.tailFrames <= baked.data.totalFrames, true);
  const a = cp.spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=sample_rate', '-of', 'csv=p=0', baked.file], { encoding: 'utf8' }).stdout.trim();
  assert.strictEqual(a, '48000');
  console.log(`speed ${speed}${reversed ? ' reversed' : ''}: ${p.frames} frames, clip starts at ${p.before}, source frame ${got[p.before]}, step ${step}`);
}

// A 29.97 fps file on a 23.976 timeline, which is what Resolve's Original preset makes from 29.97 footage.
const src2 = path.join(dir, 'COLOR_ntsc30_v01.mov');
r = cp.spawnSync('ffmpeg', ['-y', '-v', 'error', '-f', 'lavfi', '-i', "color=c=gray:s=320x180:r=30000/1001,geq=lum='N*1.4':cb=128:cr=128,format=yuv422p10le",
  '-f', 'lavfi', '-i', 'sine=f=440:r=48000', '-frames:v', '123', '-t', '4.1041', '-c:v', 'prores_ks', '-profile:v', '3', '-c:a', 'pcm_s24le', src2], { encoding: 'utf8' });
assert.strictEqual(r.status, 0, 'source clip failed: ' + r.stderr);
const raw2 = lumas(src2, 123);
const frameOf2 = y => { let bi = 20, bd = 1e9; for (let f = 20; f < 123; f++) { const d = Math.abs(y - raw2[f]); if (d < bd) { bd = d; bi = f; } } return bi; };
const TL = 23.976, SRC = 30000 / 1001, F = 24000 / 1001;
const data2 = { file: path.basename(src2), fps: TL, headFrames: 24, bodyFrames: 50, tailFrames: 24, handleFrames: 24, totalFrames: 98, hasAudio: true, disabled: '' };
for (const [speed, reversed] of [[2, false], [0.5, false], [1.6, false], [2, true]]) {
  const length = Math.round(50 / speed);
  const baked = await H.retimeGraded('ffmpeg', src2, data2, speed, reversed, length), p = baked.plan;
  const got = lumas(baked.file, p.frames).map(frameOf2);
  assert.strictEqual(got.length, p.frames);
  const head = reversed ? 24 : 24;           // head and tail are both 24 here
  // Time in the source file at output frame k: the clip's first picture is at `head` timeline frames, then moves at `speed`.
  const wantFrame = k => reversed ? ((98 - 1 - head) / F - (k - p.before) * speed / F) * SRC : (head / F + (k - p.before) * speed / F) * SRC;
  for (const k of [p.before, p.before + length - 1]) {
    const wf = reversed ? (98 - 1 - head) / F * SRC - (k - p.before) * speed / F * SRC : wantFrame(k);
    assert(Math.abs(got[k] - wf) <= 1.6, `29.97 file, speed ${speed}${reversed ? ' reversed' : ''}: output frame ${k} shows source frame ${got[k]}, wanted about ${wf.toFixed(1)}`);
  }
  console.log(`29.97 file at speed ${speed}${reversed ? ' reversed' : ''}: ok, ${p.frames} frames`);
}
// Reversed handle filler from a 29.97 file: exactly `count` timeline frames, taken from the right place.
const rev = path.join(dir, 'rev.mov');
await H.makeReverse('ffmpeg', src2, 30, 10, TL, true, rev);
const n = Number(cp.spawnSync('ffprobe', ['-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', rev], { encoding: 'utf8' }).stdout.trim());
const rate = cp.spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=r_frame_rate', '-of', 'csv=p=0', rev], { encoding: 'utf8' }).stdout.trim();
assert.strictEqual(n, 10, 'reversed handle frame count'); assert.strictEqual(rate, '24000/1001', 'reversed handle rate ' + rate);
const rg = lumas(rev, 10).map(frameOf2);
assert(Math.abs(rg[0] - (39 / F * SRC)) <= 2.5 && Math.abs(rg[9] - (30 / F * SRC)) <= 2.5, 'reversed handle content ' + rg.join(' '));
console.log('reversed handles from a 29.97 file: ok', rg.join(' '));
console.log('BAKE OK');

})().catch(e => { console.error(e); process.exit(1); });
