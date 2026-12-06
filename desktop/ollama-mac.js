// Ollama on macOS: where it is and how it is started. The app from ollama.com (in /Applications or the user's own
// Applications folder) starts its server from the menu bar; an installation by Homebrew or by hand is only the command
// line program. StarkLLM starts what is there and installs nothing itself. No Electron here, so the tests can use it.
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn } = require('child_process');
const { ollamaEnv, NAME } = require('./ollama-env');

const p = path.posix;

// { kind: 'app' | 'cli', path } or null. An app started from the Finder has a short PATH, so the usual folders are named.
function findOllama({ exists = fs.existsSync, home = os.homedir(), env = process.env } = {}) {
  const apps = ['/Applications/Ollama.app', p.join(home, 'Applications', 'Ollama.app')];
  for (const dir of apps) if (exists(p.join(dir, 'Contents', 'MacOS', 'Ollama'))) return { kind: 'app', path: dir };
  const folders = [...String(env.PATH || '').split(':').filter((d) => d.startsWith('/')), '/usr/local/bin', '/opt/homebrew/bin'];
  for (const dir of folders) if (exists(p.join(dir, 'ollama'))) return { kind: 'cli', path: p.join(dir, 'ollama') };
  return null;
}

// Starts Ollama in the background (no window in front, no argument from outside); false when it is not installed.
function startOllama({ found = findOllama(), spawnImpl = spawn, log = () => {}, offline = false, env = process.env } = {}) {
  if (!found) return false;
  const [cmd, args] = found.kind === 'app' ? ['/usr/bin/open', ['-g', '-j', ...(offline ? ['--env', `${NAME}=1`] : []), found.path]] : [found.path, ['serve']];
  try {
    const child = spawnImpl(cmd, args, { detached: true, stdio: 'ignore', env: ollamaEnv({ offline, env }) });
    child.on('error', (e) => log(`could not start Ollama (${cmd}): ${e.message}`));
    child.unref();
    log(`starting Ollama: ${found.path}`);
    return true;
  } catch (e) {
    log(`could not start Ollama (${cmd}): ${e.message}`);
    return false;
  }
}

module.exports = { findOllama, startOllama };
