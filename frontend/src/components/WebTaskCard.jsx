import React, { useEffect, useRef, useState } from 'react';
import { Compass, Loader, CheckCircle, AlertTriangle, Square, ExternalLink, ShieldAlert, Hand, Pause, Play, FilePlus, Bookmark, TerminalSquare, Undo2, Repeat, Settings } from 'lucide-react';
import styles from './WebTaskCard.module.css';
import { t, tIn } from '../i18n';
import { webTaskStepText as stepText, webTaskEndText, isLocalBlocked } from '../utils/webTaskText';
import { webTaskBridge, modelAdviceOf, retryModelOf } from '../utils/webTask';
import { UI_LOCALE, list } from '../utils/locale';
import { weekdayName } from '../utils/schedule';
import { ruleInWords } from '../utils/scheduleWords';
import { shown } from './pageText';
import { WebTaskConfirm } from './AgentConfirmCard';
import WallMark, { WallNote } from './WallMark';

// A web task in the chat (docs/web-tasks.md): StarkLLM works in its own browser window; here the user sees each
// step, answers its questions, allows or refuses a risky click, and does a sign-in, a payment or a CAPTCHA in the
// window before pressing "Continue".

// what a step of the terminal shows when it is opened: the output of a command or the change of a file
function StepDetails({ s }) {
  const x = s.extra;
  if (!x) return null;
  if (s.action === 'command') {
    return (
      <details className={styles.output}>
        <summary>{x.timedOut ? t('Stopped after the time limit') : t('Exit code {code}', { code: String(x.code) })}</summary>
        <WallMark extra={x} />
        {x.output ? <pre>{x.output}</pre> : null}
        <WallNote note={x.note} />
      </details>
    );
  }
  if ((s.action === 'edit' || s.action === 'create') && x.diff) {
    return <details className={styles.output}><summary>{t('Show the change')}</summary><Diff text={x.diff} /></details>;
  }
  return null;
}

function Diff({ text }) {
  return (
    <pre className={styles.diff}>
      {String(text).split('\n').map((l, k) => (
        <span key={k} className={l.startsWith('+ ') ? styles.add : l.startsWith('- ') ? styles.del : undefined}>{/^@@ line \d+$/.test(l) ? `@@ ${t('line {n}', { n: l.slice(8) })}` : l}{'\n'}</span>
      ))}
    </pre>
  );
}

export { shown };

