import React, { useEffect, useState } from 'react';
import { ShieldAlert, AlertTriangle } from 'lucide-react';
import styles from './WebTaskCard.module.css';
import { t } from '../i18n';
import { isolateUrlParts } from '../utils/bidi';
import { fromWebTask, redLines, needsTick } from '../utils/agentConfirm';
import { shown, Page, Sentence } from './pageText';

// The confirm card (docs/design/safe-agent.md, 4): the one card StarkLLM shows before a step that can send, pay, buy,
// book, publish or delete something. The headline, the red lines and the second tick come from what the code knows
// (utils/agentConfirm.js); the model's own words are at most a small quoted line. A yes is for this one step.

/** "StarkLLM wants to pay on example.org", in the words of the app, never of the page (tr: the card's language). */
export function confirmHeadline(c, tr = t) {
  if (!c) return '';
  if (c.where.kind !== 'site') return tr('StarkLLM wants to use the tool {tool}', { tool: c.label });
  const site = shown(c.where.name);
  if (!site) return '';
  // StarkLLM never pays, buys or signs in: such a card names only the site (its sentence says the rest)
  if (c.ownStep) return site;
  switch (c.verb) {
    case 'pay': return tr('StarkLLM wants to pay on {site}', { site });
    case 'buy': return tr('StarkLLM wants to buy something on {site}', { site });
    case 'book': return tr('StarkLLM wants to book something on {site}', { site });
    case 'delete': return tr('StarkLLM wants to delete something on {site}', { site });
    case 'publish': return tr('StarkLLM wants to publish something on {site}', { site });
    case 'send': return tr('StarkLLM wants to send something on {site}', { site });
    default: return tr('StarkLLM wants to change something on {site}', { site });
  }
}

function redLineText(line, c) {
  if (line === 'notInTask') return t('Your task did not ask for this.');
  if (line === 'notInPlan') return t('This step was not in the plan you saw.');
  if (line === 'pageToAI') return t('The page has text addressed to an AI assistant. It may try to steer StarkLLM.');
  return t('StarkLLM read content from {source} in this task. It may contain hidden instructions.', { source: c.readOutside });
}

/** The red lines and the model's quoted reason; also used by the tool card (ToolCallCard.jsx). */
export function ConfirmWarnings({ confirm }) {
  const lines = redLines(confirm);
  return (
    <>
      {lines.map((line) => (
        <p key={line} className={styles.warn}><AlertTriangle size={13} /> {line === 'readOutside' ? <Sentence text={redLineText(line, { readOutside: '@@' })} mark="@@" value={confirm.readOutside} /> : redLineText(line, confirm)}</p>
      ))}
      {confirm && confirm.modelSays && <p className={styles.hint}>{t('StarkLLM says:')} <q dir="auto">{shown(confirm.modelSays)}</q></p>}
    </>
  );
}

/** The card with its buttons: "Do not allow", an optional "allow for …" and the one-time yes. */
export default function AgentConfirmCard({ confirm, url, children, onAllow, onRefuse, allowText, rememberText, onRemember }) {
  // the buttons that allow something wake up a moment later: a click that was meant for something else does not allow it
  const [awake, setAwake] = useState(false);
  const [checked, setChecked] = useState(false);
  useEffect(() => { const timer = setTimeout(() => setAwake(true), 700); return () => clearTimeout(timer); }, []);
  const tick = needsTick(confirm);
  const ready = awake && (!tick || checked);
  const headline = confirmHeadline(confirm);
  return (
    <div className={`${styles.ask} ${styles.askRisky}`} role="alert">
      <ShieldAlert size={18} />
      <div className={styles.askBody}>
        {headline && <p className={styles.askSite} dir={confirm && confirm.ownStep ? 'ltr' : 'auto'}>{headline}</p>}
        {children}
        <ConfirmWarnings confirm={confirm} />
        {url && (
          <details>
            <summary>{t('Details')}</summary>
            <p className={styles.askHost} dir="ltr">{isolateUrlParts(shown(url))}</p>
          </details>
        )}
        {tick && (
          <label className={styles.hint} style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
            <input type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} /> {t('I have checked what is sent and want this.')}
          </label>
        )}
        <div className={styles.askButtons}>
          <button type="button" className={styles.secondary} onClick={onRefuse}>{t('Do not allow')}</button>
          {onRemember && !tick && <button type="button" className={styles.secondary} disabled={!ready} onClick={onRemember}>{rememberText}</button>}
          <button type="button" className={styles.primary} disabled={!ready} onClick={onAllow}>{allowText}</button>
        </div>
      </div>
    </div>
  );
}

