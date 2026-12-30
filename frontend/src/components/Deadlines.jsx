import React, { useEffect, useMemo, useState, useId, useRef } from 'react';
import { CalendarClock, CalendarPlus, CalendarDays, List, Bell, BellRing, Check, RotateCcw } from 'lucide-react';
import EmptyState from './EmptyState';
import DeadlineCalendar from './DeadlineCalendar';
import IndexProblem from './IndexProblem';
import { HardScanList, NotInThisList } from './PictureNote';
import { indexUnreadable } from '../utils/indexState';
import { UI_LOCALE, count, gregorian, letterAmount } from '../utils/locale';
import { isolate } from '../utils/bidi';
import { downloadFile } from '../utils/download';
import { savedFileName } from '../utils/givenNames';
import { scopeQuery, withLookBack } from '../utils/deadlineScope';
import { withoutHinted, hintsOffKey, hintsBackOn } from '../utils/deadlineHints';
import { t, language } from '../i18n';
import styles from './Deadlines.module.css';

// Deadlines of all letters (docs/document-inbox-design.md, B5): the list with page and line, reminders and a calendar
// file. Every date was read word for word from a letter by fixed rules; reminders and the calendar file stay on this PC.
// The inbox's list follows the workspace that is open (and the knowledge base when it is switched on for the chat), as
// the chat of that workspace sees the letters (§49: test letters of another workspace were mixed in).

const KIND_LABEL = { deadline: t('Deadline'), payment: t('Payment'), appointment: t('Appointment'), objection: t('Objection deadline') };
// the last day to give notice, or to cancel or refuse a renewal, is no payment
// and a refund or credit is money the user gets
export const kindLabel = (d) => (d.notice || d.cancel ? t('Last day to give notice') : d.incoming ? t('You receive') : (KIND_LABEL[d.kind] || d.kind));
const REMINDER_CHOICES = [7, 3, 1, 0];  // days before; 0 = on the day
const VIEW_KEY = 'starkllm.deadlineView';  // List or Calendar, kept on this PC
const savedView = () => {
  try { return localStorage.getItem(VIEW_KEY) === 'calendar' ? 'calendar' : 'list'; } catch { return 'list'; }
};
const STATE_CLASS = { overdue: 'stateOverdue', today: 'stateToday', soon: 'stateSoon', upcoming: 'stateUpcoming' };

const fmtDate = (iso, opts) => new Date(`${iso}T12:00:00`).toLocaleDateString(UI_LOCALE, opts);
const dayWord = (n) => (n === 0 ? t('On the day') : n === 1 ? t('1 day before') : t('{days} days before', { days: n }));

export function whenText(days) {
  if (days < 0) return days === -1 ? t('1 day overdue') : t('{days} days overdue', { days: -days });
  if (days === 0) return t('today');
  if (days === 1) return t('tomorrow');
  return t('in {days} days', { days });
}

const icsName = (keys) => savedFileName(keys.length === 1 ? t('Deadline') : t('Deadlines'), 'ics');

async function saveCalendar(headers, keys, scope) {
  const query = new URLSearchParams(scope || '');
  keys.forEach((k) => query.append('key', k));
  query.set('lang', language());
  return downloadFile(`/api/v1/dashboard/deadlines.ics?${query}`, headers, icsName(keys));
}

function useDeadlines(token, every, scope = '') {
  const [data, setData] = useState(null);
  const [error, setError] = useState(false);
  const headers = useMemo(() => ({ Authorization: `Bearer ${token}` }), [token]);
  const load = async () => {
    try {
      const res = await fetch(`/api/v1/dashboard/deadlines${scope ? `?${scope}` : ''}`, { headers });
      if (!res.ok) throw new Error(String(res.status));
      setData(await res.json());
      setError(false);
    } catch {
      setError(true);
    }
  };
  useEffect(() => {
    if (!token) return undefined;
    load();
    const timer = setInterval(load, every);
    return () => clearInterval(timer);
  }, [token, scope]);
  return { data, error, headers, load };
}

