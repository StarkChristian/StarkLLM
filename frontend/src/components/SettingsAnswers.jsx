// Settings > Answers and AI model (issue #704): the AI model, what StarkLLM knows about the user, long chats, and for
// experts the provider and the values of the model. Every value applies at once; only the form of an online AI has a
// button, so nothing is sent anywhere before the user saves it.
// Long chats (engine: services/chat_settings.py): automatic summary, the fill level that starts it, how many of the
// newest turns stay word for word, and the context size of each model.
import React, { useEffect, useRef, useState } from 'react';
import { RotateCcw } from 'lucide-react';
import styles from './SettingsParts.module.css';
import { SettingRow, Switch, Segments, Slider, Card, Experts, useSaved, nameOf } from './SettingsParts';
import { Row } from './SettingsNav';
import ModelFitBadge from './ModelFitBadge';
import HelpButton from './HelpButton';
import CloudKeyField from './CloudKeyField';
import SearchKeyRow from './SearchKeyRow';
import { useGeneration, USUAL } from '../hooks/useGeneration';
import { fitLabel, recommendationSentence, hardwareSummary } from '../utils/modelFitText';
import { LONG_MS, answerNotice, noticeBridge, noticeOn } from '../utils/answerReady';
import { deadlineBridge } from '../utils/deadlineNotice';
import { modelSettings, withContextSize } from '../utils/chatMemory';
import { cloudHostFor } from '../utils/cloud';
import { placeOf, withPlace } from '../utils/modelPlace';
import CloudMark from './CloudMark';
import { isolate } from '../utils/bidi';
import { count, list } from '../utils/locale';
import { t, language } from '../i18n';
import { personaSummary } from '../utils/answerPersona';

const USUAL_CHAT = { trigger_percent: 75, keep_turns: 3 };   // DEFAULTS in services/chat_settings.py

/** The AI model of the chat; also on the overview. */
export function ModelRow({ gen, icon, short }) {
  const { save, note } = useSaved();
  const host = cloudHostFor(gen.online.provider, gen.online.baseUrl);
  if (gen.online.provider !== 'ollama') {
    return (
      <SettingRow id="model" icon={icon} hint={host
        ? t('Not local: your questions and the document passages found for them are sent to {host}. The chat shows this while it is active.', { host })
        : t('Another AI program on this PC or in your network answers.')}>
        <bdi>{gen.online.model || gen.model}</bdi>
      </SettingRow>
    );
  }
  const advice = gen.pc?.recommendation?.text?.name ? recommendationSentence(gen.pc.recommendation, gen.pc.hardware, { name: gen.model, fit: gen.fits[gen.model], grade: gen.fits[gen.model]?.grade }) : '';
  // where the chosen model runs: said only when the engine knows it (a cloud model of Ollama gets the mark "Cloud")
  const where = gen.place === 'cloud' ? <>{t("It answers in the chat and runs on Ollama's servers, not on this PC.")}<CloudMark place="cloud" /></>
    : gen.place === 'local' ? t('It answers in the chat and runs on this PC.') : t('It answers in the chat.');
  const line = (m) => withPlace(gen.fits[m] ? `${m} \u00b7 ${fitLabel(gen.fits[m])}` : m, placeOf(m, gen.places), t('Cloud'));
  return (
    <SettingRow id="model" icon={icon} htmlFor="set-model" note={note('model')} hint={where} below={!short && (gen.missing || gen.fits[gen.model] || advice) ? (
      <>
        {gen.missing && <p className={styles.hint} role="status">{t('The AI model {wanted} is not installed. {model} is used instead, the best installed model for this PC.', { wanted: isolate(gen.missing), model: isolate(gen.model) })}</p>}
        {gen.model && <ModelFitBadge fit={gen.fits[gen.model]} />}
        {advice && <p className={styles.hint}>{advice} {t('This PC: {hardware}', { hardware: hardwareSummary(gen.pc.hardware) })}</p>}
      </>
    ) : null}>
      <select id="set-model" className={styles.select} value={gen.model} disabled={!gen.me} onChange={(e) => save('model', () => gen.chooseModel(e.target.value))}>
        {!gen.model && <option value="">{t('Default Backend Model')}</option>}
        {gen.model && !gen.models.includes(gen.model) && <option value={gen.model}>{line(gen.model)}</option>}
        {gen.models.map((m) => <option key={m} value={m}>{line(m)}</option>)}
      </select>
    </SettingRow>
  );
}

