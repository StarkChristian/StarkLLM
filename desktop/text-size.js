// Ctrl/Cmd + Plus, Minus and 0 in the main window change StarkLLM's own text size (Settings > Look,
// frontend/src/utils/textLook.js), which is saved and applies to the text only. Electron's zoom must not act as well:
// on Windows its default menu zooms the whole window with the same keys, and a zoom from an older version would stay.
// So the keys are caught here, before the menu and the page see them, and sent to the page as one step.
// No Electron here: the webContents is passed in, for tests.

// input: what 'before-input-event' gives -> 1 bigger, -1 smaller, 0 normal, null for any other key
function textSizeKey(input) {
  if (!input || input.type !== 'keyDown' || !(input.control || input.meta) || input.alt) return null;
  const { key, code } = input;
  if (key === '+' || key === '=' || code === 'NumpadAdd') return 1;
  if (key === '-' || key === '_' || code === 'NumpadSubtract') return -1;
  if (key === '0' || code === 'Digit0' || code === 'Numpad0') return 0;
  return null;
}

function attachTextSize(wc) {
  const noZoom = () => {
    try { wc.setZoomFactor(1); wc.setVisualZoomLevelLimits(1, 1); } catch { /* the window is closing */ }
  };
  wc.on('did-finish-load', noZoom);
  wc.on('before-input-event', (event, input) => {
    const dir = textSizeKey(input);
    if (dir === null) return;
    event.preventDefault();
    wc.send('text-size:step', dir);
  });
}

module.exports = { textSizeKey, attachTextSize };
