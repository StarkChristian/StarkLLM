import React, { useEffect, useState, useCallback, useMemo } from 'react';
import { ShieldCheck, WifiOff, Download, Trash2, RefreshCw, AlertTriangle, Check, X } from 'lucide-react';
import styles from './PrivacyPanel.module.css';
import { t, locale } from '../i18n';
import { count } from '../utils/locale';
import { savedFileName } from '../utils/givenNames';
import { engineText } from '../utils/engineTexts';
import { isolateLatinNames } from '../utils/bidi';
import { readNetworkLog, clearNetworkLog, toCsv, download, lastStopped, onLevelChange } from '../utils/privacy';
import { LEVELS, BLOCKS } from '../utils/privacyLevel';
import PrivacySwitch, { usePrivacyLevel, levelName, levelHelp } from './PrivacySwitch';
import { webTaskBridge } from '../utils/webTask';
import { terminalEnabled, setTerminalEnabled } from '../utils/terminalSetting';
import ScheduledWebTasks from './ScheduledWebTasks';
import AuditLogSettings from './AuditLogSettings';
import RoutineSettings from './RoutineSettings';

// Settings > Privacy and permissions (roadmap phase 3, "provable privacy"): the privacy switch (Connected, Offline =
// fully offline, Confidential) with the table of what each level blocks, and the list of every
// outgoing connection of the app and the engine, kept on this PC. The list holds hosts, purposes and sizes, never a
// path, a search term or a file name.

// Every feature of the network layers (backend/app/core/netguard.py, desktop/netguard.js) has a name here; the i18n
// check fails when one is missing (§53: the raw key "connection_install" was shown).
function featureLabel(key) {
  switch (key) {
    case 'model_download': return t('AI model download');
    case 'ollama_cloud_model': return t('Ollama cloud model');
    case 'web_search': return t('Web search');
    case 'web_search_key': return t('Web search with your own key');
    case 'web_import': return t('Web page import');
    case 'youtube_import': return t('YouTube import');
    case 'github_import': return t('GitHub import');
    case 'market_prices': return t('Live prices widget');
    case 'cloud_llm': return t('Online AI provider');
    case 'speech_model_download': return t('Speech model download');
    case 'ocr_language_pack': return t('OCR language download');
    case 'reranker_model_download': return t('Reranker model download');
    case 'voice_download': return t('Voice download');
    case 'mail_import': return t('Letters from e-mail');
    case 'scanner': return t('Scanner');
    case 'scanner_search': return t('Search for scanners');
    case 'update_check': return t('Update check');
    case 'update_download': return t('Update download');
    case 'ollama_install': return t('Ollama installer download');
    case 'engine_download': return t('Engine download');
    case 'engine_build': return t('Engine build (packages)');
    case 'ui': return t('Request of the app window');
    case 'phone_link': return t('Paired phone (incoming)');
    case 'phone_relay': return t('Phones away from home (StarkLLM relay)');
    case 'phone_direct': return t('Phones away from home (direct)');
    case 'port_mapping': return t('Router port for phones (UPnP / NAT-PMP)');
    case 'web_task': return t('Web task (Lucy by StarkLLM)');
    case 'web_task_local': return t('Local tool (Lucy by StarkLLM)');
    case 'mcp': return t('Tool server (MCP) you added');
    case 'connection_install': return t('Connection package download');
    case 'support_request': return t('Question or suggestion to StarkLLM support');
    case 'unattributed': return t('Not through the network layer');
    default: return t('Other connection');
  }
}

// the rows of the table "What each mode blocks" (utils/privacyLevel.js, BLOCKS)
function blockLabel(id) {
  switch (id) {
    case 'on_this_pc': return t('Chat, documents, search and the AI model on this computer');
    case 'web_search_import': return t('Web search and imports from the web (pages, YouTube, GitHub)');
    case 'web_tasks': return t('Web tasks in Lucy by StarkLLM');
    case 'updates_downloads': return t('Updates and downloads (models, languages, engine)');
    case 'online_ai': return t('Online AI providers and cloud models');
    case 'mail_prices': return t('Letters from e-mail and live prices');
    case 'phone': return t('Phone link (home network and away from home)');
    case 'tool_servers': return t('Tool servers (MCP) and installing connections');
    case 'folder_tasks': return t('Tasks in a project folder (terminal)');
    case 'clipboard': return t('Copy buttons (StarkLLM writes to the clipboard)');
    default: return id;
  }
}

