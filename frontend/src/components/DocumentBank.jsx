import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Lock, Unlock, ShieldCheck, Plus, Search, Eye, Download, Trash2, Pencil, Copy, Check, FileText, Loader, AlertTriangle, X, BellRing } from 'lucide-react';
import ConfirmDialog from './ConfirmDialog';
import DialogBox from './DialogBox';
import EmptyState from './EmptyState';
import { useToast } from './Toast';
import { UI_LOCALE, bytes, day } from '../utils/locale';
import { isolate } from '../utils/bidi';
import { t, language } from '../i18n';
import { BANK_ACCEPT, isBankFile, viewerFor, defaultLockMode, kindIndex, groupDocuments, matchesSearch, expiryBadge, fieldProblem,
  startFields, solarValue, dateParts } from '../utils/docbank';
import { bankCall, bankIsOpen, onBankOpenChange, openBank, lockBank, desktopBank } from '../utils/docbankApi';
import styles from './DocumentBank.module.css';

// The document bank: a separate, locked archive for lasting personal documents (passport, tax number, payslips,
// contracts). Everything in it is stored encrypted with a key of its own. The assistant, the search, web tasks, tool
// servers, other programs and the phone cannot read it; a copy leaves it only through "Export", one file at a time.
// The bank locks when this page is left, and after some minutes without use.

const OWNERS = [['me', t('Me')], ['partner', t('Partner')], ['child', t('Child')], ['other', t('Someone else')]];

let regionNames = null;
export function countryName(code) {
  if (!code) return t('General');
  try {
    regionNames = regionNames || new Intl.DisplayNames([UI_LOCALE], { type: 'region' });
    return regionNames.of(code) || code;
  } catch (_) {
    return code;
  }
}

export function badgeText(badge) {
  if (badge.tone === 'expired') return t('Expired');
  if (badge.tone === 'ok') return t('Valid');
  if (badge.days === 0) return t('Ends today');
  return badge.days === 1 ? t('1 day left') : t('{days} days left', { days: badge.days });
}

export function reminderText(reminder, kindName) {
  const name = isolate(kindName);
  if (reminder.state === 'expired') return t('{kind}: no longer valid', { kind: name });
  if (reminder.days_left === 0) return t('{kind}: ends today', { kind: name });
  return reminder.days_left === 1 ? t('{kind}: 1 day left', { kind: name }) : t('{kind}: {days} days left', { kind: name, days: reminder.days_left });
}

const PROBLEM_TEXT = {
  bad_field: t('Check the marked field.'),
  unknown_kind: t('Choose the kind of document.'),
  no_file: t('Choose a file or photo first.'),
  file_type: t('The document bank keeps PDF files and pictures (PNG, JPG, WEBP, TIFF).'),
  empty_file: t('This file is empty.'),
  file_too_large: t('The file is too large. A file in the document bank can be up to 25 MB.'),
  too_many_files: t('Too many files for one document.'),
  no_connection: t('No connection to the StarkLLM engine. Try again in a moment.'),
  protection_off: t('Turn on protection first: the document bank only stores protected data.'),
  protection_locked: t('StarkLLM is locked. Unlock it first.'),
  confirmation_needed: t('This PC did not confirm you, so the document bank stays locked.'),
  no_desktop: t('The confirmation by this PC only works in the StarkLLM desktop app.'),
  cancelled: t('Not confirmed: the document bank stays locked.'),
  refused: t('This PC did not confirm you, so the document bank stays locked.'),
  failed: t('This PC did not confirm you, so the document bank stays locked.'),
};
export const problemText = (code) => PROBLEM_TEXT[code] || t('That did not work. Try again.');

