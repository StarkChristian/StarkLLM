// The menu bar of the app on macOS. Without it Cmd+C, Cmd+V, Cmd+X, Cmd+A, Cmd+Z and Cmd+Q do nothing there. Windows
// has no such menu. No Electron here, so the tests can use it (main.js builds the menu from this template).
const { t } = require('./i18n');

// openWindow: shows the main window (it may be closed while StarkLLM stays in the menu bar)
function macMenuTemplate({ openWindow = () => {} } = {}) {
  return [
    {
      label: 'StarkLLM',
      submenu: [
        { role: 'about', label: t('About StarkLLM') },
        { type: 'separator' },
        { role: 'hide', label: t('Hide StarkLLM') },
        { role: 'hideOthers', label: t('Hide Others') },
        { role: 'unhide', label: t('Show All') },
        { type: 'separator' },
        { role: 'quit', label: t('Quit StarkLLM') },
      ],
    },
    {
      label: t('Edit'),
      submenu: [
        { role: 'undo', label: t('Undo') },
        { role: 'redo', label: t('Redo') },
        { type: 'separator' },
        { role: 'cut', label: t('Cut') },
        { role: 'copy', label: t('Copy') },
        { role: 'paste', label: t('Paste') },
        { role: 'selectAll', label: t('Select all') },
      ],
    },
    {
      label: t('Window'),
      role: 'window',
      submenu: [
        { label: t('Open StarkLLM'), click: () => openWindow() },
        { type: 'separator' },
        { role: 'minimize', label: t('Minimize') },
        { role: 'zoom', label: t('Zoom') },
        { role: 'close', label: t('Close Window') },
      ],
    },
  ];
}

module.exports = { macMenuTemplate };
