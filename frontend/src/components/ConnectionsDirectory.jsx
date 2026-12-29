import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Search, X, CheckCircle, AlertTriangle, OctagonX, Settings as Gear } from 'lucide-react';
import styles from './ConnectionsDirectory.module.css';
import McpServers from './McpServers';
import { InstallForm, errorText } from './ConnectionsInstall';
import { t, language } from '../i18n';
import { connectionsBridge, filterEntries, formatBytes, groupsPresent, tileOf, worksHere } from '../utils/connections';
import { UI_LOCALE } from '../utils/locale';
import { mcpBridge } from '../utils/mcpBridge';
import { isolate } from '../utils/bidi';

// The Connections page of the sidebar (docs/connections.md; design: owner's decision of 29 Dec 2026): the checked list
// that comes with StarkLLM, searched on this computer (nothing is sent), every entry with where it works. Install opens
// a sheet that says who made it, what it can reach and what is downloaded; the desktop app asks once more in its own
// window and installs. Below the list: what is installed, and the stop for all connections.

const GROUP_TEXT = {
  documents: () => t('Documents'),
  mail: () => t('Mail and calendar'),
  notes: () => t('Notes'),
  office: () => t('Office'),
  automation: () => t('Automation'),
  creative: () => t('Creative'),
  more: () => t('More'),
};
// the words of the catalog's tags (connections-core.js, TAGS): only for the search
const TAG_TEXT = {
  documents: () => t('Documents'), pdf: () => t('PDF'), letters: () => t('Letters'), folders: () => t('Folders'),
  mail: () => t('Mail'), calendar: () => t('Calendar'), notes: () => t('Notes'), research: () => t('Research'),
  photos: () => t('Photos'), images: () => t('Images'), video: () => t('Video'), '3d': () => t('3D'),
  spreadsheets: () => t('Spreadsheets'), office: () => t('Office'), code: () => t('Code'), 'smart-home': () => t('Smart home'),
  automation: () => t('Automation'), screen: () => t('Screen'),
};
const tagText = (tag) => (TAG_TEXT[tag] ? TAG_TEXT[tag]() : '');
// a list in a line: the comma of Persian and Arabic there, a middle dot elsewhere
const listSep = () => (['fa', 'ar'].includes(language()) ? '\u060c ' : ' · ');
const NETWORK_TEXT = { offline: () => t('On this computer'), lan: () => t('Home network'), cloud: () => t('Internet') };
const MARK_TEXT = { yes: () => t('now'), later: () => t('later'), no: () => t('not on this system') };
const SYSTEMS = [['windows', () => t('Windows')], ['mac', () => t('Mac')], ['phone', () => t('Phone')]];

// n8n is not installed from the list: it is the user's own n8n, set up in Settings › Apps and tools › Local Tools
const N8N = {
  id: 'n8n', own: true, status: 'ready', here: true, name: 'n8n', category: 'automation', tags: ['automation'], network: 'lan', installed: [],
  publisher: 'n8n', marks: { windows: 'yes', mac: 'yes', phone: 'later' },
};

function Marks({ marks }) {
  return (
    <div className={styles.marks}>
      {SYSTEMS.map(([k, label]) => (
        <span key={k} className={styles[`mark_${marks[k] || 'later'}`]} title={`${label()}: ${(MARK_TEXT[marks[k]] || MARK_TEXT.later)()}`}>{label()}</span>
      ))}
    </div>
  );
}

function Tile({ entry }) {
  const tile = tileOf(entry.id, entry.name);
  return <div className={styles.tile} style={{ '--tile-hue': tile.hue }} aria-hidden="true">{tile.text}</div>;
}

// the button of a card: what can be done with the entry on this computer
function CardButton({ e, onOpen, onOwn }) {
  if (e.own) return <button type="button" className="btn-secondary" onClick={onOwn}><Gear size={14} /> {t('Set up')}</button>;
  if (e.here === false) return <span className={styles.notHere}>{t('Not on this computer')}</span>;
  if (e.offHere) return <span className={styles.notHere}>{t('Not on this computer yet')}</span>;
  if (e.status !== 'ready') return <span className={styles.notHere}>{t('Coming later')}</span>;
  if (e.installed.length) return <button type="button" className={styles.installed} onClick={onOpen}><CheckCircle size={13} /> {t('Installed')}</button>;
  return <button type="button" className="btn-primary" onClick={onOpen}>{t('Install')}</button>;
}

