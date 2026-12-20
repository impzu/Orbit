(function () {
  var fs = require('fs'), path = require('path');
  var cfg = window.OrbitPaths.loadConfig({ version: 3, ffmpeg: 'ffmpeg', theme: '#7b8cff' });
  var PATHS = window.OrbitPaths;
  // The folders of whichever project is open right now.
  // The folders in use: what is typed in the box, else where this project's last export went, else the default.
  function effectiveFolders(res) {
    var base = PATHS.dir(res.name, res.file), f = PATHS.folders(PATHS.read(base), res.name, res.file), box = PATHS.boxes(base), last = PATHS.readLast();
    if (last.project === res.name) {
      if (!box.xml && last.xmlRoot && fs.existsSync(last.xmlRoot)) f.xml = last.xmlRoot;
      if (!box.graded && last.gradedRoot && fs.existsSync(last.gradedRoot)) f.graded = last.gradedRoot;
    }
    return f;
  }
  async function projectFolders() {
    return effectiveFolders(await host('orbitProject'));
  }
  var $ = function (id) { return document.getElementById(id); };
  var STEP = '', VERSION = '0.8';
  function clock(d) { d = d || new Date(); return [d.getHours(), d.getMinutes(), d.getSeconds()].map(function (n) { return String(n).padStart(2, '0'); }).join(':'); }
  // Say what Orbit is about to do, and remember it in case it stops there.
  function stage(text) { STEP = text; log('... ' + text); }
  var FIELDS = ['ffmpeg', 'theme'];
  FIELDS.forEach(function (k) { $(k).value = cfg[k]; });
  // Everything is also appended to %APPDATA%\orbit\orbit_log.txt, shared with the Resolve panel. The file is never cleared.
  // If Premiere stops responding, the panel's own log is gone, but this file is not.
  function fileLog(s) {
    try {
      var d = new Date(), p2 = function (n) { return String(n).padStart(2, '0'); };
      var stamp = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate()) + ' ' + p2(d.getHours()) + ':' + p2(d.getMinutes()) + ':' + p2(d.getSeconds());
      fs.appendFileSync(PATHS.logFile(), stamp + '  [Premiere]  ' + s + '\n');
    } catch (e) { /* the on screen log still works */ }
  }
  function log(s, kind) {
    var line = document.createElement('div');
    line.textContent = s;
    if (kind) line.className = kind;
    $('log').appendChild(line);
    fileLog(s);
    $('log').scrollTop = $('log').scrollHeight;
  }
  fileLog('==================== Premiere panel opened (Orbit ' + VERSION + ') ====================');
  window.addEventListener('beforeunload', function () { fileLog('==================== Premiere panel closed ===================='); });
  // Default first, then pink and red around the color wheel to purple.
  var SWATCHES = ['#7b8cff', '#ff6b8a', '#710000', '#e5383b', '#ff8a5b', '#f2c14e', '#9bd65b', '#3fd0a4', '#4cc2ff', '#c18cff'];
  function rgb(hex) { return [1, 3, 5].map(function (i) { return parseInt(hex.substr(i, 2), 16); }); }
  function hueColor(h) {  // saturation 80%, lightness 68%
    function ch(n) {
      var k = (n + h / 30) % 12, v = 0.68 - 0.256 * Math.max(-1, Math.min(k - 3, 9 - k, 1));
      return ('0' + Math.round(v * 255).toString(16)).slice(-2);
    }
    return '#' + ch(0) + ch(8) + ch(4);
  }
  function hueOf(hex) {
    var c = rgb(hex), max = Math.max.apply(null, c), d = max - Math.min.apply(null, c);
    if (!d) return 0;
    var h = max === c[0] ? (c[1] - c[2]) / d : max === c[1] ? (c[2] - c[0]) / d + 2 : (c[0] - c[1]) / d + 4;
    return Math.round((h * 60 + 360) % 360);
  }
  function theme(hex) {
    if (!/^#[0-9a-f]{6}$/i.test(hex)) return;
    var c = rgb(hex), light = 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] > 100;
    var css = document.documentElement.style;
    css.setProperty('--go', hex);
    css.setProperty('--on-go', light ? '#111' : '#fff');
    css.setProperty('--tint', 'rgba(' + c + ',.28)');
    css.setProperty('--tint2', 'rgba(' + c + ',.16)');
    $('theme').value = hex;
    $('themeLabel').textContent = hex.toLowerCase() === SWATCHES[0] ? 'Theme color (Default)' : 'Theme color';
    $('hue').value = hueOf(hex);
    Array.prototype.forEach.call($('swatches').children, function (s) { s.classList.toggle('on', s.title === hex.toLowerCase()); });
  }
  // Picking a color applies and saves it straight away, without touching the other fields.
  function pick(hex) {
    theme(hex);
    cfg.theme = hex;
    window.OrbitPaths.saveConfig(cfg);
  }
  // Show the real default paths in grey inside the empty folder boxes.
  async function showDefaults() {
    var name = '<project name>', file = '';
    try { var proj = await host('orbitProject'); name = proj.name; file = proj.file; } catch (e) {}
    var shown = effectiveFolders({ name: name, file: file });
    ['xml', 'graded'].forEach(function (k) {
      // safe() replaces < and >, so put the stand-in name back for display.
      var text = name === '<project name>' ? shown[k].replace('_project name_', name) : shown[k];
      $(k).placeholder = text;
      $(k).title = $(k).value || text;
    });
  }
  // The folder boxes belong to the open project and live in its orbit_project.json.
  async function loadProject() {
    try {
      var proj = await host('orbitProject'), shown = PATHS.boxes(PATHS.dir(proj.name, proj.file));
      $('xml').value = shown.xml;
      $('graded').value = shown.graded;
    } catch (e) { /* no project open yet */ }
    showDefaults();
  }
  async function save() {
    FIELDS.forEach(function (k) { cfg[k] = $(k).value.trim(); });
    PATHS.saveConfig(cfg);
    var proj;
    try { proj = await host('orbitProject'); } catch (e) { return; }
    PATHS.write(PATHS.dir(proj.name, proj.file), proj.name, $('xml').value.trim(), $('graded').value.trim());
  }

  // Call a function in host.jsx. Arguments and results travel as JSON.
  function host(fn, arg) {
    return new Promise(function (resolve, reject) {
      var call = fn + '(' + JSON.stringify(encodeURIComponent(JSON.stringify(arg || {}))) + ')';
      window.__adobe_cep__.evalScript(call, function (res) {
        var data;
        try { data = JSON.parse(decodeURIComponent(res)); } catch (e) { return reject(new Error('Premiere script error in ' + fn + ': ' + res)); }
        if (data.error) reject(new Error(data.error)); else resolve(data);
      });
    });
  }

  // Name a clip's graded files after its media file, or after the clip itself for nests and multicam.
  function stem(c) { return c.compound ? c.name.replace(/[<>:"\/\\|?*]/g, '_') : path.parse(c.path).name; }

  async function exportXml() {
    stage('reading the project folders');
    var dirs = await projectFolders();
    fs.mkdirSync(dirs.xml, { recursive: true });
    fs.mkdirSync(dirs.graded, { recursive: true });
    PATHS.write(dirs.dir, (await host('orbitProject')).name, dirs.xml, dirs.graded);
    log('XML folder: ' + dirs.xml + '\nGraded folder: ' + dirs.graded);
    var raw = path.join(dirs.xml, '_premiere_raw_' + Date.now().toString(36) + '.xml');
    stage('reading the timeline from Premiere (this can take a moment on long timelines)');
    var res = await host('orbitExport', { xml: raw });
    log('Premiere gave ' + res.clips.length + ' video clips from timeline "' + res.timeline + '" at ' + res.fps.toFixed(3) + ' fps.');
    stage('cleaning the XML: video only, flattened to one track, no effects');
    var seen = {}, total = {};
    res.clips.forEach(function (c) { var s = stem(c); total[s] = (total[s] || 0) + 1; });
    var stamp = Date.now().toString(36);
    res.clips.forEach(function (c, i) {
      var s = stem(c);
      seen[s] = (seen[s] || 0) + 1;
      c.label = total[s] > 1 ? s + '_' + String(seen[s]).padStart(2, '0') : s;
      // Keep the id (and so the version history) when the same source range is exported again.
      c.id = c.path + '|' + c.srcIn.toFixed(3) + '|' + c.srcOut.toFixed(3) + '|' + c.speed;
      if (res.clips.slice(0, i).some(function (p) { return p.id === c.id; })) c.id += '|' + stamp + i;
    });
    var keep = res.clips.map(function (c) { return { track: c.track, startFrame: Math.round(c.start * res.fps), disabled: c.disabled }; });
    var xml = window.cleanXml(fs.readFileSync(raw, 'utf8'), keep, DOMParser, XMLSerializer, { gap: Math.round(res.fps) });
    // Where each clip went in the XML, so Resolve can find it again.
    res.clips.forEach(function (c, i) {
      c.flatStart = keep[i].flatStart;
      c.flatEnd = keep[i].flatEnd;
      c.length = keep[i].length;
      c.retimed = !!keep[i].retimed;
    });
    // Every export gets its own folder, so an older export is never overwritten.
    var d = new Date(), pad = function (n) { return String(n).padStart(2, '0'); };
    var safe = res.timeline.replace(/[<>:"\/\\|?*]/g, '_');
    var exportDir = path.join(dirs.xml, safe + '_' + d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + '_' + pad(d.getHours()) + pad(d.getMinutes()) + pad(d.getSeconds()));
    fs.mkdirSync(exportDir, { recursive: true });
    var movedRaw = path.join(exportDir, '_premiere_raw.xml');
    try { fs.renameSync(raw, movedRaw); raw = movedRaw; } catch (e) { /* stays where it is; it is deleted below */ }
    var out = path.join(exportDir, safe + '_for_resolve.xml');
    var doc = new DOMParser().parseFromString(xml, 'text/xml'), video = doc.getElementsByTagName('video');
    var sequenceVideo = Array.prototype.filter.call(video, function (v) { return v.parentNode.nodeName === 'media' && v.parentNode.parentNode.nodeName === 'sequence'; })[0];
    var kept = 0;
    Array.prototype.forEach.call(sequenceVideo ? sequenceVideo.childNodes : [], function (track) {
      Array.prototype.forEach.call(track.childNodes, function (c) { if (c.nodeName === 'clipitem') kept++; });
    });
    var expected = res.clips.length;
    if (kept !== expected) throw new Error('The XML has ' + kept + ' video clips but the timeline has ' + expected + '. Nothing was exported.');
    // Remember each clip's label colour from the XML (Premiere's scripting cannot read it per clip).
    var LABELS = ['Violet', 'Iris', 'Caribbean', 'Lavender', 'Cerulean', 'Forest', 'Rose', 'Mango', 'Purple', 'Blue', 'Teal', 'Magenta', 'Tan', 'Green', 'Brown', 'Yellow'];
    var items = [], tix = 0;
    Array.prototype.forEach.call(sequenceVideo ? sequenceVideo.childNodes : [], function (track) {
      if (track.nodeName !== 'track') return;
      Array.prototype.forEach.call(track.childNodes, function (c) {
        if (c.nodeName !== 'clipitem') return;
        var st = c.getElementsByTagName('start')[0], lb = c.getElementsByTagName('label2')[0];
        items.push({ track: tix, start: st ? parseInt(st.textContent, 10) : NaN, label: lb ? lb.textContent.trim() : '' });
      });
      tix++;
    });
    var withLabel = 0;
    res.clips.forEach(function (c) {
      var want = Math.round(c.start * res.fps), hit = items.filter(function (it) { return it.track === c.track - 1 && Math.abs(it.start - want) <= 2; })[0];
      if (hit && hit.label && LABELS.indexOf(hit.label) >= 0) { c.label = hit.label; c.labelIndex = LABELS.indexOf(hit.label); withLabel++; }
    });
    log('Label colours saved for ' + withLabel + ' of ' + res.clips.length + ' clips.');
    stage('writing the XML and the clip list');
    fs.writeFileSync(out, xml);
    fs.writeFileSync(path.join(exportDir, 'orbit_clips.json'), JSON.stringify({ version: 4, timeline: res.timeline, fps: res.fps, clips: res.clips, gradedFolder: dirs.graded }, null, 2));
    try { fs.unlinkSync(raw); } catch (e) { /* the raw export is only a working file */ }
    PATHS.writeLast({ project: (await host('orbitProject')).name, xml: exportDir, xmlRoot: dirs.xml, graded: dirs.graded, gradedRoot: dirs.graded });
    res.skipped.forEach(function (s) { log('Left out: ' + s, 'warn'); });
    var offCount = res.clips.filter(function (c) { return c.disabled; }).length;
    if (offCount) log(offCount + ' of these are disabled. Resolve gets them switched on so you can grade them; they come back disabled.');
    var retimed = res.clips.filter(function (c) { return c.retimed || Math.abs(c.speed - 1) > 0.001 || c.reversed; });
    retimed.forEach(function (c) {
      // Premiere reports in/out points of a sped clip in sped time, so use the real source length from the XML instead.
      var span = c.length / Math.max((c.end - c.start) * res.fps, 1e-6);
      var varied = Math.abs(span - c.speed) > 0.03 * c.speed;
      log('Speed ' + Math.round(c.speed * 100) + '%' + (c.reversed ? ' reversed' : '') + ': ' + c.label + '. Resolve gets it at 100%; Orbit puts the speed back when you import.' +
        (varied ? ' The speed changes during this clip, so check it by eye after import.' : ''), varied ? 'warn' : '');
    });
    log('Only the picture goes to Resolve. Audio stays in Premiere, untouched.');
    log('Exported ' + res.clips.length + ' clips, laid end to end on one track.\nImport this into Resolve: ' + out, 'ok');
  }

  // The newest export folder inside the XML folder. An older Orbit kept the files directly in it, so that still counts.
  function newestExport(base) {
    var best = base, bestTime = fs.existsSync(path.join(base, 'orbit_clips.json')) ? fs.statSync(path.join(base, 'orbit_clips.json')).mtimeMs : -1;
    try {
      fs.readdirSync(base).forEach(function (n) {
        var f = path.join(base, n, 'orbit_clips.json');
        if (fs.existsSync(f) && fs.statSync(f).mtimeMs > bestTime) { best = path.join(base, n); bestTime = fs.statSync(f).mtimeMs; }
      });
    } catch (e) { /* no folder yet */ }
    return best;
  }

  async function importColor(mode) {
    var proj = await host('orbitProject'), dirs = effectiveFolders(proj), graded = dirs.graded, xmlDir = dirs.xml, last = PATHS.readLast();
    // The folders of the last export come first. The open project's own folders are the fallback.
    if (last.project === proj.name && last.xml && fs.existsSync(path.join(last.xml, 'orbit_clips.json'))) xmlDir = last.xml;
    else xmlDir = newestExport(dirs.xml);
    if (last.project === proj.name && last.graded && fs.existsSync(last.graded)) graded = last.graded;
    var list_file = path.join(xmlDir, 'orbit_clips.json');
    log('XML folder: ' + xmlDir + '\nGraded folder: ' + graded);
    if (!fs.existsSync(list_file)) throw new Error('Nothing has been exported from this project yet. Looked in ' + xmlDir);
    if (!fs.existsSync(graded)) throw new Error('No graded folder yet. Export from Resolve first. Looked for ' + graded);
    var manifest = JSON.parse(fs.readFileSync(list_file, 'utf8'));
    // Clip lists from before the flat timeline still work for bringing graded clips back; they just carry no speed handling.
    var legacy = (manifest.version || 0) < 3;
    if (legacy) log('This clip list is from an older Orbit, so it is used as it is. Speed changes are NOT put back on graded clips. Check any sped up or slowed clips by eye.', 'warn');
    stage(mode === 'selected' ? 'reading the selected clips' : 'copying the timeline and reading its clips');
    var list = await host('orbitPrepare', { mode: mode });
    log('Found ' + list.clips.length + ' clips to bring back. Preparing their graded files...');
    var jobs = [], used = {}, half = 0.5 / manifest.fps;
    window.Handles.setNote(function (t) { log(t); });
    for (var ci = 0; ci < list.clips.length; ci++) {
      var c = list.clips[ci];
      var cands = manifest.clips.filter(function (m) {
        return m.path === c.path && Math.abs(m.srcIn - c.srcIn) <= half && Math.abs(m.srcOut - c.srcOut) <= half;
      });
      cands.sort(function (a, b) { return (!!used[a.id] - !!used[b.id]) || Math.abs(a.start - c.start) - Math.abs(b.start - c.start); });
      if (!cands.length) { log('Skipped (not in last export, or retrimmed since): ' + c.name, 'warn'); continue; }
      var m = cands[0];
      used[m.id] = true;
      var data = window.Handles.latestGraded(graded, m.id);
      if (!data) { log('Skipped (no graded file yet): ' + m.label, 'warn'); continue; }
      // The speed comes from the clip as it is in Premiere now, so a speed you changed since exporting still applies.
      var speed = c.speed || 1, reversed = !!c.reversed, length = Math.round((c.end - c.start) * manifest.fps);
      if (legacy) {
        if (Math.abs(speed - 1) > 0.001 || reversed) log(m.label + ': is at ' + Math.round(speed * 100) + '%' + (reversed ? ' reversed' : '') + '. The graded file is not retimed, so check it by eye.', 'warn');
        speed = 1; reversed = false;
      } else if (Math.abs(speed - m.speed) > 0.001 || reversed !== !!m.reversed) log(m.label + ': speed changed since the export (' + Math.round(m.speed * 100) + '% to ' + Math.round(speed * 100) + '%). Using the new speed.', 'warn');
      var span = m.length ? m.length / Math.max((c.end - c.start) * manifest.fps, 1e-6) : speed;
      if (!legacy && Math.abs(span - speed) > 0.03 * speed) log(m.label + ': the speed changes during this clip. Orbit uses the average, ' + (span * 100).toFixed(1) + '%.', 'warn');
      log('Preparing ' + data.file + (Math.abs(speed - 1) > 0.001 || reversed ? ' at ' + Math.round(speed * 1000) / 10 + '%' + (reversed ? ' reversed' : '') : ''));
      var built;
      STEP = 'preparing ' + m.label;
      try { built = await window.Handles.prepare(cfg, graded, data, speed, reversed, length); }
      catch (e) {
        log('FAILED preparing ' + m.label + ': ' + e.message + '\nGraded file: ' + path.join(data.dir || graded, data.file) + '\nSpeed ' + Math.round(speed * 100) + '%' + (reversed ? ' reversed' : '') + ', length ' + length + ' frames, ffmpeg "' + cfg.ffmpeg + '".', 'bad');
        continue;
      }
      if (built.warn) log(m.label + ': ' + built.warn, 'warn');
      jobs.push({ track: c.track, start: c.start, label: m.label, color: built.color, disabled: data.disabled || '', labelIndex: typeof m.labelIndex === 'number' ? m.labelIndex : -1 });
    }
    var done = 0, failed = 0;
    for (var i = 0; i < jobs.length; i++) {
      STEP = 'nesting ' + jobs[i].label;
      log('Nesting ' + (i + 1) + '/' + jobs.length + ': ' + jobs[i].label + ' ...');
      try {
        var r = await host('orbitNest', { job: jobs[i], seqId: list.seqId });
        if (r.skipped) {
          log('Skipped ' + jobs[i].label + ': it is a nested sequence, which Orbit leaves as it is.', 'warn');
          continue;
        }
        r.warnings.forEach(function (w) { log(jobs[i].label + ': ' + w, 'warn'); });
        done++;
        log('Nested ' + done + '/' + jobs.length + ': ' + jobs[i].label);
      } catch (e) {
        failed++;
        log('FAILED ' + jobs[i].label + ': ' + e.message + '\nGraded file: ' + jobs[i].color + '\nIf the timeline looks wrong, use Edit > Undo, then fix this and import again.', 'bad');
        if (failed >= 3) { log('Stopped after 3 failures in a row.', 'bad'); break; }
        continue;
      }
      failed = 0;
      $('progress').value = (i + 1) / jobs.length;
      // Give Premiere a moment to finish its own background work, and save every 10 nests so a crash loses little.
      if ((i + 1) % 10 === 0 && i + 1 < jobs.length) {
        log('... saving the project and pausing 3 s (' + (i + 1) + '/' + jobs.length + ' done)');
        try { await host('orbitSave', {}); } catch (e) { log('Could not save the project: ' + e.message, 'warn'); }
        await new Promise(function (r) { setTimeout(r, 3000); });
      } else await new Promise(function (r) { setTimeout(r, 400); });
    }
    await host('orbitShow', { seqId: list.seqId });
    log('Finished: ' + done + ' of ' + list.clips.length + ' clips.', 'ok');
  }

  function run(task, label) {
    var buttons = document.querySelectorAll('button.run');
    buttons.forEach(function (b) { b.disabled = true; });
    $('log').textContent = '';
    $('progress').value = 0;
    var began = Date.now(), name = (label || 'Task');
    var took = function () { var s = (Date.now() - began) / 1000; return s < 90 ? s.toFixed(1) + 's' : Math.floor(s / 60) + 'm ' + Math.round(s % 60) + 's'; };
    fileLog('-------------------- ' + name + ' --------------------');
    log('Started: ' + name + ' at ' + clock());
    log('Working. The buttons are off until this says Finished or Stopped, so there is no need to press again.');
    STEP = 'starting';
    var failedRun = false;
    Promise.resolve().then(save).then(task).catch(function (e) {
        failedRun = true;
        log('STOPPED while ' + STEP + ': ' + e.message + '\nOrbit ' + VERSION + ', Premiere ' + (window.__adobe_cep__ ? 'CEP' : '?') + ', ffmpeg "' + cfg.ffmpeg + '"' +
          (e.stack ? '\n' + String(e.stack).split('\n').slice(0, 4).join('\n') : ''), 'bad');
      })
      .then(function () { log((failedRun ? 'Stopped: ' : 'Finished: ') + name + ' at ' + clock() + ' (took ' + took() + ')', failedRun ? 'bad' : 'ok'); buttons.forEach(function (b) { b.disabled = false; }); });
  }
  $('export').onclick = function () { run(exportXml, 'Export timeline XML'); };
  $('importTimeline').onclick = function () { run(function () { return importColor('timeline'); }, 'Import whole timeline'); };
  $('importSelected').onclick = function () { run(function () { return importColor('selected'); }, 'Import selected clips'); };
  $('save').onclick = function () { run(function () { log('Settings saved.', 'ok'); }, 'Save settings'); };
  $('openFolder').onclick = function () {
    run(async function () {
      var dir = (await projectFolders()).xml;
      fs.mkdirSync(dir, { recursive: true });
      var opener = process.platform === 'win32' ? 'explorer' : 'open';
      require('child_process').spawn(opener, [path.normalize(dir)], { detached: true });
    }, 'Open folder');
  };
  $('logPath').value = PATHS.logFile();
  $('clearLog').onclick = function () {
    run(function () {
      fs.writeFileSync(PATHS.logFile(), '');
      log('Log file cleared. It is shared with the Resolve panel.', 'ok');
    }, 'Clear log');
  };
  // Reset Path: the log file goes back to the default folder. Resolve's panel follows. The old file stays where it was.
  $('resetLog').onclick = function () {
    run(function () {
      var before = PATHS.logFile();
      PATHS.resetLogFolder();
      $('logPath').value = PATHS.logFile();
      log('Log file path reset to ' + PATHS.logFile() + (before !== PATHS.logFile() ? '\nThe old log stays at ' + before + '.' : ''), 'ok');
    }, 'Reset log path');
  };
  $('testFfmpeg').onclick = function () {
    run(function () {
      var r = require('child_process').spawnSync(cfg.ffmpeg, ['-version'], { encoding: 'utf8' });
      if (r.status !== 0) throw new Error('ffmpeg not found at "' + cfg.ffmpeg + '". Enter the full path to ffmpeg.');
      log(r.stdout.split('\n')[0], 'ok');
    }, 'Test ffmpeg');
  };
  document.querySelectorAll('.browse').forEach(function (b) {
    b.onclick = function () {
      var id = b.getAttribute('data-for');
      // Start at the folder in the box, or the grey one shown in it (this project's last location), or the nearest folder that exists.
      var start = $(id).value || $(id).placeholder || '';
      while (start && !fs.existsSync(start) && path.dirname(start) !== start) start = path.dirname(start);
      if (!start || !fs.existsSync(start)) {
        start = path.join(window.OrbitPaths.home, 'projects');
        fs.mkdirSync(start, { recursive: true });
      }
      var r = window.cep.fs.showOpenDialogEx(false, true, 'Choose a folder', start);
      if (r && r.data && r.data.length) $(id).value = r.data[0];
      showDefaults();
    };
  });
  SWATCHES.forEach(function (hex) {
    var b = document.createElement('button');
    b.className = 'swatch';
    b.title = hex;
    b.setAttribute('aria-label', 'Theme ' + hex);
    b.style.background = hex;
    b.onclick = function () { pick(hex); };
    $('swatches').appendChild(b);
    if (hex === SWATCHES[0]) {
      var line = document.createElement('span');
      line.className = 'divider';
      line.setAttribute('aria-hidden', 'true');
      $('swatches').appendChild(line);
    }
  });
  $('hue').oninput = function () { theme(hueColor(Number($('hue').value))); };
  $('hue').onchange = function () { pick($('theme').value); };
  $('theme').onchange = function () { if (/^#[0-9a-f]{6}$/i.test($('theme').value)) pick($('theme').value); else theme(cfg.theme); };
  theme(cfg.theme);
  $('xml').onchange = $('graded').onchange = showDefaults;
  loadProject();
  document.querySelectorAll('.tab').forEach(function (t) {
    t.onclick = function () {
      document.querySelectorAll('.tab,section').forEach(function (e) { e.classList.remove('on'); });
      t.classList.add('on'); $(t.getAttribute('data-t')).classList.add('on');
      if (t.getAttribute('data-t') === 'settings') loadProject(); else showDefaults();
    };
  });
})();