// [name, address, model] of the services offered as a start; the names are not translated
const PRESETS = [
  ['DeepSeek V3', 'https://api.deepseek.com/v1', 'deepseek-chat'], ['DeepSeek R1', 'https://api.deepseek.com/v1', 'deepseek-reasoner'],
  ['OpenRouter', 'https://openrouter.ai/api/v1', 'anthropic/claude-3.5-sonnet'], ['Groq', 'https://api.groq.com/openai/v1', 'llama-3.3-70b-versatile'],
  ['LM Studio', 'http://localhost:1234/v1', 'local-model'],
];

function ProviderRow({ token, gen, saved }) {
  const isOnline = gen.online.provider !== 'ollama';
  const [open, setOpen] = useState(isOnline);
  const [form, setForm] = useState(gen.online);
  // a new key only: a saved one is never shown (CloudKeyField.jsx); tries: the field asks again what is saved
  const [newKey, setNewKey] = useState('');
  const [keyFailed, setKeyFailed] = useState(false);
  const [tries, setTries] = useState(0);
  const host = cloudHostFor('openai_compatible', form.baseUrl);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  const choose = (value) => {
    setOpen(value === 'other');
    if (value === 'pc' && isOnline) saved.save('provider', gen.useLocal);
  };
  const submit = async () => {
    const done = await gen.useOnline(form, newKey);
    setKeyFailed(done === 'key');
    if (done !== 'key') setNewKey('');
    setTries((n) => n + 1);
    return done === true;
  };
  const field = (key, label, technical, props) => (
    <label className={styles.field}><span><b>{label}</b> <span className={styles.technical} dir="ltr">{technical}</span></span>
      <input className={styles.input} dir="ltr" value={form[key]} onChange={set(key)} autoComplete="off" spellCheck={false} {...props} /></label>
  );
  return (
    <SettingRow id="provider" note={saved.note('provider')} hint={t('Normally the AI runs on this PC. With an online AI, your questions and the passages found for them leave this PC.')} below={open ? (
      <form className={styles.form} onSubmit={(e) => { e.preventDefault(); saved.save('provider', submit); }}>
        <div className={styles.buttons} role="group" aria-label={t('Quick Presets')}>
          {PRESETS.map(([name, baseUrl, model]) => <button key={name} type="button" className={styles.button} onClick={() => setForm({ ...form, baseUrl, model })}>{name}</button>)}
        </div>
        {field('baseUrl', t('Address'), 'Base URL', { type: 'text', required: true, placeholder: 'https://api.deepseek.com/v1' })}
        <CloudKeyField token={token} address={form.baseUrl} value={newKey} onChange={setNewKey} reload={tries} failed={keyFailed} />
        {field('model', t('Model'), 'Model ID', { type: 'text', required: true, placeholder: 'deepseek-chat' })}
        {host && <p className={styles.warning}>{t('Not local: your questions and the document passages found for them are sent to {host}. The chat shows this while it is active.', { host })}</p>}
        <div className={styles.buttons}>
          <button type="submit" className="btn-primary">{isOnline ? t('Save') : t('Save and use this AI')}</button>
          {!isOnline && <span className={styles.hint}>{t('Nothing changes before you save.')}</span>}
        </div>
      </form>
    ) : null}>
      <Segments choices={[['pc', t('On this PC')], ['other', t('Online or other')]]} value={open ? 'other' : 'pc'} onChange={choose} label={nameOf('provider')} disabled={!gen.me} />
    </SettingRow>
  );
}

