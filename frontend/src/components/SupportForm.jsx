// The support / suggestion form of the help (2.8.1): a question to the StarkLLM support team, or a suggestion to make
// the app better. The one part of the help that sends something, so:
// - the form shows exactly what will be sent (the payload, as it goes out), and nothing else is added;
// - technical details are off until the user ticks them, and are listed before they are sent;
// - nothing can be sent in the Offline and Confidential modes (the engine refuses it as well, utils/support.js);
// - the answer comes by e-mail, to the address the user types.
// It goes to the website (www.starkllm.com), which forwards it to the support mailbox; the engine records the
// connection in Settings > Privacy and permissions.
import React, { useEffect, useMemo, useState } from 'react';
import { X, Send, ShieldOff, CheckCircle2 } from 'lucide-react';
import DialogBox from './DialogBox';
import styles from './HelpSupport.module.css';
import { t, language } from '../i18n';
import { supportRequest, MAX_MESSAGE } from '../utils/help';
import { gatherDiagnostics, diagnosticsList, sendSupport } from '../utils/support';
import { levelName } from './PrivacySwitch';

function diagnosticLabel(key) {
  switch (key) {
    case 'app_version': return t('StarkLLM version');
    case 'platform': return t('Operating system');
    case 'desktop_app': return t('Desktop app or browser');
    case 'ui_language': return t('Interface language');
    case 'privacy_level': return t('Privacy mode');
    case 'model': return t('AI model');
    default: return key;
  }
}

function diagnosticValue(key, value) {
  if (key === 'desktop_app') return value ? t('Desktop app') : t('Browser');
  if (key === 'privacy_level') return levelName(value);
  return String(value);
}

function problemText(reason) {
  switch (reason) {
    case 'empty': return t('Write your message.');
    case 'short': return t('Please write a little more (at least 10 characters).');
    case 'long': return t('The message is too long (at most 4000 characters).');
    case 'email': return t('Enter the e-mail address we should answer to.');
    default: return '';
  }
}

function errorText(error) {
  switch (error) {
    case 'offline':
    case 'confidential': return t('Nothing was sent: StarkLLM is in a private mode. Switch to Connected in the top bar to send it.');
    case 'wait': return t('Please wait half a minute before you send the next message.');
    case 'busy': return t('Too many messages were sent from this connection. Please try again later.');
    case 'invalid': return t('The message could not be sent. Check the e-mail address and the text.');
    case 'unreachable': return t('The StarkLLM website could not be reached. Check the internet connection and try again.');
    default: return t('The message could not be sent. Please try again later.');
  }
}

