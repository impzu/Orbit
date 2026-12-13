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

  /* keep: [{track: 1-based video track, startFrame}] */
  function cleanXml(text, keep, Parser, Serializer) {
    var doc = new Parser().parseFromString(text, 'text/xml');
    if (doc.getElementsByTagName('parsererror').length) throw new Error('Premiere wrote XML that could not be read.');
    var seq = doc.getElementsByTagName('sequence')[0];
    var media = kid(seq, 'media');
    // A <file> is defined once and later referenced by id, so remember definitions before deleting anything.
    var defs = {};
    Array.prototype.forEach.call(doc.getElementsByTagName('file'), function (f) {
      if (f.childNodes.length && !defs[f.getAttribute('id')]) defs[f.getAttribute('id')] = f.cloneNode(true);
    });
    var removedIds = {};
    ['video', 'audio'].forEach(function (kind) {
      var section = kid(media, kind);
      if (!section) return;
      kids(section, 'track').forEach(function (track, ti) {
        squareEdges(track);
        kids(track, 'generatoritem').forEach(drop);
        kids(track, 'clipitem').forEach(function (c) {
          var wanted = kind === 'audio' || keep.some(function (k) {
            return k.track === ti + 1 && Math.abs(k.startFrame - num(c, 'start')) <= 1;
          });
          if (!wanted || kid(c, 'sequence')) { removedIds[c.getAttribute('id')] = true; drop(c); return; }
          kids(c, 'filter').forEach(function (f) { if (!isRetime(f)) drop(f); });
          kids(c, 'compositemode').forEach(drop);
        });
      });
    });
    Array.prototype.slice.call(doc.getElementsByTagName('link')).forEach(function (l) {
      var r = kid(l, 'linkclipref');
      if (r && removedIds[r.textContent]) drop(l);
    });
    var seen = {};
    Array.prototype.slice.call(doc.getElementsByTagName('file')).forEach(function (f) {
      var id = f.getAttribute('id');
      if (seen[id]) return;
      seen[id] = true;
      if (!f.childNodes.length && defs[id]) f.parentNode.replaceChild(defs[id].cloneNode(true), f);
    });
    return new Serializer().serializeToString(doc);
  }
  root.cleanXml = cleanXml;
  if (typeof module !== 'undefined') module.exports = cleanXml;
})(typeof window !== 'undefined' ? window : this);
