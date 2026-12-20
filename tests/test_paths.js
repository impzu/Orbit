// latestGraded searches the timestamped export folders; last_export.json round trips.
const fs = require('fs'), os = require('os'), path = require('path'), assert = require('assert');
process.env.APPDATA = fs.mkdtempSync(path.join(os.tmpdir(), 'orbitpaths-'));
const H = require('../premiere/com.orbit.panel/js/handles.js'), P = require('../premiere/com.orbit.panel/js/paths.js');
const root = fs.mkdtempSync(path.join(os.tmpdir(), 'graded-'));
function put(dir, name, id, version, mtime) {
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, name + '.mov'), 'x');
  const sc = path.join(dir, name + '.orbit.json');
  fs.writeFileSync(sc, JSON.stringify({ id, version, file: name + '.mov', fps: 24, totalFrames: 10 }));
  fs.utimesSync(sc, mtime, mtime);
}
put(path.join(root, 'cut_2026-12-20_010000'), 'COLOR_a_v01', 'a', 1, 1000);
put(path.join(root, 'cut_2026-12-20_010000'), 'COLOR_b_v01', 'b', 1, 1000);
put(path.join(root, 'cut_2026-12-20_020000'), 'COLOR_a_v02', 'a', 2, 2000);   // a re-export of clip a only
const a = H.latestGraded(root, 'a'), b = H.latestGraded(root, 'b');
assert.strictEqual(a.file, 'COLOR_a_v02.mov'); assert.strictEqual(path.basename(a.dir), 'cut_2026-12-20_020000');
assert.strictEqual(b.file, 'COLOR_b_v01.mov'); assert.strictEqual(path.basename(b.dir), 'cut_2026-12-20_010000');
// a folder that is one export itself works too
assert.strictEqual(H.latestGraded(a.dir, 'a').file, 'COLOR_a_v02.mov');
assert.strictEqual(H.latestGraded(root, 'nope'), null); assert.strictEqual(H.latestGraded(path.join(root, 'missing'), 'a'), null);
P.writeLast({ project: 'Film', xml: '/x/cut_1', xmlRoot: '/x', graded: '/g', gradedRoot: '/g' });
const l = P.readLast(); assert(l.project === 'Film' && l.xmlRoot === '/x' && l.gradedRoot === '/g' && l.updated);
P.writeLast({ graded: '/g/new' }); assert.strictEqual(P.readLast().gradedRoot, '/g'); assert.strictEqual(P.readLast().graded, '/g/new');
const lg = fs.mkdtempSync(path.join(os.tmpdir(), 'orbitlog-'));
assert.strictEqual(P.logFile(), path.join(P.home, 'orbit_log.txt'));
P.setLogFolder(lg); assert.strictEqual(P.logFile(), path.join(lg, 'orbit_log.txt'));
P.setLogFolder(path.join(lg, 'gone')); assert.strictEqual(P.logFile(), path.join(P.home, 'orbit_log.txt'));
P.setLogFolder(lg); P.resetLogFolder(); assert.strictEqual(P.logFile(), path.join(P.home, 'orbit_log.txt')); P.resetLogFolder();
console.log('PATHS OK');
