// "Keep this computer awake while phones may connect from away" (Settings > Phone, 2.11, off by default). While it is
// on, a phone is allowed away from home and the computer runs on mains power, the app asks the system not to suspend
// it (Electron's powerSaveBlocker 'prevent-app-suspension': the screen may still turn off). On battery, or when no
// phone may connect from away, nothing is held. No Wake-on-LAN. The choice is kept in the profile folder as
// keep-awake.json. No Electron here: the blocker, powerMonitor, the file and fs are passed in, so the tests run without
// the app (test/keep-awake.test.js).

function readOn(file, fs) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')).on === true; } catch { return false; }
}

/** A phone may connect from away: away mode on and at least one paired phone allowed away (phonelink.js status()). */
function awayWanted(status) {
  return Boolean(status && status.enabled !== false && status.away === true
    && Array.isArray(status.devices) && status.devices.some((d) => d && d.away === true && !d.expired));
}

function shouldHold({ on, away, onBattery }) {
  return Boolean(on && away && !onBattery);
}

function createKeepAwake({ blocker, power, file, fs, log = () => {} }) {
  let on = readOn(file, fs);
  let away = false;
  let id = null;
  const onBattery = () => {
    try { return Boolean(power && typeof power.isOnBatteryPower === 'function' && power.isOnBatteryPower()); } catch { return false; }
  };
  const release = () => {
    if (id === null) return;
    try { if (blocker.isStarted(id)) blocker.stop(id); } catch { /* already gone */ }
    id = null;
    log('keep awake: released');
  };
  const apply = () => {
    if (!shouldHold({ on, away, onBattery: onBattery() })) { release(); return; }
    if (id !== null) return;
    try { id = blocker.start('prevent-app-suspension'); log('keep awake: held while phones may connect from away'); } catch { id = null; }
  };
  if (power && typeof power.on === 'function') { power.on('on-ac', apply); power.on('on-battery', apply); }
  const status = () => ({ on, holding: id !== null, onBattery: onBattery() });
  return {
    /** phonelink.js status() after every change of the phones (onChange) */
    update(phoneStatus) { away = awayWanted(phoneStatus); apply(); return status(); },
    set(next) {
      on = next === true;
      try { fs.writeFileSync(file, JSON.stringify({ on }, null, 1)); } catch { /* kept for this run */ }
      apply();
      return status();
    },
    status,
    /** the app quits: nothing stays held */
    stop: release,
  };
}

module.exports = { createKeepAwake, awayWanted, shouldHold, readOn };
