// The user's settings for web tasks (Settings > Privacy and permissions), kept in the profile folder as webtask-settings.json.
// cookies: the user's choice for cookie banners (webtask-core.js): 'accept', 'necessary', or '' while not decided (the
// first banner of a task asks, and the answer is stored here for all sites).
// No Electron here: the file and fs are passed in, so the tests run without the app.
const { cookieSetting } = require('./webtask-core');

function readSettings(file, fs) {
  let s = null;
  try { s = JSON.parse(fs.readFileSync(file, 'utf8')); } catch (e) { s = null; }
  return { cookies: cookieSetting(s && typeof s === 'object' ? s.cookies : '') };
}

// value: 'accept', 'necessary' or '' (not decided: ask again at the next banner)
// -> the settings as they are stored now, or null when the value is none of these
function writeCookies(file, fs, value) {
  if (value !== '' && cookieSetting(value) !== value) return null;
  const next = { ...readSettings(file, fs), cookies: value };
  fs.writeFileSync(file, JSON.stringify(next, null, 1));
  return next;
}

module.exports = { readSettings, writeCookies };