// what the sheet says about an entry, row by row (from the catalog, nothing guessed)
function sheetRows(e) {
  const folders = e.fields.some((f) => f.kind === 'folder');
  const secrets = e.fields.some((f) => f.kind === 'secret');
  const reach = [folders ? t('Only the folders you choose.') : '',
    e.network === 'offline' ? t('No internet.') : e.internet ? t('Your home network, or your own server on the internet (only with https).')
      : e.network === 'lan' ? t('Your home network, not the internet.') : t('The internet.'),
    e.blockedOnline ? t('Its tools for {services} cannot be turned on.', { services: e.blockedOnline }) : ''].filter(Boolean).join(' ');
  const runs = e.startsProgram ? t('On this computer, with the programs StarkLLM brings along')
    : e.network === 'lan' ? t('On a device in your home network') : e.network === 'cloud' ? t('At the service, over the internet') : t('In another app on this computer');
  const marks = SYSTEMS.map(([k, label]) => `${label()}: ${(MARK_TEXT[e.marks[k]] || MARK_TEXT.later)()}`).join(listSep());
  return [
    [t('Runs'), runs],
    [t('Can reach'), reach],
    [t('Accounts and keys'), secrets ? t('A key or password that you type in. StarkLLM keeps it in the key store of this computer.') : t('None')],
    [t('Download'), e.source ? t('{package} from {host}, only when installing', { package: isolate(e.package), host: e.source })
      : e.runtime === 'builtin' ? t('Nothing: it is part of StarkLLM.') : t('Nothing is downloaded.')],
    // a setup that fetches models (Docling): from where, and that it is done before it is used, not while
    e.setupSource ? [t('Models'), t('From {host}, only when installing. Then it works without the internet.', { host: e.setupSource })] : null,
    e.sizeMb ? [t('Space needed'), t('About {disk} on this computer, download about {download}', { disk: mb(e.sizeMb.disk), download: mb(e.sizeMb.download) })] : null,
    e.needsApp ? [t('Needs'), e.needsApp] : null,
    [t('Works on'), marks],
    e.source ? [t('Version'), t('Fixed for this version of StarkLLM; it changes only with an update of StarkLLM.')] : null,
    e.license ? [t('Licence'), isolate(e.license)] : null,
  ].filter(Boolean);
}

const mb = (n) => formatBytes(n * 1048576, UI_LOCALE);

function InstallSheet({ entry, offline, onDone, onClose }) {
  const box = useRef(null);
  useEffect(() => {
    const prev = document.activeElement;
    box.current?.focus();
    const key = (ev) => { if (ev.key === 'Escape') onClose(); };
    window.addEventListener('keydown', key);
    return () => { window.removeEventListener('keydown', key); if (prev && prev.focus) prev.focus(); };
  }, [onClose]);
  const e = entry;
  const builtin = e.runtime === 'builtin';
  return (
    <>
      <div className={styles.shade} onClick={onClose} aria-hidden="true" />
      <div className={styles.sheet} role="dialog" aria-modal="true" aria-labelledby="conn-sheet-title" tabIndex={-1} ref={box}>
        <div className={styles.sheetTop}>
          <Tile entry={e} />
          <h2 id="conn-sheet-title" dir="auto">{e.name}</h2>
          <button type="button" className={styles.close} onClick={onClose} aria-label={t('Close')}><X size={18} /></button>
        </div>
        <p className={styles.from}>{builtin ? t('Part of StarkLLM') : t('From {publisher} · not made by StarkLLM', { publisher: isolate(e.publisher) })}</p>
        <p className={styles.sheetDesc}>{e.description}</p>
        <dl className={styles.rows}>
          {sheetRows(e).map(([k, v]) => <div key={k} className={styles.row}><dt>{k}</dt><dd>{v}</dd></div>)}
        </dl>
        <p className={styles.note}>{t('After installing, every tool is off until you turn it on. StarkLLM asks before a tool is used. You can remove the connection at any time, together with its files and keys.')}</p>
        {e.installed.length > 0 && <p className={styles.hint}>{t('Already installed. You can add it once more, for example for another folder.')}</p>}
        {offline ? <p className={styles.warn}><AlertTriangle size={14} /> {errorText({ error: 'offline' })}</p>
          : !e.runtimeReady ? <p className={styles.warn}><AlertTriangle size={14} /> {errorText({ error: 'runtime-missing' })}</p>
            : <InstallForm entry={e} onDone={onDone} onCancel={onClose} />}
      </div>
    </>
  );
}