// The list of all deadlines, in the inbox
export default function Deadlines({ token, onOpen, workspaceId = null, workspaceName = '', includeKb = false }) {
  const scope = scopeQuery(workspaceId, includeKb);
  const [view, setView] = useState(savedView);
  // the calendar also shows the last two months (past entries, not counted); the calendar file keeps `scope`
  const { data, error, headers, load } = useDeadlines(token, 20000, view === 'calendar' ? withLookBack(scope) : scope);
  const [selected, setSelected] = useState(() => new Set());
  const [failed, setFailed] = useState(false);
  const [showDone, setShowDone] = useState(false);
  const [hintsOff, setHintsOff] = useState([]);   // deadlines with "Not for this letter" (DeadlineHints)
  useEffect(() => {
    if (!token) return;
    fetch('/api/v1/hints/off', { headers }).then((r) => (r.ok ? r.json() : null))
      .then((b) => setHintsOff(b?.keys || [])).catch(() => {});
  }, [token, data]);
  const uid = useId();
  const backFocus = useRef(null);   // the row whose "Turn them back on" went away: the focus goes to its letter
  const [said, setSaid] = useState('');
  useEffect(() => {
    if (!backFocus.current) return;
    document.getElementById(backFocus.current)?.focus();
    backFocus.current = null;
  }, [hintsOff]);
  const hintsBack = async (key, rowId) => {
    backFocus.current = rowId;
    setSaid(t('Hints are on again.'));
    await fetch('/api/v1/hints/state', {
      method: 'PUT', headers: { ...headers, 'Content-Type': 'application/json' }, body: JSON.stringify(hintsBackOn(key)),
    }).catch(() => {});
    setHintsOff((keys) => keys.filter((k) => k !== key));
  };

  const showView = (next) => {
    setView(next);
    try { localStorage.setItem(VIEW_KEY, next); } catch { /* private mode: the choice lasts until the tab closes */ }
  };
  const every = data?.deadlines || [];
  const all = every.filter((d) => !d.past);
  const doneCount = all.filter((d) => d.done).length;
  const deadlines = showDone ? all : all.filter((d) => !d.done);
  const keys = new Set(deadlines.map((d) => d.key));
  const chosen = [...selected].filter((k) => keys.has(k) && !all.find((d) => d.key === k)?.done);

  const toggle = (key) => setSelected((prev) => {
    const next = new Set(prev);
    if (next.has(key)) next.delete(key); else next.add(key);
    return next;
  });

  const setReminders = async (deadline, daysBefore) => {
    await fetch('/api/v1/dashboard/deadlines/reminders', {
      method: 'PUT',
      headers: { ...headers, 'Content-Type': 'application/json' },
      body: JSON.stringify({ key: deadline.key, days_before: daysBefore }),
    });
    load();
  };
  const toggleReminder = (deadline, days) => {
    const has = deadline.reminders.includes(days);
    setReminders(deadline, has ? deadline.reminders.filter((x) => x !== days) : [...deadline.reminders, days]);
  };
  // a paid invoice is done, the letter stays in the inbox; the mark can be taken back
  const setDone = async (deadline, done) => {
    await fetch('/api/v1/dashboard/deadlines/done', {
      method: 'PUT',
      headers: { ...headers, 'Content-Type': 'application/json' },
      body: JSON.stringify({ key: deadline.key, done }),
    });
    load();
  };
  const calendar = async (list) => setFailed(!(await saveCalendar(headers, list, scope)));
  const scopeNote = workspaceId == null ? null : (includeKb
    ? t('Letters of the workspace {name} and of the knowledge base', { name: workspaceName })
    : t('Letters of the workspace {name}', { name: workspaceName }));

  if (!data) return <p className={styles.note}>{error ? t('The deadlines could not be loaded. Is StarkLLM running?') : t('Looking through your documents…')}</p>;
  if (all.length === 0 || (deadlines.length === 0 && doneCount === 0)) {
    return (
      <>
        {scopeNote && <p className={styles.note}>{scopeNote}</p>}
        <IndexProblem index={data.index} />
        <NotInThisList files={data.index?.read_by_model} />
        <HardScanList files={data.index?.hard_scan} />
        {!indexUnreadable(data.index) && <EmptyState icon={CalendarClock} title={t('No deadlines')} hint={t('When a letter names a deadline, a payment date or an appointment, it shows up here.')} />}
      </>
    );
  }
  const counts = data.counts || {};

  return (
    <div className={styles.wrap}>
      <p className="sr-only" role="status" aria-live="polite" aria-atomic="true">{said}</p>
      {scopeNote && <p className={styles.note}>{scopeNote}</p>}
      <IndexProblem index={data.index} />
      <NotInThisList files={data.index?.read_by_model} />
      <HardScanList files={data.index?.hard_scan} />
      <div className={styles.toolbar}>
        <span className={styles.summary}>
          {counts.overdue > 0 && <span className={styles.stateOverdue}>{t('{count} overdue', { count: counts.overdue })}</span>}
          {counts.today + counts.soon > 0 && <span className={styles.stateSoon}>{t('{count} due within a week', { count: counts.today + counts.soon })}</span>}
          <span>{t('{count} in total', { count: all.length - doneCount })}</span>
          {doneCount > 0 && (
            <label className={styles.showDone}>
              <input type="checkbox" checked={showDone} onChange={(e) => setShowDone(e.target.checked)} /> {t('Show done ({count})', { count: doneCount })}
            </label>
          )}
        </span>
        <span className={styles.toolbarActions}>
          <span className={styles.viewSwitch} role="group" aria-label={t('Show the deadlines as a list or as a calendar')}>
            <button type="button" className={view === 'list' ? styles.viewOn : styles.viewOff} aria-pressed={view === 'list'} onClick={() => showView('list')}>
              <List size={15} /> {t('List')}
            </button>
            <button type="button" className={view === 'calendar' ? styles.viewOn : styles.viewOff} aria-pressed={view === 'calendar'} onClick={() => showView('calendar')}>
              <CalendarDays size={15} /> {t('Calendar')}
            </button>
          </span>
          {view === 'list' && (
            <button className="btn-secondary" disabled={chosen.length === 0} onClick={() => calendar(chosen)}>
              <CalendarPlus size={15} /> {t('Add selected to calendar')}{chosen.length > 0 ? ` (${count(chosen.length)})` : ''}
            </button>
          )}
          <button className="btn-secondary" onClick={() => calendar([])} title={t('All deadlines from today on, as a calendar file for Outlook, Google or your phone')}>
            <CalendarPlus size={15} /> {t('Add all to calendar')}
          </button>
        </span>
      </div>
      {failed && <p className={styles.error} role="alert">{t('The calendar file could not be made.')}</p>}

      {view === 'calendar' ? (
        <DeadlineCalendar deadlines={every} today={data.today} kindLabel={kindLabel} whenText={whenText}
          onOpen={onOpen} onDone={setDone} onCalendar={calendar} />
      ) : (
      <ul className={styles.list}>
        {deadlines.map((d) => (
          <li key={d.key} className={`${styles.item} ${d.state === 'overdue' && !d.done ? styles.itemOverdue : ''} ${d.done ? styles.itemDone : ''}`}>
            <label className={styles.pick}>
              <input type="checkbox" disabled={d.done} checked={selected.has(d.key) && !d.done} onChange={() => toggle(d.key)} aria-label={t('Select for the calendar')} />
            </label>
            <span className={styles.dateBox} title={gregorian(d.date)}>
              <span className={styles.day}>{fmtDate(d.date, { day: 'numeric' })}</span>
              <span className={styles.month}>{fmtDate(d.date, { month: 'short', year: 'numeric' })}</span>
            </span>
            <div className={styles.body}>
              <div className={styles.meta}>
                <span className={styles[`kind_${d.kind}`]}>{kindLabel(d)}</span>
                {gregorian(d.date) && <span className={styles.gregorian}><bdi>{gregorian(d.date)}</bdi></span>}
                {d.done
                  ? <span className={styles.doneTag}><Check size={13} /> {d.done_by ? t('Marked done by {name}', { name: isolate(d.done_by) }) : t('Done')}</span>
                  : <span className={styles[STATE_CLASS[d.state]]}>{whenText(d.days)}{d.time ? ` · ${t('at {time}', { time: d.time })}` : ''}</span>}
                {d.amount && <strong><bdi>{letterAmount(d.amount)}</bdi></strong>}
                {d.reminder_active && <span className={styles.bell} title={t('Reminder is on')}><BellRing size={13} /> {t('Reminder due')}</span>}
              </div>
              <div className={styles.who} id={`${uid}${d.key}who`}><bdi>{d.title || d.sender || d.filename}</bdi></div>
              {d.notice && <div className={styles.copies}>{t('counted back from the end of the contract on {date}', { date: fmtDate(d.notice.base) })}</div>}
              {!d.done && hintsOffKey(d, hintsOff) && (
                <div className={styles.copies}>
                  <span id={`${uid}${d.key}off`}>{t('Hints for this letter are off.')}</span>
                  <button className={styles.source} onClick={() => hintsBack(hintsOffKey(d, hintsOff), `${uid}${d.key}open`)}
                    aria-describedby={`${uid}${d.key}who ${uid}${d.key}off`}>{t('Turn them back on')}</button>
                </div>
              )}
              <button className={styles.text} dir="auto" onClick={() => onOpen(d)} title={t('Show on page {page}: {text}', { page: d.page, text: isolate(d.text) })}>
                {d.text}
              </button>
              <button className={styles.source} onClick={() => onOpen(d)} id={`${uid}${d.key}open`}>
                <bdi>{d.filename}</bdi> · {t('Page {page}', { page: d.page })}{d.line ? `, ${t('line {line}', { line: d.line })}` : ''}
              </button>
              {(d.sources || []).length > 1 && (
                <div className={styles.copies}>
                  <span>{t('Same letter also in:')}</span>
                  {d.sources.slice(1).map((c) => (
                    <button key={c.key} className={styles.source} onClick={() => onOpen({ ...d, scope: c.scope, document_id: c.document_id, workspace_id: c.workspace_id, page: c.page })}>
                      <bdi>{c.filename}</bdi>
                    </button>
                  ))}
                </div>
              )}
              {!d.done && (
              <div className={styles.reminders} role="group" aria-label={t('Remind me')}>
                <Bell size={13} />
                <span className={styles.remindLabel}>{t('Remind me')}</span>
                {REMINDER_CHOICES.map((days) => (
                  <button
                    key={days}
                    className={d.reminders.includes(days) ? styles.chipOn : styles.chip}
                    aria-pressed={d.reminders.includes(days)}
                    onClick={() => toggleReminder(d, days)}
                  >
                    {dayWord(days)}
                  </button>
                ))}
              </div>
              )}
            </div>
            <span className={styles.itemActions}>
              {d.done ? (
                <button className={styles.undoBtn} onClick={() => setDone(d, false)} title={t('Take back the done mark')}>
                  <RotateCcw size={14} /> {t('Not done')}
                </button>
              ) : (
                <>
                  <button className={styles.doneBtn} onClick={() => setDone(d, true)} title={t('Mark this deadline done; the letter stays in the inbox')}>
                    <Check size={14} /> {t('Done')}
                  </button>
                  <button className={styles.calBtn} onClick={() => calendar([d.key])} title={t('Add to calendar')} aria-label={t('Add to calendar')}>
                    <CalendarPlus size={16} />
                  </button>
                </>
              )}
            </span>
          </li>
        ))}
      </ul>
      )}
      <p className={styles.hint}>{t('Found by fixed rules, word for word in your documents. Check the letter before you act on it.')}</p>
    </div>
  );
}

