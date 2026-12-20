/* Where Orbit keeps its settings and, by default, each project's files. */
(function (root) {
  var fs = require('fs'), path = require('path'), os = require('os');
  var home = path.join(process.env.APPDATA || path.join(os.homedir(), 'AppData', 'Roaming'), 'orbit');

  function safe(name) {
    return String(name).replace(/\.prproj$/i, '').replace(/[<>:"\/\\|?*]/g, '_').replace(/[. ]+$/, '') || 'Untitled';
  }
  /* The orbit folder: next to the .prproj, or under AppData while the project has never been saved. */
  function dir(project, projectFile) {
    return projectFile ? path.join(path.dirname(projectFile), 'orbit') : path.join(home, 'projects', safe(project));
  }
  function within(base, p) { return p ? (path.isAbsolute(p) ? p : path.join(base, p)) : ''; }

  /* orbit_project.json holds this project's folder choices. Folders inside the orbit folder are stored
     relative to it, so the whole project can be moved. Blank means the default. */
  function read(base) {
    var saved = {};
    try { saved = JSON.parse(fs.readFileSync(path.join(base, 'orbit_project.json'), 'utf8')); } catch (e) {}
    return { xml: saved.xml || 'xml', graded: saved.graded || 'graded' };
  }
  function store(base, p) {
    if (!p) return '';
    var rel = path.relative(base, within(base, p));
    return rel && rel.split(/[\\/]/)[0] !== '..' && !path.isAbsolute(rel) ? rel.split(path.sep).join('/') : p;
  }
  function write(base, project, xml, graded) {
    fs.mkdirSync(base, { recursive: true });
    var data = { version: 1, project: safe(project), xml: store(base, xml) || 'xml', graded: store(base, graded) || 'graded' };
    fs.writeFileSync(path.join(base, 'orbit_project.json'), JSON.stringify(data, null, 2));
    return data;
  }
  /* What the folder boxes should show: nothing when the project uses the defaults. */
  function boxes(base) {
    var s = read(base);
    return { xml: s.xml === 'xml' ? '' : within(base, s.xml), graded: s.graded === 'graded' ? '' : within(base, s.graded) };
  }
  /* last_export.json, in the Orbit folder, remembers where the last export went. Both apps read and update it. */
  function readLast() {
    try { return JSON.parse(fs.readFileSync(path.join(home, 'last_export.json'), 'utf8')) || {}; } catch (e) { return {}; }
  }
  function writeLast(patch) {
    var data = Object.assign({ version: 1, xml: '', graded: '' }, readLast(), patch, { updated: new Date().toISOString() });
    fs.mkdirSync(home, { recursive: true });
    fs.writeFileSync(path.join(home, 'last_export.json'), JSON.stringify(data, null, 2));
    return data;
  }
  /* Where the log goes. Both panels read log_location.json each time they write, so a change in either panel applies to both. */
  function logFolder() {
    try {
      var f = (JSON.parse(fs.readFileSync(path.join(home, 'log_location.json'), 'utf8')) || {}).folder;
      if (f && fs.existsSync(f) && fs.statSync(f).isDirectory()) return f;
    } catch (e) {}
    return home;
  }
  function logFile() { return path.join(logFolder(), 'orbit_log.txt'); }
  function resetLogFolder() {
    try { fs.unlinkSync(path.join(home, 'log_location.json')); } catch (e) { /* already the default */ }
  }
  function setLogFolder(folder) {
    fs.mkdirSync(home, { recursive: true });
    fs.writeFileSync(path.join(home, 'log_location.json'), JSON.stringify({ version: 1, folder: folder }, null, 2));
  }
  function folders(settings, project, projectFile) {
    var base = dir(project, projectFile), s = { xml: settings.xml || 'xml', graded: settings.graded || 'graded' };
    return { dir: base, xml: within(base, s.xml), graded: within(base, s.graded) };
  }
  function loadConfig(defaults) {
    try {
      var saved = JSON.parse(fs.readFileSync(path.join(home, 'orbit_premiere.json'), 'utf8'));
      // Folder choices from before settings were versioned are reset to the defaults.
      var keep = saved.version === defaults.version ? Object.keys(defaults) : ['buffer', 'ffmpeg', 'theme'];
      keep.forEach(function (k) { if (saved[k] !== undefined) defaults[k] = saved[k]; });
    } catch (e) {}
    return defaults;
  }
  function saveConfig(cfg) {
    fs.mkdirSync(home, { recursive: true });
    fs.writeFileSync(path.join(home, 'orbit_premiere.json'), JSON.stringify(cfg, null, 2));
  }
  var api = { home: home, dir: dir, read: read, write: write, boxes: boxes, readLast: readLast, writeLast: writeLast, logFolder: logFolder, logFile: logFile, setLogFolder: setLogFolder, resetLogFolder: resetLogFolder, folders: folders, loadConfig: loadConfig, saveConfig: saveConfig };
  root.OrbitPaths = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : this);