// the settings of long chats and the context size the engine allows for the current model
function useChatSettings(token, model) {
  const [prefs, setPrefs] = useState(null);
  const [limit, setLimit] = useState(null);
  const latest = useRef(null);   // what is on screen: a slider is saved a moment later, with the newest values of the others
  const headers = { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` };
  useEffect(() => {
    fetch('/api/v1/chat/settings', { headers }).then((r) => (r.ok ? r.json() : null)).then((d) => { if (d) { latest.current = d; setPrefs(d); } }).catch(() => {});
  }, [token]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!model) { setLimit(null); return; }
    const { provider, base_url: baseUrl } = modelSettings(window.localStorage);
    const q = new URLSearchParams({ model, provider: provider || 'ollama', ...(baseUrl ? { base_url: baseUrl } : {}) });
    fetch(`/api/v1/chat/settings/context-size?${q}`, { headers }).then((r) => (r.ok ? r.json() : null)).then(setLimit).catch(() => setLimit(null));
  }, [token, model]); // eslint-disable-line react-hooks/exhaustive-deps
  const show = (change) => { latest.current = { ...latest.current, ...change }; setPrefs(latest.current); };
  const put = async () => {
    const r = await fetch('/api/v1/chat/settings', { method: 'PUT', headers, body: JSON.stringify(latest.current) });
    return r.ok;
  };
  return { prefs, show, limit, put };
}

export default function SettingsAnswers({ token, currentModel, onModel, activeWorkspace, onOpen }) {
  const gen = useGeneration(token, currentModel, onModel);
  const chat = useChatSettings(token, gen.model);
  const [notice, setNotice] = useState(() => noticeOn());
  const [deadlineNotice, setDeadlineNotice] = useState(null); // kept by the desktop app (desktop/deadline-notice.js)
  useEffect(() => {
    let live = true;
    deadlineBridge()?.get().then((on) => { if (live && typeof on === 'boolean') setDeadlineNotice(on); }).catch(() => {});
    return () => { live = false; };
  }, []);
  const saved = useSaved();
  const { later, save, note } = saved;
  const [hasWsText, setHasWsText] = useState(null);
  useEffect(() => {
    if (!activeWorkspace) return;
    fetch(`/api/v1/workspaces/${activeWorkspace.id}/system-prompt`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => r.json()).then((d) => setHasWsText(Boolean(d.system_prompt))).catch(() => {});
  }, [token, activeWorkspace]);

  const { me } = gen;
  const { prefs, limit } = chat;
  const size = prefs?.context_sizes?.[gen.model] ?? '';
  const others = Object.entries(prefs?.context_sizes || {}).filter(([m]) => m !== gen.model);
  const value = (id, key, next) => { gen.show({ [key]: next }); later(id, () => gen.put()); };
  const chatValue = (id, change, now) => {
    chat.show(change);
    (now ? save : later)(id, chat.put);
  };
  const reset = () => save('reset-model', async () => {
    gen.show(USUAL);
    if (prefs) chat.show({ ...USUAL_CHAT, context_sizes: withContextSize(prefs.context_sizes, gen.model, null) });
    const done = await Promise.all([gen.put(), prefs ? chat.put() : true]);
    return done.every(Boolean);
  });

  // what the closed part for experts says: an online AI first, then values that are not the usual ones
  const host = cloudHostFor(gen.online.provider, gen.online.baseUrl);
  const changed = [
    me && me.temperature !== USUAL.temperature && 'temperature', me && me.top_p !== USUAL.top_p && 'top-p', me && me.max_tokens && 'max-tokens',
    prefs && prefs.trigger_percent !== USUAL_CHAT.trigger_percent && 'summary-at', prefs && prefs.keep_turns !== USUAL_CHAT.keep_turns && 'keep-turns', size && 'context-size',
  ].filter(Boolean).map(nameOf);
  const alert = host ? t('An online AI is in use: {host}', { host }) : changed.length ? t('Changed: {names}', { names: list(changed) }) : '';
  const stateOf = (filled) => (filled ? t('Filled in') : t('Empty'));

  return (
    <>
      <Card><ModelRow gen={gen} /></Card>
      <Card title={t('How StarkLLM answers you')}>
        <Row id="panel-instructions" label={t('About you and how to answer')} hint={t('Answer language, how StarkLLM calls you, and what it should know about you')} state={me && personaSummary(me, t, language())} onOpen={() => onOpen('instructions')} />
        <Row id="panel-workspace-prompt" label={nameOf('workspace-instructions')} state={hasWsText !== null && stateOf(hasWsText)} onOpen={() => onOpen('workspace-prompt')}
          hint={activeWorkspace ? t('Only for the workspace you are in: {name}', { name: isolate(activeWorkspace.name) }) : t('Only for the workspace you are in')} />
      </Card>
      {prefs && (
        <Card title={t('Long chats')} help={<HelpButton topic="chat-memory#settings" />}>
          <SettingRow id="long-chats" note={note('long-chats')} hint={t('When the conversation memory gets full, StarkLLM writes a summary of the older part for the AI.')}>
            <Switch checked={prefs.auto_summary} onChange={(on) => chatValue('long-chats', { auto_summary: on }, true)} label={nameOf('long-chats')} />
          </SettingRow>
        </Card>
      )}
      {noticeBridge() && (
        <Card>
          <SettingRow id="answer-notice" hint={t('A short notice of your computer when an answer took longer than {seconds} seconds and StarkLLM is not in front. It never shows your question or the answer.', { seconds: count(LONG_MS / 1000) })}>
            <Switch checked={notice} onChange={(on) => { answerNotice(on); setNotice(on); }} label={nameOf('answer-notice')} />
          </SettingRow>
          {deadlineNotice !== null && (
            <SettingRow id="deadline-notice" hint={t('A short notice of your computer 3 days before a deadline of your letters, and on the day. It only says that a deadline is near. You see the rest in StarkLLM.')}>
              <Switch checked={deadlineNotice} onChange={(on) => { setDeadlineNotice(on); deadlineBridge()?.set(on).catch(() => {}); }} label={nameOf('deadline-notice')} />
            </SettingRow>
          )}
        </Card>
      )}
      {me && (
        <Experts what={t('Online AI, web search with your own key, length and style of the answers, memory')} alert={alert}>
          <ProviderRow token={token} gen={gen} saved={saved} />
          <SearchKeyRow token={token} saved={saved} />
          <SettingRow id="temperature" htmlFor="set-temperature" note={note('temperature')} hint={t('Low: exact and always much the same. High: freer, with more surprises.')}>
            <Slider id="set-temperature" min={0} max={1.5} step={0.1} value={me.temperature} text={count(me.temperature)} onChange={(v) => value('temperature', 'temperature', v)} />
          </SettingRow>
          <SettingRow id="top-p" htmlFor="set-top-p" note={note('top-p')} hint={t('How many different words the AI chooses from. Low: only the most likely ones.')}>
            <Slider id="set-top-p" min={0} max={1} step={0.05} value={me.top_p} text={count(me.top_p)} onChange={(v) => value('top-p', 'top_p', v)} />
          </SettingRow>
          <SettingRow id="max-tokens" htmlFor="set-max-tokens" note={note('max-tokens')} hint={t('In tokens: 1000 tokens are about 700 words. Empty: the AI decides.')}>
            <input id="set-max-tokens" type="number" min={1} className={`${styles.input} ${styles.number}`} placeholder={t('Automatic')} value={me.max_tokens ?? ''}
              onChange={(e) => { const n = parseInt(e.target.value, 10); value('max-tokens', 'max_tokens', n > 0 ? n : null); }} />
          </SettingRow>
          {prefs && (
            <>
              <SettingRow id="summary-at" htmlFor="set-summary-at" note={note('summary-at')} hint={t('Lower: summaries come earlier and more often. Higher: the AI reads more of the chat word for word, with less room to spare.')}>
                <Slider id="set-summary-at" min={prefs.limits?.trigger_percent?.[0] ?? 50} max={prefs.limits?.trigger_percent?.[1] ?? 95} step={5} disabled={!prefs.auto_summary}
                  value={prefs.trigger_percent} text={t('{percent} % full', { percent: count(prefs.trigger_percent) })} onChange={(v) => chatValue('summary-at', { trigger_percent: v })} />
              </SettingRow>
              <SettingRow id="keep-turns" htmlFor="set-keep-turns" note={note('keep-turns')} hint={t('A turn is one question and its answer. These are never summarized or shortened.')}>
                <Slider id="set-keep-turns" min={1} max={10} step={1} value={prefs.keep_turns} text={count(prefs.keep_turns)} onChange={(v) => chatValue('keep-turns', { keep_turns: v })} />
              </SettingRow>
              {gen.model && limit && (
                <SettingRow id="context-size" htmlFor="set-context-size" note={note('context-size')}
                  hint={t('For {model}. This PC allows up to {max} tokens. Larger: the AI reads more at once, but needs more memory and answers more slowly. Empty: automatic.', { model: isolate(gen.model), max: count(limit.max) })}
                  below={others.length > 0 ? (
                    <ul className={styles.sizes} aria-label={t('Context sizes of other models')}>
                      {others.map(([m, n]) => (
                        <li key={m}><span><bdi>{m}</bdi>: {count(Number(n))}</span>
                          <button type="button" className={styles.button} onClick={() => chatValue('context-size', { context_sizes: withContextSize(prefs.context_sizes, m, null) }, true)}>{t('Remove')}</button></li>
                      ))}
                    </ul>
                  ) : null}>
                  <input id="set-context-size" type="number" min={limit.min} max={limit.max} step={1024} className={`${styles.input} ${styles.number}`} placeholder={t('Automatic')} defaultValue={size} key={`${gen.model} ${size === ''}`}
                    onBlur={(e) => { const n = parseInt(e.target.value, 10); const fit = n > 0 ? Math.min(limit.max, Math.max(limit.min, n)) : null; if ((fit || '') !== size) chatValue('context-size', { context_sizes: withContextSize(prefs.context_sizes, gen.model, fit) }, true); if (fit) e.target.value = fit; }}
                    onKeyDown={(e) => { if (e.key === 'Enter') e.target.blur(); }} />
                </SettingRow>
              )}
            </>
          )}
          <SettingRow id="reset-model" note={note('reset-model')} hint={t('The values of this part. Your AI model and an online AI stay as they are.')}>
            <button type="button" className={styles.button} onClick={reset}><RotateCcw size={15} aria-hidden="true" />{t('Reset')}</button>
          </SettingRow>
        </Experts>
      )}
    </>
  );
}
