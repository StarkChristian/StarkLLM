// Saving an encrypted backup made by hand (EncryptedBackupSettings.jsx). In the app the app itself writes the file: its
// page may not write files, and until 2.8.4 the attempt left an empty file (desktop/backup-schedule.js saveByHand).

function reason(code, t) {
  if (code === 'gone') return t('The backup is no longer here. Make a new one.');
  if (code === 'disk-full') return t('There is not enough free space in the backup folder.');
  if (code === 'folder-not-writable') return t('StarkLLM cannot write into the backup folder. Choose another folder or check its permissions.');
  return t('The file could not be saved.');
}

/** made: { id, filename } of the engine; t: the translation. Returns the name of the saved file, null when the user closed the window. */
export async function saveBackup(made, token, { t = (s) => s, win = window, request = fetch } = {}) {
  const desktop = win.starkllmDesktop && win.starkllmDesktop.backup && win.starkllmDesktop.backup.save;
  if (desktop) {
    const r = await desktop({ id: made.id, filename: made.filename, token });
    if (r && r.canceled) return null;
    if (!r || !r.ok) throw new Error(reason(r && r.error, t));
    return r.name;
  }
  let handle = null;
  if (win.showSaveFilePicker) {
    try { handle = await win.showSaveFilePicker({ suggestedName: made.filename, types: [{ description: 'StarkLLM backup', accept: { 'application/octet-stream': ['.starkbackup'] } }] }); }
    catch (e) { if (e.name === 'AbortError') return null; }
  }
  const res = await request(`/api/v1/system/backup/download/${made.id}?filename=${encodeURIComponent(made.filename)}`, { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error(t('The backup is no longer here. Make a new one.'));
  const blob = await res.blob();
  if (handle) {
    const before = handle.getFile ? await handle.getFile().then((f) => f.size, () => 1) : 1;
    try {
      const w = await handle.createWritable();
      await w.write(blob);
      await w.close();
      return handle.name || made.filename;
    } catch {
      // not allowed or the drive is full: no empty file stays behind (an older backup that was chosen does), and the
      // browser downloads it instead
      if (!before && handle.remove) await handle.remove().catch(() => {});
    }
  }
  const url = win.URL.createObjectURL(blob);
  const a = win.document.createElement('a');
  a.href = url; a.download = made.filename;
  win.document.body.appendChild(a); a.click(); win.document.body.removeChild(a);
  win.URL.revokeObjectURL(url);
  return made.filename;
}
