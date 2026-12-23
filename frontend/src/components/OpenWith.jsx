// A file opened with StarkLLM in Explorer ("Open with", docs/open-with.md): shows its name and asks what to do. Nothing
// is read or added before a click here.
//   Add and ask: the file goes to the chosen workspace like any upload, and that workspace opens.
//   Only ask:    questions about the file in this window; the file and the answers are not kept.
import React, { useEffect, useRef, useState } from 'react';
import MarkdownIt from 'markdown-it';
import { FileText } from 'lucide-react';
import DialogBox from './DialogBox';
import DocumentWarnings from './DocumentWarnings';
import styles from './OpenWith.module.css';
import { t, language } from '../i18n';
import { isolate } from '../utils/bidi';
import { cjkEmphasis } from '../utils/markdownCjk';
import { answerDirections } from '../utils/answerBidi';
import { readStream } from '../utils/sideQuestion';
import { addTo, askAbout, openWithBridge, problemText, readOpened } from '../utils/openWith';

// as in a side question: no HTML, no links, no images
const md = answerDirections(cjkEmphasis(new MarkdownIt({ html: false, linkify: false, breaks: true })));
md.disable(['link', 'image', 'autolink']);

function AskPanel({ file, model, headers, onClose }) {
  const [question, setQuestion] = useState('');
  const [turns, setTurns] = useState([]); // { question, answer, failed, whole, warnings }
  const [running, setRunning] = useState(false);
  const abortRef = useRef(null);
  const listRef = useRef(null);
  useEffect(() => () => { if (abortRef.current) abortRef.current.abort(); }, []);
  useEffect(() => { if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight; }, [turns]);

  const ask = async () => {
    const asked = question.trim();
    if (!asked || running) return;
    const before = turns.filter((x) => x.answer && !x.failed).pop();
    const change = (more) => setTurns((all) => all.map((x, i) => (i === all.length - 1 ? { ...x, ...more } : x)));
    const controller = new AbortController();
    abortRef.current = controller;
    setTurns((all) => [...all, { question: asked, answer: '' }]);
    setQuestion('');
    setRunning(true);
    try {
      const { response, whole, warnings } = await askAbout(file, { question: asked, previous: before, model, language: language(), headers, signal: controller.signal });
      change({ whole, warnings });
      const full = await readStream(response, (answer) => change({ answer }));
      if (!full.trim()) change({ failed: 'failed' });
    } catch (err) {
      if (err.name !== 'AbortError') change({ failed: err.code || 'failed' });
      else change({ stopped: true });
    } finally {
      abortRef.current = null;
      setRunning(false);
    }
  };

  return (
    <>
      <p className={styles.text}>{t('The file is not added to a workspace. It is read on this computer for each question, and neither the file nor the answers are kept.')}</p>
      <div className={styles.turns} ref={listRef} role="log" aria-label={t('Answers about this file')} tabIndex={0}>
        {turns.map((x, i) => (
          <div key={i} className={styles.turn}>
            <div className={styles.question} dir="auto">{x.question}</div>
            {x.warnings && x.warnings.length > 0 && <DocumentWarnings warnings={x.warnings} lang={language()} />}
            {x.answer && <div className={`bidi-text ${styles.answer}`} dir="auto" dangerouslySetInnerHTML={{ __html: md.render(x.answer) }} />}
            {!x.answer && !x.failed && !x.stopped && <div className={styles.note} role="status">{t('Reading the file…')}</div>}
            {x.failed && <div className={styles.problem} role="alert">{t(problemText(x.failed))}</div>}
            {x.whole === false && <div className={styles.note}>{t('This file is long: the answer uses its beginning and the parts that fit your question. To search all of it, add it to a workspace.')}</div>}
          </div>
        ))}
      </div>
      <textarea
        className={styles.input} rows={2} maxLength={2000} dir="auto" data-autofocus value={question}
        aria-label={t('Your question')} placeholder={t('Ask about this file…')}
        onChange={(e) => setQuestion(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.ctrlKey && !e.nativeEvent.isComposing) { e.preventDefault(); ask(); } }}
      />
      <div className={styles.buttons}>
        <button type="button" className="btn-secondary" onClick={onClose}>{t('Close')}</button>
        {running
          ? <button type="button" className="btn-primary" onClick={() => abortRef.current && abortRef.current.abort()}>{t('Stop')}</button>
          : <button type="button" className="btn-primary" onClick={ask} disabled={!question.trim()}>{t('Ask')}</button>}
      </div>
    </>
  );
}

