// Settings > Answers and AI model > My words (engine: services/glossary.py, api/glossary.py): the user's own
// translations of words ("Nebenkosten" = "service charges"). A pair goes with a question only when its word is in the
// question or in the document passages found for it. Saved on this PC only; save as a file, load from a file, delete.
import React, { useEffect, useRef, useState } from 'react';
import { BookA, Trash2, Download, Upload, Loader } from 'lucide-react';
import styles from './Settings.module.css';
import own from './GlossaryPanel.module.css';
import { useToast } from './Toast';
import ConfirmDialog from './ConfirmDialog';
import { t } from '../i18n';
import { downloadFile } from '../utils/download';
import { GLOSSARY_MAX_CHARS, filterPairs, importText, pairsFromFile, rejectionText } from '../utils/glossary';

const BASE = '/api/v1/glossary';

export default function GlossaryPanel({ token }) {
  const toast = useToast();
  const headers = { Authorization: `Bearer ${token}` };
  const json = { ...headers, 'Content-Type': 'application/json' };
  const [pairs, setPairs] = useState(null);
  const [max, setMax] = useState(0);
  const [source, setSource] = useState('');
  const [target, setTarget] = useState('');
  const [problem, setProblem] = useState('');
  const [query, setQuery] = useState('');
  const [askAll, setAskAll] = useState(false);
  const file = useRef(null);

  const load = async () => {
    try {
      const r = await fetch(BASE, { headers });
      if (!r.ok) throw new Error(String(r.status));
      const d = await r.json();
      setPairs(d.pairs || []); setMax(d.max || 0);
    } catch {
      toast.error(t('Your words could not be loaded.'));
      setPairs([]);
    }
  };
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const add = async (e) => {
    e.preventDefault();
    setProblem('');
    try {
      const r = await fetch(BASE, { method: 'POST', headers: json, body: JSON.stringify({ source, target }) });
      if (!r.ok) {
        const d = await r.json().catch(() => ({}));
        setProblem(rejectionText(d?.detail?.code, t));
        return;
      }
      setSource(''); setTarget('');
      await load();
    } catch { setProblem(rejectionText('', t)); }
  };
  const remove = async (id) => {
    const r = await fetch(`${BASE}/${encodeURIComponent(id)}`, { method: 'DELETE', headers }).catch(() => null);
    if (!r || !r.ok) toast.error(t('This could not be deleted. Please try again.'));
    await load();
  };
  const removeAll = async () => {
    setAskAll(false);
    const r = await fetch(BASE, { method: 'DELETE', headers }).catch(() => null);
    if (!r || !r.ok) toast.error(t('This could not be deleted. Please try again.'));
    await load();
  };
  const save = () => downloadFile(`${BASE}/export`, headers, `${t('My words')}.json`);
  const loadFile = async (e) => {
    const chosen = e.target.files && e.target.files[0];
    e.target.value = '';
    if (!chosen) return;
    const found = pairsFromFile(await chosen.text());
    if (!found) { toast.error(t('This file has no words StarkLLM can read.')); return; }
    try {
      const r = await fetch(`${BASE}/import`, { method: 'POST', headers: json, body: JSON.stringify({ pairs: found }) });
      if (!r.ok) throw new Error(String(r.status));
      toast.success(importText(await r.json(), t));
    } catch { toast.error(t('This file has no words StarkLLM can read.')); }
    await load();
  };

  if (!pairs) return <div className={styles.panel}><Loader size={18} className="spinner" /></div>;
  const shown = filterPairs(pairs, query);
  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <BookA size={18} />
        <h2>{t('My words')}</h2>
      </div>
      <p className={styles.panelDesc}>{t('Your own translations of words in your letters, for example “Nebenkosten” = “service charges”. StarkLLM uses them when such a word is in your question or in the document, also when it translates.')}</p>
      <form onSubmit={add} className={own.add}>
        <div className={styles.formGroup}>
          <label className={styles.label} htmlFor="glossary-source">{t('Word in the letter')}</label>
          <input id="glossary-source" className="input-field" value={source} maxLength={GLOSSARY_MAX_CHARS} dir="auto" onChange={(e) => setSource(e.target.value)} />
        </div>
        <div className={styles.formGroup}>
          <label className={styles.label} htmlFor="glossary-target">{t('Your translation')}</label>
          <input id="glossary-target" className="input-field" value={target} maxLength={GLOSSARY_MAX_CHARS} dir="auto" onChange={(e) => setTarget(e.target.value)} />
        </div>
        <button type="submit" className="btn-primary" disabled={!source.trim() || !target.trim()}>{t('Add')}</button>
      </form>
      {problem && <p className={styles.hint} role="alert">{problem}</p>}
      <p className={styles.hint}>{t('You can also say in the chat: “Always translate Nebenkosten as service charges”. StarkLLM then asks before it saves.')}</p>

      {pairs.length > 8 && (
        <input className="input-field" type="search" value={query} onChange={(e) => setQuery(e.target.value)} aria-label={t('Search your words')} placeholder={t('Search your words')} />
      )}
      {pairs.length === 0 ? <p className={styles.hint}>{t('No words yet.')}</p> : (
        <ul className={own.list} aria-label={t('My words')}>
          {shown.map((p) => (
            <li key={p.id} className={own.pair}>
              <bdi className={own.word}>{p.source}</bdi>
              <span aria-hidden="true">=</span>
              <bdi className={own.word}>{p.target}</bdi>
              <button type="button" className="btn-secondary" onClick={() => remove(p.id)} aria-label={t('Delete “{word}”', { word: p.source })} title={t('Delete')}><Trash2 size={14} /></button>
            </li>
          ))}
        </ul>
      )}
      <p className={styles.hint}>{t('{count} of {max} words', { count: pairs.length, max })}</p>
      <div className={own.buttons}>
        <button type="button" className="btn-secondary" onClick={save} disabled={!pairs.length}><Download size={14} /> {t('Save as file')}</button>
        <button type="button" className="btn-secondary" onClick={() => file.current && file.current.click()}><Upload size={14} /> {t('Load from file')}</button>
        <input ref={file} type="file" accept=".json,application/json" hidden onChange={loadFile} />
        <button type="button" className="btn-danger" onClick={() => setAskAll(true)} disabled={!pairs.length}>{t('Delete all')}</button>
      </div>
      <p className={styles.hint}>{t('Stored only on this PC, and encrypted when protection is on (Settings, Protection).')}</p>
      {askAll && (
        <ConfirmDialog title={t('Delete all your words?')} message={t('This cannot be undone. Save them as a file first if you may need them again.')}
          confirmLabel={t('Delete all')} onConfirm={removeAll} onCancel={() => setAskAll(false)} />
      )}
    </div>
  );
}