function outcomeLabel(o, error) {
  if (o === 'blocked' && error === 'local address') return t('Blocked (this computer or home network)');
  if (o === 'blocked' && error && error !== 'offline mode') return t('Blocked');
  if (o === 'blocked') return t('Blocked (offline)');
  if (o === 'cut') return t('Ended by the switch');
  if (o === 'error') return t('Failed');
  return t('Sent');
}

function bytes(n) {
  if (n === null || n === undefined) return '–';
  if (n < 1024) return `${count(n)} B`;
  if (n < 1024 * 1024) return `${count(Math.round(n / 102.4) / 10)} KB`;
  return `${count(Math.round(n / 1024 / 102.4) / 10)} MB`;
}

// a web task that met a blocked address of this PC offers this page (WebTaskCard.jsx): the section is scrolled into view once
function showIfAsked(el) {
  if (!el) return;
  try {
    if (sessionStorage.getItem('starkllm_privacy_focus') !== 'local-tools') return;
    sessionStorage.removeItem('starkllm_privacy_focus');
  } catch { return; }
  if (el.scrollIntoView) el.scrollIntoView({ block: 'start' });
}

export default function PrivacyPanel({ token }) {
  const level = usePrivacyLevel(token); // the privacy switch: connected, offline, confidential
  const offline = level !== 'connected';
  const [data, setData] = useState({ entries: [], localRequests: 0 });
  const [filter, setFilter] = useState('all');
  const [live, setLive] = useState(true);
  const [terminalShown, setTerminalShown] = useState(() => terminalEnabled());
  // what closing the switch just ended (downloads, updates, requests that ran)
  const [stopped, setStopped] = useState([]);
  useEffect(() => onLevelChange(() => setStopped(lastStopped())), []);

  const load = useCallback(async () => setData(await readNetworkLog(token)), [token]);

  useEffect(() => {
    load();
    if (!live) return undefined;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [load, live]);

  const rows = useMemo(() => data.entries.filter((e) => (filter === 'blocked' ? e.outcome === 'blocked' : filter === 'left' ? e.outcome !== 'blocked' : true)), [data, filter]);
  const left = data.entries.filter((e) => e.outcome !== 'blocked').length;
  const blocked = data.entries.length - left;

  const exportAs = (kind) => {
    const stamp = new Date().toISOString().slice(0, 10);
    if (kind === 'csv') download(savedFileName(t('Network log'), 'csv', stamp), toCsv(data.entries), 'text/csv;charset=utf-8');
    else download(savedFileName(t('Network log'), 'json', stamp), JSON.stringify(data.entries, null, 2), 'application/json');
  };
  // Web tasks: the StarkLLM browser window keeps its own cookies and sign-ins; this deletes them
  const [browserCleared, setBrowserCleared] = useState(false);
  // the user's site rules for web tasks ("always allow" / "never"), set from the questions in the chat
  const [siteRules, setSiteRules] = useState({});
  useEffect(() => {
    const bridge = webTaskBridge();
    if (!bridge || !bridge.sites) return;
    bridge.sites().then((r) => setSiteRules((r && r.rules) || {})).catch(() => {});
  }, []);
  // the user's stored choice for cookie banners in web tasks: 'accept', 'necessary', or '' while not decided
  const [cookieChoice, setCookieChoice] = useState('');
  useEffect(() => {
    const bridge = webTaskBridge();
    if (!bridge || !bridge.settings) return;
    bridge.settings().then((r) => { if (r && typeof r.cookies === 'string') setCookieChoice(r.cookies); }).catch(() => {});
  }, []);
  const chooseCookies = async (value) => {
    const r = await webTaskBridge().setCookies(value);
    if (r && typeof r.cookies === 'string') setCookieChoice(r.cookies);
  };
  const removeSiteRule = async (host) => {
    const r = await webTaskBridge().setSiteRule(host, null);
    if (r && r.rules) setSiteRules(r.rules);
  };
  // local tools on this PC that StarkLLM's browser may open: typed here by the user; the app itself asks once more
  const [localTools, setLocalTools] = useState([]);
  const [localText, setLocalText] = useState('');
  const [localError, setLocalError] = useState('');
  useEffect(() => {
    const bridge = webTaskBridge();
    if (!bridge || !bridge.localTools) return;
    bridge.localTools().then((r) => setLocalTools((r && r.origins) || [])).catch(() => {});
  }, []);
  const localProblem = (code) => {
    switch (code) {
      case 'invalid': return t('This is not an address like http://127.0.0.1:5678.');
      case 'not-this-pc': return t('Only addresses of this computer can be added: 127.0.0.1, [::1] or localhost. Addresses of the home network or the internet cannot.');
      case 'path': return t('Type only the address with its port, without a path or anything after it.');
      case 'own': return t('This address belongs to StarkLLM itself and cannot be added.');
      case 'too-many': return t('The list is full. Remove an entry first.');
      case 'cancelled': return '';
      default: return t('The local tool could not be added.');
    }
  };
  const addLocalTool = async (e) => {
    e.preventDefault();
    setLocalError('');
    if (!localText.trim()) return;
    const r = await webTaskBridge().addLocalTool(localText.trim()).catch(() => ({ error: 'failed' }));
    if (r && r.origins) { setLocalTools(r.origins); setLocalText(''); } else setLocalError(localProblem(r && r.error));
  };
  const removeLocalTool = async (origin) => {
    const r = await webTaskBridge().removeLocalTool(origin).catch(() => null);
    if (r && r.origins) setLocalTools(r.origins);
  };
  const clearBrowser = async () => {
    if (!window.confirm(t('Delete the cookies, sign-ins and stored pages of Lucy by StarkLLM? Your own browser is not affected.'))) return;
    const r = await webTaskBridge().clearData();
    setBrowserCleared(Boolean(r && r.ok));
  };
  const clear = async () => {
    if (!window.confirm(t('Delete the list of connections? This does not change anything else.'))) return;
    try { await clearNetworkLog(token); } catch (e) { window.alert(engineText(e.message)); }
    load();
  };

  return (
    <div className={styles.panel}>
      <div className={styles.header}>
        <ShieldCheck size={18} />
        <h2>{t('Privacy & network')}</h2>
      </div>
      <p className={styles.desc}>
        {t('StarkLLM makes no connection to the internet unless you turn on a feature that needs one. This page shows every connection the app and its engine make, and lets you cut them all.')}
      </p>

      <div className={`${styles.switchRow} ${offline ? styles.switchRowOn : ''}`}>
        <div>
          <strong>{t('Privacy mode')}</strong>
          <span className={styles.muted}>{levelHelp(level)}</span>
          {offline && <span className={styles.muted} style={{ display: 'block', marginTop: 4 }}>{t('Ollama, which runs the AI models, is a program of its own and can make connections that StarkLLM does not control. When StarkLLM starts Ollama while fully offline, it starts it in local only mode; an Ollama that runs already is left as it is.')}</span>}
        </div>
        <PrivacySwitch token={token} level={level} />
      </div>
      <p className={styles.notice} role="status" hidden={!(offline && stopped.length)}>
        {offline && stopped.length > 0 && t('Ended just now: {list}', { list: stopped.map(featureLabel).join(', ') })}
      </p>
      {offline && (
        <p className={styles.notice}><WifiOff size={14} /> {t('The first start needs internet once, to download the engine and an AI model. Do this before you turn the switch on.')}</p>
      )}

      <h3 className={styles.sub}>{t('What each mode blocks')}</h3>
      <div className={styles.tableWrap} role="region" aria-label={t('What each mode blocks')} tabIndex={0}>
        <table className={`${styles.table} ${styles.modes}`}>
          <thead>
            <tr>
              <th scope="col">{t('Feature')}</th>
              {LEVELS.map((l) => <th scope="col" key={l} className={l === level ? styles.modeNow : ''}>{levelName(l)}</th>)}
            </tr>
          </thead>
          <tbody>
            {BLOCKS.map((row) => (
              <tr key={row.id}>
                <th scope="row">{isolateLatinNames(blockLabel(row.id))}</th>
                {LEVELS.map((l) => (
                  <td key={l} className={`${row[l] ? styles.modeYes : styles.modeNo} ${l === level ? styles.modeNow : ''}`}>
                    {row[l] ? <Check size={14} aria-hidden="true" /> : <X size={14} aria-hidden="true" />} {row[l] ? t('Allowed') : t('Switched off')}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className={styles.summary}>
        {t('StarkLLM sends no usage data (telemetry) in any mode. The mode is kept after a restart and is enforced by the app and its engine, not only by this page.')}
      </p>

      {/* the browser window, its site rules, the local tools and the scheduled tasks come before the connection list:
          the list can be very long, and what the user sets must not sit below it */}
      {webTaskBridge() && (
        <>
          <h3 className={styles.sub}>{isolateLatinNames(t('Lucy by StarkLLM (browser for web tasks)'))}</h3>
          <p className={styles.summary}>
            {t('Web tasks run in a separate browser window with its own storage, never in your own browser. Sites you visited there may have stored cookies or a sign-in.')}
          </p>
          <div className={styles.toolbar}>
            <button type="button" className={styles.btn} onClick={clearBrowser}><Trash2 size={14} /> {t('Delete its cookies and sign-ins')}</button>
            {browserCleared && <span className={styles.muted}>{t('Deleted.')}</span>}
          </div>
          {webTaskBridge().settings && (
            <fieldset className={styles.choices}>
              <legend>{t('Cookie banners in web tasks')}</legend>
              <p className={styles.summary}>
                {t('The first time a web task meets a cookie banner, StarkLLM asks you once and remembers your answer for all websites. Here you can see and change it. If a banner has no button that fits your choice, StarkLLM hands it to you.')}
              </p>
              {[['accept', t('Accept')], ['necessary', t('Only necessary')], ['', t('Not decided yet (StarkLLM asks at the next cookie banner)')]].map(([value, label]) => (
                <label key={value || 'undecided'}>
                  <input type="radio" name="webtask-cookies" value={value} checked={cookieChoice === value} onChange={() => chooseCookies(value)} /> {label}
                </label>
              ))}
            </fieldset>
          )}
          <p className={styles.summary} data-setting="site-rules">
            {t('Banks, payment, health and government sites: StarkLLM asks before it works there. Adult sites are blocked. Your answers "always" and "never" are listed here.')}
          </p>
          {Object.keys(siteRules).length === 0 ? (
            <p className={styles.muted}>{t('No site rules yet.')}</p>
          ) : (
            <ul className={styles.siteRules}>
              {Object.entries(siteRules).sort(([a], [b]) => a.localeCompare(b)).map(([host, rule]) => (
                <li key={host}>
                  <code>{host}</code> <span className={styles.muted}>{rule === 'allow' ? t('always allowed') : t('never allowed')}</span>
                  <button type="button" className={styles.btn} onClick={() => removeSiteRule(host)}>{t('Remove')}</button>
                </li>
              ))}
            </ul>
          )}
          {/* the terminal of the "+" menu: off by default, it changes files on this PC (chat page F, issue #575) */}
          <h3 className={styles.sub}>{t('Terminal')}</h3>
          <label className={styles.liveLabel}>
            <input type="checkbox" checked={terminalShown} onChange={(e) => { setTerminalEnabled(e.target.checked); setTerminalShown(e.target.checked); }} />
            {t('Show the terminal in the + menu')}
          </label>
          <p className={styles.summary}>
            {t('The terminal works in one project folder you choose and asks before every change of a file and every command. Off: the terminal does not appear in the message box.')}
          </p>
          {webTaskBridge().localTools && (
            <>
              <h3 className={styles.sub} ref={showIfAsked}>{t('Local tools on this computer')}</h3>
              <p className={styles.summary}>
                {t('Lucy by StarkLLM does not open pages of this computer or your home network. Here you can allow single tools that you run on this computer yourself (for example n8n). Type the exact address: http or https, then 127.0.0.1, [::1] or localhost, and the port.')}
              </p>
              <p className={styles.summary}>
                {t('A web task works in such a tool only when your task names this address. It then works there and nowhere else, and StarkLLM asks before it runs, activates, deletes or sends something. Scheduled tasks never use local tools.')}
              </p>
              <form className={styles.toolbar} onSubmit={addLocalTool}>
                <input type="text" dir="ltr" value={localText} onChange={(e) => { setLocalText(e.target.value); setLocalError(''); }}
                  placeholder="http://127.0.0.1:5678" aria-label={t('Address of the local tool')} spellCheck={false} autoComplete="off" maxLength={80} />
                <button type="submit" className={styles.btn} disabled={!localText.trim()}>{t('Add')}</button>
              </form>
              {localError && <p className={styles.error} role="alert">{localError}</p>}
              {localTools.length === 0 ? (
                <p className={styles.muted}>{t('No local tool is allowed.')}</p>
              ) : (
                <ul className={styles.siteRules}>
                  {localTools.map((e) => (
                    <li key={e.origin}>
                      <code dir="ltr">{e.origin}</code>
                      {e.added && <span className={styles.muted}>{new Date(e.added).toLocaleDateString(locale())}</span>}
                      <button type="button" className={styles.btn} onClick={() => removeLocalTool(e.origin)}>{t('Remove')}</button>
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}
          <ScheduledWebTasks />
        </>
      )}

      <h3 className={styles.sub} data-setting="connection-log">{t('Connections')}</h3>
      <p className={styles.summary}>
        {t('{left} left this computer, {blocked} were blocked. {local} requests stayed on this computer (they are only counted).', { left, blocked, local: data.localRequests })}
      </p>
      <div className={styles.toolbar}>
        <select value={filter} onChange={(e) => setFilter(e.target.value)} aria-label={t('Show')}>
          <option value="all">{t('All')}</option>
          <option value="left">{t('Left this computer')}</option>
          <option value="blocked">{t('Blocked')}</option>
        </select>
        <label className={styles.liveLabel}>
          <input type="checkbox" checked={live} onChange={(e) => setLive(e.target.checked)} /> {t('Live')}
        </label>
        <button type="button" className={styles.btn} onClick={load}><RefreshCw size={14} /> {t('Refresh')}</button>
        <button type="button" className={styles.btn} onClick={() => exportAs('csv')}><Download size={14} /> CSV</button>
        <button type="button" className={styles.btn} onClick={() => exportAs('json')}><Download size={14} /> JSON</button>
        <button type="button" className={styles.btn} onClick={clear}><Trash2 size={14} /> {t('Clear list')}</button>
      </div>

      {rows.length === 0 ? (
        <p className={styles.empty}><ShieldCheck size={14} /> {t('No connection to the internet so far.')}</p>
      ) : (
        <div className={styles.tableWrap} role="region" aria-label={t('Connections')} tabIndex={0}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>{t('Time')}</th><th>{t('Destination')}</th><th>{t('What for')}</th><th>{t('Made by')}</th>
                <th>{t('Sent')}</th><th>{t('Received')}</th><th>{t('Result')}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((e) => (
                <tr key={e.id} className={e.outcome === 'blocked' ? styles.rowBlocked : e.outcome === 'error' ? styles.rowError : ''}>
                  <td>{new Date(e.time).toLocaleString(locale())}</td>
                  <td><code>{e.host}</code>{e.via ? <span className={styles.muted}> ({t('via the local Ollama')})</span> : null}</td>
                  <td title={e.purpose}>{isolateLatinNames(featureLabel(e.feature))}</td>
                  <td>{e.source === 'app' ? t('App') : t('Engine')}</td>
                  <td>{bytes(e.bytes_out)}</td>
                  <td>{bytes(e.bytes_in)}</td>
                  <td title={e.error || ''}>{outcomeLabel(e.outcome, e.error)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className={styles.fine}>
        <AlertTriangle size={13} /> {t('The list shows the host and the size, never the address path, a search term or a file name. It is kept on this computer only. Connections of other programs (Ollama itself, Docker, your browser) are not StarkLLM\'s: see docs/verify-privacy.md to check them with Windows tools.')}
      </p>
      <RoutineSettings token={token} />
      <AuditLogSettings token={token} />
    </div>
  );
}
