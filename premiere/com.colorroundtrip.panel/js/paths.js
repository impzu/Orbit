/* Where Orbit keeps its settings and, by default, each project's files. */
(function (root) {
  var fs = require('fs'), path = require('path'), os = require('os');
  var home = path.join(process.env.APPDATA || path.join(os.homedir(), 'AppData', 'Roaming'), 'Orbit');

  function safe(name) {
    return String(name).replace(/\.prproj$/i, '').replace(/[<>:"\/\\|?*]/g, '_').replace(/[. ]+$/, '') || 'Untitled';
  }
  /* Blank settings mean "use this project's folders under AppData". */
  function folders(cfg, project) {
    var base = path.join(home, 'projects', safe(project));
    var xml = cfg.exchange || path.join(base, 'xml');
    var graded = cfg.graded || (cfg.exchange ? path.join(cfg.exchange, 'GRADED') : path.join(base, 'graded'));
    return { xml: xml, graded: graded };
  }
  /* Read settings, moving the file from its old name the first time. */
  function loadConfig(defaults) {
    var file = path.join(home, 'orbit_premiere.json');
    var old = path.join(os.homedir(), '.color_roundtrip_premiere.json');
    try {
      if (!fs.existsSync(file) && fs.existsSync(old)) {
        fs.mkdirSync(home, { recursive: true });
        fs.writeFileSync(file, fs.readFileSync(old));
        fs.unlinkSync(old);
      }
      var saved = JSON.parse(fs.readFileSync(file, 'utf8'));
      for (var k in saved) defaults[k] = saved[k];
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
