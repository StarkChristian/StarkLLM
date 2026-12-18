// A separate test copy of the desktop app on a PC that also runs the user's own StarkLLM (MSI test, owner's OK 16 Dec
// 2026): started with --starkllm-profile=<folder> (or STARKLLM_PROFILE=<folder>), every file of the app goes to that
// folder instead of the user's: the single-instance lock, engine.log, data, secret.key, the language, protection and
// phone folders (all under userData), and the Knowledge Base (STARKLLM_KB_DIR, else <folder>/Knowledge Base, never the
// user's Documents). Ports: STARKLLM_UI_PORT and STARKLLM_API_PORT (docs/settings.md). Without the switch nothing changes.
const fs = require('fs');
const path = require('path');

let active = '';

// the folder of the test copy, or '' for a normal start
function profileDir(switchValue, env = process.env) {
  const value = String(switchValue || env.STARKLLM_PROFILE || '').trim();
  return value ? path.resolve(value) : '';
}

// in main.js, before the single-instance lock and before anything reads userData
function applyProfile(app, env = process.env) {
  const dir = profileDir(app.commandLine.getSwitchValue('starkllm-profile'), env);
  if (!dir) return '';
  fs.mkdirSync(dir, { recursive: true });
  app.setPath('userData', dir);
  active = dir;
  return dir;
}

// the Knowledge Base folder (engine.js): the user's own, unless this is a test copy
function kbDir(normal, env = process.env, dir = active) {
  if (!dir) return normal;
  return env.STARKLLM_KB_DIR ? path.resolve(env.STARKLLM_KB_DIR) : path.join(dir, 'Knowledge Base');
}

module.exports = { profileDir, applyProfile, kbDir };
