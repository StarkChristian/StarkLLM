// The connection levels of StarkLLM and what each one lets through. The engine has the same rules in
// backend/app/core/netlevel.py; one table checks both (tests/network-levels.json).
//
//  * connected: what the user turned on (as before the levels).
//  * home: no internet. Only the features that make sense at home, and only to devices of a home network the user
//    confirmed (zone "home"). Nothing sets that zone yet, so for now home refuses every other device too.
//  * confidential: this PC only. This is what "Fully offline" was; a saved "offline": true is read as this level.
//
// Whenever something is not known (a level, a state file that cannot be read), the stricter reading is used.
const LEVELS = ['connected', 'home', 'confidential']; // from open to closed
const HOME_FEATURES = new Set(['cloud_llm', 'ollama', 'phone_link']);

const known = (level) => (LEVELS.includes(level) ? level : 'confidential');
const rank = (level) => LEVELS.indexOf(known(level));
const stricter = (...levels) => levels.map(known).reduce((a, b) => (rank(b) > rank(a) ? b : a), 'connected');

// May this feature connect to this zone ('this_pc', 'home', 'lan', 'internet')?
function allows(level, zone, feature = '') {
  if (zone === 'this_pc') return true;
  const l = known(level);
  if (l === 'connected') return true;
  return l === 'home' && zone === 'home' && HOME_FEATURES.has(feature);
}

// The saved state (privacy.json); null when there is no file yet. Older versions wrote only "offline" (and "asked").
// The level is written only when it is home, so an older version that reads it stays closed.
// -> { level, asked }; after a state that cannot be read the first-start question is not asked: its default would open.
function readState(text) {
  if (text === null || text === undefined) return { level: 'connected', asked: false };
  let data = null;
  try {
    data = JSON.parse(text);
  } catch (e) {
    // cut off or not a state file
  }
  if (!data || typeof data !== 'object' || typeof data.offline !== 'boolean') return { level: 'confidential', asked: true };
  let level;
  if (!('level' in data)) level = data.offline ? 'confidential' : 'connected';
  else {
    level = known(data.level);
    if (data.offline && level === 'connected') level = 'confidential';
  }
  return { level, asked: data.asked === true };
}

// what is written to privacy.json
function saveState({ level, asked }) {
  return JSON.stringify({ offline: level !== 'connected', ...(level === 'home' ? { level } : {}), asked });
}

module.exports = { LEVELS, known, rank, stricter, allows, readState, saveState };
