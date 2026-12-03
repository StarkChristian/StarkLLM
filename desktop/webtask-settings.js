// The user's settings for web tasks (Settings > Privacy & network), kept in the profile folder as webtask-settings.json.
// cookies: what a web task chooses on a cookie banner (webtask-core.js): 'necessary' (the default), 'ask' or 'accept'.
// No Electron here: the file and fs are passed in, so the tests run without the app.
const { cookieSetting } = require('./webtask-core');

function readSettings(file, fs) {
  let s = null;
  try { s = JSON.parse(fs.readFileSync(file, 'utf8')); } catch (e) { s = null; }
  return { cookies: cookieSetting(s && typeof s === 'object' ? s.cookies : '') };
}

// -> the settings as they are stored now, or null when the value is none of the choices
function writeCookies(file, fs, value) {
  if (cookieSetting(value) !== value) return null;
  const next = { ...readSettings(file, fs), cookies: value };
  fs.writeFileSync(file, JSON.stringify(next, null, 1));
  return next;
}

module.exports = { readSettings, writeCookies };
