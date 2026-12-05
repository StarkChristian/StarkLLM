// The settings page in a window (desktop/tools/restored-key-try.js): the engine and the desktop bridge are stand-ins.
import React from 'react';
import { createRoot } from 'react-dom/client';
import EncryptedBackupSettings from '../../src/components/EncryptedBackupSettings.jsx';

const q = new URLSearchParams(location.search);
const state = { calls: [], waiting: q.get('waiting') === '1', pending: q.get('pending') === '1', undo: false };
window.state = state;
window.starkllmDesktop = {
  protection: {
    storeKey: async (k) => { state.calls.push(`store ${k}`); return q.get('storeFails') ? { error: 'no-key-store', message: 'no place for the key' } : { recoveryKey: 'RECOVERY-KEY-1' }; },
    unlock: async () => { state.calls.push('unlock'); return { ok: true }; },
  },
};
const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
window.fetch = async (url, options = {}) => {
  const path = String(url).replace('/api/v1/system/backup', '');
  if (path !== '/status') state.calls.push(path);
  if (path === '/status') return json(200, { key_waiting: state.waiting, pending_restore: state.pending ? 'x' : null, undo_available: state.undo });
  if (path === '/restored-key') return state.waiting ? json(200, { data_key: 'KEY' }) : json(404, { detail: 'No key is waiting.' });
  if (path === '/key-stored') { state.waiting = false; return json(200, { ok: true }); }
  if (path === '/restore') {
    state.waiting = true;
    await new Promise((r) => setTimeout(r, 300));
    if (q.get('lost')) throw new TypeError('Failed to fetch');
    return json(200, { restored: true, data_key: 'KEY', report: { documents: 1, rows: 2, tables: 3, collections: 4, protected: true } });
  }
  return json(404, {});
};
window.confirm = () => true;
const root = createRoot(document.getElementById('root'));
window.open2 = () => { root.render(<div key="none" />); setTimeout(() => root.render(<EncryptedBackupSettings key="again" token="T" />), 50); };
root.render(<EncryptedBackupSettings token="T" />);
