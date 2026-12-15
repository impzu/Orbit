/* Where Orbit keeps its settings and, by default, each project's files. */
(function (root) {
  var fs = require('fs'), path = require('path'), os = require('os');
  var home = path.join(process.env.APPDATA || path.join(os.homedir(), 'AppData', 'Roaming'), 'Orbit');

  function safe(name) {
    return String(name).replace(/\.prproj$/i, '').replace(/[<>:"\/\\|?*]/g, '_').replace(/[. ]+$/, '') || 'Untitled';
  }
  /* Blank settings mean "use an orbit folder next to the .prproj", or under AppData if the project is unsaved. */
  function folders(cfg, project, projectFile) {
    var base = projectFile ? path.join(path.dirname(projectFile), 'orbit') : path.join(home, 'projects', safe(project));
    var xml = cfg.xml || path.join(base, 'xml');
    var graded = cfg.graded || (cfg.xml ? path.join(cfg.xml, 'GRADED') : path.join(base, 'graded'));
    return { xml: xml, graded: graded };
  }
  function loadConfig(defaults) {
    try {
      var saved = JSON.parse(fs.readFileSync(path.join(home, 'orbit_premiere.json'), 'utf8'));
      // Folder choices from before settings were versioned are reset to the defaults.
      var keep = saved.version === defaults.version ? Object.keys(defaults) : ['buffer', 'ffmpeg', 'bin', 'theme'];
      keep.forEach(function (k) { if (saved[k] !== undefined) defaults[k] = saved[k]; });
    } catch (e) {}
    return defaults;
  }
  function saveConfig(cfg) {
    fs.mkdirSync(home, { recursive: true });
    fs.writeFileSync(path.join(home, 'orbit_premiere.json'), JSON.stringify(cfg, null, 2));
  }
  var api = { home: home, folders: folders, loadConfig: loadConfig, saveConfig: saveConfig };
  root.OrbitPaths = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : this);
