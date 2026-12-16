/* Premiere side (ExtendScript + QE). Every entry point takes and returns URI-encoded JSON. */
var TICKS = 254016000000;

function orbitStr(v) {
  if (v === null || v === undefined) return 'null';
  if (typeof v === 'number') return isFinite(v) ? String(v) : 'null';
  if (typeof v === 'boolean') return String(v);
  if (typeof v === 'string') {
    return '"' + v.replace(/[\\"\x00-\x1f]/g, function (c) { return '\\u' + ('000' + c.charCodeAt(0).toString(16)).slice(-4); }) + '"';
  }
  var out = [], k, i;
  if (v instanceof Array) { for (i = 0; i < v.length; i++) out.push(orbitStr(v[i])); return '[' + out.join(',') + ']'; }
  for (k in v) if (v.hasOwnProperty(k)) out.push(orbitStr(k) + ':' + orbitStr(v[k]));
  return '{' + out.join(',') + '}';
}
function orbitRun(encoded, fn) {
  var res;
  try { res = fn(eval('(' + decodeURIComponent(encoded) + ')')); }
  catch (e) { res = { error: String(e.message || e) + (e.line ? ' (line ' + e.line + ')' : '') }; }
  return encodeURIComponent(orbitStr(res));
}
function orbitSeq(id) {
  if (!id) return app.project.activeSequence;
  for (var i = 0; i < app.project.sequences.numSequences; i++) {
    if (app.project.sequences[i].sequenceID === id) return app.project.sequences[i];
  }
  throw new Error('Sequence not found.');
}
function orbitFps(seq) { return TICKS / Number(seq.timebase); }
function orbitEach(tracks, fn) {
  for (var t = 0; t < tracks.numTracks; t++) {
    var clips = tracks[t].clips;
    for (var i = 0; i < clips.numItems; i++) fn(clips[i], t);
  }
}
/* Why a clip cannot go to Resolve, or null if it can. Disabled clips and nests are included. */
function orbitSkipReason(c) {
  if (c.isAdjustmentLayer()) return 'adjustment layer';
  var p = c.projectItem;
  if (!p) return 'title or graphic';
  if (!orbitCompound(p) && !p.getMediaPath()) return 'no media file: title, graphic or color matte';
  return null;
}
/* Nests, multicam and merged clips have no single media file, so they are matched by name. */
function orbitCompound(p) {
  return !!((p.isSequence && p.isSequence()) || (p.isMulticamClip && p.isMulticamClip()) || (p.isMergedClip && p.isMergedClip()));
}
function orbitKey(p) { return orbitCompound(p) || !p.getMediaPath() ? 'seq:' + p.name : p.getMediaPath(); }
function orbitPartners(seq, key, start, tol) {
  var found = [];
  orbitEach(seq.audioTracks, function (c, t) {
    if (c.projectItem && Math.abs(c.start.seconds - start) < tol && orbitKey(c.projectItem) === key) found.push({ clip: c, track: t });
  });
  return found;
}
function orbitInfo(seq, c, t) {
  var key = orbitKey(c.projectItem), audio = orbitPartners(seq, key, c.start.seconds, 0.5 / orbitFps(seq));
  var audioOff = audio.length > 0;
  for (var i = 0; i < audio.length; i++) if (!audio[i].clip.disabled) audioOff = false;
  var off = c.disabled ? (audioOff ? 'A&V' : 'V') : (audioOff ? 'A' : '');
  return { name: c.name, path: key, compound: orbitCompound(c.projectItem), disabled: off, track: t + 1,
           start: c.start.seconds, end: c.end.seconds, srcIn: c.inPoint.seconds, srcOut: c.outPoint.seconds,
           speed: c.getSpeed(), reversed: !!c.isSpeedReversed() };
}

function orbitExport(a) {
  return orbitRun(a, function (args) {
    var seq = orbitSeq();
    if (!seq) throw new Error('Open a timeline first.');
    var clips = [], skipped = [], black = [];
    orbitEach(seq.videoTracks, function (c, t) {
      // Black video has no file; Orbit makes one for Resolve and Premiere keeps the original.
      if (!c.isAdjustmentLayer() && c.projectItem && !orbitCompound(c.projectItem) && !c.projectItem.getMediaPath() &&
          /^black video/i.test(c.projectItem.name)) {
        black.push({ track: t + 1, start: c.start.seconds, end: c.end.seconds, disabled: c.disabled ? 'V' : '' });
        return;
      }
      var why = orbitSkipReason(c);
      if (why) skipped.push(c.name + ' (' + why + ')');
      else clips.push(orbitInfo(seq, c, t));
    });
    if (!clips.length) throw new Error('No video clips to export.');
    clips.sort(function (x, y) { return x.start - y.start || x.track - y.track; });
    seq.exportAsFinalCutProXML(args.xml, 1);
    if (!new File(args.xml).exists) throw new Error('Premiere did not write the XML.');
    return { timeline: seq.name, fps: orbitFps(seq), clips: clips, skipped: skipped, black: black,
             width: seq.frameSizeHorizontal, height: seq.frameSizeVertical };
  });
}

function orbitProject(a) {
  return orbitRun(a, function () { return { name: app.project.name, file: String(app.project.path || '') }; });
}

/* timeline -> timeline_COLOR_v1, then _v2 and so on. Starting from a _COLOR copy still counts from the original name. */
function orbitColorName(name) {
  var base = name.replace(/_COLOR(_v\d+)?$/, ''), top = 0, found = new RegExp('^' + base.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '_COLOR(?:_v(\\d+))?$');
  for (var i = 0; i < app.project.sequences.numSequences; i++) {
    var m = found.exec(app.project.sequences[i].name);
    if (m) top = Math.max(top, m[1] ? parseInt(m[1], 10) : 1);
  }
  return base + '_COLOR_v' + (top + 1);
}

function orbitPrepare(a) {
  return orbitRun(a, function (args) {
    var seq = orbitSeq(), chosen = [];
    if (!seq) throw new Error('Open a timeline first.');
    app.project.save();
    if (args.mode === 'selected') {
      orbitEach(seq.videoTracks, function (c, t) { if (c.isSelected() && !orbitSkipReason(c)) chosen.push(orbitInfo(seq, c, t)); });
      if (!chosen.length) throw new Error('Select one or more video clips first.');
    } else {
      var before = {}, i;
      for (i = 0; i < app.project.sequences.numSequences; i++) before[app.project.sequences[i].sequenceID] = true;
      if (!seq.clone()) throw new Error('Could not copy the timeline.');
      var copy = null;
      for (i = 0; i < app.project.sequences.numSequences; i++) {
        if (!before[app.project.sequences[i].sequenceID]) copy = app.project.sequences[i];
      }
      copy.name = orbitColorName(seq.name);
      app.project.openSequence(copy.sequenceID);
      seq = copy;
      orbitEach(seq.videoTracks, function (c, t) { if (!orbitSkipReason(c) && c.projectItem.name.indexOf('NEST_') !== 0) chosen.push(orbitInfo(seq, c, t)); });
    }
    return { seqId: seq.sequenceID, clips: chosen };
  });
}

function orbitBin(name) {
  var root = app.project.rootItem;
  for (var i = 0; i < root.children.numItems; i++) {
    if (root.children[i].name === name && root.children[i].type === ProjectItemType.BIN) return root.children[i];
  }
  return root.createBin(name);
}
function orbitImport(path, bin) {
  var i;
  function find() {
    for (i = 0; i < bin.children.numItems; i++) {
      if (bin.children[i].getMediaPath() === new File(path).fsName) return bin.children[i];
    }
    return null;
  }
  var found = find();
  if (found) { found.refreshMedia(); return found; }
  if (!app.project.importFiles([new File(path).fsName], true, bin, false)) throw new Error('Could not import ' + path);
  found = find();
  if (!found) throw new Error('Imported but cannot find ' + path);
  return found;
}
function orbitSourceSize(item) {
  var m = String(item.getProjectColumnsMetadata()).match(/(\d{3,5})\s*[x×]\s*(\d{3,5})/);
  return m ? { w: Number(m[1]), h: Number(m[2]) } : null;
}
function orbitQE(seq) {
  app.enableQE();
  app.project.openSequence(seq.sequenceID);
  return qe.project.getActiveSequence();
}
function orbitQEItem(seq, kind, track, start) {
  var q = orbitQE(seq), t = kind === 'video' ? q.getVideoTrackAt(track) : q.getAudioTrackAt(track);
  for (var i = 0; i < t.numItems; i++) {
    var it = t.getItemAt(i);
    if (it.type !== 'Empty' && Math.abs(Number(it.start.secs) - start) < 0.02) return it;
  }
  return null;
}

/* Read every effect into plain data, so the originals can be removed before the nest is placed. */
function orbitSnapshot(clip, warnings) {
  var out = [];
  for (var i = 0; i < clip.components.numItems; i++) {
    var c = clip.components[i];
    if (c.displayName === 'Time Remapping') continue;  // speed already lives in the clip and the graded file
    var fx = { name: c.displayName, params: [] };
    for (var j = 0; j < c.properties.numItems; j++) {
      var p = c.properties[j], d = { name: p.displayName };
      try {
        if (p.isTimeVarying && p.isTimeVarying()) {
          var keys = p.getKeys();
          d.keys = [];
          for (var k = 0; k < keys.length; k++) d.keys.push({ t: keys[k].seconds, v: p.getValueAtKey(keys[k]) });
        } else d.value = p.getValue();
      } catch (e) { warnings.push('could not read "' + fx.name + ' > ' + d.name + '"'); }
      fx.params.push(d);
    }
    out.push(fx);
  }
  return out;
}

function orbitApply(effects, to, seq, kind, track, mapTime, warnings) {
  var intrinsic = { 'Motion': 1, 'Opacity': 1, 'Volume': 1, 'Channel Volume': 1, 'Panner': 1 };
  var taken = {};
  for (var i = 0; i < effects.length; i++) {
    var src = effects[i], name = src.name, dst = null, j;
    if (!intrinsic[name]) {
      var qItem = orbitQEItem(seq, kind, track, to.start.seconds);
      var fx = kind === 'video' ? qe.project.getVideoEffectByName(name) : qe.project.getAudioEffectByName(name);
      if (!qItem || !fx) { warnings.push('could not re-add effect "' + name + '"'); continue; }
      if (kind === 'video') qItem.addVideoEffect(fx); else qItem.addAudioEffect(fx);
    }
    var nth = taken[name] || 0, seen = 0;
    for (j = 0; j < to.components.numItems; j++) {
      if (to.components[j].displayName === name) { if (seen === nth) { dst = to.components[j]; break; } seen++; }
    }
    taken[name] = nth + 1;
    if (!dst) { warnings.push('effect "' + name + '" is missing on the nest'); continue; }
    var count = Math.min(src.params.length, dst.properties.numItems);
    for (j = 0; j < count; j++) {
      var d = src.params[j], dp = dst.properties[j];
      try {
        if (d.keys) {
          dp.setTimeVarying(true);
          for (var k = 0; k < d.keys.length; k++) {
            var t = orbitSecs(mapTime(d.keys[k].t));
            dp.addKey(t);
            dp.setValueAtKey(t, d.keys[k].v, true);
          }
        } else if (d.value !== undefined) dp.setValue(d.value, true);
      } catch (e) { warnings.push('check "' + name + ' > ' + d.name + '" by hand'); }
    }
  }
}

/* An audio track with nothing between start and end; adds one if they are all busy. */
function orbitFreeAudioTrack(seq, start, end) {
  for (var t = 0; t < seq.audioTracks.numTracks; t++) {
    var clips = seq.audioTracks[t].clips, busy = false;
    for (var i = 0; i < clips.numItems; i++) {
      if (clips[i].start.seconds < end - 0.001 && clips[i].end.seconds > start + 0.001) busy = true;
    }
    if (!busy) return t;
  }
  var n = seq.audioTracks.numTracks;
  orbitQE(seq).addTracks(0, seq.videoTracks.numTracks, 1);
  return n;
}

function orbitSecs(s) { var t = new Time(); t.seconds = s; return t; }

/* Timeline positions must sit exactly on a frame. At 23.976 one second is 23.976 frames, so a raw 1.0s would land
   between frames and the clip could come out one frame off. Source in/out points keep using orbitSecs. */
var orbitFrame = 0, orbitFrameTicks = 0;
function orbitUseFrames(seq) { orbitFrameTicks = Number(seq.timebase); orbitFrame = orbitFrameTicks / TICKS; }
function orbitSnap(s) { return orbitFrame ? Math.round(s / orbitFrame) * orbitFrame : s; }
function orbitAt(s) {
  var t = new Time();
  t.seconds = orbitSnap(s);
  if (orbitFrameTicks) { try { t.ticks = String(Math.round(s / orbitFrame) * orbitFrameTicks); } catch (e) {} }
  return t;
}

function orbitNest(a) {
  return orbitRun(a, function (args) {
    var job = args.job, seq = orbitSeq(args.seqId), warnings = [];
    app.project.openSequence(seq.sequenceID);
    orbitUseFrames(seq);
    var fps = orbitFps(seq), B = Math.round(args.buffer * fps) * orbitFrame, tol = 0.5 / fps, vt = job.track - 1, video = null, audio = [];
    orbitEach(seq.videoTracks, function (c, t) { if (t === vt && Math.abs(c.start.seconds - job.start) < tol) video = c; });
    if (!video) throw new Error('Cannot find ' + job.label + ' on the timeline.');
    var start = video.start.seconds, end = video.end.seconds, origIn = video.inPoint.seconds, key = orbitKey(video.projectItem);
    var label = video.projectItem.getColorLabel(), size = orbitSourceSize(video.projectItem);
    audio = orbitPartners(seq, key, start, tol);

    // Build the nest from exactly this clip and its linked audio.
    orbitEach(seq.videoTracks, function (c) { c.setSelected(false, false); });
    orbitEach(seq.audioTracks, function (c) { c.setSelected(false, false); });
    video.disabled = false;
    for (var n = 0; n < audio.length; n++) audio[n].clip.disabled = false;
    video.setSelected(true, true);
    for (var i = 0; i < audio.length; i++) audio[i].clip.setSelected(true, true);
    var oldIn = seq.getInPoint ? seq.getInPoint() : null, oldOut = seq.getOutPoint ? seq.getOutPoint() : null;
    seq.setInPoint(start);
    seq.setOutPoint(end);
    var nest = seq.createSubsequence(true);
    if (!nest) throw new Error('Premiere could not create the nest for ' + job.label);
    nest.name = 'NEST_' + job.label;
    var nestItem = nest.projectItem, bin = orbitBin(args.bin);
    nestItem.moveBin(bin);
    nestItem.setColorLabel(label);
    if (size) {
      var st = nest.getSettings();
      st.videoFrameWidth = size.w;
      st.videoFrameHeight = size.h;
      nest.setSettings(st);
    } else warnings.push('source size unknown; check framing');

    // Inside: original moves to the buffer point with its video and audio both off.
    var innerTrack = -1;
    orbitEach(nest.videoTracks, function (c, t) { innerTrack = t; c.move(orbitAt(B - c.start.seconds)); c.disabled = true; });
    orbitEach(nest.audioTracks, function (c) { c.move(orbitAt(B - c.start.seconds)); c.disabled = true; });
    if (innerTrack < 0) throw new Error('The nest came out empty for ' + job.label);
    function extendInner(c) {
      try {
        var extra = Math.min(B, c.inPoint.seconds), newStart = c.start.seconds - extra, newEnd = c.end.seconds + B;
        c.inPoint = orbitSecs(c.inPoint.seconds - extra);
        c.start = orbitAt(newStart);
        c.outPoint = orbitSecs(c.outPoint.seconds + B);
        c.end = orbitAt(newEnd);
      } catch (e) { warnings.push('original inside the nest was not extended (it is switched off anyway)'); }
    }
    orbitEach(nest.videoTracks, extendInner);
    orbitEach(nest.audioTracks, extendInner);

    // Graded file plus reversed handles, one track above the original.
    var top = innerTrack + 1;
    var needV = top + 1 - nest.videoTracks.numTracks, needA = top + 1 - nest.audioTracks.numTracks;
    if (needV > 0 || needA > 0) orbitQE(nest).addTracks(Math.max(needV, 0), nest.videoTracks.numTracks, Math.max(needA, 0));
    var files = [{ path: job.color, at: job.colorAt }].concat(job.pieces);
    for (i = 0; i < files.length; i++) {
      nest.overwriteClip(orbitImport(files[i].path, bin), orbitAt(files[i].at), top, top);
    }

    // Outside: swap the originals for the nest, showing only the body so no neighbour is touched.
    nestItem.setInPoint(orbitSnap(B), 4);
    nestItem.setOutPoint(orbitSnap(B + (end - start)), 4);
    nest.setInPoint(orbitSnap(B));
    nest.setOutPoint(orbitSnap(B + (end - start)));
    var videoFx = orbitSnapshot(video, warnings);
    var audioFx = audio.length ? orbitSnapshot(audio[0].clip, warnings) : null;
    var aTrack = audio.length ? audio[0].track : -1;
    for (i = 0; i < audio.length; i++) audio[i].clip.remove(false, false);
    video.remove(false, false);
    if (aTrack < 0) aTrack = orbitFreeAudioTrack(seq, start, end);
    app.project.openSequence(seq.sequenceID);
    seq.overwriteClip(nestItem, orbitAt(start), vt, aTrack);
    nestItem.clearInPoint(4);
    nestItem.clearOutPoint(4);

    var placedV = null, placedA = null;
    orbitEach(seq.videoTracks, function (c, t) { if (t === vt && Math.abs(c.start.seconds - start) < tol) placedV = c; });
    orbitEach(seq.audioTracks, function (c, t) { if (t === aTrack && Math.abs(c.start.seconds - start) < tol) placedA = c; });
    if (!placedV) throw new Error('Could not place the nest for ' + job.label + '. Use Edit > Undo.');
    if (Math.abs(placedV.end.seconds - end) > tol) {
      throw new Error('The nest for ' + job.label + ' landed with the wrong length and may have covered the next clip. Use Edit > Undo.');
    }
    var mapTime = function (k) { return B + (k - origIn); };
    orbitApply(videoFx, placedV, seq, 'video', vt, mapTime, warnings);
    if (placedA && audioFx) orbitApply(audioFx, placedA, seq, 'audio', aTrack, mapTime, warnings);
    var off = job.disabled || '';
    placedV.disabled = off.indexOf('V') >= 0;
    if (placedA) placedA.disabled = off.indexOf('A') >= 0;
    if (oldIn !== null && Number(oldIn) >= 0) seq.setInPoint(Number(oldIn));
    if (oldOut !== null && Number(oldOut) >= 0) seq.setOutPoint(Number(oldOut));
    return { warnings: warnings };
  });
}

function orbitShow(a) {
  return orbitRun(a, function (args) {
    app.project.openSequence(args.seqId);
    return { ok: true };
  });
}