// A date of a document. The Persian interface types the day in the Solar Hijri calendar; the engine converts it.
function DateField({ id, value, onChange }) {
  const solar = language() === 'fa';
  const [parts, setParts] = useState(() => (solar ? dateParts(value) || { y: '', m: '', d: '' } : null));
  if (!solar) {
    return <input id={id} type="date" className="input-field" value={/^\d{4}-\d{2}-\d{2}$/.test(value || '') ? value : ''} onChange={(e) => onChange(e.target.value)} />;
  }
  const set = (key, v) => {
    const next = { ...parts, [key]: v };
    setParts(next);
    onChange(next.y || next.m || next.d ? solarValue(next.y, next.m, next.d) || 'sh:' : '');
  };
  return (
    <span className={styles.solar} dir="ltr">
      <input id={id} className="input-field" inputMode="numeric" maxLength={4} placeholder={t('Year')} aria-label={t('Year')} value={parts.y} onChange={(e) => set('y', e.target.value)} />
      <input className="input-field" inputMode="numeric" maxLength={2} placeholder={t('Month')} aria-label={t('Month')} value={parts.m} onChange={(e) => set('m', e.target.value)} />
      <input className="input-field" inputMode="numeric" maxLength={2} placeholder={t('Day')} aria-label={t('Day')} value={parts.d} onChange={(e) => set('d', e.target.value)} />
    </span>
  );
}

