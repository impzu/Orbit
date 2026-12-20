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

  async function makeReverse(ffmpeg, src, first, count, fps, hasAudio, out) {
    var info = probe(ffmpeg, src), enc = encoding(info);
    // Frame numbers are in timeline frames. The file may run at another rate (29.97 on a 23.976 timeline), so cut by
    // time and conform to the timeline rate afterwards.
    var F = exactNumber(fps), t0 = (first / F).toFixed(6), t1 = ((first + count) / F).toFixed(6);
    var vf = 'setpts=PTS-STARTPTS,trim=start=' + t0 + ':end=' + t1 + ',setpts=PTS-STARTPTS,reverse,setpts=PTS-STARTPTS,fps=fps=' + exactRate(fps) + ':round=near';
    var args = ['-y', '-v', 'error', '-i', src];
    if (hasAudio) args.push('-f', 'lavfi', '-i', 'anullsrc=r=' + enc.rate + ':cl=stereo');
    args.push('-map', '0:v:0', '-vf', vf);
    if (hasAudio) args.push('-map', '1:a:0', '-c:a', 'pcm_f32le', '-t', String(count / fps));
    args = args.concat(enc.video, ['-frames:v', String(count)], enc.tags, [out]);
    var r = await run(ffmpeg, args, 'making reversed handles ' + path.basename(out));
    if (r.status !== 0) fail('Making reversed handles', r, args);
    return out;
  }

  /* Plan for a speed change. Everything is in frames of the sequence. The graded file runs at 100%; the copy runs at
     `speed` (reversed first if asked). The first frame of the clip stays on the same source frame, so the picture
     lines up with the clip inside the nest, which keeps Premiere's own speed.
       head, body, tail: frames of the graded file before, inside and after the clip's own picture
       length: how long the clip is on the timeline */
  function retimePlan(data, speed, reversed, length) {
    var head = reversed ? data.tailFrames : data.headFrames, tail = reversed ? data.headFrames : data.tailFrames;
    var total = data.totalFrames;
    var before = Math.round(head / speed);                   // output frames ahead of the clip
    var frames = Math.floor(before + (total - 1 - head) / speed) + 1;
    return { before: before, frames: frames, length: length, head: head, total: total,
      shift: before - head / speed,                          // output frames to add to every time stamp
      after: Math.max(0, frames - before - length),
      handle: Math.round(data.handleFrames / speed) };
  }

  async function retimeGraded(ffmpeg, src, data, speed, reversed, length) {
    var plan = retimePlan(data, speed, reversed, length), fps = data.fps;
    if (reversed && data.totalFrames > 900) {
      throw new Error('This clip is reversed and ' + data.totalFrames + ' frames long. Orbit can only reverse up to 900 frames. Set Reverse on its nest by hand.');
    }
    var tag = '_x' + Math.round(speed * 1000) + (reversed ? 'R' : '');
    var out = src.replace(/\.[^.]+$/, '') + tag + '.mov';
    var cached = fs.existsSync(out) && fs.statSync(out).size > 0 && fs.statSync(out).mtimeMs >= fs.statSync(src).mtimeMs;
    var info = probe(ffmpeg, src), enc = encoding(info);
    if (!cached) {
      // Output slot j shows the frame that lands within half a frame of j. The half-frame bias plus round=down makes
      // that window [j-0.5, j+0.5), so a frame that falls exactly on a slot (the clip's first frame) is never lost to
      // a rounding tie. One extra frame of lead-in keeps every time stamp above zero; it is trimmed off again.
      // Time based, so a file at another frame rate (29.97 on a 23.976 timeline) lines up too. Hsec is how far into
      // the file the clip's own picture starts. For a file at the timeline rate this is the same as counting frames.
      var F = exactNumber(fps), Hsec = (plan.head / F).toFixed(9), lead = ((plan.before + 1.5001) / F).toFixed(9);
      var pts = '((N/FR-' + Hsec + ')/' + speed + '+' + lead + ')/TB';
      var vf = (reversed ? 'reverse,' : '') + 'setpts=' + pts + ',fps=fps=' + exactRate(fps) + ':round=down:start_time=0,trim=start_frame=1,setpts=PTS-STARTPTS';
      var args = ['-y', '-v', 'error', '-i', src, '-map', '0:v:0', '-vf', vf];
      if (data.hasAudio) {
        // Same pitch change Premiere makes when it speeds audio up, lined up to the same frame as the picture.
        var delay = plan.shift / fps, sr = enc.rate;
        var af = (reversed ? 'areverse,' : '') + 'asetrate=' + (sr * speed) + ',aresample=' + sr +
          (delay > 0 ? ',adelay=' + Math.round(delay * 1000) + ':all=1' : delay < 0 ? ',atrim=start=' + (-delay) + ',asetpts=PTS-STARTPTS' : '') +
          ',apad';
        args.push('-map', '0:a:0', '-af', af, '-c:a', 'pcm_f32le', '-t', String(plan.frames / fps));
      }
      args = args.concat(enc.video, ['-frames:v', String(plan.frames)], enc.tags, [out]);
      note('Re-encoding ' + path.basename(src) + ' at ' + Math.round(speed * 1000) / 10 + '%' + (reversed ? ' reversed' : '') + ' (' + plan.frames + ' frames). This can take a while on 4K.');
      var r = await run(ffmpeg, args, 'speed change for ' + path.basename(src));
      if (r.status !== 0) fail('Putting the ' + Math.round(speed * 100) + '% speed' + (reversed ? ' and reverse' : '') + ' back into ' + path.basename(src), r, args);
    }
    return { file: out, plan: plan,
      data: { file: path.basename(out), fps: fps, headFrames: plan.before, bodyFrames: length, tailFrames: plan.after,
              handleFrames: plan.handle, totalFrames: plan.frames, hasAudio: data.hasAudio, disabled: data.disabled } };
  }

  /* Returns paths and positions (seconds inside the nest) for one graded clip.
     speed and reversed come from the clip in Premiere; length is its length on the timeline, in frames. */
  async function buildPieces(cfg, graded, data, buffer, reverse, speed, reversed, length) {
    var fps = data.fps, want = Math.round(buffer * fps), src = path.join(graded, data.file);
    if (data.handleFrames !== want) throw new Error('Buffer mismatch: Resolve used ' + (data.handleFrames / fps).toFixed(2) + 's, Premiere is set to ' + buffer + 's.');
    speed = speed || 1;
    var changed = Math.abs(speed - 1) > 0.001 || !!reversed;
    if (changed) {
      var baked = await retimeGraded(cfg.ffmpeg, src, data, speed, reversed, length);
      src = baked.file;
      data = baked.data;
      want = data.handleFrames;
    }
    var head = Math.min(data.headFrames, want), tail = Math.min(data.tailFrames, want);
    var out = { color: src, colorAt: (want - head) / fps, pieces: [], body: data.bodyFrames / fps, handle: want / fps,
      handleFrames: want, hasAudio: data.hasAudio !== false, speed: speed, retimed: changed };
    var stem = src.replace(/\.[^.]+$/, '');
    async function piece(tag, count, at, atStart) {
      if (count <= 0) return;
      if (count > data.totalFrames) throw new Error(data.file + ' is too short to fill the handle by reversing it.');
      var spare = data.totalFrames > count ? 1 : 0;  // skip the boundary frame so it is not shown twice
      var first = atStart ? spare : data.totalFrames - count - spare;
      var file = stem + '_rev' + tag + '.mov';
      var made = fs.existsSync(file) && fs.statSync(file).size > 0 && fs.statSync(file).mtimeMs >= fs.statSync(src).mtimeMs;
      if (!made) await makeReverse(cfg.ffmpeg, src, first, count, fps, data.hasAudio, file);
      out.pieces.push({ path: file, at: at });
    }
    if (reverse === false) return out;  // leave missing handles empty
    await piece('HEAD', want - head, 0, true);
    await piece('TAIL', want - tail, (want + data.bodyFrames + tail) / fps, false);
    return out;
  }
  var api = { latestGraded: latestGraded, makeReverse: makeReverse, buildPieces: buildPieces, retimePlan: retimePlan, retimeGraded: retimeGraded, setNote: function (fn) { note = fn || function () {}; } };
  root.Handles = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : this);
