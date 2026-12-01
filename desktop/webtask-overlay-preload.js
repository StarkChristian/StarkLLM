// The bridge of the transparent view above the page while the AI works (webtask-overlay.html): it says that
// the user clicked or scrolled there (the desktop app checks that it comes from that view, webtask.js) and hears where
// the AI's pointer is.
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('starkllmOverlay', {
  input: () => ipcRenderer.send('weboverlay:input'),
  onPointer: (cb) => ipcRenderer.on('weboverlay:pointer', (_e, p) => cb(p)),
});