// The sheet the user checks before anything is stored: kind, title, whose it is, and the fields of the kind.
function BankForm({ packs, index, start, onSave, onCancel, busy, problem }) {
  const [kindId, setKindId] = useState(start.kind || '');
  const [title, setTitle] = useState(start.title || '');
  const [owner, setOwner] = useState(start.owner || 'me');
  const [fields, setFields] = useState(() => startFields(index[start.kind], start.fields));
  const [removeOriginal, setRemoveOriginal] = useState(false);
  const kind = index[kindId];
  const chooseKind = (id) => { setKindId(id); setFields((old) => startFields(index[id], old)); };
  const bad = kind ? kind.fields.filter((f) => fieldProblem(f, fields[f.id]) || (f.type === 'date' && fields[f.id] === 'sh:')).map((f) => f.id) : [];
  const marked = new Set([...bad, problem && problem.field].filter(Boolean));
  const save = (e) => {
    e.preventDefault();
    if (!kind || bad.length || busy) return;
    onSave({ kind: kindId, title: title.trim(), owner, fields }, removeOriginal);
  };
  return (
    <form className={styles.form} onSubmit={save}>
      <h2 className={styles.formTitle}>{start.id ? t('Change the details') : t('Add to the document bank')}</h2>
      {start.fileName && <p className={styles.fileLine}><FileText size={16} /> <bdi>{start.fileName}</bdi></p>}
      {start.guessed && <p className={styles.note}>{t('StarkLLM filled in what it could read. Please check every field before you save.')}</p>}
      <label className={styles.field}>
        <span className={styles.label}>{t('Kind of document')}</span>
        <select className="input-field" value={kindId} onChange={(e) => chooseKind(e.target.value)} required>
          <option value="">{t('Choose…')}</option>
          {packs.filter((p) => p.enabled || p.kinds.some((k) => k.id === kindId)).map((p) => (
            <optgroup key={p.pack} label={countryName(p.country)}>
              {p.kinds.map((k) => <option key={k.id} value={k.id}>{k.name}</option>)}
            </optgroup>
          ))}
        </select>
      </label>
      <label className={styles.field}>
        <span className={styles.label}>{t('Title (optional)')}</span>
        <input className="input-field" value={title} maxLength={160} onChange={(e) => setTitle(e.target.value)} />
      </label>
      <label className={styles.field}>
        <span className={styles.label}>{t('Whose document')}</span>
        <select className="input-field" value={owner} onChange={(e) => setOwner(e.target.value)}>
          {OWNERS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
        </select>
      </label>
      {kind && kind.fields.map((f) => (
        <div key={f.id} className={styles.field}>
          <label className={styles.label} htmlFor={`bank-field-${f.id}`}>{f.name}{f.required ? ' *' : ''}</label>
          {f.type === 'date'
            ? <DateField key={kindId} id={`bank-field-${f.id}`} value={fields[f.id]} onChange={(v) => setFields((old) => ({ ...old, [f.id]: v }))} />
            : <input id={`bank-field-${f.id}`} className="input-field" dir="auto" value={fields[f.id] || ''} maxLength={400}
                inputMode={f.type === 'number' ? 'numeric' : undefined} aria-invalid={marked.has(f.id) || undefined}
                onChange={(e) => setFields((old) => ({ ...old, [f.id]: e.target.value }))} />}
          {marked.has(f.id) && <span className={styles.fieldError}>{f.type === 'date' ? t('This is not a date.') : t('This does not look right. Please check it.')}</span>}
        </div>
      ))}
      {start.fromWorkspace && (
        <label className={styles.check}>
          <input type="checkbox" checked={removeOriginal} onChange={(e) => setRemoveOriginal(e.target.checked)} />
          <span>{t('Also remove it from the workspace, so that the assistant no longer reads it')}</span>
        </label>
      )}
      {problem && <p className={styles.error} role="alert">{problemText(problem.code)}</p>}
      <div className={styles.formButtons}>
        <button type="button" className="btn-secondary" onClick={onCancel}>{t('Cancel')}</button>
        <button type="submit" className="btn-primary" disabled={!kind || bad.length > 0 || busy}>
          {busy ? <Loader size={16} className="spinner" /> : <Check size={16} />} {t('Save in the document bank')}
        </button>
      </div>
    </form>
  );
}

function Card({ doc, kind, onView, onExport, onEdit, onDelete }) {
  const [copied, setCopied] = useState('');
  const badge = expiryBadge(doc);
  const copy = async (field, value) => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(field);
      setTimeout(() => setCopied(''), 1800);
    } catch (_) { /* no clipboard: the number can still be read */ }
  };
  const owner = OWNERS.find(([id]) => id === doc.owner);
  return (
    <li className={styles.card}>
      <div className={styles.cardHead}>
        <div>
          <h3 className={styles.cardTitle}><bdi>{doc.title || kind.name}</bdi></h3>
          <p className={styles.cardKind}>{doc.title ? kind.name : ''}{doc.owner !== 'me' && owner ? `${doc.title ? ' · ' : ''}${owner[1]}` : ''}</p>
        </div>
        {badge && <span className={`${styles.badge} ${styles[`badge_${badge.tone}`]}`}>{badgeText(badge)}</span>}
      </div>
      <dl className={styles.fields}>
        {kind.fields.filter((f) => doc.fields[f.id]).map((f) => (
          <div key={f.id} className={styles.fieldRow}>
            <dt>{f.name}</dt>
            <dd>
              <bdi>{f.type === 'date' ? day(doc.fields[f.id], { day: 'numeric', month: 'long', year: 'numeric' }) : doc.fields[f.id]}</bdi>
              {f.copy && (
                <button type="button" className={styles.copy} onClick={() => copy(f.id, doc.fields[f.id])} title={t('Copy the number')} aria-label={t('Copy the number')}>
                  {copied === f.id ? <Check size={14} /> : <Copy size={14} />}
                </button>
              )}
            </dd>
          </div>
        ))}
      </dl>
      <ul className={styles.files}>
        {doc.files.map((f) => (
          <li key={f.id} className={styles.file}>
            <FileText size={15} /> <bdi className={styles.fileName}>{f.name}</bdi> <span className={styles.muted}>{bytes(f.size)}</span>
            <button type="button" className={styles.fileButton} onClick={() => onView(doc, f)}><Eye size={14} /> {t('Show')}</button>
            <button type="button" className={styles.fileButton} onClick={() => onExport(doc, f)}><Download size={14} /> {t('Export this document')}</button>
          </li>
        ))}
      </ul>
      <div className={styles.cardButtons}>
        <button type="button" className={styles.linkButton} onClick={() => onEdit(doc)}><Pencil size={14} /> {t('Change the details')}</button>
        <button type="button" className={`${styles.linkButton} ${styles.dangerLink}`} onClick={() => onDelete(doc)}><Trash2 size={14} /> {t('Delete')}</button>
      </div>
    </li>
  );
}

