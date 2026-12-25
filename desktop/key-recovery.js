// Settings > Protection, "Unlock with recovery key": the key of this PC, or (docs/encryption-design.md) an older one whose
// envelope was kept when a newer key took its place. Says which data it opens. No Electron here.
//   keys: DataKeyManager; unlockEngine(): hands the key of this PC to the engine -> { ok } or { error, message }
//   deliver(key): hands this key to the engine -> { ok }; engineStatus(): { enabled, key_available } or null
const { t } = require('./i18n');

async function recoverWith({ keys, text, unlockEngine, deliver, engineStatus }) {
  let older;
  try {
    keys.recover(text);
    const r = await unlockEngine();
    return r && r.ok ? { ...r, opens: 'current' } : r;
  } catch (e) {
    if (e.code !== 'older-data') throw e;
    older = keys.find(text);
  }
  const { keptAt } = older;
  const engine = await engineStatus();
  // the data is locked and the key of this PC does not open it: the engine itself says whether this one does
  if (engine && engine.enabled && !engine.key_available) {
    const r = await deliver(older.key);
    if (r && r.ok) {
      keys.adopt(older);
      return { ok: true, opens: 'older', keptAt };
    }
  // nothing is locked and this PC has no key: the older one is its key again
  } else if (engine && !engine.enabled && !keys.status().hasKey) {
    keys.adopt(older);
    const r = await unlockEngine();
    return r && r.ok ? { ok: true, opens: 'older', keptAt } : r;
  }
  return { error: 'older-data', keptAt, message: t('This recovery key belongs to older data.') };
}

module.exports = { recoverWith };