function AskBox({ ask, onReply }) {
  const [answer, setAnswer] = useState('');
  const x = ask.extra || {};
  // the yes was given here; the desktop app now asks once more in a window of its own, and the task waits for that answer
  if (ask.waiting) {
    return (
      <div className={`${styles.ask} ${styles.askHandoff}`} role="status">
        <Loader size={18} className={styles.spin} />
        <div className={styles.askBody}>
          <p>{ask.kind === 'command' ? t('Confirm the command in the StarkLLM window that just opened.') : t('Confirm the change of {file} in the StarkLLM window that just opened.', { file: ask.text })}</p>
          <p className={styles.hint}>{t('If you do not see that window, it may be behind another window: click StarkLLM in the taskbar. The task goes on after your answer there.')}</p>
        </div>
      </div>
    );
  }
  const again = ask.native ? <p className={styles.hint}>{t('After your yes here StarkLLM asks once more in a window of its own.')}</p> : null;
  if (ask.kind === 'command') {
    return (
      <div className={`${styles.ask} ${x.network || x.deletes ? styles.askRisky : styles.askHandoff}`} role="alert">
        <TerminalSquare size={18} />
        <div className={styles.askBody}>
          <p>{t('StarkLLM wants to run this command in the folder {folder}:', { folder: x.folder || '' })}</p>
          <pre className={styles.command}>{x.shown || ask.text}</pre>
          {x.shown && x.shown !== ask.text && <p className={styles.hint}>{t('Characters that cannot be seen are shown as {mark}.', { mark: '\u27e8U+\u2026\u27e9' })}</p>}
          {Array.isArray(x.parts) && x.parts.length > 1 && (
            <>
              <p>{t('This command has {count} parts:', { count: x.parts.length })}</p>
              <ol className={styles.commandParts}>{x.parts.map((p, i) => <li key={i}><code>{p}</code></li>)}</ol>
            </>
          )}
          <WallMark extra={x} />
          {x.network && <p className={styles.warn}>{t('This command uses the internet.')}</p>}
          {x.deletes && <p className={styles.warn}>{t('This command deletes or throws away something.')}</p>}
          {x.offline && <p className={styles.warn}>{t('StarkLLM is fully offline, but a program you allow can still use the internet by itself.')}</p>}
          {again}
          <div className={styles.askButtons}>
            <button type="button" className={styles.secondary} onClick={() => onReply(ask.qid, { ok: false })}>{t('Do not run')}</button>
            {x.canRemember === true && !x.deletes && (
              <button type="button" className={styles.secondary} onClick={() => onReply(ask.qid, { ok: true, remember: true })}>{t('Allow this command for the task')}</button>
            )}
            <button type="button" className={styles.primary} onClick={() => onReply(ask.qid, { ok: true })}>{t('Run once')}</button>
          </div>
        </div>
      </div>
    );
  }
  if (ask.kind === 'edit') {
    return (
      <div className={`${styles.ask} ${styles.askHandoff}`} role="alert">
        <TerminalSquare size={18} />
        <div className={styles.askBody}>
          <p>{x.created ? t('StarkLLM wants to create the file {file}:', { file: ask.text }) : t('StarkLLM wants to change the file {file}:', { file: ask.text })}</p>
          {x.diff && <Diff text={x.diff} />}
          {again}
          <div className={styles.askButtons}>
            <button type="button" className={styles.secondary} onClick={() => onReply(ask.qid, { ok: false })}>{t('Do not change')}</button>
            <button type="button" className={styles.secondary} onClick={() => onReply(ask.qid, { ok: true, remember: true })}>{t('Apply all changes in this task')}</button>
            <button type="button" className={styles.primary} onClick={() => onReply(ask.qid, { ok: true })}>{t('Apply this change')}</button>
          </div>
        </div>
      </div>
    );
  }
  if (ask.kind === 'confirm') return <WebTaskConfirm ask={ask} onReply={onReply} />;
  if (ask.kind === 'site') {
    const why = ask.siteKind === 'finance' ? t('This looks like a bank or payment site.')
      : ask.siteKind === 'health' ? t('This looks like a health site.')
        : t('This looks like a government site.');
    return (
      <div className={`${styles.ask} ${styles.askRisky}`} role="alert">
        <ShieldAlert size={18} />
        <div className={styles.askBody}>
          <p>{t('StarkLLM wants to work on {site}.', { site: shown(ask.text) })} {why} {t('Allow it?')}</p>
          <div className={styles.askButtons}>
            <button type="button" className={styles.secondary} onClick={() => onReply(ask.qid, { ok: false, remember: true })}>{t('Never on this site')}</button>
            <button type="button" className={styles.secondary} onClick={() => onReply(ask.qid, { ok: false })}>{t('Not now')}</button>
            <button type="button" className={styles.secondary} onClick={() => onReply(ask.qid, { ok: true, remember: true })}>{t('Always allow this site')}</button>
            <button type="button" className={styles.primary} onClick={() => onReply(ask.qid, { ok: true })}>{t('Allow for this task')}</button>
          </div>
        </div>
      </div>
    );
  }
  if (ask.kind === 'cookies') {
    return (
      <div className={`${styles.ask} ${styles.askHandoff}`} role="alert">
        <ShieldAlert size={18} />
        <div className={styles.askBody}>
          <p>{t('The website {site} shows a cookie banner. Do you accept cookies, or only the necessary ones?', { site: shown(ask.text) })}</p>
          <p className={styles.hint}>{t('Your choice is remembered for all websites from now on. You can change it under Settings › Privacy and permissions.')}</p>
          {!x.decline && <p className={styles.hint}>{t('This banner has no button for only the necessary cookies. If you choose that, the banner is yours to answer in the Lucy by StarkLLM window.')}</p>}
          <div className={styles.askButtons}>
            <button type="button" className={styles.secondary} onClick={() => onReply(ask.qid, { ok: true, choice: 'accept' })}>{t('Accept')}</button>
            <button type="button" className={styles.primary} onClick={() => onReply(ask.qid, { ok: true, choice: 'necessary' })}>{t('Only necessary')}</button>
          </div>
        </div>
      </div>
    );
  }
  if (ask.kind === 'handoff') {
    const captcha = ask.text === 'captcha';
    return (
      <div className={`${styles.ask} ${styles.askHandoff}`} role="alert">
        <Hand size={18} />
        <div className={styles.askBody}>
          <p>
            {captcha
              ? t('The website wants to check that a person is there. Please answer the check yourself in the Lucy by StarkLLM window, then press Continue.')
              : ask.text === 'cookies'
              ? t('The cookie banner of this website has no button that fits your choice for cookies. Please answer the banner yourself in the Lucy by StarkLLM window, then press Continue.')
              : x.how === 'agree'
              ? t('This step is for you: “{label}”. Accepting terms or giving consent is your own decision, so StarkLLM does not tick this box. If you agree, tick it yourself in the Lucy by StarkLLM window, then press Continue.', { label: shown(ask.text) })
              : t('This step is for you: “{label}”. StarkLLM never types passwords, payment details or codes. Please do it in the Lucy by StarkLLM window, then press Continue.', { label: shown(ask.text) })}
          </p>
          <div className={styles.askButtons}>
            <button type="button" className={styles.secondary} onClick={() => onReply(ask.qid, { ok: false })}>{t('Skip')}</button>
            <button type="button" className={styles.primary} onClick={() => onReply(ask.qid, { ok: true })}>{t('Continue')}</button>
          </div>
        </div>
      </div>
    );
  }
  return (
    <div className={styles.ask} role="alert">
      <Compass size={18} />
      <div className={styles.askBody}>
        <p dir="auto">{shown(ask.text)}</p>
        <p className={styles.hint}>{t('Never enter passwords, codes or card numbers here. Enter those yourself in the Lucy by StarkLLM window.')}</p>
        <form onSubmit={(e) => { e.preventDefault(); onReply(ask.qid, { ok: Boolean(answer.trim()), text: answer.trim() }); }}>
          <input className={styles.askInput} value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder={t('Your answer')} aria-label={t('Your answer')} autoFocus />
          <div className={styles.askButtons}>
            <button type="button" className={styles.secondary} onClick={() => onReply(ask.qid, { ok: false })}>{t('Skip')}</button>
            <button type="submit" className={styles.primary} disabled={!answer.trim()}>{t('Send')}</button>
          </div>
        </form>
      </div>
    </div>
  );
}