export default function DocumentBank({ token, draft = null, onDraftDone, onOpenSettings, onChanged }) {
  const toast = useToast();
  const [status, setStatus] = useState(null);
  const [open, setOpen] = useState(bankIsOpen());
  const [packs, setPacks] = useState([]);
  const [docs, setDocs] = useState(null);
  const [query, setQuery] = useState('');
  const [form, setForm] = useState(null);          // what the sheet starts with, or null
  const [problem, setProblem] = useState(null);
  const [busy, setBusy] = useState(false);
  const [opening, setOpening] = useState(false);
  const [lockNote, setLockNote] = useState('');
  const [viewer, setViewer] = useState(null);      // { doc, file, url, kind }
  const [ask, setAsk] = useState(null);            // { type: 'export' | 'delete', doc, file }
  const fileInput = useRef(null);
  const tokenRef = useRef(token);
  tokenRef.current = token;
  const index = useMemo(() => kindIndex(packs), [packs]);

  const loadStatus = useCallback(async () => {
    const r = await bankCall(token, '/status');
    if (r.ok) setStatus(r.data);
    return r.ok ? r.data : null;
  }, [token]);

  const loadDocs = useCallback(async () => {
    const r = await bankCall(token, '/documents');
    if (r.ok) setDocs(r.data.documents);
  }, [token]);

  useEffect(() => onBankOpenChange(setOpen), []);
  useEffect(() => {
    loadStatus();
    bankCall(token, `/kinds?lang=${encodeURIComponent(language())}`).then((r) => { if (r.ok) setPacks(r.data.packs); });
  }, [token, loadStatus]);
  useEffect(() => { if (open) loadDocs(); else { setDocs(null); setForm(null); setAsk(null); closeViewer(); } }, [open, loadDocs]);
  // the bank is opened for one visit: leaving the page locks it
  useEffect(() => () => { lockBank(tokenRef.current); }, []);

  // some minutes without a key or a click lock it too (the engine does the same on its side)
  const idleMinutes = (status && status.idle_minutes) || 5;
  useEffect(() => {
    if (!open) return undefined;
    let timer = null;
    const lock = () => { lockBank(tokenRef.current); setLockNote(t('The document bank locked itself after {minutes} minutes without use.', { minutes: idleMinutes })); };
    const again = () => { clearTimeout(timer); timer = setTimeout(lock, idleMinutes * 60 * 1000); };
    again();
    window.addEventListener('pointerdown', again);
    window.addEventListener('keydown', again);
    return () => { clearTimeout(timer); window.removeEventListener('pointerdown', again); window.removeEventListener('keydown', again); };
  }, [open, idleMinutes]);

  function closeViewer() {
    setViewer((v) => { if (v && v.url) URL.revokeObjectURL(v.url); return null; });
  }

  const unlock = async () => {
    setOpening(true);
    setLockNote('');
    let mode = status && status.lock_mode;
    if (!mode) {
      // the first visit: confirmation by this PC where the PC has one, else the protection of the app
      const bridge = desktopBank();
      let info = null;
      try { info = bridge ? await bridge.lockInfo() : null; } catch (_) { info = null; }
      mode = defaultLockMode(info);
      await bankCall(token, '/settings', { method: 'PUT', json: { lock_mode: mode } });
    }
    const r = await openBank(token, mode, t('StarkLLM: open the document bank'));
    if (!r.ok) setLockNote(problemText(r.reason));
    await loadStatus();
    setOpening(false);
  };

  // "Yes, keep it in the bank" for a document that was just added to a workspace: the sheet opens once the bank is open
  useEffect(() => {
    if (!draft || !open || !packs.length || form) return;
    const s = draft.suggestion || {};
    setProblem(null);
    setForm({ kind: s.kind || '', fields: s.fields || {}, fileName: draft.name, fromWorkspace: draft.ref, guessed: Boolean(s.kind) });
  }, [draft, open, packs.length]);

  const chooseFile = async (e) => {
    const file = e.target.files && e.target.files[0];
    e.target.value = '';
    if (!file) return;
    setProblem(null);
    if (!isBankFile(file.name)) { toast.warning(problemText('file_type')); return; }
    setBusy(true);
    const body = new FormData();
    body.append('file', file);
    const r = await bankCall(token, `/recognise?lang=${encodeURIComponent(language())}`, { method: 'POST', form: body });
    setBusy(false);
    if (!r.ok && r.code !== 'docbank_locked') { toast.warning(problemText(r.code)); if (r.code === 'file_type' || r.code === 'file_too_large') return; }
    if (r.code === 'docbank_locked') return;
    const hit = (r.ok && r.data) || {};
    setForm({ kind: hit.kind || '', fields: hit.fields || {}, file, fileName: file.name, guessed: Boolean(hit.kind) });
  };

  const save = async (meta, removeOriginal) => {
    setBusy(true);
    setProblem(null);
    let r;
    if (form.id) {
      r = await bankCall(token, `/documents/${form.id}`, { method: 'PUT', json: { meta } });
    } else if (form.fromWorkspace) {
      r = await bankCall(token, '/documents/from-workspace', { method: 'POST', json: { ...form.fromWorkspace, meta } });
    } else {
      const body = new FormData();
      body.append('meta', JSON.stringify(meta));
      body.append('files', form.file);
      r = await bankCall(token, '/documents', { method: 'POST', form: body });
    }
    setBusy(false);
    if (!r.ok) { setProblem({ code: r.code, field: r.field }); return; }
    if (form.fromWorkspace) {
      let removed = false;
      if (removeOriginal) {
        const ref = form.fromWorkspace;
        const gone = await fetch(`/api/v1/documents/${ref.workspace_id}/documents/${ref.document_id}`, { method: 'DELETE', headers: { Authorization: `Bearer ${token}` } }).catch(() => null);
        removed = Boolean(gone && gone.ok);
        if (!removed) toast.warning(t('The document is in the bank now, but it could not be removed from the workspace.'));
      }
      if (onDraftDone) onDraftDone(removed);
    }
    toast.success(form.id ? t('Saved.') : t('The document is in the document bank now.'));
    setForm(null);
    await loadDocs();
    const now = await loadStatus();
    if (onChanged && now) onChanged(now);
  };

  const cancelForm = () => {
    if (form && form.fromWorkspace && onDraftDone) onDraftDone(false);
    setForm(null);
    setProblem(null);
  };

  const view = async (doc, file) => {
    const r = await bankCall(token, `/documents/${doc.id}/files/${file.id}`, { blob: true });
    if (!r.ok) { if (r.code !== 'docbank_locked') toast.warning(problemText(r.code)); return; }
    closeViewer();
    setViewer({ doc, file, url: URL.createObjectURL(r.data), kind: viewerFor(file.type) });
  };

  const exportNow = async ({ doc, file }) => {
    setAsk(null);
    // the user's yes to the warning goes with the request; the engine gives no file without it
    const r = await bankCall(token, `/documents/${doc.id}/files/${file.id}/export`, { method: 'POST', json: { acknowledged: true }, blob: true });
    if (!r.ok) { if (r.code !== 'docbank_locked') toast.warning(problemText(r.code)); return; }
    const url = URL.createObjectURL(r.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = file.name || 'document';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  };

  const deleteNow = async ({ doc }) => {
    setAsk(null);
    const r = await bankCall(token, `/documents/${doc.id}`, { method: 'DELETE' });
    if (!r.ok) { if (r.code !== 'docbank_locked') toast.warning(problemText(r.code)); return; }
    await loadDocs();
    const now = await loadStatus();
    if (onChanged && now) onChanged(now);
  };

  const edit = (doc) => {
    setProblem(null);
    setForm({ id: doc.id, kind: doc.kind, title: doc.title, owner: doc.owner, fields: doc.fields, fileName: doc.files[0] && doc.files[0].name });
  };

  const shown = useMemo(() => (docs || []).filter((d) => matchesSearch(d, (index[d.kind] || {}).name, query)), [docs, index, query]);
  const groups = useMemo(() => groupDocuments(shown, packs), [shown, packs]);
  const reminders = (status && status.reminders) || [];

  const header = (
    <header className={styles.header}>
      <div>
        <h1 className={styles.title}><ShieldCheck size={24} /> {t('Document bank')}</h1>
        <p className={styles.subtitle}>{t('A locked place for the documents you keep for years: passport, tax number, payslips, contracts. Everything here is stored encrypted on this PC. The assistant, web tasks, tools, other programs and your phone cannot read it.')}</p>
      </div>
      {open && (
        <div className={styles.headerActions}>
          <button type="button" className="btn-primary" disabled={busy} onClick={() => fileInput.current && fileInput.current.click()}>
            {busy ? <Loader size={16} className="spinner" /> : <Plus size={16} />} {t('Add a file or photo')}
          </button>
          <button type="button" className="btn-secondary" onClick={() => lockBank(token)}><Lock size={16} /> {t('Lock now')}</button>
        </div>
      )}
    </header>
  );

  const reminderList = reminders.length > 0 && (
    <ul className={styles.reminders} aria-label={t('Documents that end soon')}>
      {reminders.map((r, i) => (
        <li key={`${r.kind}-${i}`} className={r.state === 'expired' ? styles.reminderExpired : styles.reminderSoon}>
          <BellRing size={15} /> {reminderText(r, (index[r.kind] || {}).name || '')}
        </li>
      ))}
    </ul>
  );

  if (!status) {
    return <div className={styles.page}>{header}<p className={styles.note}><Loader size={16} className="spinner" /> {t('Loading…')}</p></div>;
  }

  if (!status.protection.enabled || status.protection.locked) {
    return (
      <div className={styles.page}>
        {header}
        <div className={styles.gate}>
          <AlertTriangle size={28} className={styles.gateIcon} />
          <h2 className={styles.gateTitle}>{status.protection.locked ? t('StarkLLM is locked. Unlock it first.') : t('The document bank needs protection')}</h2>
          {!status.protection.locked && (
            <>
              <p className={styles.gateText}>{t('The document bank never stores anything unprotected. Turn on protection in the settings once; after that you can add documents here.')}</p>
              {onOpenSettings && <button type="button" className="btn-primary" onClick={() => onOpenSettings('protection')}>{t('Open the protection settings')}</button>}
            </>
          )}
        </div>
      </div>
    );
  }

  if (!open) {
    return (
      <div className={styles.page}>
        {header}
        <div className={styles.gate}>
          <Lock size={28} className={styles.gateIcon} />
          <h2 className={styles.gateTitle}>{t('The document bank is locked')}</h2>
          <p className={styles.gateText}>
            {status.lock_mode === 'app'
              ? t('It opens with one click, because you chose the protection of StarkLLM as its lock.')
              : t('To open it, this PC asks for your fingerprint, your face or your Windows PIN. On a PC without that, the protection of StarkLLM is the lock.')}
            {' '}{status.count === 0 ? t('It is still empty.') : status.count === 1 ? t('One document is kept here.') : t('{count} documents are kept here.', { count: status.count })}
          </p>
          {draft && <p className={styles.note}>{t('Open the document bank to keep {name} in it.', { name: isolate(draft.name || '') })}</p>}
          <button type="button" className="btn-primary" disabled={opening} onClick={unlock}>
            {opening ? <Loader size={16} className="spinner" /> : <Unlock size={16} />} {t('Open the document bank')}
          </button>
          {lockNote && <p className={styles.error} role="status">{lockNote}</p>}
          {onOpenSettings && <button type="button" className={styles.linkButton} onClick={() => onOpenSettings('docbank')}>{t('Choose the lock in the settings')}</button>}
        </div>
        {reminderList}
      </div>
    );
  }

  return (
    <div className={styles.page}>
      {header}
      <input ref={fileInput} type="file" accept={BANK_ACCEPT} className="sr-only" tabIndex={-1} aria-hidden="true" onChange={chooseFile} />
      {reminderList}
      {form ? (
        <BankForm key={form.id || form.fileName || 'new'} packs={packs} index={index} start={form} onSave={save} onCancel={cancelForm} busy={busy} problem={problem} />
      ) : (
        <>
          {docs && docs.length > 0 && (
            <label className={styles.search}>
              <Search size={16} />
              <input className={styles.searchInput} value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t('Search in titles, numbers and kinds…')} aria-label={t('Search in the document bank')} />
              {query && <button type="button" className={styles.copy} onClick={() => setQuery('')} aria-label={t('Clear the search')} title={t('Clear the search')}><X size={14} /></button>}
            </label>
          )}
          {docs === null && <p className={styles.note}><Loader size={16} className="spinner" /> {t('Loading…')}</p>}
          {docs && docs.length === 0 && (
            <EmptyState icon={ShieldCheck} title={t('No documents yet')}
              hint={t('Add a scan or a photo of a document. StarkLLM reads it on this PC, suggests the kind and the fields, and you check them before anything is saved.')}
              action={{ label: t('Add a file or photo'), onClick: () => fileInput.current && fileInput.current.click() }} />
          )}
          {docs && docs.length > 0 && groups.length === 0 && <p className={styles.note}>{t('Nothing found for this search.')}</p>}
          {groups.map((group) => (
            <section key={group.pack} className={styles.group}>
              <h2 className={styles.groupTitle}>{countryName(group.country)}</h2>
              {group.kinds.map(({ kind, docs: mine }) => (
                <div key={kind.id} className={styles.kind}>
                  <h3 className={styles.kindTitle}>{kind.name}</h3>
                  <ul className={styles.cards}>
                    {mine.map((doc) => (
                      <Card key={doc.id} doc={doc} kind={kind} onView={view} onEdit={edit}
                        onExport={(d, f) => setAsk({ type: 'export', doc: d, file: f })} onDelete={(d) => setAsk({ type: 'delete', doc: d })} />
                    ))}
                  </ul>
                </div>
              ))}
            </section>
          ))}
        </>
      )}

      {viewer && (
        <div className={styles.overlay}>
          <DialogBox className={styles.viewer} onClose={closeViewer} label={t('Document from the document bank')}>
            <div className={styles.viewerHead}>
              <bdi className={styles.fileName}>{viewer.file.name}</bdi>
              <button type="button" className={styles.copy} onClick={closeViewer} aria-label={t('Close')} title={t('Close')}><X size={18} /></button>
            </div>
            {viewer.kind === 'picture' && <img className={styles.viewerImage} src={viewer.url} alt={viewer.doc.title || (index[viewer.doc.kind] || {}).name || ''} />}
            {viewer.kind === 'pdf' && <iframe className={styles.viewerFrame} src={viewer.url} title={viewer.file.name} />}
            {viewer.kind === 'none' && <p className={styles.note}>{t('This kind of file cannot be shown here. Export it to open it with another program.')}</p>}
          </DialogBox>
        </div>
      )}

      {ask && ask.type === 'export' && (
        <ConfirmDialog danger={false} title={t('Export this document?')}
          message={t('A copy of {name} is saved outside the document bank. That copy is not encrypted and not locked any more: whoever can open the file can read it. Only this one document is exported.', { name: isolate(ask.file.name) })}
          confirmLabel={t('Export this document')} onConfirm={() => exportNow(ask)} onCancel={() => setAsk(null)} />
      )}
      {ask && ask.type === 'delete' && (
        <ConfirmDialog title={t('Delete this document from the bank?')}
          message={t('{name} and its file are deleted from the document bank. This cannot be undone.', { name: isolate(ask.doc.title || (index[ask.doc.kind] || {}).name || '') })}
          confirmLabel={t('Delete')} onConfirm={() => deleteNow(ask)} onCancel={() => setAsk(null)} />
      )}
    </div>
  );
}
