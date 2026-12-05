// The key of a protected restore whose answer did not arrive (the window was closed, a time limit): the engine keeps it in
// memory until the desktop app has stored it (backend/app/api/backup.py). It becomes this PC's key now, and the engine
// forgets it only after that. pending: the restore is put in place at the next start.
export async function takeRestoredKey({ request, protection, pending }) {
  const { data_key: key } = await request('/restored-key', { method: 'POST' });
  const stored = await protection.storeKey(key);
  if (stored.error) return { error: stored.message || stored.error };
  await request('/key-stored', { method: 'POST' }).catch(() => {}); // it is on this PC; asked again later
  if (!pending) await protection.unlock();
  return { restored: !pending, recovery: stored.recoveryKey };
}
