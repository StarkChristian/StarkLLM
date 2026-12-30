import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { Lightbulb, PenLine, FileText, Check } from 'lucide-react';
import ReplyLetterModal from './ReplyLetterModal';
import HintButton from './HoverHint';
import { whenText } from './Deadlines';
import { day, gregorian } from '../utils/locale';
import { scopeQuery } from '../utils/deadlineScope';
import { hintSentence, hintOffer, hintLetter, hintOpen, hintChoice, hintDone } from '../utils/deadlineHints';
import { t } from '../i18n';
import styles from './DeadlineHints.module.css';

// the date in the UI's calendar, with the Gregorian date the letter writes next to it in a Persian UI
const dateText = (iso) => {
  const shown = day(iso, { day: 'numeric', month: 'long', year: 'numeric' });
  const letter = gregorian(iso, { day: 'numeric', month: 'long', year: 'numeric' });
  return letter ? `${shown} (${letter})` : shown;
};

// Hints before deadlines (docs/design/proactive.md, section 4): at most three cards built from the deadline list, each
// with its source and an offered next step. Nothing is written or sent by a hint: "Prepare ... letter" opens the reply
// dialog, where the user reads, edits, saves or prints the draft. On the start page (all letters) and in the deadline
// tab (the open workspace); the tab also has the switch "Show hints before deadlines".
// onShown gets the hints on the card each time they are loaded (the start page shows no reminder row for them).
export default function DeadlineHints({ token, onOpen, onShown, workspaceId = null, includeKb = false, withSwitch = false }) {
  const headers = useMemo(() => ({ Authorization: `Bearer ${token}` }), [token]);
  const scope = scopeQuery(workspaceId, includeKb);
  const [data, setData] = useState(null);
  const [replying, setReplying] = useState(null);
  const uid = useId();                 // ids of the hint sentences: every button of a card names its letter
  const listRef = useRef(null);
  const headRef = useRef(null);
  const focusAt = useRef(null);        // the place of a card that an action took away: the focus goes on from there
  const [said, setSaid] = useState(''); // what the last action did, in the status line (read out by screen readers)
  const [doneHere, setDoneHere] = useState([]); // deadlines marked done on this card: no reminder row comes back for them

  const load = async () => {
    try {
      const res = await fetch(`/api/v1/hints${scope ? `?${scope}` : ''}`, { headers });
      if (res.ok) setData(await res.json());
    } catch { /* the hints wait for the next load */ }
  };
  useEffect(() => {
    if (!token) return undefined;
    load();
    const timer = setInterval(load, 60000);
    return () => clearInterval(timer);
  }, [token, scope]);
  useEffect(() => {
    if (onShown) onShown([...(data?.hints || []), ...doneHere.map((k) => ({ deadline_key: k }))]);
  }, [data, doneHere]);

  // the focused button went with its card: the next card's first button, or the heading when no card is left
  useEffect(() => {
    if (focusAt.current === null || !data) return;
    const at = focusAt.current;
    focusAt.current = null;
    const items = listRef.current ? listRef.current.querySelectorAll(':scope > li') : [];
    const next = items.length ? items[Math.min(at, items.length - 1)].querySelector('button') : null;
    (next || headRef.current)?.focus();
  }, [data]);

  const send = async (method, path, body) => {
    await fetch(`/api/v1/hints${path}`, {
      method, headers: { ...headers, 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined,
    }).catch(() => {});
    load();
  };
  const goneAt = (h, words) => {
    setSaid(words);
    focusAt.current = Math.max(0, (data?.hints || []).findIndex((x) => x.key === h.key));
  };
  const choose = (h, state) => {
    goneAt(h, state === 'never' ? t('There are no more hints for this deadline.') : t('This hint is hidden until the date comes closer.'));
    return send('PUT', '/state', hintChoice(h, state));
  };
  const turnBackOn = () => { setSaid(t('Hints are on again.')); focusAt.current = 0; return send('POST', '/turn-back-on'); };
  const markDone = async (h) => {
    goneAt(h, t('The deadline is marked done.'));
    await fetch('/api/v1/dashboard/deadlines/done', {
      method: 'PUT', headers: { ...headers, 'Content-Type': 'application/json' }, body: JSON.stringify(hintDone(h)),
    }).catch(() => {});
    setDoneHere((keys) => [...keys, h.deadline_key]);
    load();
  };

  if (!data) return null;
  const hints = data.hints || [];
  if (!withSwitch && hints.length === 0 && !said) return null;   // after an action the heading stays for the focus

  return (
    <section className={styles.card} aria-labelledby={withSwitch ? 'hints-tab' : 'hints-home'}>
      <h2 className={styles.head} id={withSwitch ? 'hints-tab' : 'hints-home'} ref={headRef} tabIndex={-1}>
        <Lightbulb size={16} /> {t('Hints before deadlines')}
      </h2>
      {hints.length > 0 && (
        <ul className={styles.list} ref={listRef}>
          {hints.map((h) => {
            const offer = hintOffer(h.action, t);
            const about = `${uid}${h.key}`;   // the sentence names the letter and the date for every button below
            return (
              <li key={h.key} className={styles.hint}>
                <p className={styles.text} id={about}>{hintSentence(h, t, dateText(h.date), whenText(h.days))}</p>
                {offer && <p className={styles.offer}>{offer[0]}</p>}
                <p className={styles.source}>
                  <bdi>{h.source?.filename}</bdi>
                  {h.source?.page ? `, ${t('Page {page}', { page: h.source.page })}` : ''}
                  {h.source?.line ? `, ${t('line {line}', { line: h.source.line })}` : ''}
                </p>
                <div className={styles.actions}>
                  {offer && (
                    <button className={styles.primary} onClick={() => setReplying(h)} aria-describedby={about}>
                      <PenLine size={14} /> {offer[1]}
                    </button>
                  )}
                  <button className={styles.button} onClick={() => onOpen(hintOpen(h))} aria-describedby={about}>
                    <FileText size={14} /> {t('Open the letter')}
                  </button>
                  {/* what these do is shown on pointing, on Tab and on a long press, not only to a mouse (HoverHint) */}
                  <HintButton className={styles.button} onClick={() => markDone(h)} aria-describedby={about}
                    name={t('Done')} text={t('Mark this deadline done; the letter stays in the inbox')}>
                    <Check size={14} /> {t('Done')}
                  </HintButton>
                  <HintButton className={styles.button} onClick={() => choose(h, 'later')} aria-describedby={about}
                    name={t('Not now')} text={t('Hide this hint until the date comes closer')}>
                    {t('Not now')}
                  </HintButton>
                  <HintButton className={styles.button} onClick={() => choose(h, 'never')} aria-describedby={about}
                    name={t('Not for this letter')} text={t('No more hints for this deadline')}>
                    {t('Not for this letter')}
                  </HintButton>
                </div>
              </li>
            );
          })}
        </ul>
      )}
      {data.more > 0 && <p className={styles.muted}>{t('{count} more', { count: data.more })}</p>}
      {/* always there, so a screen reader hears the change; empty until the user acts */}
      <p className={styles.muted} role="status" aria-live="polite" aria-atomic="true">{said}</p>
      {withSwitch && (
        <div className={styles.footer}>
          <label className={styles.switch}>
            <input type="checkbox" checked={!!data.on} onChange={(e) => send('PUT', '/settings', { on: e.target.checked })} />
            {t('Show hints before deadlines')}
          </label>
          {data.off > 0 && (
            <span className={styles.muted}>
              <span id={`${uid}off`}>{t('Hints are off for {count} letters.', { count: data.off })}</span>{' '}
              <button className={styles.link} onClick={turnBackOn} aria-describedby={`${uid}off`}>{t('Turn them back on')}</button>
            </span>
          )}
        </div>
      )}
      {replying && (
        <ReplyLetterModal
          token={token}
          doc={hintLetter(replying)}
          initialKind={replying.action}
          onClose={() => setReplying(null)}
          onOpenSource={() => onOpen(hintOpen(replying))}
        />
      )}
    </section>
  );
}
