/* Cleans a Premiere FCP7 XML: cuts, sources and constant speed only. */
(function (root) {
  function kids(el, name) { return Array.prototype.filter.call(el.childNodes, function (c) { return c.nodeName === name; }); }
  function kid(el, name) { return kids(el, name)[0]; }
  function num(el, name) { var k = kid(el, name); return k ? Number(k.textContent) : NaN; }
  function set(el, name, v) { var k = kid(el, name); if (k) k.textContent = String(v); }
  function drop(el) { el.parentNode.removeChild(el); }

  // Premiere writes -1 for a clip edge that sits under a transition. Put the edit on the cut.
  function cutPoint(t) {
    var s = num(t, 'start'), e = num(t, 'end');
    var a = kid(t, 'alignment') ? kid(t, 'alignment').textContent : 'center';
    if (a.indexOf('start') === 0) return s;
    if (a.indexOf('end') === 0) return e;
    return Math.round((s + e) / 2);
  }
  function squareEdges(track) {
    var nodes = Array.prototype.filter.call(track.childNodes, function (c) { return c.nodeType === 1; });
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

  /* keep: [{track: 1-based video track, startFrame, disabled: ''|'V'|'A'|'A&V'}] */
  function cleanXml(text, keep, Parser, Serializer) {
    var doc = new Parser().parseFromString(text, 'text/xml');
    if (doc.getElementsByTagName('parsererror').length) throw new Error('Premiere wrote XML that could not be read.');
    var top = doc.getElementsByTagName('sequence')[0];
    var files = definitions(doc, 'file'), sequences = definitions(doc, 'sequence');
    restore(doc, 'sequence', sequences);
    var removedIds = {}, audioState = {};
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
            if (kind === 'video' && seq === top) {
              keep.forEach(function (k) {
                if (k.track === ti + 1 && Math.abs(k.startFrame - num(c, 'start')) <= 1) match = k;
              });
              wanted = !!match;
            } else if (kind === 'video') wanted = hasMedia(c, files);  // inside a nest
            if (!wanted) { removedIds[c.getAttribute('id')] = true; drop(c); return; }
            if (match) {
              var off = match.disabled || '';
              setEnabled(doc, c, off.indexOf('V') < 0);
              kids(c, 'link').forEach(function (l) {
                var r = kid(l, 'linkclipref');
                if (r) audioState[r.textContent] = off.indexOf('A') < 0;
              });
              audioState[c.getAttribute('id')] = undefined;
            }
            kids(c, 'filter').forEach(function (f) { if (!isRetime(f)) drop(f); });
            kids(c, 'compositemode').forEach(drop);
          });
        });
      });
    });
    Array.prototype.forEach.call(doc.getElementsByTagName('clipitem'), function (c) {
      var on = audioState[c.getAttribute('id')];
      if (on !== undefined) setEnabled(doc, c, on);
    });
    Array.prototype.slice.call(doc.getElementsByTagName('link')).forEach(function (l) {
      var r = kid(l, 'linkclipref');
      if (r && removedIds[r.textContent]) drop(l);
    });
    restore(doc, 'file', files);
    return new Serializer().serializeToString(doc);
  }
  root.cleanXml = cleanXml;
  if (typeof module !== 'undefined') module.exports = cleanXml;
})(typeof window !== 'undefined' ? window : this);