function RepeatForm({ onSchedule, task }) {
  const [open, setOpen] = useState(false);
  const [every, setEvery] = useState('day');
  const [time, setTime] = useState('08:00');
  const [weekday, setWeekday] = useState(1);
  const [state, setState] = useState('');
  const [signedIn, setSignedIn] = useState(false);
  const save = async () => {
    setState('saving');
    const rule = every === 'week' ? { every, time, weekday: Number(weekday) } : { every, time };
    const ok = await onSchedule(task, rule, signedIn);
    setState(ok ? `saved:${ruleInWords(rule)}` : 'failed');
  };
  if (state.startsWith('saved:')) {
    return <span className={styles.hint}>{t('Scheduled {when}. It only looks; results are under Settings › Privacy and permissions.', { when: state.slice(6) })}</span>;
  }
  if (!open) {
    return (
      <button type="button" className={styles.secondary} onClick={() => setOpen(true)}>
        <Repeat size={14} /> {t('Repeat this task')}
      </button>
    );
  }
  return (
    <span className={styles.repeatForm}>
      <select value={every} onChange={(e) => setEvery(e.target.value)} aria-label={t('How often')}>
        <option value="day">{t('daily')}</option>
        <option value="week">{t('weekly')}</option>
      </select>
      {every === 'week' && (
        <select value={weekday} onChange={(e) => setWeekday(e.target.value)} aria-label={t('Day')}>
          {[1, 2, 3, 4, 5, 6, 0].map((d) => <option key={d} value={d}>{weekdayName(d, UI_LOCALE)}</option>)}
        </select>
      )}
      <input type="time" value={time} onChange={(e) => setTime(e.target.value)} aria-label={t('Time')} />
      <label><input type="checkbox" checked={signedIn} onChange={(e) => setSignedIn(e.target.checked)} /> {t('May use your sign-ins of Lucy by StarkLLM')}</label>
      <button type="button" className={styles.primary} onClick={save} disabled={state === 'saving' || !/^\d{2}:\d{2}$/.test(time)}>{t('Schedule')}</button>
      {state === 'failed' && <span className={styles.error}>{t('The task could not be scheduled.')}</span>}
    </span>
  );
}

