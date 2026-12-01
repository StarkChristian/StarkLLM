// The bridge of the transparent view above the page while the AI works (webtask-overlay.html): it only says that the
// user clicked or scrolled there. The desktop app checks that it comes from that view (webtask.js).
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('starkllmOverlay', {
  input: () => ipcRenderer.send('weboverlay:input'),
});
