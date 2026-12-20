/* Finds the newest graded version of a clip and puts a speed change back into it with ffmpeg. */
(function (root) {
  var fs = require('fs'), path = require('path'), cp = require('child_process');

  /* The newest graded file for a clip. `folder` is a graded folder or the folder that holds the timestamped export
     folders; both are searched. A re-export of a few clips lands in a newer folder, and those clips win. */
  function latestGraded(folder, id) {
    var best = null, dirs = [folder];
    try {
      fs.readdirSync(folder).forEach(function (n) {
        var p = path.join(folder, n);
        try { if (fs.statSync(p).isDirectory()) dirs.push(p); } catch (e) { /* skip */ }
      });
    } catch (e) { return null; }
    dirs.forEach(function (dir) {
      var names; try { names = fs.readdirSync(dir); } catch (e) { return; }
      names.forEach(function (f) {
        if (!/\.orbit\.json$/.test(f)) return;
        var d, sc = path.join(dir, f);
        try { d = JSON.parse(fs.readFileSync(sc, 'utf8')); } catch (e) { return; }
        if (d.id !== id || !fs.existsSync(path.join(dir, d.file))) return;
        d.dir = dir; d.stamp = fs.statSync(sc).mtimeMs;
        if (!best || d.stamp > best.stamp || (d.stamp === best.stamp && d.version > best.version)) best = d;
      });
    });
    return best;
  }

  var note = function () {};
  /* Runs ffmpeg without freezing the panel. While it works, `note` is called every 15 seconds. */
  function run(ffmpeg, args, what) {
    return new Promise(function (resolve) {
      var err = '', began = Date.now(), child;
      try { child = cp.spawn(ffmpeg, args, { windowsHide: true }); }
      catch (e) { return resolve({ status: -1, stderr: String(e.message || e) }); }
      child.stderr.on('data', function (d) { err = (err + d).slice(-4000); });
      var beat = setInterval(function () { note('... still working: ' + what + ' (' + Math.round((Date.now() - began) / 1000) + 's)'); }, 15000);
      child.on('error', function (e) { clearInterval(beat); resolve({ status: -1, stderr: String(e.message || e) }); });
      child.on('close', function (code) { clearInterval(beat); resolve({ status: code, stderr: err }); });
    });
  }

  function probe(ffmpeg, file) {
    // ffmpeg prints stream details on stderr and exits non-zero when given no output.
    return cp.spawnSync(ffmpeg, ['-hide_banner', '-i', file], { encoding: 'utf8' }).stderr || '';
  }

  // Resolve reports 23.976; the real rate is 24000/1001. ffmpeg gets the exact fraction so long clips do not drift.
  function exactRate(fps) {
    var bases = [24, 30, 48, 60, 120];
    for (var i = 0; i < bases.length; i++) if (Math.abs(fps - bases[i] * 1000 / 1001) < 0.002) return (bases[i] * 1000) + '/1001';
    return String(fps);
  }

  function exactNumber(fps) {
    var m = /^(\d+)\/(\d+)$/.exec(exactRate(fps));
    return m ? Number(m[1]) / Number(m[2]) : fps;
  }

  function fail(what, r, args) {
    var text = (r.stderr || (r.error && r.error.message) || '').trim().split('\n').slice(-8).join('\n');
    throw new Error(what + ' failed (ffmpeg exit ' + r.status + ').\nCommand: ffmpeg ' + args.join(' ') + '\n' + text);
  }

  // Colour tags and codec choice that keep a re-encoded copy looking like the graded file.
  function encoding(info) {
    var tags = [], m = info.match(/yuv\w+\((tv|pc)(?:, *([\w-]+)(?:\/([\w-]+)\/([\w-]+))?)?/);
    if (m) {
      tags.push('-color_range', m[1]);
      var space = m[2], prim = m[3] || m[2], trc = m[4] || m[2];
      if (space && !/unknown|progressive/.test(space)) tags.push('-colorspace', space);
      if (prim && !/unknown|progressive/.test(prim)) tags.push('-color_primaries', prim);
      if (trc && !/unknown|progressive/.test(trc)) tags.push('-color_trc', trc);
    }
    // Graded stills may be transparent, which only ProRes 4444 can carry.
    var alpha = /yuva/.test(info);
    return { tags: tags, alpha: alpha, rate: Number((info.match(/(\d+) Hz/) || [0, 48000])[1]),
      video: ['-c:v', 'prores_ks', '-profile:v', alpha ? '4' : '3', '-pix_fmt', alpha ? 'yuva444p10le' : 'yuv422p10le'] };
  }

  /* Puts a speed change back into a graded clip.
     Resolve exports the clip at 100%: exactly the source frames the clip uses, nothing before or after. The copy made
     here runs at `speed` (backwards first if the clip is reversed) and is exactly `length` timeline frames long, so it
     lines up with the clip inside the nest and Premiere's own speed is not needed on it.
     Works by time, so a file at another frame rate (29.97 on a 23.976 timeline) lines up too. */
  async function retimeGraded(ffmpeg, src, data, speed, reversed, length) {
    var fps = data.fps;
    if (reversed && data.totalFrames > 900) {
      throw new Error('This clip is reversed and ' + data.totalFrames + ' frames long. Orbit can only reverse up to 900 frames. Set Reverse on its nest by hand.');
    }
    var tag = '_x' + Math.round(speed * 1000) + (reversed ? 'R' : '') + '_' + length + 'f';
    var out = src.replace(/\.[^.]+$/, '') + tag + '.mov';
    var cached = fs.existsSync(out) && fs.statSync(out).size > 0 && fs.statSync(out).mtimeMs >= fs.statSync(src).mtimeMs;
    var info = probe(ffmpeg, src), enc = encoding(info);
    if (!cached) {
      // Output slot j shows the frame that lands within half a frame of j. A lead-in of one and a half frames plus
      // round=down puts that window at [j-0.5, j+0.5), so a frame exactly on a slot is never lost to a rounding tie.
      // The extra frame is trimmed off again.
      var F = exactNumber(fps), lead = (1.5001 / F).toFixed(9);
      var pts = '((N/FR)/' + speed + '+' + lead + ')/TB';
      var vf = (reversed ? 'reverse,' : '') + 'setpts=' + pts + ',fps=fps=' + exactRate(fps) + ':round=down:start_time=0,trim=start_frame=1,setpts=PTS-STARTPTS';
      var args = ['-y', '-v', 'error', '-i', src, '-map', '0:v:0', '-an', '-vf', vf].concat(enc.video, ['-frames:v', String(length)], enc.tags, [out]);
      note('Re-encoding ' + path.basename(src) + ' at ' + Math.round(speed * 1000) / 10 + '%' + (reversed ? ' reversed' : '') + ' (' + length + ' frames). This can take a while on 4K.');
      var r = await run(ffmpeg, args, 'speed change for ' + path.basename(src));
      if (r.status !== 0) fail('Putting the ' + Math.round(speed * 100) + '% speed' + (reversed ? ' and reverse' : '') + ' back into ' + path.basename(src), r, args);
    }
    return { file: out, frames: length };
  }

  /* The file to put on top of a clip. `speed` and `reversed` come from the clip in Premiere; `length` is its length on
     the timeline in frames. Returns { color: path to the file, frames, retimed, warn }. */
  async function prepare(cfg, graded, data, speed, reversed, length) {
    var src = path.join(data.dir || graded, data.file);
    speed = speed || 1;
    var changed = Math.abs(speed - 1) > 0.001 || !!reversed, out;
    if (changed) {
      var baked = await retimeGraded(cfg.ffmpeg, src, data, speed, reversed, length);
      out = { color: baked.file, frames: baked.frames, retimed: true };
    } else out = { color: src, frames: data.totalFrames, retimed: false };
    // A graded file that is not the length of the clip means the clip was trimmed after it was exported.
    if (changed && Math.floor(data.totalFrames / speed) < length - 1) out.warn = 'the graded file only has ' + data.totalFrames + ' frames, so at ' + Math.round(speed * 100) + '% it runs out ' + (length - Math.floor(data.totalFrames / speed)) + ' frames early.';
    else if (Math.abs(out.frames - length) > 1 && !changed) out.warn = 'the graded file has ' + out.frames + ' frames but the clip is ' + length + ' frames long. Trimmed since the export?';
    return out;
  }
  var api = { latestGraded: latestGraded, prepare: prepare, retimeGraded: retimeGraded, setNote: function (fn) { note = fn || function () {}; } };
  root.Handles = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : this);
