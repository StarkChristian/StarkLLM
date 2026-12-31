// The settings of Settings > Phone that only change how phones may connect (level, away from home, the direct way,
// the router port, keeping the computer awake). Moved out of main.js, which may not grow (scripts/architecture-budget.json).
// yes(kind, name): the app's own confirmation before a riskier choice; notDone(): the answer when the user said no.
function registerPhoneSettings({ ipcMain, allowed, phone, yes, notDone, keepAwake }) {
  ipcMain.handle('phone:set-level', allowed(async (id, level) => {
    const d = (phone().status().devices || []).find((x) => x.id === String(id || ''));
    if (level === 'manage' && d && d.level !== 'manage' && !(await yes('manage', d.name))) return notDone();
    return phone().setLevel(String(id || ''), String(level || ''));
  }));
  ipcMain.handle('phone:set-away', allowed(async (on) => (on && !phone().status().away && !(await yes('away')) ? notDone() : phone().setAway(Boolean(on)))));
  ipcMain.handle('phone:set-device-away', allowed((id, on) => phone().setDeviceAway(String(id || ''), Boolean(on))));
  ipcMain.handle('phone:set-direct', allowed((on) => phone().setDirect(Boolean(on))));
  ipcMain.handle('phone:set-port-map', allowed(async (on) => (on && !(await yes('router')) ? notDone() : phone().setPortMap(Boolean(on)))));
  // 2.11: keep this computer awake while phones may connect from away (keep-awake.js); mains power only
  ipcMain.handle('phone:keep-awake', allowed(() => keepAwake().update(phone().status())));
  ipcMain.handle('phone:set-keep-awake', allowed((on) => { keepAwake().set(on === true); return keepAwake().update(phone().status()); }));
}

module.exports = { registerPhoneSettings };
