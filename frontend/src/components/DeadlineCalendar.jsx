import React, { useMemo, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight, Check, RotateCcw, CalendarPlus } from 'lucide-react';
import { UI_LOCALE, day, gregorian, count } from '../utils/locale';
import { isolate } from '../utils/bidi';
import {
  byDay, calendarOf, dayMark, firstDayOfWeek, monthDays, monthGrid, moveDay, shiftMonth, weekHeader,
} from '../utils/deadlineCalendar';
import { t } from '../i18n';
import styles from './DeadlineCalendar.module.css';

// The deadlines of the letters as a month (docs/design/proactive.md, 3.1): the same entries as the list, each with
// its letter, page and line. The month is the month of the UI's calendar (Persian: Solar Hijri, weeks from Saturday),
// and every entry also shows the Gregorian date the letter wrote. Nothing here finds a date: the engine's list does.

const MARK_CLASS = { notice: 'markNotice', overdue: 'markOverdue', done: 'markDone', due: 'markDue' };
const rtl = () => typeof document !== 'undefined' && document.documentElement.dir === 'rtl';

export default function DeadlineCalendar({ deadlines, today, kindLabel, whenText, onOpen, onDone, onCalendar }) {
  const calendar = useMemo(() => calendarOf(UI_LOCALE), []);
  const firstDay = useMemo(() => firstDayOfWeek(UI_LOCALE), []);
  const [month, setMonth] = useState(() => shiftMonth(today, 0, calendar));
  const [selected, setSelected] = useState(today);
  const grid = useRef(null);

  const entries = useMemo(() => byDay(deadlines), [deadlines]);
  const weeks = useMemo(() => monthGrid(month, calendar, firstDay), [month, calendar, firstDay]);
  const inMonth = useMemo(() => new Set(monthDays(month, calendar)), [month, calendar]);
  const chosen = entries[selected] || [];
  const focusDay = inMonth.has(selected) ? selected : [...inMonth][0];  // the one day the Tab key reaches

  const choose = (iso, focus = false) => {
    setSelected(iso);
    if (!inMonth.has(iso)) setMonth(shiftMonth(iso, 0, calendar));
    if (focus) requestAnimationFrame(() => grid.current?.querySelector(`[data-day="${iso}"]`)?.focus());
  };
  const onKey = (e, iso) => {
    if (e.key === 'PageUp' || e.key === 'PageDown') {
      e.preventDefault();
      const first = shiftMonth(month, e.key === 'PageUp' ? -1 : 1, calendar);
      setMonth(first);
      choose(first, true);
      return;
    }
    const next = moveDay(iso, e.key, rtl());
    if (next) {
      e.preventDefault();
      choose(next, true);
    }
  };

  return (
    <div className={styles.wrap}>
      <div className={styles.calendar}>
        <div className={styles.head}>
          <button type="button" className={styles.nav} onClick={() => setMonth(shiftMonth(month, -1, calendar))}
            title={t('Previous month')} aria-label={t('Previous month')}>
            <ChevronLeft size={16} className={styles.flip} />
          </button>
          <h3 className={styles.title} aria-live="polite">{day(monthDays(month, calendar)[14], { month: 'long', year: 'numeric' })}</h3>
          <button type="button" className={styles.nav} onClick={() => setMonth(shiftMonth(month, 1, calendar))}
            title={t('Next month')} aria-label={t('Next month')}>
            <ChevronRight size={16} className={styles.flip} />
          </button>
          <button type="button" className="btn-secondary" onClick={() => choose(today, true)}>{t('Today')}</button>
        </div>
        <table className={styles.grid} role="grid" ref={grid}>
          <thead>
            <tr>
              {weekHeader(firstDay).map((iso) => (
                <th key={iso} scope="col" abbr={day(iso, { weekday: 'long' })}>{day(iso, { weekday: 'short' })}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {weeks.map((week) => (
              <tr key={week.find(Boolean)}>
                {week.map((iso, i) => {
                  if (!iso) return <td key={`empty-${i}`} className={styles.empty} />;
                  const list = entries[iso] || [];
                  const mark = dayMark(list);
                  const label = day(iso, { dateStyle: 'full' }) + (list.length ? ` · ${t('Deadlines')}: ${count(list.length)}` : '');
                  return (
                    <td key={iso} role="gridcell" aria-selected={iso === selected}>
                      <button type="button" data-day={iso} tabIndex={iso === focusDay ? 0 : -1} aria-label={label}
                        className={`${styles.day} ${iso === today ? styles.today : ''} ${iso === selected ? styles.selected : ''}`}
                        onClick={() => choose(iso)} onKeyDown={(e) => onKey(e, iso)}>
                        <span className={styles.number}>{day(iso, { day: 'numeric' })}</span>
                        {mark && (
                          <span className={`${styles.mark} ${styles[MARK_CLASS[mark]]}`} aria-hidden="true">
                            {list.length > 1 ? count(list.length) : ''}
                          </span>
                        )}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
        <p className={styles.legend}>
          <span><span className={`${styles.mark} ${styles.markDue}`} aria-hidden="true" /> {t('Deadline')}</span>
          <span><span className={`${styles.mark} ${styles.markNotice}`} aria-hidden="true" /> {t('Last day to give notice')}</span>
          <span><span className={`${styles.mark} ${styles.markDone}`} aria-hidden="true" /> {t('Done')}</span>
        </p>
      </div>

      <section className={styles.side} aria-live="polite" aria-label={day(selected, { dateStyle: 'full' })}>
        <h4 className={styles.sideTitle}>
          {day(selected, { dateStyle: 'full' })}
          {gregorian(selected) && <span className={styles.gregorian}> · <bdi>{gregorian(selected)}</bdi></span>}
        </h4>
        {chosen.length === 0 && <p className={styles.none}>{t('No deadlines on this day.')}</p>}
        <ul className={styles.entries}>
          {chosen.map((d) => (
            <li key={d.key} className={`${styles.entry} ${d.done ? styles.entryDone : ''}`}>
              <div className={styles.meta}>
                <strong>{kindLabel(d)}</strong>
                {!d.done && <span>{whenText(d.days)}{d.time ? ` · ${t('at {time}', { time: d.time })}` : ''}</span>}
                {d.done && <span><Check size={13} /> {d.done_by ? t('Marked done by {name}', { name: isolate(d.done_by) }) : t('Done')}</span>}
                {d.amount && <strong><bdi>{d.amount}</bdi></strong>}
              </div>
              <div className={styles.who}><bdi>{d.title || d.sender || d.filename}</bdi></div>
              <button type="button" className={styles.source} onClick={() => onOpen(d)}>
                <bdi>{d.filename}</bdi> · {t('Page {page}', { page: d.page })}{d.line ? `, ${t('line {line}', { line: d.line })}` : ''}
              </button>
              <div className={styles.actions}>
                {d.done ? (
                  <button type="button" className="btn-secondary" onClick={() => onDone(d, false)} title={t('Take back the done mark')}>
                    <RotateCcw size={14} /> {t('Not done')}
                  </button>
                ) : (
                  <>
                    <button type="button" className="btn-secondary" onClick={() => onDone(d, true)} title={t('Mark this deadline done; the letter stays in the inbox')}>
                      <Check size={14} /> {t('Done')}
                    </button>
                    <button type="button" className="btn-secondary" onClick={() => onCalendar([d.key])} title={t('Add to calendar')} aria-label={t('Add to calendar')}>
                      <CalendarPlus size={14} />
                    </button>
                  </>
                )}
              </div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
