// The menu bar on macOS: copy, paste and quit have to work, in the language of the interface.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const i18n = require('../i18n');
const { macMenuTemplate } = require('../mac-menu');

const roles = (menu) => menu.flatMap((m) => m.submenu.map((x) => x.role).filter(Boolean));

test('the Mac menu has the editing keys, hiding, the window and quitting', () => {
  const have = roles(macMenuTemplate());
  for (const r of ['undo', 'redo', 'cut', 'copy', 'paste', 'selectAll', 'hide', 'quit', 'minimize', 'close', 'about']) assert.ok(have.includes(r), r);
  // nothing that opens developer tools or reloads the page past the start screen
  for (const r of ['reload', 'forceReload', 'toggleDevTools']) assert.ok(!have.includes(r), r);
  let opened = 0;
  macMenuTemplate({ openWindow: () => { opened++; } }).at(-1).submenu[0].click();
  assert.equal(opened, 1);
});

test('the Mac menu follows the language', () => {
  i18n.setLanguage('de');
  try {
    assert.equal(macMenuTemplate()[1].label, 'Bearbeiten');
  } finally {
    i18n.setLanguage('en');
  }
});

test('the menu bar picture is a template image: black with transparency, in both sizes', () => {
  const zlib = require('zlib');
  for (const [name, size] of [['trayTemplate.png', 18], ['trayTemplate@2x.png', 36]]) {
    const png = fs.readFileSync(path.join(__dirname, '..', 'assets', name));
    assert.equal(png.readUInt32BE(16), size);
    assert.equal(png.readUInt32BE(20), size);
    assert.equal(png[25], 6, 'RGBA');
    let data = Buffer.alloc(0);
    for (let at = 8; at < png.length; at += 12 + png.readUInt32BE(at)) if (png.toString('latin1', at + 4, at + 8) === 'IDAT') data = Buffer.concat([data, png.subarray(at + 8, at + 8 + png.readUInt32BE(at))]);
    const raw = zlib.inflateSync(data);
    let visible = 0;
    for (let y = 0; y < size; y++) {
      const row = raw.subarray(y * (size * 4 + 1) + 1, (y + 1) * (size * 4 + 1));
      assert.equal(raw[y * (size * 4 + 1)], 0, 'no row filter');
      for (let x = 0; x < size; x++) {
        assert.equal(row[x * 4] + row[x * 4 + 1] + row[x * 4 + 2], 0, 'black');
        if (row[x * 4 + 3] > 128) visible++;
      }
    }
    assert.ok(visible > size && visible < size * size, `${name}: ${visible} visible pixels`);
  }
});