export default function SupportForm({ token, level = 'connected', initialKind = 'question', initialMessage = '', onClose }) {
  const [kind, setKind] = useState(initialKind);
  const [message, setMessage] = useState(initialMessage);
  const [email, setEmail] = useState('');
  const [withDetails, setWithDetails] = useState(false);
  const [details, setDetails] = useState(null);
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState(null);      // { ok } or { ok: false, error }
  const blocked = level === 'offline' || level === 'confidential';

  useEffect(() => {
    if (!withDetails || details) return undefined;
    let alive = true;
    gatherDiagnostics(token, { level, language: language() }).then((d) => alive && setDetails(d)).catch(() => {});
    return () => { alive = false; };
  }, [withDetails, details, token, level]);

  const request = useMemo(() => supportRequest({
    kind, message, email, language: language(), includeDiagnostics: withDetails, diagnostics: details, level,
  }), [kind, message, email, withDetails, details, level]);
  const waitingForDetails = withDetails && !details;

  const send = async (e) => {
    e.preventDefault();
    if (!request.allowed || sending || waitingForDetails) return;
    setSending(true);
    setResult(null);
    const r = await sendSupport(token, request.payload);
    setSending(false);
    setResult(r);
  };

  const title = kind === 'suggestion' ? t('Suggest an improvement') : t('Ask support');
  return (
    <div className={styles.overlay} onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <DialogBox className={styles.box} onClose={onClose} labelledBy="support-form-title">
        <header className={styles.head}>
          <h2 id="support-form-title" className={styles.title}>{title}</h2>
          <button type="button" className={styles.iconBtn} onClick={onClose} title={t('Close')} aria-label={t('Close')}>
            <X size={18} aria-hidden="true" />
          </button>
        </header>

        {blocked ? (
          <div className={styles.blocked} role="status">
            <ShieldOff size={22} aria-hidden="true" />
            <div>
              <p className={styles.blockedLead}>{t('Sending is switched off in the {mode} mode.', { mode: levelName(level) })}</p>
              <p>{t('In this mode StarkLLM sends nothing to the internet, and that includes this form. To send a question or a suggestion, switch to Connected in the top bar first.')}</p>
            </div>
          </div>
        ) : result?.ok ? (
          <div className={styles.done} role="status">
            <CheckCircle2 size={22} aria-hidden="true" />
            <div>
              <p className={styles.blockedLead}>{kind === 'suggestion' ? t('Thank you! Your suggestion was sent.') : t('Sent. We will answer by e-mail.')}</p>
              {request.payload?.email && <p>{t('The answer goes to {email}.', { email: request.payload.email })}</p>}
              <button type="button" className="btn-secondary" onClick={onClose}>{t('Close')}</button>
            </div>
          </div>
        ) : (
          <form className={styles.form} onSubmit={send}>
            <fieldset className={styles.kinds}>
              <legend className={styles.label}>{t('What would you like to send?')}</legend>
              <label><input type="radio" name="support-kind" checked={kind === 'question'} onChange={() => setKind('question')} /> {t('A question to support')}</label>
              <label><input type="radio" name="support-kind" checked={kind === 'suggestion'} onChange={() => setKind('suggestion')} /> {t('A suggestion to improve StarkLLM')}</label>
            </fieldset>

            <label className={styles.label} htmlFor="support-message">{kind === 'suggestion' ? t('Your suggestion') : t('Your question')}</label>
            <textarea id="support-message" className={styles.textarea} rows={5} value={message} maxLength={MAX_MESSAGE}
              onChange={(e) => setMessage(e.target.value)} data-autofocus />
            <p className={styles.hint}>{t('Do not write passwords or the content of your documents here.')} {t('{n} of {max} characters', { n: message.trim().length, max: MAX_MESSAGE })}</p>

            <label className={styles.label} htmlFor="support-email">
              {kind === 'suggestion' ? t('Your e-mail address (optional, if you want an answer)') : t('Your e-mail address (for the answer)')}
            </label>
            <input id="support-email" type="email" className={styles.input} value={email} maxLength={254} autoComplete="email"
              onChange={(e) => setEmail(e.target.value)} required={kind === 'question'} dir="ltr" />

            <label className={styles.check}>
              <input type="checkbox" checked={withDetails} onChange={(e) => setWithDetails(e.target.checked)} />
              {t('Add technical details (helps us find the cause)')}
            </label>
            {withDetails && (
              <ul className={styles.details}>
                {waitingForDetails && <li>{t('Reading the technical details…')}</li>}
                {details && diagnosticsList(details).map((d) => (
                  <li key={d.key}><span>{diagnosticLabel(d.key)}</span> <bdi>{diagnosticValue(d.key, d.value)}</bdi></li>
                ))}
              </ul>
            )}

            <div className={styles.preview}>
              <p className={styles.label}>{t('Exactly this will be sent:')}</p>
              <pre className={styles.payload} dir="ltr">{JSON.stringify(request.payload, null, 2)}</pre>
              <p className={styles.hint}>
                {t('It goes to the StarkLLM website (www.starkllm.com), which forwards it to our support mailbox. Nothing else is sent: no documents, chats, files or settings.')} {t('We keep your message for 90 days and then delete it.')}
              </p>
            </div>

            {request.reason && request.reason !== 'empty' && <p className={styles.problem}>{problemText(request.reason)}</p>}
            {result && !result.ok && <p className={styles.problem} role="alert">{errorText(result.error)}</p>}

            <div className={styles.actions}>
              <button type="button" className="btn-secondary" onClick={onClose}>{t('Cancel')}</button>
              <button type="submit" className="btn-primary" disabled={!request.allowed || sending || waitingForDetails}>
                <Send size={15} aria-hidden="true" /> {sending ? t('Sending…') : t('Send')}
              </button>
            </div>
          </form>
        )}
      </DialogBox>
    </div>
  );
}
