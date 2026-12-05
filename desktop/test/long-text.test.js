// A long text of a question is shown in full, or the question is answered with no.
const test = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { showText } = require('../long-text');
const { createConfirm } = require('../native-confirm');

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'long-'));
test.after(() => fs.rmSync(dir, { recursive: true, force: true }));
const left = () => fs.readdirSync(dir).filter((f) => f.startsWith('shown-text-'));

// a window like Electron's: loadURL refuses addresses above 2 MB
class Win extends EventEmitter {
  constructor(fail = false) { super(); this.fail = fail; this.text = ''; this.gone = false; }
  isDestroyed() { return this.gone; }
  destroy() { this.gone = true; this.emit('closed'); }
  async loadURL(url) { if (url.length > 2 * 1024 * 1024) throw new Error('ERR_INVALID_URL'); this.text = decodeURIComponent(url.slice(url.indexOf(',') + 1)); }
  async loadFile(file) { if (this.fail) throw new Error('ERR_FAILED'); this.text = fs.readFileSync(file, 'utf8'); setImmediate(() => this.destroy()); }
}

test('a text of any length is shown whole, and its file is gone when the window closes', async () => {
  for (const text of ['short', '\u200b'.repeat(160000) + 'LAST', '\u6f22'.repeat(2_000_000) + 'LAST', '<b>&amp;\r\n%41']) {
    let win;
    assert.equal(await showText({ text, dir, makeWindow: () => (win = new Win()) }), true);
    assert.equal(win.text, '\ufeff' + text);
    assert.deepEqual(left(), []);
  }
});

test('what cannot be shown is not shown: no, and no file stays', async () => {
  let win;
  assert.equal(await showText({ text: 'x', dir, makeWindow: () => (win = new Win(true)) }), false);
  assert.equal(win.gone, true);
  assert.equal(await showText({ text: 'x', dir, makeWindow: () => { throw new Error('no window'); } }), false);
  assert.equal(await showText({ text: 'x', dir: path.join(dir, 'none'), makeWindow: () => new Win() }), false);
  assert.deepEqual(left(), []);
  fs.writeFileSync(path.join(dir, 'shown-text-old.txt'), 'left by a StarkLLM that ended');
  await showText({ text: 'x', dir, makeWindow: () => new Win() });
  assert.deepEqual(left(), []);
});

test('the question cannot be answered with yes after its text could not be shown', async () => {
  for (const [shown, want] of [[true, true], [false, false], [undefined, false]]) {
    const boxes = [];
    const answers = [{ response: 2 }, { response: 0 }];
    const dialog = { showMessageBox: async (a, b) => { const o = b || a; boxes.push(o); return o.type === 'error' ? { response: 0 } : answers.shift(); } };
    const confirm = createConfirm({ dialog, showText: async () => shown });
    assert.equal(await confirm.runTool({ server: 's', tool: 't', args: { code: 'x\n'.repeat(5000) } }), want);
    if (!want) assert.match(boxes[boxes.length - 1].detail, /could not be shown in full, so the answer is no/);
  }
});
