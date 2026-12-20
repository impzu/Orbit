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
    var clips = [], skipped = [];
    orbitEach(seq.videoTracks, function (c, t) {
      var why = orbitSkipReason(c);
      if (why) skipped.push(c.name + ' (' + why + ')');
      else clips.push(orbitInfo(seq, c, t));
    });
    if (!clips.length) throw new Error('No video clips to export.');
    clips.sort(function (x, y) { return x.start - y.start || x.track - y.track; });
    seq.exportAsFinalCutProXML(args.xml, 1);
    if (!new File(args.xml).exists) throw new Error('Premiere did not write the XML.');
    return { timeline: seq.name, fps: orbitFps(seq), clips: clips, skipped: skipped,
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

// Finds or makes a bin by path, e.g. 'ORBIT/NESTS'.
function orbitBin(path) {
  var parts = String(path).split('/'), cur = app.project.rootItem;
  for (var p = 0; p < parts.length; p++) {
    var found = null;
    for (var i = 0; i < cur.children.numItems; i++) {
      if (cur.children[i].name === parts[p] && cur.children[i].type === ProjectItemType.BIN) { found = cur.children[i]; break; }
    }
    cur = found || cur.createBin(parts[p]);
  }
  return cur;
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

/* Audio that belongs to this video clip: the same file, linked to it or starting where it starts.
   synced = it plays the same part of the file at the same time as the picture. */
function orbitAudioFor(seq, video, key, tol) {
  var found = orbitPartners(seq, key, video.start.seconds, tol), linked = {}, i, k;
  try {
    var items = video.getLinkedItems();
    for (i = 0; i < items.numItems; i++) linked[items[i].nodeId] = true;
  } catch (e) {}
  orbitEach(seq.audioTracks, function (c, t) {
    if (!c.projectItem || !linked[c.nodeId] || orbitKey(c.projectItem) !== key) return;
    for (k = 0; k < found.length; k++) if (found[k].clip.nodeId === c.nodeId) return;
    found.push({ clip: c, track: t });
  });
  var speed = video.getSpeed() || 1, origIn = video.inPoint.seconds;
  for (i = 0; i < found.length; i++) {
    var a = found[i].clip;
    found[i].synced = Math.abs(a.start.seconds - video.start.seconds) < tol &&
      Math.abs(a.inPoint.seconds - origIn) < tol * Math.max(1, speed) + 0.0005 &&
      Math.abs(a.end.seconds - video.end.seconds) < tol * 2;
  }
  return found;
}

/* Inside a new nest keep only this clip: its picture and its audio. Everything else Premiere pulled in from other
   tracks or neighbours is removed. Returns what is left. */
function orbitPrune(nest, key, vt, tol, keepAudio) {
  var drop = [], keepV = null, keepA = [];
  orbitTrace('prune: scanning ' + nest.videoTracks.numTracks + ' video and ' + nest.audioTracks.numTracks + ' audio tracks');
  orbitEach(nest.videoTracks, function (c, t) {
    var mine = c.projectItem && orbitKey(c.projectItem) === key && Math.abs(c.start.seconds) < tol;
    if (mine && (!keepV || (t === vt && keepV.t !== vt))) { if (keepV) drop.push(keepV.c); keepV = { c: c, t: t }; }
    else drop.push(c);
  });
  orbitEach(nest.audioTracks, function (c, t) {
    if (keepAudio && c.projectItem && orbitKey(c.projectItem) === key && Math.abs(c.start.seconds) < tol) keepA.push({ clip: c, track: t });
    else drop.push(c);
  });
  orbitTrace('prune: removing ' + drop.length + ' pieces');
  for (var i = 0; i < drop.length; i++) {
    if (drop.length > 3) orbitTrace('prune: removing ' + (i + 1) + ' of ' + drop.length + ' (' + drop[i].name + ')');
    try { drop[i].remove(false, false); } catch (e) {}
  }
  orbitTrace('prune: done');
  return { video: keepV, audio: keepA, removed: drop.length };
}

/* Unlocks every track in the nest, so nothing carried over from the timeline's locked layers blocks the edits. */
function orbitUnlock(nest) {
  try {
    var q = orbitQE(nest), k;
    for (k = 0; k < q.numVideoTracks; k++) { try { q.getVideoTrackAt(k).setLock(false); } catch (e) {} }
    for (k = 0; k < q.numAudioTracks; k++) { try { q.getAudioTrackAt(k).setLock(false); } catch (e2) {} }
  } catch (e3) {}
}

/* A finished nest holds the original picture on V1 and the graded picture on V2 and nothing else. */
function orbitCleanNest(nest, top) {
  var drop = [];
  orbitEach(nest.videoTracks, function (c, t) { if (t > top) drop.push(c); });
  orbitEach(nest.audioTracks, function (c) { drop.push(c); });
  for (var i = 0; i < drop.length; i++) { try { drop[i].remove(false, false); } catch (e) {} }
  return drop.length;
}

/* Transitions touching the start or end of a clip, so they can be put back on the nest that replaces it.
   Premiere's QE interface is the only way to see them. Best effort: a failure only means a warning. */
function orbitTransitionsAround(seq, track, start, end) {
  var out = [];
  try {
    var q = orbitQE(seq), t = q.getVideoTrackAt(track), tol = 0.03;
    for (var i = 0; i < t.numItems; i++) {
      var it = t.getItemAt(i);
      if (it.type !== 'Transition') continue;
      var s = Number(it.start.secs), e = Number(it.end.secs);
      if (s <= start + tol && e >= start - tol) out.push({ name: it.name, dur: e - s, atStart: true });
      else if (e >= end - tol && s <= end + tol) out.push({ name: it.name, dur: e - s, atStart: false });
    }
  } catch (e) {}
  return out;
}
function orbitTc(seconds, fps) {
  var base = Math.round(fps), total = Math.max(1, Math.round(seconds * fps)), z = function (n) { return (n < 10 ? '0' : '') + n; };
  return '00:00:' + z(Math.floor(total / base)) + ':' + z(total % base);
}
function orbitAddTransitions(seq, track, start, list, fps, warnings) {
  for (var i = 0; i < list.length; i++) {
    try {
      var item = orbitQEItem(seq, 'video', track, start), tr = qe.project.getVideoTransitionByName(list[i].name);
      if (!item || !tr) throw new Error('not found');
      item.addTransition(tr, list[i].atStart, orbitTc(list[i].dur, fps));
    } catch (e) { warnings.push('could not put the transition "' + list[i].name + '" back on the nest; add it by hand'); }
  }
}

// Writes one line to the shared orbit_log.txt right away, so if Premiere hangs the last line names the step.
function orbitTrace(msg) {
  try {
    var d = new Date(), z = function (n) { return (n < 10 ? '0' : '') + n; };
    var f = new File(Folder.userData.fsName + '/orbit/orbit_log.txt');
    f.encoding = 'UTF-8'; f.open('a');
    f.write(d.getFullYear() + '-' + z(d.getMonth() + 1) + '-' + z(d.getDate()) + ' ' + z(d.getHours()) + ':' + z(d.getMinutes()) + ':' + z(d.getSeconds()) + '  [Premiere]    ... ' + msg + '\n');
    f.close();
  } catch (e) {}
}

function orbitSave() {
  return orbitRun('({})', function () { orbitTrace('saving the project'); app.project.save(); return { ok: true }; });
}

function orbitReadBack(item) {
  try { return { i: item.getInPoint(4).seconds, o: item.getOutPoint(4).seconds }; } catch (e) { return null; }
}

var ORBIT_DEFAULT_LABEL = 7;

function orbitNest(a) {
  return orbitRun(a, function (args) {
    var job = args.job, seq = orbitSeq(args.seqId), warnings = [], step = 'finding the clip';
    orbitTrace(job.label + ': ' + step);
    try {
    app.project.openSequence(seq.sequenceID);
    orbitUseFrames(seq);
    var fps = orbitFps(seq), tol = 0.5 / fps, vt = job.track - 1, video = null, i;
    orbitEach(seq.videoTracks, function (c, t) { if (t === vt && Math.abs(c.start.seconds - job.start) < tol) video = c; });
    if (!video) throw new Error('Cannot find ' + job.label + ' on video track ' + job.track + ' at ' + job.start + 's.');
    if (orbitCompound(video.projectItem)) {
      orbitTrace(job.label + ': this is a nested sequence, skipping it');
      return { skipped: true, warnings: [], audio: 'linked' };
    }
    var start = video.start.seconds, end = video.end.seconds, origIn = video.inPoint.seconds, origOut = video.outPoint.seconds, length = end - start;
    orbitTrace(job.label + ': looking up speed, label and audio');
    var key = orbitKey(video.projectItem), speed = video.getSpeed() || 1, reversed = !!video.isSpeedReversed();
    var label = video.projectItem.getColorLabel(), size = orbitSourceSize(video.projectItem);
    var audio = orbitAudioFor(seq, video, key, tol), allSynced = audio.length > 0;
    for (i = 0; i < audio.length; i++) if (!audio[i].synced) allSynced = false;
    orbitTrace(job.label + ': found ' + audio.length + ' audio clip(s), speed ' + speed);

    step = 'making the nest'; orbitTrace(job.label + ': ' + step);
    // Premiere cuts a nest from the in/out range of every track, so it also grabs neighbours. Prune it right after.
    orbitEach(seq.videoTracks, function (c) { c.setSelected(false, false); });
    orbitEach(seq.audioTracks, function (c) { c.setSelected(false, false); });
    video.disabled = false;
    video.setSelected(true, true);   // picture only: the original audio is never selected, copied or moved
    var oldIn = seq.getInPoint ? seq.getInPoint() : null, oldOut = seq.getOutPoint ? seq.getOutPoint() : null;
    seq.setInPoint(start);
    seq.setOutPoint(end);
    // Target only this clip's video track so Premiere cuts the nest from that track alone (fewer stray pieces to clean up).
    var targeted = null, k;
    try {
      targeted = { v: [], a: [] };
      for (k = 0; k < seq.videoTracks.numTracks; k++) { targeted.v.push(seq.videoTracks[k].isTargeted()); seq.videoTracks[k].setTargeted(k === vt, true); }
      for (k = 0; k < seq.audioTracks.numTracks; k++) { targeted.a.push(seq.audioTracks[k].isTargeted()); seq.audioTracks[k].setTargeted(false, true); }
    } catch (eT) { targeted = null; orbitTrace(job.label + ': track targeting is not available here, using the old way'); }
    var nest = seq.createSubsequence(targeted ? false : true);
    if (targeted) {
      try {
        for (k = 0; k < targeted.v.length; k++) seq.videoTracks[k].setTargeted(targeted.v[k], true);
        for (k = 0; k < targeted.a.length; k++) seq.audioTracks[k].setTargeted(targeted.a[k], true);
      } catch (eR) { orbitTrace(job.label + ': could not put the track targeting back'); }
    }
    if (!nest) throw new Error('Premiere could not create the nest for ' + job.label);
    nest.name = 'NEST_' + job.label;
    var nestItem = nest.projectItem, bin = orbitBin('ORBIT/NESTS'), gradedBin = orbitBin('ORBIT/GRADED');
    nestItem.moveBin(bin);
    // The clip's own label colour from the XML; if the XML had none, the default video label (slot 7, A-Roll in the project's label preset).
    var wantLabel = (typeof job.labelIndex === 'number' && job.labelIndex >= 0) ? job.labelIndex : ORBIT_DEFAULT_LABEL;
    nestItem.setColorLabel(wantLabel);
    orbitTrace(job.label + ': label colour set to ' + wantLabel + ' (reads back as ' + nestItem.getColorLabel() + ')');
    if (size) {
      var st = nest.getSettings();
      st.videoFrameWidth = size.w;
      st.videoFrameHeight = size.h;
      nest.setSettings(st);
    } else warnings.push('source size unknown; check framing');

    orbitUnlock(nest);
    step = 'keeping only ' + job.label + ' in the nest'; orbitTrace(job.label + ': ' + step);
    var kept = orbitPrune(nest, key, vt, tol * 2, false);
    if (!kept.video) throw new Error('The nest for ' + job.label + ' does not contain the clip. Premiere cut it from the wrong place.');
    if (kept.removed) warnings.push(kept.removed + ' other clip pieces Premiere pulled into the nest were removed');
    var innerTrack = kept.video.t;

    step = 'lining the original up inside the nest'; orbitTrace(job.label + ': ' + step);
    function place(c) { if (Math.abs(c.start.seconds) > 1e-6) c.move(orbitAt(-c.start.seconds)); }
    place(kept.video.c);
    if (innerTrack !== 0) {
      // The original always sits on V1 inside the nest and the graded picture on V2.
      var pi0 = video.projectItem;
      pi0.setInPoint(origIn, 4); pi0.setOutPoint(origOut, 4);
      nest.overwriteClip(pi0, orbitAt(0), 0, 0);
      try { pi0.clearInPoint(4); pi0.clearOutPoint(4); } catch (e2) {}
      try { kept.video.c.remove(false, false); } catch (e4) {}
      var onV1 = null;
      orbitEach(nest.videoTracks, function (c, t) { if (t === 0 && Math.abs(c.start.seconds) < tol * 2) onV1 = c; });
      if (!onV1) throw new Error('Could not move the original picture to V1 inside the nest.');
      kept.video = { c: onV1, t: 0 };
      innerTrack = 0;
    }
    kept.video.c.disabled = true;     // the graded picture replaces it
    if (kept.video.c.end.seconds > length + tol) { try { kept.video.c.end = orbitAt(length); } catch (e5) {} }

    step = 'adding tracks in the nest'; orbitTrace(job.label + ': ' + step);
    var top = innerTrack + 1;
    var needV = top + 1 - nest.videoTracks.numTracks;
    if (needV > 0) orbitQE(nest).addTracks(needV, nest.videoTracks.numTracks, 0);

    step = 'adding the graded picture'; orbitTrace(job.label + ': ' + step);
    nest.overwriteClip(orbitImport(job.color, gradedBin), orbitAt(0), top, top);
    // Picture only: anything with sound that came in with the graded file is taken out again.
    var strays = [];
    orbitEach(nest.audioTracks, function (c) { strays.push(c); });
    for (i = 0; i < strays.length; i++) { try { strays[i].remove(false, false); } catch (e3) {} }
    // The graded picture must be exactly as long as the clip. Longer would stretch the nest over the next clip.
    var gradedEnd = 0;
    orbitEach(nest.videoTracks, function (c, t) {
      if (t !== top) return;
      if (c.end.seconds > length + tol) { try { c.end = orbitAt(length); } catch (e) { warnings.push('the graded picture is longer than the clip and could not be trimmed'); } }
      gradedEnd = Math.max(gradedEnd, c.end.seconds);
    });
    if (gradedEnd < length - tol * 1.5) warnings.push('the graded picture ends ' + Math.round((length - gradedEnd) / orbitFrame) + ' frames before the clip does');

    var cleared = orbitCleanNest(nest, top);
    if (cleared) warnings.push(cleared + ' stray pieces were cleared from the nest');

    step = 'putting the nest on the timeline'; orbitTrace(job.label + ': ' + step);
    var videoFx = orbitSnapshot(video, warnings);
    var transitions = orbitTransitionsAround(seq, vt, start, end);
    var aTrack = 0;   // the nest has no audio, so this never writes sound
    // Unlink the picture from its audio first, so taking the picture out cannot take the sound with it.
    try {
      orbitEach(seq.videoTracks, function (c) { c.setSelected(false, false); });
      orbitEach(seq.audioTracks, function (c) { c.setSelected(false, false); });
      video.setSelected(true, true);
      for (i = 0; i < audio.length; i++) audio[i].clip.setSelected(true, true);
      if (audio.length) {
        if (typeof seq.unlinkSelection !== 'function') throw new Error('unlinking is not available');
        seq.unlinkSelection();
      }
    } catch (eU) { warnings.push('could not unlink the original audio from its picture first (' + (eU.message || eU) + '). Check the audio'); }
    orbitEach(seq.videoTracks, function (c) { c.setSelected(false, false); });
    orbitEach(seq.audioTracks, function (c) { c.setSelected(false, false); });
    video.remove(false, false);
    if (audio.length && orbitPartners(seq, key, start, tol).length < audio.length) warnings.push('the original audio may have been removed with the picture. Use Edit > Undo if the sound is gone');
    app.project.openSequence(seq.sequenceID);
    seq.overwriteClip(nestItem, orbitAt(start), vt, aTrack);

    step = 'checking the result'; orbitTrace(job.label + ': ' + step);
    var placedV = null;
    orbitEach(seq.videoTracks, function (c, t) { if (t === vt && Math.abs(c.start.seconds - start) < tol) placedV = c; });
    if (!placedV) throw new Error('Could not place the nest for ' + job.label + '. Use Edit > Undo.');
    if (Math.abs(placedV.end.seconds - end) > tol) {
      var got = placedV.end.seconds;
      try { placedV.end = orbitAt(end); } catch (e) {}
      if (Math.abs(placedV.end.seconds - end) > tol) {
        throw new Error('The nest for ' + job.label + ' landed with the wrong length (ends at ' + got.toFixed(3) + 's, should end at ' + end.toFixed(3) + 's) and may have covered the next clip. Use Edit > Undo.');
      }
      warnings.push('the nest was placed ' + (got > end ? 'longer' : 'shorter') + ' than the clip and was trimmed to fit. Check the clip after it');
    }
    step = 'copying effects'; orbitTrace(job.label + ': ' + step);
    var mapTime = function (k) { return (k - origIn) / speed; };
    orbitApply(videoFx, placedV, seq, 'video', vt, mapTime, warnings);
    orbitAddTransitions(seq, vt, start, transitions, fps, warnings);
    var off = job.disabled || '';
    placedV.disabled = off.indexOf('V') >= 0;
    if (oldIn !== null && Number(oldIn) >= 0) seq.setInPoint(Number(oldIn));
    if (oldOut !== null && Number(oldOut) >= 0) seq.setOutPoint(Number(oldOut));
    return { warnings: warnings, audio: 'linked', speed: speed, reversed: reversed };
    } catch (e) {
      var where = 'Step: ' + step + '. Clip: ' + job.label + ' (video track ' + job.track + ', at ' + job.start + 's, speed ' + Math.round((speed || 1) * 100) + '%).';
      throw new Error(String(e.message || e) + ' ' + where + (e.line ? ' [host.jsx line ' + e.line + ']' : ''));
    }
  });
}

function orbitShow(a) {
  return orbitRun(a, function (args) {
    app.project.openSequence(args.seqId);
    return { ok: true };
  });
}