// onAdded(workspace): open that workspace; headers: the sign-in of the page
export default function OpenWith({ token, workspaces, activeWorkspace, model, headers, toast, onAdded }) {
  const [files, setFiles] = useState([]);
  const [chosen, setChosen] = useState(null);   // the id of the workspace
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState('');
  const [asking, setAsking] = useState(null);   // the file, once the user chose "Only ask"
  const bridge = openWithBridge();

  useEffect(() => {
    if (!bridge) return undefined;
    const load = () => bridge.files().then((list) => setFiles(Array.isArray(list) ? list : [])).catch(() => {});
    load();
    return bridge.onFile(load);
  }, [bridge]);

  const current = files[0];
  if (!bridge || !token || !current) return null;
  const workspaceId = workspaces.some((w) => w.id === chosen) ? chosen : (activeWorkspace || workspaces[0] || {}).id;
  const name = isolate(current.name);

  const next = () => {
    bridge.dismiss(current.token).catch(() => {});
    setFiles((list) => list.slice(1));
    setAsking(null);
    setFailed('');
  };
  const withFile = async (work) => {
    setBusy(true);
    setFailed('');
    try {
      await work(await readOpened(bridge, current.token));
    } catch (err) {
      setFailed(err.code || 'failed');
    } finally {
      setBusy(false);
    }
  };
  const add = () => withFile(async (file) => {
    const workspace = workspaces.find((w) => w.id === workspaceId);
    const doc = await addTo(workspace.id, file, headers());
    next();
    onAdded(workspace);
    toast.success(doc.duplicate
      ? t('{name} is already in your documents (as {existing}); it was not added again.', { name, existing: isolate(doc.filename) })
      : t('{name} was added to {workspace}. You can ask about it as soon as it is read.', { name, workspace: isolate(workspace.name) }));
  });

  const problem = current.problem || failed;
  return (
    <div className={styles.overlay}>
      <DialogBox className={styles.box} onClose={next} closeOnEscape={!busy} labelledBy="open-with-title">
        <h2 id="open-with-title" className={styles.title}>{asking ? t('Ask about this file') : t('What should StarkLLM do with this file?')}</h2>
        <p className={styles.file}><FileText size={18} aria-hidden="true" /><strong dir="auto">{current.name}</strong></p>
        {asking ? <AskPanel key={current.token} file={asking} model={model} headers={headers()} onClose={next} /> : (
          <>
            {problem && <p className={styles.problem} role="alert">{t(problemText(problem))}</p>}
            {!current.problem && (
              <>
                <p className={styles.text}>{t('You opened this file with StarkLLM. Nothing has been added yet.')}</p>
                {workspaces.length > 0 && (
                  <label className={styles.field}>
                    <span>{t('Workspace')}</span>
                    <select value={workspaceId} onChange={(e) => setChosen(Number(e.target.value))} disabled={busy}>
                      {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
                    </select>
                  </label>
                )}
                <ul className={styles.choices}>
                  <li><strong>{t('Add and ask')}</strong>: {t('a copy goes to this workspace; you find it there again and in later answers.')}</li>
                  <li><strong>{t('Only ask')}</strong>: {t('StarkLLM answers questions about the file and does not keep it.')}</li>
                </ul>
              </>
            )}
            <div className={styles.buttons}>
              <button type="button" className="btn-secondary" onClick={next} disabled={busy} data-autofocus>{current.problem ? t('Close') : t('Cancel')}</button>
              {!current.problem && <button type="button" className="btn-secondary" onClick={() => withFile(async (file) => setAsking(file))} disabled={busy}>{t('Only ask')}</button>}
              {!current.problem && <button type="button" className="btn-primary" onClick={add} disabled={busy || !workspaceId}>{t('Add and ask')}</button>}
            </div>
          </>
        )}
      </DialogBox>
    </div>
  );
}
