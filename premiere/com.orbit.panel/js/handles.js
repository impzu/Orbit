/* Finds the newest graded version of a clip and builds reversed handles with ffmpeg. */
(function (root) {
  var fs = require('fs'), path = require('path'), cp = require('child_process');

  function latestGraded(folder, id) {
    var best = null;
    fs.readdirSync(folder).forEach(function (f) {
      if (!/\.orbit\.json$/.test(f)) return;
      var d;
      try { d = JSON.parse(fs.readFileSync(path.join(folder, f), 'utf8')); } catch (e) { return; }
      if (d.id !== id || !fs.existsSync(path.join(folder, d.file))) return;
      if (!best || d.version > best.version) best = d;
    });
    return best;
  }

  function probe(ffmpeg, file) {
    // ffmpeg prints stream details on stderr and exits non-zero when given no output.
    return cp.spawnSync(ffmpeg, ['-hide_banner', '-i', file], { encoding: 'utf8' }).stderr || '';
  }

  function makeReverse(ffmpeg, src, first, count, fps, hasAudio, out) {
    var info = probe(ffmpeg, src), rate = (info.match(/(\d+) Hz/) || [0, 48000])[1];
    var tags = [];
    var m = info.match(/yuv\w+\((tv|pc)(?:, *([\w-]+)(?:\/([\w-]+)\/([\w-]+))?)?/);
    if (m) {
      tags.push('-color_range', m[1]);
      var space = m[2], prim = m[3] || m[2], trc = m[4] || m[2];
      if (space && !/unknown|progressive/.test(space)) tags.push('-colorspace', space);
      if (prim && !/unknown|progressive/.test(prim)) tags.push('-color_primaries', prim);
      if (trc && !/unknown|progressive/.test(trc)) tags.push('-color_trc', trc);
    }
    var vf = 'trim=start_frame=' + first + ':end_frame=' + (first + count) + ',reverse,setpts=PTS-STARTPTS';
    var args = ['-y', '-v', 'error', '-i', src];
    if (hasAudio) args.push('-f', 'lavfi', '-i', 'anullsrc=r=' + rate + ':cl=stereo');
    args.push('-map', '0:v:0', '-vf', vf);
    if (hasAudio) args.push('-map', '1:a:0', '-c:a', 'pcm_f32le', '-t', String(count / fps));
    // Graded stills may be transparent, which only ProRes 4444 can carry.
    var alpha = /yuva/.test(info);
    args.push('-c:v', 'prores_ks', '-profile:v', alpha ? '4' : '3', '-pix_fmt', alpha ? 'yuva444p10le' : 'yuv422p10le',
      '-frames:v', String(count));
    args = args.concat(tags, [out]);
    var r = cp.spawnSync(ffmpeg, args, { encoding: 'utf8' });
    if (r.status !== 0) throw new Error('ffmpeg failed: ' + (r.stderr || (r.error && r.error.message)));
    return out;
  }

  /* A black ProRes file matching the timeline, long enough for the longest black clip. */
  function makeBlack(ffmpeg, folder, width, height, fps, frames) {
    var whole = Math.round(fps * 1001 / 1000);
    var rate = Math.abs(fps - Math.round(fps)) < 0.001 ? String(Math.round(fps)) : (whole * 1000) + '/1001';
    var out = path.join(folder, 'orbit_black_' + width + 'x' + height + '_' + rate.replace('/', '-') + '_' + frames + '.mov');
    if (fs.existsSync(out) && fs.statSync(out).size > 0) return out;
    var r = cp.spawnSync(ffmpeg, ['-y', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=black:s=' + width + 'x' + height + ':r=' + rate,
      '-frames:v', String(frames), '-c:v', 'prores_ks', '-profile:v', '0', '-pix_fmt', 'yuv422p10le',
      '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', out], { encoding: 'utf8' });
    if (r.status !== 0) throw new Error('Could not make the black video. Check ffmpeg in Settings. ' + (r.stderr || ''));
    return out;
  }

  /* Returns paths and positions (seconds inside the nest) for one graded clip. */
  function buildPieces(cfg, graded, data, buffer, reverse) {
    var fps = data.fps, want = Math.round(buffer * fps), src = path.join(graded, data.file);
    var head = Math.min(data.headFrames, want), tail = Math.min(data.tailFrames, want);
    if (data.handleFrames !== want) throw new Error('Buffer mismatch: Resolve used ' + (data.handleFrames / fps).toFixed(2) + 's, Premiere is set to ' + buffer + 's.');
    var out = { color: src, colorAt: (want - head) / fps, pieces: [], body: data.bodyFrames / fps };
    var stem = src.replace(/\.[^.]+$/, '');
    function piece(tag, count, at, atStart) {
      if (count <= 0) return;
      if (count > data.totalFrames) throw new Error(data.file + ' is too short to fill the handle by reversing it.');
      var spare = data.totalFrames > count ? 1 : 0;  // skip the boundary frame so it is not shown twice
      var first = atStart ? spare : data.totalFrames - count - spare;
      var file = stem + '_rev' + tag + '.mov';
      var made = fs.existsSync(file) && fs.statSync(file).size > 0 && fs.statSync(file).mtimeMs >= fs.statSync(src).mtimeMs;
      if (!made) makeReverse(cfg.ffmpeg, src, first, count, fps, data.hasAudio, file);
      out.pieces.push({ path: file, at: at });
    }
    if (reverse === false) return out;  // leave missing handles empty
    piece('HEAD', want - head, 0, true);
    piece('TAIL', want - tail, (want + data.bodyFrames + tail) / fps, false);
    return out;
  }
  var api = { makeBlack: makeBlack, latestGraded: latestGraded, makeReverse: makeReverse, buildPieces: buildPieces };
  root.Handles = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : this);
