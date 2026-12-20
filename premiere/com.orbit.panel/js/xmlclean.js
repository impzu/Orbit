/* Cleans a Premiere FCP7 XML for Resolve.
   Only the chosen video clips stay. They are laid end to end on video track 1 at their original speed, with no
   effects and nothing disabled. Each clip's own audio goes with it; audio that belongs to no chosen clip is dropped.
   Speed, reverse and enabled state are not sent. They live in orbit_clips.json and Premiere puts them back. */
(function (root) {
  function kids(el, name) { return Array.prototype.filter.call(el.childNodes, function (c) { return c.nodeName === name; }); }
  function kid(el, name) { return kids(el, name)[0]; }
  function num(el, name) { var k = kid(el, name); return k ? Number(k.textContent) : NaN; }
  function set(el, name, v) { var k = kid(el, name); if (k) k.textContent = String(v); }
  function drop(el) { el.parentNode.removeChild(el); }
  function elements(el) { return Array.prototype.filter.call(el.childNodes, function (c) { return c.nodeType === 1; }); }

  // Premiere writes -1 for a clip edge that sits under a transition. Put the edit on the cut.
  function cutPoint(t) {
    var s = num(t, 'start'), e = num(t, 'end');
    var a = kid(t, 'alignment') ? kid(t, 'alignment').textContent : 'center';
    if (a.indexOf('start') === 0) return s;
    if (a.indexOf('end') === 0) return e;
    return Math.round((s + e) / 2);
  }
  function squareEdges(track) {
    var nodes = elements(track);
    nodes.forEach(function (c, i) {
      if (c.nodeName !== 'clipitem') return;
      if (num(c, 'start') === -1) {
        var p = nodes[i - 1];
        if (!p || p.nodeName !== 'transitionitem') throw new Error('Cannot work out the start of a clip in the XML.');
        var cut = cutPoint(p);
        set(c, 'start', cut); set(c, 'in', num(c, 'in') + cut - num(p, 'start'));
      }
      if (num(c, 'end') === -1) {
        var n = nodes[i + 1];
        if (!n || n.nodeName !== 'transitionitem') throw new Error('Cannot work out the end of a clip in the XML.');
        var cut2 = cutPoint(n);
        set(c, 'end', cut2); set(c, 'out', num(c, 'out') - (num(n, 'end') - cut2));
      }
    });
    kids(track, 'transitionitem').forEach(drop);
  }
  function isRetime(filter) {
    var e = kid(filter, 'effect'), id = e && kid(e, 'effectid');
    return !!id && id.textContent === 'timeremap';
  }
  /* The source frames a speed-changed clip really uses. In a retimed clip <in> and <out> are measured after the
     speed change; the graph that maps one to the other holds the source frames. Null if there is no retime. */
  function sourceRange(clip) {
    var f = kids(clip, 'filter').filter(isRetime)[0], effect = f && kid(f, 'effect');
    if (!effect) return null;
    var graph = null;
    kids(effect, 'parameter').forEach(function (p) {
      var id = kid(p, 'parameterid');
      if (id && id.textContent === 'graphdict') graph = p;
    });
    if (!graph) return { broken: true };
    var a = null, b = null;
    kids(graph, 'keyframe').forEach(function (k) {
      var point = { when: num(k, 'when'), value: num(k, 'value') };
      if (kid(k, 'speedkfin')) a = point;
      if (kid(k, 'speedkfout')) b = point;
    });
    if (!a || !b || isNaN(a.value) || isNaN(b.value) || a.value === b.value) return { broken: true };
    return { lo: Math.min(a.value, b.value), hi: Math.max(a.value, b.value) };
  }

  function setEnabled(doc, clip, on) {
    var e = kid(clip, 'enabled');
    if (!e) e = clip.appendChild(doc.createElement('enabled'));
    e.textContent = on ? 'TRUE' : 'FALSE';
  }
  // Premiere defines a <file> or nested <sequence> once, then refers to it by id.
  function definitions(doc, tag) {
    var defs = {};
    Array.prototype.forEach.call(doc.getElementsByTagName(tag), function (el) {
      var id = el.getAttribute('id');
      if (id && el.childNodes.length && !defs[id]) defs[id] = el.cloneNode(true);
    });
    return defs;
  }
  // Put a definition back at the first surviving reference if the original was removed.
  function restore(doc, tag, defs) {
    var seen = {};
    Array.prototype.slice.call(doc.getElementsByTagName(tag)).forEach(function (el) {
      var id = el.getAttribute('id');
      if (!id || seen[id]) return;
      seen[id] = true;
      if (!el.childNodes.length && defs[id]) el.parentNode.replaceChild(defs[id].cloneNode(true), el);
    });
  }
  function hasMedia(clip, files) {
    if (kid(clip, 'sequence')) return true;
    var f = kid(clip, 'file');
    if (!f) return false;
    var full = f.childNodes.length ? f : files[f.getAttribute('id')];
    return !!full && !!kid(full, 'pathurl');
  }
  function fileId(clip) {
    var f = kid(clip, 'file');
    return f ? f.getAttribute('id') : null;
  }
  // Clips go before the track's own <enabled> and <locked> settings.
  function insertClip(track, clip) {
    var anchor = elements(track).filter(function (c) { return ['clipitem', 'transitionitem', 'generatoritem'].indexOf(c.nodeName) < 0; })[0];
    track.insertBefore(clip, anchor || null);
  }

  /* keep: [{track: 1-based video track, startFrame, disabled}], one per video clip to send.
     Each entry is filled in with: flatStart, flatEnd (frames in the new XML), length (frames at original speed),
     srcIn, srcOut (source frames, only when the clip had a speed change), retimed, retimeUnknown, audioClips.
     keep.stats gets {audioDropped}. opts: {gap: frames left between clips}. */
  function cleanXml(text, keep, Parser, Serializer, opts) {
    opts = opts || {};
    var gap = opts.gap === undefined ? 0 : opts.gap;
    var doc = new Parser().parseFromString(text, 'text/xml');
    if (doc.getElementsByTagName('parsererror').length) throw new Error('Premiere wrote XML that could not be read.');
    var top = doc.getElementsByTagName('sequence')[0];
    var files = definitions(doc, 'file'), sequences = definitions(doc, 'sequence');
    restore(doc, 'sequence', sequences);
    var removedIds = {}, chosen = [];   // chosen: [{clip, k, track, start, end, range}] in the top sequence

    Array.prototype.slice.call(doc.getElementsByTagName('sequence')).forEach(function (seq) {
      var media = kid(seq, 'media');
      if (!media) return;
      ['video', 'audio'].forEach(function (kind) {
        var section = kid(media, kind);
        if (!section) return;
        kids(section, 'track').forEach(function (track, ti) {
          squareEdges(track);
          kids(track, 'generatoritem').forEach(drop);
          kids(track, 'clipitem').forEach(function (c) {
            var wanted = true, match = null;
            if (seq === top && kind === 'video') {
              keep.forEach(function (k) {
                if (k.track === ti + 1 && Math.abs(k.startFrame - num(c, 'start')) <= 1) match = k;
              });
              wanted = !!match;
            } else if (seq === top) {
              wanted = true;    // audio is sorted out below, once the chosen video is known
            } else if (kind === 'video') wanted = hasMedia(c, files);  // inside a nest
            if (!wanted) { removedIds[c.getAttribute('id')] = true; drop(c); return; }
            if (seq === top && kind === 'video') {
              chosen.push({ clip: c, k: match, track: ti + 1, start: num(c, 'start'), end: num(c, 'end'), range: sourceRange(c) });
            }
            if (seq !== top) kids(c, 'filter').forEach(function (f) { if (!isRetime(f)) drop(f); });
            kids(c, 'compositemode').forEach(drop);
          });
        });
      });
    });

    // Lay the chosen clips out end to end, in the order they play, at their original speed.
    chosen.sort(function (a, b) { return a.start - b.start || a.track - b.track; });
    var cursor = 0, byId = {};
    chosen.forEach(function (m) {
      var r = m.range, length = m.end - m.start;
      m.length = r && !r.broken ? r.hi - r.lo : length;
      if (!(m.length > 0)) m.length = length;
      m.flatStart = cursor;
      m.flatEnd = cursor + m.length;
      cursor = m.flatEnd + gap;
      byId[m.clip.getAttribute('id')] = m;
    });

    // Audio: a clip's own audio is the same file, linked to it or starting where it starts.
    var audioDropped = 0, partners = {};
    var section = function (kind) { var media = kid(top, 'media'); return media && kid(media, kind); };
    var audioSection = section('audio');
    kids(audioSection || top, 'track').forEach(function (track) {
      kids(track, 'clipitem').forEach(function (a) {
        var owner = null;
        var fid = fileId(a), start = num(a, 'start');
        kids(a, 'link').forEach(function (l) {
          var r = kid(l, 'linkclipref'), m = r && byId[r.textContent];
          if (!owner && m && fid && fileId(m.clip) === fid) owner = m;
        });
        if (!owner) {
          chosen.forEach(function (m) {
            if (!owner && fid && fileId(m.clip) === fid && Math.abs(num(m.clip, 'start') - start) <= 1) owner = m;
          });
        }
        if (!owner) { removedIds[a.getAttribute('id')] = true; drop(a); audioDropped++; return; }
        partners[a.getAttribute('id')] = { m: owner };
      });
    });
    keep.stats = { audioDropped: audioDropped };

    // Video: one track, in the new order. Every other video track goes.
    var videoSection = section('video'), videoTracks = videoSection ? kids(videoSection, 'track') : [];
    var first = videoTracks[0];
    if (!first) throw new Error('The XML has no video track.');
    chosen.forEach(function (m) {
      var c = m.clip, r = m.range;
      m.in = num(c, 'in');
      m.out = num(c, 'out');
      if (r && !r.broken) {
        m.in = r.lo;
        m.out = r.hi;
        set(c, 'in', r.lo);
        set(c, 'out', r.hi);
        kids(c, 'pproTicksIn').concat(kids(c, 'pproTicksOut')).forEach(drop);
      }
      set(c, 'start', m.flatStart);
      set(c, 'end', m.flatEnd);
      m.k.flatStart = m.flatStart;
      m.k.flatEnd = m.flatEnd;
      m.k.length = m.length;
      m.k.retimed = !!r;
      m.k.retimeUnknown = !!(r && r.broken);
      if (r && !r.broken) { m.k.srcIn = r.lo; m.k.srcOut = r.hi; }
      m.k.audioClips = 0;
      kids(c, 'filter').forEach(drop);
      setEnabled(doc, c, true);
      if (c.parentNode) drop(c);
    });
    videoTracks.slice(1).forEach(drop);
    chosen.forEach(function (m) { insertClip(first, m.clip); });

    // Audio keeps its own tracks (Premiere writes each stereo track as two mono ones) but is lined up with its picture:
    // same source frames, same place. Audio that was slipped, trimmed differently or at another speed ends up in sync.
    kids(audioSection || top, 'track').forEach(function (track) {
      kids(track, 'clipitem').forEach(function (a) {
        var m = partners[a.getAttribute('id')].m;
        set(a, 'in', m.in);
        set(a, 'out', m.in + m.length);
        kids(a, 'pproTicksIn').concat(kids(a, 'pproTicksOut')).forEach(drop);
        set(a, 'start', m.flatStart);
        set(a, 'end', m.flatEnd);
        kids(a, 'filter').forEach(drop);
        setEnabled(doc, a, true);
        m.k.audioClips++;
      });
    });
    kids(audioSection || top, 'track').forEach(function (track) {
      if (!kids(track, 'clipitem').length) drop(track);
    });

    // Links point at clips by id; make their track and clip numbers match the new layout.
    var where = {};
    ['video', 'audio'].forEach(function (kind) {
      var s = section(kind);
      kids(s || top, 'track').forEach(function (track, ti) {
        kids(track, 'clipitem').forEach(function (c, ci) { where[c.getAttribute('id')] = { track: ti + 1, index: ci + 1 }; });
      });
    });
    Array.prototype.slice.call(doc.getElementsByTagName('link')).forEach(function (l) {
      var r = kid(l, 'linkclipref'), owner = l.parentNode && l.parentNode.getAttribute && l.parentNode.getAttribute('id');
      if (!r) return;
      var spot = where[r.textContent], inTop = !!where[owner];
      if (removedIds[r.textContent] || (inTop && !spot)) return drop(l);
      if (inTop && spot) {
        ['trackindex', 'clipindex'].forEach(function (n) { if (!kid(l, n)) l.appendChild(doc.createElement(n)); });
        set(l, 'trackindex', spot.track);
        set(l, 'clipindex', spot.index);
      }
    });
    set(top, 'duration', cursor - gap);
    restore(doc, 'file', files);
    return new Serializer().serializeToString(doc);
  }
  root.cleanXml = cleanXml;
  if (typeof module !== 'undefined') module.exports = cleanXml;
})(typeof window !== 'undefined' ? window : this);
