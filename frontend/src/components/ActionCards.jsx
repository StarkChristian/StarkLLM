// Action cards for official letters (law & services, phase 1). The backend answers {enabled: false} unless the switch
// STARKLLM_ACTION_CARDS=on is set, and then nothing is shown. Every word of a card comes from the backend in the UI
// language (backend/app/services/action_cards): the card files are reviewed data, so no text is made up here.
import React, { useCallback, useEffect, useState } from 'react';
import { Scale, ExternalLink, Copy, Check, Sparkles } from 'lucide-react';
import { language } from '../i18n';
import { UI_LOCALE, gregorian } from '../utils/locale';
import styles from './ActionCards.module.css';

const fmt = (iso) => (iso ? new Date(`${iso}T12:00:00`).toLocaleDateString(UI_LOCALE) : '');
const fill = (text, values) => String(text || '').replace(/\{(\w+)\}/g, (_, k) => (values[k] ?? ''));

// the cards of every inbox letter, loaded once per token and UI language
export function useActionCards(token) {
  const [state, setState] = useState({ enabled: false, labels: {}, byDoc: {} });
  const lang = language();
  const headers = { Authorization: `Bearer ${token}` };
  useEffect(() => {
    if (!token) return;
    let gone = false;
    fetch(`/api/v1/action-cards/inbox?lang=${encodeURIComponent(lang)}`, { headers })
      .then((r) => (r.ok ? r.json() : { enabled: false }))
      .then((body) => { if (!gone && body.enabled) setState({ enabled: true, labels: body.labels || {}, byDoc: body.cards || {} }); })
      .catch(() => {});
    return () => { gone = true; };
  }, [token, lang]); // eslint-disable-line react-hooks/exhaustive-deps

  // one letter again: with a date the user typed in, or after asking the local model
  const reload = useCallback(async (doc, params = {}, model = false) => {
    const query = new URLSearchParams({ lang, ...params }).toString();
    const url = `/api/v1/action-cards/${doc.scope}/${doc.id}${model ? '/model' : ''}?${query}`;
    const res = await fetch(url, { method: model ? 'POST' : 'GET', headers });
    if (!res.ok) return null;
    const body = await res.json();
    if (!body.enabled) return null;
    setState((s) => ({ ...s, byDoc: { ...s.byDoc, [`${doc.scope}-${doc.id}`]: body.cards || [] } }));
    return body;
  }, [token, lang]); // eslint-disable-line react-hooks/exhaustive-deps

  return { ...state, reload };
}

function DateLine({ label, iso }) {
  if (!iso) return null;
  return (
    <div className={styles.dateLine}>
      <span>{label}</span> <strong title={gregorian(iso)}>{fmt(iso)}</strong>
    </div>
  );
}

function MissingDate({ card, labels, onCount }) {
  const [values, setValues] = useState({});
  // the day the letter arrived, or the days the card asks for (card.asks: for the withdrawal card the day the goods
  // arrived and the day the contract was made); only the days filled in are sent
  const names = card.missing ? [card.missing] : (card.asks || ['received']);
  const filled = Object.fromEntries(Object.entries(values).filter(([, v]) => v));
  const hint = card.missing ? labels.missing : (labels[`${names[0]}_hint`] || labels.received_hint);
  return (
    <form className={styles.missing} onSubmit={(e) => { e.preventDefault(); if (Object.keys(filled).length) onCount(filled); }}>
      <span>{hint}</span>
      {names.map((name) => (
        <label key={name}>
          {labels[`input_${name}`]}
          <input type="date" value={values[name] || ''} onChange={(e) => setValues((v) => ({ ...v, [name]: e.target.value }))} />
        </label>
      ))}
      <button type="submit" className="btn-secondary" disabled={!Object.keys(filled).length}>{labels.count}</button>
    </form>
  );
}

function Draft({ draft, labels }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try { await navigator.clipboard.writeText(draft.text); setCopied(true); } catch { /* no clipboard */ }
  };
  return (
    <details className={styles.draft}>
      <summary>{labels.draft}</summary>
      <p className={styles.aiNote}>{draft.note}</p>
      <pre dir="ltr" lang={draft.language}>{draft.text}</pre>
      <button type="button" className="btn-secondary" onClick={copy}>
        {copied ? <Check size={14} /> : <Copy size={14} />} {copied ? labels.copied : labels.copy}
      </button>
    </details>
  );
}

const ASKS_RECEIVED = new Set(['three_days', 'fourteen_days', 'three_weeks', 'two_months']);

