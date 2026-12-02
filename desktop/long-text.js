// Shows a text of any length in a window of its own. Not as a data: address: Chromium refuses one above 2 MB, and the window
// stayed empty. The text goes into a file of the profile for as long as the window is open.
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

const PREFIX = 'shown-text-';

// left by a StarkLLM that ended while a window was open
function removeLeft(dir) {
  for (const name of fs.readdirSync(dir)) if (name.startsWith(PREFIX) && name.endsWith('.txt')) fs.rmSync(path.join(dir, name), { force: true });
}

// -> true when the text was shown and the window closed; false when it could not be shown
async function showText({ text, dir, makeWindow }) {
  const file = path.join(dir, `${PREFIX}${crypto.randomBytes(12).toString('hex')}.txt`);
  let win = null;
  try {
    removeLeft(dir);
    fs.writeFileSync(file, '\uFEFF' + text, { mode: 0o600, flag: 'wx' });
    win = makeWindow();
    const closed = new Promise((resolve) => win.once('closed', resolve));
    let early = false;
    closed.then(() => { early = true; });
    await win.loadFile(file);
    if (!early) await closed;
    return true;
  } catch (e) {
    if (win && !win.isDestroyed()) win.destroy();
    return false;
  } finally {
    fs.rmSync(file, { force: true });
  }
}

module.exports = { showText };