// Reminders that have begun, and what is overdue, on the dashboard. Shows nothing when there is nothing to do.
// hints: the hint cards on the same page; their deadlines get no second row here
export function DueReminders({ token, onOpen, onShowAll, hints = [] }) {
  const { data, headers, load } = useDeadlines(token, 60000);
  const due = (data?.deadlines || []).filter((d) => !d.done && (d.reminder_active || d.state === 'overdue'));
  const list = withoutHinted(due, hints);
  if (list.length === 0) return null;
  const markDone = async (d) => {
    await fetch('/api/v1/dashboard/deadlines/done', {
      method: 'PUT',
      headers: { ...headers, 'Content-Type': 'application/json' },
      body: JSON.stringify({ key: d.key, done: true }),
    });
    load();
  };
  const confirm = async (d) => {
    await fetch('/api/v1/dashboard/deadlines/reminders/ack', {
      method: 'POST',
      headers: { ...headers, 'Content-Type': 'application/json' },
      body: JSON.stringify({ key: d.key }),
    });
    load();
  };
  return (
    <section className={styles.reminderCard} aria-labelledby="home-reminders">
      <div className={styles.reminderHead} id="home-reminders">
        <BellRing size={16} /> {t('Deadlines to look at')}
        <button className={styles.allLink} onClick={onShowAll}>{t('All deadlines')}</button>
      </div>
      <ul className={styles.reminderList}>
        {list.slice(0, 6).map((d) => (
          <li key={d.key} className={styles.reminderRow}>
            <button className={styles.reminderMain} onClick={() => onOpen(d)}>
              <span className={styles[STATE_CLASS[d.state]]}>{whenText(d.days)}</span>
              <strong title={gregorian(d.date)}>{fmtDate(d.date, { day: 'numeric', month: 'short' })}</strong>
              <span>{kindLabel(d)}: <bdi>{d.title || d.sender || d.filename}</bdi></span>
              {d.amount && <strong><bdi>{letterAmount(d.amount)}</bdi></strong>}
            </button>
            <button className={styles.gotIt} onClick={() => markDone(d)} title={t('Mark this deadline done; the letter stays in the inbox')}>
              <Check size={14} /> {t('Done')}
            </button>
            {d.reminder_active && (
              <button className={styles.gotIt} onClick={() => confirm(d)} title={t('Hide this reminder')}>
                <Check size={14} /> {t('Got it')}
              </button>
            )}
          </li>
        ))}
      </ul>
      {list.length > 6 && <p className={styles.hint}>{t('{count} more', { count: list.length - 6 })}</p>}
    </section>
  );
}