// "qwen2.5:7b" -> true; "qwen3:14b", "qwen3.8:27b" or a name without a size -> false
export function smallModel(name) {
  const m = /(\d+(?:\.\d+)?)b\b/i.exec(String(name || '').split(':').pop() || '');
  return Boolean(m && parseFloat(m[1]) < 14);
}

export default function WebTaskCard({ task, onReply, onShowWindow, onPause, onResume, onSavePage, onSaveTask, onUndo, onSchedule, onRetryWith, onOpenLocalTools }) {
  const running = task.status === 'starting' || task.status === 'running';
  const [saved, setSaved] = useState('');
  const [taskSaved, setTaskSaved] = useState('');
  const [undone, setUndone] = useState('');
  const [stepsOpen, setStepsOpen] = useState(false);
  // a new question or confirm card, or "Zum Chat" in the task window: the card's buttons in view (MSI demo film v2)
  const askEnd = useRef(null);
  const askId = task.ask ? task.ask.qid : '';
  useEffect(() => { if (askId && askEnd.current && askEnd.current.scrollIntoView) askEnd.current.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }, [askId, task.shown]);
  const files = task.files || [];
  // a web task that stopped or was not finished: the user can go on in the window, or try again with a stronger model
  // that is already on this PC (the desktop app names it; nothing is downloaded)
  const ended = (task.status === 'error' || task.status === 'stopped') && !task.folder;
  const [advice, setAdvice] = useState(null);
  useEffect(() => {
    let live = true;
    if (!ended || !onRetryWith || !task.model) return undefined;
    modelAdviceOf(webTaskBridge(), task.model).then((a) => { if (live) setAdvice(a); });
    return () => { live = false; };
  }, [ended, task.model, Boolean(onRetryWith)]);
  const retryModel = onRetryWith ? retryModelOf(task, advice) : '';
  const undo = async () => {
    setUndone('working');
    const ok = await onUndo(task.taskId);
    setUndone(ok === 'not-latest' ? 'not-latest' : ok ? 'done' : 'failed');
  };
  const saveTask = async () => {
    setTaskSaved('saving');
    const ok = await onSaveTask(task.fullTask || task.task); // a follow-up is saved with the task it follows
    setTaskSaved(ok ? 'saved' : 'failed');
  };
  const save = async () => {
    setSaved('saving');
    const ok = await onSavePage();
    setSaved(ok ? 'saved' : 'failed');
  };
  const header = running && task.paused
    ? <><Pause size={16} />{t('Web task paused: the window is yours')}</>
    : running && task.folder
    ? <><Loader size={16} className={styles.spin} />{t('Task: StarkLLM is working in the folder {folder}', { folder: task.folder })}</>
    : running
    ? <><Loader size={16} className={styles.spin} />{t('Web task: StarkLLM is working in its browser, Lucy by StarkLLM')}</>
    : task.status === 'done'
      ? <><CheckCircle size={16} />{task.folder ? t('Task done') : t('Web task done')}</>
      : task.status === 'stopped'
        ? <><Square size={16} />{task.folder ? t('Task stopped') : t('Web task stopped')}</>
        : <><AlertTriangle size={16} />{task.folder ? t('Task not finished') : t('Web task not finished')}</>;
  const webPage = /^https?:\/\//i.test(task.url || '');
  return (
    <div className={styles.card}>
      <div className={styles.header}>
        <span className={styles.title} role="status">{header}</span>
        <span className={styles.actions}>
          {running && !task.ask && onPause && !task.paused && (
            <button type="button" className={styles.link} onClick={onPause} title={t('Pause the task and use the window yourself')}>
              <Pause size={14} /> {t('Take over')}
            </button>
          )}
          {running && task.paused && onResume && (
            <button type="button" className={styles.link} onClick={onResume}>
              <Play size={14} /> {t('Hand back to StarkLLM')}
            </button>
          )}
          {onShowWindow && (webPage || (running && !task.folder)) && (
            <button type="button" className={styles.link} onClick={onShowWindow}>
              <ExternalLink size={14} /> {t('Show the window')}
            </button>
          )}
        </span>
      </div>
      {running && task.paused && (
        <p className={styles.hint}>{t('StarkLLM waits. Do what you like in its browser window, then hand it back: StarkLLM looks at the page again and goes on.')}</p>
      )}
      {task.steps.length > 0 && (
        <details className={styles.steps} open={running || stepsOpen} onToggle={(e) => { if (!running) setStepsOpen(e.currentTarget.open); }}>
          <summary>{task.steps.length === 1 ? t('1 step') : t('{count} steps', { count: task.steps.length })}</summary>
          <ol>
            {task.steps.map((s, k) => <li key={k}>{stepText(s)}<StepDetails s={s} /></li>)}
          </ol>
        </details>
      )}
      {task.ask && <AskBox key={task.ask.qid} ask={task.ask} onReply={onReply} />}
      {task.ask && <span ref={askEnd} aria-hidden="true" />}
      {task.error && <p className={styles.error} role="alert">{webTaskEndText(task, (text, values) => tIn(task.lang, text, values))}</p>}
      {task.error && onOpenLocalTools && isLocalBlocked(task.error) && (
        // it only opens the page where the user can allow a tool; nothing is allowed from the chat
        <div className={styles.saveRow}>
          <button type="button" className={styles.secondary} onClick={onOpenLocalTools}>
            <Settings size={14} /> {t('Open Settings')}
          </button>
        </div>
      )}
      {task.status === 'done' && onSavePage && webPage && (
        <div className={styles.saveRow}>
          <button type="button" className={styles.secondary} onClick={save} disabled={saved === 'saving' || saved === 'saved'}>
            <FilePlus size={14} /> {t('Save this page to the workspace')}
          </button>
          {saved === 'saved' && <span className={styles.hint} role="status">{t('Saved. You can ask about it like about your other documents.')}</span>}
          {saved === 'failed' && <span className={styles.error} role="alert">{t('The page could not be saved.')}</span>}
        </div>
      )}
      {task.status === 'done' && onSaveTask && task.task && !task.folder && (
        <div className={styles.saveRow}>
          <button type="button" className={styles.secondary} onClick={saveTask} disabled={taskSaved === 'saving' || taskSaved === 'saved'}>
            <Bookmark size={14} /> {t('Save as a reusable web task')}
          </button>
          {taskSaved === 'saved' && <span className={styles.hint}>{t('Saved under Templates. Choose it there to run the task again; parts in {{double braces}} become fields to fill in.')}</span>}
          {taskSaved === 'failed' && <span className={styles.error}>{t('The task could not be saved.')}</span>}
        </div>
      )}
      {!running && files.length > 0 && onUndo && (
        <div className={styles.saveRow}>
          <span className={styles.hint}>{files.length === 1 ? t('1 file changed: {files}', { files: files[0] }) : t('{count} files changed: {files}', { count: files.length, files: list(files) })}</span>
          <button type="button" className={styles.secondary} onClick={undo} disabled={undone === 'working' || undone === 'done'}>
            <Undo2 size={14} /> {t('Undo the file changes')}
          </button>
          {undone === 'done' && <span className={styles.hint}>{t('Undone: the files are as they were before the task. Changes made by commands, for example installed packages, are not undone.')}</span>}
          {undone === 'failed' && <span className={styles.error}>{t('The changes could not be undone. A newer task may have started.')}</span>}
          {undone === 'not-latest' && <span className={styles.error}>{t('Only the changes of the newest task can be undone.')}</span>}
        </div>
      )}
      {task.status === 'done' && onSchedule && task.task && !task.folder && (
        <div className={styles.saveRow}>
          <RepeatForm onSchedule={onSchedule} task={task.fullTask || task.task} />
        </div>
      )}
      {ended && ((onShowWindow && webPage) || retryModel) && (
        <div className={styles.saveRow}>
          {onShowWindow && webPage && (
            <button type="button" className={styles.secondary} onClick={onShowWindow}>
              <Hand size={14} /> {t('Continue yourself in the window')}
            </button>
          )}
          {retryModel && (
            <button type="button" className={styles.secondary} onClick={() => onRetryWith(task, retryModel)}>
              <Repeat size={14} /> {t('Retry with {model}', { model: retryModel })}
            </button>
          )}
        </div>
      )}
      {task.status === 'error' && smallModel(task.model) && !retryModel && (
        // measured (docs/web-tasks.md): 7B models finish few web tasks, 14B and larger finish them
        <p className={styles.hint}>{t('Web tasks work much better with a larger local model (14B or more, for example qwen3:14b).')}</p>
      )}
    </div>
  );
}