// a neutral note in place of a card (the letter says there is no withdrawal right): one line and where to check it
function Note({ card, labels }) {
  return (
    <section className={`${styles.card} ${styles.refer}`} aria-label={card.title}>
      <p>{card.do}</p>
      <p className={styles.why}>{card.why}</p>
      <ul className={styles.links}>
        {card.refer_to.map((r) => (
          <li key={r.name}>{labels.advice}: <a href={r.url} target="_blank" rel="noreferrer"><bdi>{r.name}</bdi> <ExternalLink size={12} /></a></li>
        ))}
        {card.sources.map((s) => (
          <li key={s.cite}>{labels.source}: <a href={s.url} target="_blank" rel="noreferrer"><bdi>{s.cite}</bdi> <ExternalLink size={12} /></a></li>
        ))}
      </ul>
    </section>
  );
}

function Card({ card, labels, onCount }) {
  if (card.mode === 'note') return <Note card={card} labels={labels} />;
  const d = card.deadline || {};
  const refer = card.mode === 'refer';
  return (
    <section className={`${styles.card} ${card.mode === 'refer' ? styles.refer : ''}`} aria-label={card.title}>
      <h4><Scale size={15} aria-hidden="true" /> {card.title}</h4>
      {card.found_by === 'model' && <p className={styles.byModel}>{labels.by_model}</p>}
      <p>{card.do}</p>
      <p className={styles.why}>{card.why}</p>
      {refer && <p className={styles.referNote}>{labels.refer}</p>}
      {/* a referral card only names the court day, it never asks the user to go to court; a card with its own name
          for the day ("last day for an objection, if you want to make one") uses it */}
      <DateLine label={labels[card.due_label] || (refer ? labels.refer_due : labels.do_by)} iso={d.due} />
      {d.past && <p className={styles.pastDue}>{labels.past_due}</p>}
      {d.today && <p className={styles.pastDue}>{labels[`${card.due_label}_today`] || (refer ? labels.refer_due_today : labels.due_today)}</p>}
      {d.due && card.deadline_text && <p className={styles.basis}>{card.deadline_text}</p>}
      {d.legal_due && <p className={styles.basis}>{fill(labels.legal_due, { date: fmt(d.legal_due) })}</p>}
      <DateLine label={labels.earliest} iso={d.earliest} />
      {d.start_from && <p className={styles.basis}>{fill(labels.start_from, { date: fmt(d.start_from) })}</p>}
      {!d.due && !card.missing && card.mode !== 'refer' && <p className={styles.basis}>{labels.no_date}</p>}
      {(card.missing || ASKS_RECEIVED.has(d.basis)) && <MissingDate card={card} labels={labels} onCount={onCount} />}
      <ul className={styles.links}>
        {card.official && (
          <li><a href={card.official.url} target="_blank" rel="noreferrer">{labels.official}: <bdi>{card.official.name}</bdi> <ExternalLink size={12} /></a></li>
        )}
        {card.refer_to.map((r) => (
          <li key={r.name}>{labels.advice}: {r.url ? <a href={r.url} target="_blank" rel="noreferrer"><bdi>{r.name}</bdi> <ExternalLink size={12} /></a> : <bdi>{r.name}</bdi>}</li>
        ))}
        {card.sources.map((s) => (
          <li key={s.cite}>{labels.source}: <a href={s.url} target="_blank" rel="noreferrer"><bdi>{s.cite}</bdi> <ExternalLink size={12} /></a> ({fill(labels.checked, { date: fmt(s.checked_on) })})</li>
        ))}
      </ul>
      {card.draft && <Draft draft={card.draft} labels={labels} />}
    </section>
  );
}

// the cards of one letter, or (for a letter without one) the offer to let the local model pick from the closed list
export default function ActionCards({ doc, hub }) {
  const [asked, setAsked] = useState(null); // null, 'busy' or 'none'
  const [inputs, setInputs] = useState({});
  if (!hub.enabled || !doc.facts?.letter || doc.suspicious) return null;
  const labels = hub.labels;
  const cards = hub.byDoc[`${doc.scope}-${doc.id}`] || [];
  const count = (values) => {
    const next = { ...inputs, ...values };
    setInputs(next);
    hub.reload(doc, next);
  };
  const askModel = async () => {
    setAsked('busy');
    const body = await hub.reload(doc, {}, true);
    setAsked(body && (body.cards || []).length ? null : 'none');
  };
  if (!cards.length) {
    return (
      <div className={styles.wrap}>
        <button type="button" className="btn-secondary" onClick={askModel} disabled={asked === 'busy'}>
          <Sparkles size={14} /> {labels.ask_model}
        </button>
        {asked === 'none' && <span className={styles.basis}> {labels.model_none}</span>}
      </div>
    );
  }
  return (
    <div className={styles.wrap}>
      <h3 className={styles.heading}>{labels.heading}</h3>
      {cards.map((c) => <Card key={c.id} card={c} labels={labels} onCount={count} />)}
      <p className={styles.disclaimer}>{labels.disclaimer}</p>
    </div>
  );
}
