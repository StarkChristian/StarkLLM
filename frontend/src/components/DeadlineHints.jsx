import React, { useEffect, useMemo, useState } from 'react';
import { Lightbulb, PenLine, FileText } from 'lucide-react';
import ReplyLetterModal from './ReplyLetterModal';
import { whenText } from './Deadlines';
import { day, gregorian } from '../utils/locale';
import { scopeQuery } from '../utils/deadlineScope';
import { hintSentence, hintOffer, hintLetter, hintOpen, hintChoice } from '../utils/deadlineHints';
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
export default function DeadlineHints({ token, onOpen, workspaceId = null, includeKb = false, withSwitch = false }) {
  const headers = useMemo(() => ({ Authorization: `Bearer ${token}` }), [token]);
  const scope = scopeQuery(workspaceId, includeKb);
  const [data, setData] = useState(null);
  const [replying, setReplying] = useState(null);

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

  const send = async (method, path, body) => {
    await fetch(`/api/v1/hints${path}`, {
      method, headers: { ...headers, 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined,
    }).catch(() => {});
    load();
  };
  const choose = (h, state) => send('PUT', '/state', hintChoice(h, state));

  if (!data) return null;
  const hints = data.hints || [];
  if (!withSwitch && hints.length === 0) return null;

  return (
    <section className={styles.card} aria-labelledby={withSwitch ? 'hints-tab' : 'hints-home'}>
      <div className={styles.head} id={withSwitch ? 'hints-tab' : 'hints-home'}>
        <Lightbulb size={16} /> {t('Hints before deadlines')}
      </div>
      {hints.length > 0 && (
        <ul className={styles.list}>
          {hints.map((h) => {
            const offer = hintOffer(h.action, t);
            return (
              <li key={h.key} className={styles.hint}>
                <p className={styles.text}>{hintSentence(h, t, dateText(h.date), whenText(h.days))}</p>
                {offer && <p className={styles.offer}>{offer[0]}</p>}
                <p className={styles.source}>
                  <bdi>{h.source?.filename}</bdi>
                  {h.source?.page ? `, ${t('Page {page}', { page: h.source.page })}` : ''}
                  {h.source?.line ? `, ${t('line {line}', { line: h.source.line })}` : ''}
                </p>
                <div className={styles.actions}>
                  {offer && (
                    <button className={styles.primary} onClick={() => setReplying(h)}>
                      <PenLine size={14} /> {offer[1]}
                    </button>
                  )}
                  <button className={styles.button} onClick={() => onOpen(hintOpen(h))}>
                    <FileText size={14} /> {t('Open the letter')}
                  </button>
                  <button className={styles.button} onClick={() => choose(h, 'later')} title={t('Hide this hint until the date comes closer')}>
                    {t('Not now')}
                  </button>
                  <button className={styles.button} onClick={() => choose(h, 'never')} title={t('No more hints for this deadline')}>
                    {t('Not for this letter')}
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
      {data.more > 0 && <p className={styles.muted}>{t('{count} more', { count: data.more })}</p>}
      {withSwitch && (
        <div className={styles.footer}>
          <label className={styles.switch}>
            <input type="checkbox" checked={!!data.on} onChange={(e) => send('PUT', '/settings', { on: e.target.checked })} />
            {t('Show hints before deadlines')}
          </label>
          {data.off > 0 && (
            <span className={styles.muted}>
              {t('Hints are off for {count} letters.', { count: data.off })}{' '}
              <button className={styles.link} onClick={() => send('POST', '/turn-back-on')}>{t('Turn them back on')}</button>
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
