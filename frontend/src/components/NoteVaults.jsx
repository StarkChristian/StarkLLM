import React, { useEffect, useState } from 'react';
import { NotebookPen, FolderOpen, Plus, Trash2, Loader, AlertTriangle } from 'lucide-react';
import styles from './Settings.module.css';
import own from './WatchedFolders.module.css';
import { useToast } from './Toast';
import { t } from '../i18n';

// The engine's answers in the user's language (utils/noteVaults.js, VAULT_ERRORS); '' for any other text
export function vaultErrorText(detail) {
  return ({
    'Please choose the folder of your vault on this PC.': t('Please choose the folder of your vault on this PC.'),
    'This folder was not found on this PC.': t('This folder was not found on this PC.'),
    "This is StarkLLM's own data folder. Please choose another folder.": t("This is StarkLLM's own data folder. Please choose another folder."),
    'This folder, or a folder around or inside it, is already a knowledge source.': t('This folder, or a folder around or inside it, is already a knowledge source.'),
    'Another account of this PC uses this folder or a folder in it.': t('Another account of this PC uses this folder or a folder in it.'),
    'This can only be done in the StarkLLM window on this PC.': t('This can only be done in the StarkLLM window on this PC.'),
    'The vault folder is not there right now.': t('The vault folder is not there right now.'),
    'The note would be outside the vault.': t('The note would be outside the vault.'),
  })[typeof detail === 'string' ? detail : ''] || '';
}

// Settings > Notes apps: the user's Obsidian vault as a knowledge source (backend: api/note_vaults.py). The notes are
// read where they are; StarkLLM writes only when the user clicks "Save to Obsidian" under an answer.
export default function NoteVaults({ token }) {
  const toast = useToast();
  const headers = { Authorization: `Bearer ${token}` };
  const desktop = typeof window !== 'undefined' ? window.starkllmDesktop : null;
  const byDesktop = Boolean(desktop?.notes?.addVault);
  const [vaults, setVaults] = useState(null);
  const [path, setPath] = useState('');
  const [busy, setBusy] = useState(null);

  const load = async () => {
    try {
      const res = await fetch('/api/v1/note-vaults/', { headers });
      if (!res.ok) throw new Error(String(res.status));
      setVaults(await res.json());
    } catch (_) {
      setVaults((now) => now || []);
      toast.error(t('Could not load the vaults.'));
    }
  };

  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const choose = async () => {
    try {
      const r = await desktop.notes.chooseVault();
      if (r && r.folder) setPath(r.folder);
    } catch (_) { /* nothing chosen */ }
  };

  const failed = (detail, status) => vaultErrorText(detail) || detail || String(status || '');

  const add = async () => {
    setBusy('add');
    try {
      let vault;
      if (byDesktop) {
        const r = await desktop.notes.addVault(token, path);
        if (!r?.ok) throw new Error(failed(r?.detail, r?.status));
        vault = r.vault;
      } else {
        const res = await fetch('/api/v1/note-vaults/', {
          method: 'POST', headers: { ...headers, 'Content-Type': 'application/json' },
          body: JSON.stringify({ vault_path: path, kind: 'obsidian' }),
        });
        const body = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(failed(body.detail, res.status));
        vault = body;
      }
      // the notes are read now; the knowledge base keeps them up to date from here on
      fetch(`/api/v1/knowledge-base/folders/${vault.kb_folder_id}/sync`, { method: 'POST', headers }).catch(() => {});
      setPath('');
      toast.success(t('StarkLLM now reads the notes of {vault}.', { vault: vault.name }));
      await load();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(null);
    }
  };

  const remove = async (v) => {
    setBusy(`del${v.id}`);
    try {
      const res = await fetch(`/api/v1/note-vaults/${v.id}`, { method: 'DELETE', headers });
      if (!res.ok) throw new Error(String(res.status));
      await load();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(null);
    }
  };

  if (vaults === null) return <div className={styles.panel}><Loader size={18} className="spinner" /></div>;

  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <NotebookPen size={24} className={styles.panelIcon} />
        <h2>{t('Notes apps')}</h2>
      </div>
      <p className={styles.panelDesc}>
        {t('StarkLLM reads the Markdown notes of your Obsidian vault and uses them as a knowledge source, with their [[links]] and #tags. It only reads them. It writes only when you click "Save to Obsidian" under an answer, and only inside the vault folder.')}
      </p>

      <div className={own.addBox}>
        <div className={styles.formGroup}>
          <label className={styles.label} htmlFor="vault-path">{t('Vault folder')}</label>
          <div className={own.pathRow}>
            <input id="vault-path" className={styles.input} value={path} onChange={(e) => setPath(e.target.value)}
              placeholder={t('Full path of the folder')} spellCheck={false} readOnly={byDesktop} onClick={byDesktop ? choose : undefined} />
            {byDesktop && (
              <button className="btn-secondary" onClick={choose} disabled={busy !== null}>
                <FolderOpen size={16} /> {t('Choose vault…')}
              </button>
            )}
          </div>
        </div>
        <button className="btn-primary" onClick={add} disabled={busy !== null || !path.trim()} style={{ width: 'fit-content' }}>
          {busy === 'add' ? <Loader size={14} className="spinner" /> : <Plus size={14} />} {t('Add vault')}
        </button>
      </div>

      <h3 className={styles.panelSubheader}>{t('Your vaults')}</h3>
      {vaults.length === 0 ? (
        <p className={styles.hint}>{t('No vault is connected yet.')}</p>
      ) : (
        <ul className={own.list}>
          {vaults.map((v) => (
            <li key={v.id} className={own.folder}>
              <div className={own.folderHead}>
                <div className={own.folderText}>
                  <strong>{v.name}</strong>
                  <code className={own.path}>{v.vault_path}</code>
                  {v.daily && (
                    <span className={own.meta}>
                      {t('Daily notes: {folder}, named {format}', { folder: v.daily.folder || t('the vault itself'), format: v.daily.format })}
                    </span>
                  )}
                </div>
                <button className={own.small} disabled={busy !== null} title={t('Your notes stay where they are.')} onClick={() => remove(v)}>
                  <Trash2 size={14} /> {t('Remove from StarkLLM')}
                </button>
              </div>
              {v.available && !v.looks_like_vault && (
                <p className={own.warn}><AlertTriangle size={14} /> {t('This folder has no .obsidian folder. Is it really an Obsidian vault?')}</p>
              )}
              {!v.available && (
                <p className={own.warn}><AlertTriangle size={14} /> {t('This folder cannot be found at the moment (moved, renamed, or on a drive that is not connected).')}</p>
              )}
            </li>
          ))}
        </ul>
      )}
      <p className={styles.hint}>{t('Your notes stay where they are.')}</p>
    </div>
  );
}