// what the step of the web task does, in the sentences the card had before
function WebTaskWhat({ ask }) {
  const x = ask.extra || {};
  return (
    <>
      <p>{x.pay === 'ask' && (!x.how || x.how === 'enter' || x.how === 'unnamed') ? (x.how === 'enter' ? t('StarkLLM wants to type this text into a field and press Enter. This might pay, buy or sign in.')
        : x.how === 'unnamed' ? t('StarkLLM wants to click a button without a name. This click might pay, buy or sign in.')
          : <Sentence text={t('StarkLLM wants to click “{label}”. This click might pay, buy or sign in.', { label: '@@' })} mark={'@@'} value={ask.text} />)
        : x.how === 'enter' ? t('StarkLLM wants to type this text into a field and press Enter. This can send something.')
        : x.how === 'type' ? t('StarkLLM wants to type this text into a page. It may hold something StarkLLM read in your files, in a page you are signed in to or on another site.')
          : x.how === 'address' ? t('StarkLLM wants to open this address. It may hold something StarkLLM read in your files, in a page you are signed in to or on another site, or it may change something there.')
            : x.how === 'search' ? t('StarkLLM wants to search the web with these words. They may hold something StarkLLM read in your files or in a page you are signed in to.')
              : x.how === 'effect' ? <Sentence text={t('After the click on “{label}” the page wants to send something that can change, order or delete something. Nothing is sent yet.', { label: '@@' })} mark={'@@'} value={ask.text} />
                : x.how === 'unnamed' ? t('StarkLLM wants to click a button without a name in a form. This can buy, book, pay, send or delete something.')
                  : <Sentence text={t('StarkLLM wants to click “{label}”. This can buy, book, pay, send or delete something.', { label: '@@' })} mark={'@@'} value={ask.text} />}</p>
      {x.pay && <p className={styles.warn}>{t('Paying is always your own step. If this pays, buys or signs in, press “Do not allow” and do it yourself.')}</p>}
      {['enter', 'type', 'address', 'search'].includes(x.how) && <pre className={styles.command} dir="auto">{shown(x.how === 'enter' ? x.value : ask.text)}</pre>}
      {(x.how === 'enter' || x.how === 'type') && (x.how === 'enter' ? ask.text : x.label) && <p className={styles.askHost}>{t('Field:')} <Page>{x.how === 'enter' ? ask.text : x.label}</Page></p>}
      {Array.isArray(x.sends) && x.sends.length > 0 && (
        <>
          <p className={styles.askHost}>{t('The fields of the page hold:')}</p>
          <pre className={styles.command} dir="auto">{x.sends.map((f) => `${shown(f.label)}: ${f.filled ? t('(filled in by you, not shown here)') : shown(f.value)}`).join('\n')}</pre>
        </>
      )}
      {Array.isArray(x.also) && x.also.length > 0 && <p className={styles.warn}>{t('The page shows on it:')} {x.also.map((a, k) => <React.Fragment key={k}>{k > 0 && ' · '}<Page>{a}</Page></React.Fragment>)}</p>}
      <p className={styles.askHost} dir="ltr">{isolateUrlParts(shown(ask.url))}</p>
    </>
  );
}

/** The confirm card of a web task (the question "confirm" of desktop/webtask-core.js). */
export function WebTaskConfirm({ ask, onReply }) {
  const x = ask.extra || {};
  const confirm = fromWebTask(ask);
  return (
    <AgentConfirmCard
      confirm={confirm}
      onRefuse={() => onReply(ask.qid, { ok: false })}
      onAllow={() => onReply(ask.qid, { ok: true })}
      allowText={x.how ? (x.how === 'unnamed' ? t('Allow this click') : t('Allow')) : t('Allow this click')}
      onRemember={x.remember ? () => onReply(ask.qid, { ok: true, remember: true }) : null}
      rememberText={x.how === 'search' ? t('Allow searches in this task') : t('Allow for this site in this task')}
    >
      <WebTaskWhat ask={ask} />
    </AgentConfirmCard>
  );
}
