// The lock page (hello-lock.html) gets three calls and nothing else.
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('helloLock', {
  texts: () => ipcRenderer.invoke('hello-lock:texts'),
  unlock: () => ipcRenderer.invoke('hello-lock:unlock'),
  onAsk: (cb) => { ipcRenderer.on('hello-lock:ask', () => cb()); },
});
