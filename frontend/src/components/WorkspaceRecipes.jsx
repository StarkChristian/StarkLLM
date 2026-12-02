import React, { useEffect, useState } from 'react';
import { ListChecks, Save, Trash2, Download, Upload, AlertTriangle, Play, Plus } from 'lucide-react';
import styles from './Settings.module.css';
import own from './WorkspaceRecipes.module.css';
import { useToast } from './Toast';
import { t } from '../i18n';
import { downloadFile } from '../utils/download';
import { recipeError } from '../utils/recipes';

const EMPTY = { task: '', read: '', skip: '', todo: '', numbers: '' };

// Settings > Recipes (docs/workspace-recipes.md): small text files of the active workspace that say what StarkLLM
// reads for a task. A builder writes them from a few answers; they stay plain text the user can change. A hand-over
// from another StarkLLM waits here until the user has read it.
export default function WorkspaceRecipes({ token, activeWorkspace }) {
  const toast = useToast();
  const auth = { Authorization: `Bearer ${token}` };
  const json = { ...auth, 'Content-Type': 'application/json' };
  const wsId = activeWorkspace?.id;
  const [data, setData] = useState(null);
  const [drafts, setDrafts] = useState({});
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [tryText, setTryText] = useState('');
  const [tried, setTried] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [chosen, setChosen] = useState([]);
  const [withDocuments, setWithDocuments] = useState(false);

  const errorText = (body) => {
    const e = recipeError(body);
    if (!e) return t('The file could not be saved.');
    return {
      too_long: t('The text is too long for this file.'),
      too_many_lines: t('The map can have at most {lines} lines.', { lines: Number(e.detail) || 50 }),
      too_many_steps: t('A workspace can have at most {count} step files.', { count: Number(e.detail) || 30 }),
      owner_only: t('Only the owner of this workspace can change its recipes.'),
      not_a_handover: t('This file is not a hand-over of StarkLLM recipes.'),
      zip_too_large: t('The hand-over file is too large.'),
      documents_too_large: t('The hand-over file is too large.'),
    }[e.code] || t('The file could not be saved.');
  };

  const take = (state) => {
    setData(state);
    setDrafts({});
  };

  useEffect(() => {
    setData(null);
    setTried(null);
    setChosen([]);
    if (!wsId) return;
    fetch(`/api/v1/recipes/${wsId}`, { headers: auth })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(take)
      .catch(() => toast.error(t('Could not load the recipes.')));
    fetch(`/api/v1/documents/${wsId}`, { headers: auth })
      .then((r) => (r.ok ? r.json() : []))
      .then((list) => setDocuments(Array.isArray(list) ? list : (list.documents || [])))
      .catch(() => setDocuments([]));
  }, [wsId, token]); // eslint-disable-line react-hooks/exhaustive-deps

  const send = async (path, options, done) => {
    setBusy(true);
    try {
      const res = await fetch(`/api/v1/recipes/${wsId}${path}`, options);
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        toast.error(errorText(body));
        return null;
      }
      if (body && 'guide' in body) take(body);
      if (done) done(body);
      return body;
    } catch {
      toast.error(t('The file could not be saved.'));
      return null;
    } finally {
      setBusy(false);
    }
  };

  const saveFile = (kind, name, content) => send('/file', { method: 'PUT', headers: json, body: JSON.stringify({ kind, name, content }) },
    () => toast.success(t('Saved!')));

  const build = () => send('/builder', {
    method: 'POST',
    headers: json,
    body: JSON.stringify({ task: form.task, read: form.read, skip: form.skip, do: form.todo, numbers: form.numbers, output: '' }),
  }, (body) => {
    setForm(EMPTY);
    toast.success(t('The recipe was created. You can change its files below.'));
    for (const n of body.numbers || []) {
      if (!n.understood) toast.error(t('This line is not a calculation StarkLLM knows: {line}', { line: n.text }));
    }
  });

  const tryIt = async () => {
    if (!tryText.trim()) return;
    const today = new Date();
    const iso = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;
    const res = await fetch(`/api/v1/recipes/${wsId}/preview`, { method: 'POST', headers: json, body: JSON.stringify({ message: tryText, today: iso }) });
    setTried(res.ok ? await res.json() : null);
  };

  const exportZip = async () => {
    const ok = await downloadFile(`/api/v1/recipes/${wsId}/export?documents=${chosen.join(',')}`, auth, `starkllm-recipes-${wsId}.zip`);
    if (!ok) toast.error(t('The file could not be saved.'));
  };

  const importZip = async (file) => {
    if (!file) return;
    const body = new FormData();
    body.append('file', file);
    body.append('with_documents', withDocuments ? 'true' : 'false');
    await send('/import', { method: 'POST', headers: auth, body }, (state) => {
      const added = (state.documents_added || []).length;
      if (added > 0) toast.success(t('{count} documents were added to the workspace.', { count: added }));
    });
  };

  const decide = (accept) => send('/pending', { method: 'POST', headers: json, body: JSON.stringify({ accept }) },
    () => toast.success(accept ? t('The imported files are now in use.') : t('The imported files were discarded.')));

  const field = (id, label, hint, value, onChange, rows) => (
    <div className={styles.formGroup}>
      <label className={styles.label} htmlFor={id}>{label}</label>
      {rows ? (
        <textarea id={id} className="input-field" rows={rows} dir="auto" value={value} onChange={(e) => onChange(e.target.value)} style={{ resize: 'vertical' }} />
      ) : (
        <input id={id} type="text" className="input-field" dir="auto" value={value} onChange={(e) => onChange(e.target.value)} />
      )}
      {hint && <p className={styles.hint}>{hint}</p>}
    </div>
  );

  const editor = (key, kind, name, title, hint, content, rows) => {
    const value = key in drafts ? drafts[key] : content;
    const canEdit = data.can_edit;
    return (
      <div className={own.file} key={key}>
        <label className={own.fileTitle} htmlFor={`recipe-file-${key}`}>{title}</label>
        {hint && <p className={styles.hint}>{hint}</p>}
        <textarea
          id={`recipe-file-${key}`}
          className={`input-field ${own.text}`}
          rows={rows}
          dir="auto"
          readOnly={!canEdit}
          value={value}
          onChange={(e) => setDrafts((d) => ({ ...d, [key]: e.target.value }))}
        />
        {canEdit && (
          <div className={own.row}>
            <button type="button" className="btn-primary" disabled={busy || value === content} onClick={() => saveFile(kind, name, value)}>
              <Save size={14} /> {t('Save')}
            </button>
            {kind === 'step' && (
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => saveFile(kind, name, '')}>
                <Trash2 size={14} /> {t('Delete this step file')}
              </button>
            )}
          </div>
        )}
      </div>
    );
  };

  const [before, after = ''] = t('Recipes for the workspace {name}: small text files that say what StarkLLM reads for a task. Less is read, so answers are faster and more exact, and you see what was read.').split('{name}');

  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <ListChecks size={18} />
        <h2>{t('Recipes')}</h2>
      </div>
      <p className={styles.panelDesc}>{before}<strong>{activeWorkspace?.name || t('active workspace')}</strong>{after}</p>

      {!activeWorkspace && <div className={styles.msg}>{t('No active workspace selected. Switch to a workspace to set up its recipes.')}</div>}

      {activeWorkspace && data && (
        <>
          {!data.can_edit && <div className={styles.msg}>{t('Only the owner of this workspace can change its recipes.')}</div>}

          {data.pending.length > 0 && (
            <div className={own.pending}>
              <h3 className={own.heading}><AlertTriangle size={15} /> {t('Imported files waiting for you')}</h3>
              <p className={styles.hint}>{t('These files came from a hand-over. They can contain instructions for the AI. Read them before you use them. They never turn on tools or connections.')}</p>
              {data.pending.map((p) => (
                <div className={own.file} key={p.file}>
                  <span className={own.fileTitle}><bdi>{p.file}</bdi></span>
                  {p.addresses_ai && <p className={own.warn}><AlertTriangle size={13} /> {t('This file speaks to an AI assistant. Read it carefully.')}</p>}
                  <pre className={own.preview} dir="auto">{p.content}</pre>
                </div>
              ))}
              <div className={own.row}>
                <button type="button" className="btn-primary" disabled={busy} onClick={() => decide(true)}>{t('Use these files')}</button>
                <button type="button" className="btn-secondary" disabled={busy} onClick={() => decide(false)}>{t('Discard them')}</button>
              </div>
            </div>
          )}

          {data.can_edit && (
            <div className={own.box}>
              <h3 className={own.heading}><Plus size={15} /> {t('New recipe')}</h3>
              {field('recipe-task', t('What is the task?'), t('The words you will use to ask for it, for example: monthly report'), form.task, (v) => setForm({ ...form, task: v }))}
              {field('recipe-read', t('Which documents should be read?'), t('File names, also with *, for example: notes-*.md; expenses.csv. Empty: all documents.'), form.read, (v) => setForm({ ...form, read: v }))}
              {field('recipe-skip', t('What should not be read?'), t('For example: archive-*; type:pdf'), form.skip, (v) => setForm({ ...form, skip: v }))}
              {field('recipe-do', t('What should StarkLLM do, and how should the result look?'), t('For example: Write a short report with the headings Summary, Numbers and Open points.'), form.todo, (v) => setForm({ ...form, todo: v }), 3)}
              {field('recipe-numbers', t('Numbers StarkLLM calculates (optional)'), `${t('One per line, for example:')} sum(amount) from expenses.csv where date in {period}. ${t('The numbers are calculated by StarkLLM itself, not by the model: sum, average, min, max and count over a column of a CSV or XLSX table, and the days between two dates.')}`, form.numbers, (v) => setForm({ ...form, numbers: v }), 2)}
              <div className={own.row}>
                <button type="button" className="btn-primary" disabled={busy || form.task.trim().length < 2} onClick={build}>{t('Create recipe')}</button>
              </div>
            </div>
          )}

          <div className={own.box}>
            <h3 className={own.heading}><Play size={15} /> {t('Try it')}</h3>
            <div className={own.row}>
              <label className="sr-only" htmlFor="recipe-try">{t('Type a message to see what it would read. Nothing is sent to the model.')}</label>
              <input id="recipe-try" type="text" className="input-field" dir="auto" value={tryText} onChange={(e) => setTryText(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') tryIt(); }} style={{ flex: 1, minWidth: 180 }} />
              <button type="button" className="btn-secondary" onClick={tryIt} disabled={!tryText.trim()}>{t('Check')}</button>
            </div>
            <p className={styles.hint}>{t('Type a message to see what it would read. Nothing is sent to the model.')}</p>
            {tried && !tried.matched && <p className={styles.msg}>{t('No task of the guide fits this message. It is answered as usual.')}</p>}
            {tried && tried.matched && (
              <div className={styles.msg} role="status">
                <p className={own.line}>{t('Recipe: {task}', { task: tried.task })}</p>
                <p className={own.line}><strong>{t('Read:')}</strong> {tried.may_read.length > 0 ? tried.may_read.map((f, i) => <React.Fragment key={i}>{i > 0 && ', '}<bdi>{f}</bdi></React.Fragment>) : t('no document')}</p>
                <p className={own.line}>{t('Not touched: {count} files', { count: tried.not_touched })}</p>
                {tried.numbers.map((n, i) => (
                  <p className={own.line} key={i}><bdi>{n.label}</bdi>{': '}{n.error ? t('could not be calculated') : <bdi>{n.value}</bdi>}</p>
                ))}
              </div>
            )}
          </div>

          <h3 className={own.heading}>{t('Files of this workspace')}</h3>
          {editor('map', 'map', '', t('Map (STARK.md)'), t('What this workspace is, how it is ordered and three or four rules. Short: at most {lines} lines. It goes with every answer in this workspace.', { lines: data.limits.map_lines }), data.map, 8)}
          {editor('guide', 'guide', '', t('Guide (GUIDE.md)'), t('A table: task, what to read, what not to read, step file.'), data.guide, 6)}
          {data.steps.map((s) => editor(`step-${s.name}`, 'step', s.name, t('Step file: {name}', { name: s.file }), null, s.content, 8))}
          {editor('progress', 'progress', '', t('Progress (PROGRESS.md)'), t('What was done and decided. StarkLLM proposes a line after an answer with a recipe and adds it only after your yes.'), data.progress, 5)}
          {data.watched_notes.length > 0 && (
            <p className={styles.hint}>{t('Notes StarkLLM also reads from watched folders: {files}', { files: data.watched_notes.map((n) => `${n.folder}/${n.name}`).join(', ') })}</p>
          )}

          {data.can_edit && (
            <div className={own.box}>
              <h3 className={own.heading}>{t('Hand-over')}</h3>
              <p className={styles.hint}>{t('Export the recipes of this workspace as one file and import it in another StarkLLM.')}</p>
              {documents.length > 0 && (
                <details>
                  <summary className={own.summary}>{t('Also export these documents')}</summary>
                  <div className={own.docs}>
                    {documents.map((d) => (
                      <label className={own.check} key={d.id}>
                        <input type="checkbox" checked={chosen.includes(d.id)}
                          onChange={(e) => setChosen(e.target.checked ? [...chosen, d.id] : chosen.filter((x) => x !== d.id))} />
                        <bdi>{d.filename}</bdi>
                      </label>
                    ))}
                  </div>
                </details>
              )}
              <div className={own.row}>
                <button type="button" className="btn-secondary" onClick={exportZip}><Download size={14} /> {t('Export recipes')}</button>
                <label className={`btn-secondary ${own.upload}`}>
                  <Upload size={14} /> {t('Import a hand-over')}
                  <input type="file" accept=".zip,application/zip" className="sr-only" disabled={busy}
                    onChange={(e) => { importZip(e.target.files && e.target.files[0]); e.target.value = ''; }} />
                </label>
              </div>
              <label className={own.check}>
                <input type="checkbox" checked={withDocuments} onChange={(e) => setWithDocuments(e.target.checked)} />
                {t('Also add the documents in the file to this workspace')}
              </label>
            </div>
          )}
        </>
      )}
    </div>
  );
}
