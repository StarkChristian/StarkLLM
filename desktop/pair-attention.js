'use strict';

// A phone asks to be paired (pair-confirm.js): the answer must come within two minutes, so the StarkLLM window comes to
// the front once per request, as "Show QR code" left it or a new one if it was closed. When the system refuses the
// focus (Windows does for a program in the background), the taskbar button flashes, or the Dock icon bounces on
// macOS, until the window is in front or the request has ended. Used by main.js with the phone link's status.

function createPairAttention({ getWindow, open, app = null, platform = process.platform }) {
  let shown = null;      // the request already brought to the front
  let flashing = null;   // the window whose taskbar button flashes
  let bounce = null;     // the Dock's bounce on macOS

  function stop() {
    if (flashing && !flashing.isDestroyed()) flashing.flashFrame(false);
    if (bounce !== null && app && app.dock) app.dock.cancelBounce(bounce);
    flashing = null;
    bounce = null;
  }

  // status: the phone link's status(); its pairRequest is { id, name, match, expiresAt } or null
  return function notice(status) {
    const request = status && status.pairRequest;
    if (!request) { shown = null; stop(); return; }
    if (request.id === shown) return;
    shown = request.id;
    stop();
    open();                                   // shown, restored, focused; a new window if it was closed
    if (platform === 'darwin' && app && typeof app.focus === 'function') app.focus();
    const win = getWindow();
    if (!win || win.isDestroyed() || win.isFocused()) return;
    if (platform === 'darwin' && app && app.dock) bounce = app.dock.bounce('critical');
    else { win.flashFrame(true); flashing = win; }
  };
}

module.exports = { createPairAttention };