export default function ConnectionsDirectory({ onOpenSettings }) {
  const bridge = connectionsBridge();
  const mcp = mcpBridge();
  const [entries, setEntries] = useState([]);
  const [meta, setMeta] = useState({});
  const [query, setQuery] = useState('');
  const [group, setGroup] = useState('all');
  const [hereOnly, setHereOnly] = useState(false);
  const [open, setOpen] = useState('');
  const [notice, setNotice] = useState('');
  const [refresh, setRefresh] = useState(0);

  const load = useCallback(() => {
    if (!bridge) return;
    bridge.catalog(language()).then((r) => {
      if (r && r.entries) { setEntries(r.entries); setMeta({ secretStore: r.secretStore, offline: r.offline }); }
    }).catch(() => {});
  }, [bridge]);
  useEffect(() => { load(); }, [load, refresh]);
  const close = useCallback(() => setOpen(''), []);
  if (!bridge || !mcp) return null;

  const n8n = { ...N8N, description: t('Runs and builds workflows in the n8n you run yourself.'), publisher: t('n8n, the one you run yourself') };
  const all = [...entries, n8n];
  const chips = ['all', ...groupsPresent(all)];
  const shown = filterEntries(all, { query, group, hereOnly, tagText });
  const sheet = entries.find((e) => e.id === open);
  const installed = (r) => {
    setOpen('');
    setNotice(r.startError ? t('Installed, but it did not start yet: {message}', { message: r.startError }) : t('Installed. All its tools are switched off: turn on the ones you want below.'));
    setRefresh((n) => n + 1);
  };
  const stopAll = async () => {
    await mcp.stopAll();
    setNotice(t('All connections are stopped.'));
    setRefresh((n) => n + 1);
  };

  return (
    <div className={styles.page}>
      <section className={styles.hero}>
        <p className={styles.crumb}>{t('Connections')}</p>
        <h1>{t('Connect StarkLLM to the apps you use for letters and documents')}</h1>
        <p className={styles.sub}>{t('Each connection is a small program from another publisher. It stays off until you turn it on, and StarkLLM asks before it is used.')}</p>
        <div className={styles.search} role="search">
          <Search size={16} aria-hidden="true" />
          <input type="search" value={query} onChange={(ev) => setQuery(ev.target.value)} placeholder={t('Search connections')} aria-label={t('Search connections')} />
        </div>
      </section>

      {meta.offline && <p className={styles.warn}><AlertTriangle size={14} /> {errorText({ error: 'offline' })}</p>}
      {notice && <p className={styles.notice} role="status"><CheckCircle size={14} /> {notice}</p>}

      <div className={styles.bar}>
        <div className={styles.chips} role="group" aria-label={t('Show')}>
          {chips.map((g) => (
            <button key={g} type="button" className={`${styles.chip} ${group === g ? styles.chipOn : ''}`} aria-pressed={group === g} onClick={() => setGroup(g)}>
              {g === 'all' ? t('All') : GROUP_TEXT[g]()}
            </button>
          ))}
        </div>
        <label className={styles.here}>
          <input type="checkbox" checked={hereOnly} onChange={(ev) => setHereOnly(ev.target.checked)} /> {t('Only what works on this computer')}
        </label>
      </div>

      <div className={styles.count}>
        <h2>{t('All connections')}</h2>
        <span>{t('{count} connections, updated with each StarkLLM version', { count: all.length })}</span>
      </div>

      {shown.length === 0 && <p className={styles.empty}>{t('No connection matches your search.')}</p>}
      <div className={styles.grid}>
        {shown.map((e) => (
          <div key={e.id} className={`${styles.card} ${worksHere(e) ? '' : styles.cardOff}`}>
            <div className={styles.top}>
              <Tile entry={e} />
              <div className={styles.titles}>
                <h3 dir="auto">{e.name}</h3>
                <span className={styles.by} title={e.publisher}>{t('By {publisher}', { publisher: isolate(e.publisher) })}</span>
              </div>
            </div>
            <p className={styles.desc}>{e.description}</p>
            {e.needsApp && <p className={styles.needs} title={e.needsApp}>{t('Needs: {app}', { app: e.needsApp })}</p>}
            <div className={styles.tags}>
              <span className={`${styles.tag} ${styles[`net_${e.network}`] || ''}`}>{e.internet ? t('Home network or internet') : (NETWORK_TEXT[e.network] || NETWORK_TEXT.offline)()}</span>
              {(e.fields || []).some((f) => f.kind === 'secret') && <span className={styles.tag}>{t('Key or password needed')}</span>}
            </div>
            <div className={styles.foot}>
              <Marks marks={e.marks || {}} />
              <CardButton e={e} onOpen={() => { setOpen(e.id); setNotice(''); }} onOwn={() => onOpenSettings && onOpenSettings('mcp')} />
            </div>
          </div>
        ))}
      </div>
      <p className={styles.legend}>
        <span className={styles.mark_yes}>{t('works now')}</span>
        <span className={styles.mark_later}>{t('later')}</span>
        <span className={styles.mark_no}>{t('not on this system')}</span>
        <span>{t('Phone: through your computer, later')}</span>
      </p>

      <section className={styles.mine}>
        <h2>{t('Your connections')}</h2>
        <McpServers kinds={['catalog', 'bundle']} allowAdd={false} refreshKey={refresh} onChange={() => setRefresh((n) => n + 1)} />
        <div className={styles.mineButtons}>
          <button type="button" className={`btn-secondary ${styles.stop}`} onClick={stopAll}><OctagonX size={14} /> {t('Stop all connections')}</button>
          <button type="button" className="btn-secondary" onClick={() => onOpenSettings && onOpenSettings('connections')}><Gear size={14} /> {t('Install from a file, and the call log')}</button>
        </div>
      </section>

      {sheet && <InstallSheet entry={sheet} offline={meta.offline} onDone={installed} onClose={close} />}
    </div>
  );
}
