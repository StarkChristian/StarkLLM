import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Smartphone, AlertTriangle, CheckCircle, Loader, Trash2, QrCode, WifiOff, Copy, Check } from 'lucide-react';
import styles from './Settings.module.css';
import { SettingRow, Switch, Experts, nameOf } from './SettingsParts';
import { t, locale } from '../i18n';
import { copyPairLink, minutesLeft } from '../utils/pairLink';
import { qrLayout } from '../utils/qrLayout';
import { isPhoneStatus, offersNetworkSettings } from '../utils/phoneStatus';
import PhonePairRequest from './PhonePairRequest';

// Settings > Phone: the StarkLLM app for Android on the home network (desktop/phonelink.js, docs/android-companion.md).
// The desktop app does everything; this page switches it on, shows the pairing QR code and lists the paired phones.

const bridge = () => (typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.phoneLink) || null;
export const hasPhoneLink = () => Boolean(bridge());

const card = { background: 'var(--bg-tertiary)', border: '1px solid var(--border-color)', borderRadius: 12, padding: 20, display: 'flex', flexDirection: 'column', gap: 12 };
const note = (ok) => ({ padding: 12, borderRadius: 8, fontSize: '0.9rem', lineHeight: 1.5, display: 'flex', gap: 8,
  background: ok ? 'rgba(34,197,94,0.1)' : 'rgba(239,68,68,0.1)', color: ok ? 'var(--success)' : 'var(--danger-text)',
  border: `1px solid ${ok ? 'rgba(34,197,94,0.25)' : 'rgba(239,68,68,0.25)'}` });

const MESSAGES = {
  offline: t('The phone link is closed while StarkLLM is fully offline (Settings > Privacy and permissions).'),
  'port-busy': t('The phone link could not start: its network ports are used by another program.'),
  certificate: t('The phone link could not create its encryption certificate.'),
  failed: t('The phone link could not start.'),
  'no-network': t('This computer is not connected to a home network (Wi-Fi or cable), so a phone cannot reach it.'),
  'public-network': t('Windows marks this network as public (as in a café), so phones cannot reach this computer here. At home, set it to “Private network” in the Windows network settings.'),
  'too-many-devices': t('Ten phones are paired already. Remove one first.'),
  'not-on': t('Turn on the phone link first.'),
  'no-account': t('StarkLLM could not tell which account is signed in here. Please try again in a moment.'),
};
const say = (code, fallback) => MESSAGES[code] || fallback || t('The phone link could not start.');

// What a paired phone may do (desktop/phonelink.js, LEVELS)
const LEVELS = [
  ['ask', t('Ask only')],
  ['work', t('Ask and send documents')],
  ['manage', t('Ask, send and manage this computer')],
];
const LEVEL_HINTS = {
  ask: t('Reads workspaces, chats, the inbox and deadlines, and asks questions. Changes nothing.'),
  work: t('Also sends photos and documents, deletes chats and marks deadlines as done.'),
  manage: t('Also starts a backup now and can switch StarkLLM fully offline. The phone asks for your fingerprint first.'),
};

// The QR code as squares (the desktop app makes it; no library and no network here). Dark on white with a quiet zone
// and a white surround, also in the dark theme, at whole pixels per square (utils/qrLayout.js), so phone cameras read it.
function QrSquares({ matrix }) {
  const n = matrix.length;
  const { side, quiet, px, surround } = qrLayout(n);
  const runs = [];
  matrix.forEach((row, y) => {
    let x = 0;
    while (x < n) {
      if (!row[x]) { x += 1; continue; }
      let end = x;
      while (end < n && row[end]) end += 1;
      runs.push(<rect key={`${y}-${x}`} x={x + quiet} y={y + quiet} width={end - x} height={1} />);
      x = end;
    }
  });
  return (
    <div style={{ background: '#fff', padding: surround, borderRadius: 12, alignSelf: 'center', maxWidth: '100%', boxSizing: 'border-box', lineHeight: 0 }}>
      <svg viewBox={`0 0 ${side} ${side}`} width={px} height={px} shapeRendering="crispEdges" role="img" aria-label={t('QR code for pairing a phone')}
           style={{ background: '#fff', display: 'block', maxWidth: '100%', height: 'auto' }}>
        <g fill="#000">{runs}</g>
      </svg>
    </div>
  );
}

export default function PhoneSettings() {
  const api = bridge();
  const [status, setStatus] = useState(null);
  const [pairing, setPairing] = useState(null);     // { qr, expiresAt, addresses, port, devicesBefore }
  const [justPaired, setJustPaired] = useState('');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [clock, setClock] = useState(Date.now());
  const [copied, setCopied] = useState('');        // '', 'yes' (the link of this pairing is on the clipboard) or 'failed'
  const [copyFlash, setCopyFlash] = useState(false);
  const [awake, setAwake] = useState(null);         // 2.11: { on, holding, onBattery } (desktop/keep-awake.js)
  const pairingRef = useRef(null);
  pairingRef.current = pairing;

  const refresh = useCallback(async () => {
    if (!api) return;
    const s = await api.status();
    if (!isPhoneStatus(s)) return;   // a status with the phone link's own problem is shown, not dropped
    setStatus(s);
    if (api.keepAwake) setAwake(await api.keepAwake());
    const p = pairingRef.current;
    if (p && s.devices.length > p.devicesBefore) {
      setJustPaired(s.devices[s.devices.length - 1].name);
      setPairing(null);
    } else if (p && !s.pairing) {
      setPairing(null);                              // expired, or closed after wrong codes
    }
  }, [api]);

  useEffect(() => {
    if (!api) return undefined;
    refresh();
    const off = api.onChange ? api.onChange(refresh) : () => {};
    const timer = setInterval(refresh, 10000);
    return () => { off(); clearInterval(timer); };
  }, [api, refresh]);

  // a new pairing, or none: the note about the copied link belongs to the pairing it was copied from
  useEffect(() => { setCopied(''); setCopyFlash(false); }, [pairing]);

  useEffect(() => {
    if (!copyFlash) return undefined;
    const timer = setTimeout(() => setCopyFlash(false), 2000);
    return () => clearTimeout(timer);
  }, [copyFlash]);

  useEffect(() => {
    if (!pairing) return undefined;
    const timer = setInterval(() => setClock(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [pairing]);

  if (!api) return null;

  const run = async (name, fn) => {
    setBusy(name); setError('');
    try { await fn(); await refresh(); } catch (e) { setError(e.message); } finally { setBusy(''); }
  };
  const check = (r) => { if (r && r.error) throw new Error(say(r.error, r.message)); return r; };

  const setAway = (on) => run('away', async () => { check(await api.setAway(on)); });
  const setKeepAwake = (on) => run('awake', async () => { check(await api.setKeepAwake(on)); });
  const setDeviceAway = (d, on) => run(`away-${d.id}`, async () => { check(await api.setDeviceAway(d.id, on)); });
  const relayText = (s) => ({
    online: t('Connected to the StarkLLM relay.'), connecting: t('Connecting to the StarkLLM relay…'),
    retrying: t('The StarkLLM relay cannot be reached right now; StarkLLM tries again.'),
    refused: t('The StarkLLM relay refused this computer.'), offline: t('Fully offline: phones away from home are off.'),
    off: t('No phone may be used away from home yet: allow it for a phone below.'),
  }[s] || '');
  // the direct way (phone-direct.js) and the port on the home router (port-map.js), docs/phone-away.md
  const setDirect = (on) => run('direct', async () => { check(await api.setDirect(on)); });
  const setPortMap = (on) => run('portmap', async () => { check(await api.setPortMap(on)); });
  const portMapText = (s) => ({
    mapping: t('Asking the router for a port…'),
    mapped: t('The router forwards a port to StarkLLM. Only your paired phones get past it; everything else is closed without an answer.'),
    unavailable: t('The router did not open a port: UPnP and NAT-PMP are not available or turned off there. Phones use IPv6, UDP through the routers or the relay.'),
    'double-nat': t('The router has no public address of its own (provider NAT): a port on it would not help. Phones use IPv6, UDP through the routers or the relay.'),
    offline: t('Fully offline: phones away from home are off.'),
  }[s] || '');
  const direct = status && status.direct;

  const toggle = () => run('enable', async () => {
    const s = await api.setEnabled(!(status && status.enabled));
    if (!isPhoneStatus(s)) check(s);
    if (!s.enabled) setPairing(null);
    setJustPaired('');
  });
  const pair = () => run('pair', async () => {
    setJustPaired('');
    const p = check(await api.startPairing(localStorage.getItem('token') || ''));
    setPairing({ ...p, devicesBefore: status ? status.devices.length : 0 });
  });
  // "Copy link": only on this click, the same link as the QR code (single use, same expiry); never logged
  const copyLink = async () => {
    const ok = await copyPairLink(typeof navigator !== 'undefined' ? navigator.clipboard : null, pairing && pairing.uri);
    setCopied(ok ? 'yes' : 'failed');
    setCopyFlash(ok);
  };
  const cancel = () => run('cancel', async () => { await api.cancelPairing(); setPairing(null); });
  const remove = (d) => {
    if (!window.confirm(t('Remove "{name}"? The phone can no longer reach StarkLLM until you pair it again.', { name: d.name }))) return;
    run(`remove-${d.id}`, async () => { check(await api.removeDevice(d.id)); });
  };

  const setLevel = (d, level) => run(`level-${d.id}`, async () => { check(await api.setLevel(d.id, level)); });

  const when = (iso) => (iso ? new Date(iso).toLocaleString(locale()) : '');
  const left = pairing ? Math.max(0, Math.round((pairing.expiresAt - clock) / 1000)) : 0;
  const minutes = pairing ? minutesLeft(pairing.expiresAt, clock) : 0;
  const on = Boolean(status && status.enabled);

  return (
    <>
    <div className={styles.panel}>
      <div><span className="badge badge-accent">{t('Preview')}</span></div>
      <p className={styles.panelDesc}>
        {t('Ask about your documents and send photos of letters from your Android phone. The documents and the AI model stay on this computer: the phone connects over your home network, encrypted, and only after you paired it here. Away from home, if you allow it, the link goes through the StarkLLM relay, which cannot read it.')}
      </p>
      <p className={styles.hint}>
        {t('The StarkLLM app for Android is in a closed test on Google Play before everyone can download it. How to take part:')}{' '}
        <a href="https://www.starkllm.com/android" style={{ textDecoration: 'underline' }} target="_blank" rel="noreferrer">www.starkllm.com/android</a>
      </p>

      {error && <div style={note(false)}><AlertTriangle size={18} style={{ flexShrink: 0 }} />{error}</div>}

      <div style={card}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, justifyContent: 'space-between' }}>
          <div>
            <strong>{t('Allow a phone on the home network')}</strong>
            <div className={styles.hint}>{on && status.listening ? t('On: paired phones can reach StarkLLM while this computer is on and StarkLLM runs.') : t('Off: no phone can reach StarkLLM.')}</div>
          </div>
          <button className={on ? 'btn-secondary' : 'btn-primary'} disabled={busy === 'enable' || !status} onClick={toggle}>
            {busy === 'enable' ? <Loader size={16} className="spinner" /> : null} {on ? t('Turn off') : t('Turn on')}
          </button>
        </div>
        {status && status.offline && <div style={note(false)}><WifiOff size={18} style={{ flexShrink: 0 }} />{MESSAGES.offline}</div>}
        {status && on && !status.offline && status.error && <div style={note(false)}><AlertTriangle size={18} style={{ flexShrink: 0 }} /><span>{say(status.error)}{offersNetworkSettings(status, api) && (
          <> <button className="btn-secondary" onClick={() => api.openNetworkSettings()}>{t('Open the Windows network settings')}</button></>)}</span></div>}
        {on && <div className={styles.hint}>{t('Windows may ask once whether StarkLLM may be reached on networks. Allow it for private networks (your home) only.')}</div>}
      </div>

      {on && status.relay && status.relay.available && (
        <div style={card}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, justifyContent: 'space-between' }}>
            <div>
              <strong>{t('Phones away from home')}</strong>
              <div className={styles.hint}>{t('A phone you allow below can also reach this computer when it is not in your home network: directly where the networks allow it, otherwise through the StarkLLM relay. The connection stays encrypted from the phone to this computer: the relay passes on encrypted bytes only and never sees a question, an answer or a document.')}</div>
              {status.away && <div className={styles.hint}>{relayText(status.relay.state)}</div>}
            </div>
            <button className={status.away ? 'btn-secondary' : 'btn-primary'} disabled={busy === 'away'} onClick={() => setAway(!status.away)}>
              {busy === 'away' ? <Loader size={16} className="spinner" /> : null} {status.away ? t('Turn off') : t('Turn on')}
            </button>
          </div>
          {status.away && awake && (
            <SettingRow id="keep-awake" name={t('Keep this computer awake while phones may connect from away')}
              hint={t('Only on mains power, and only while a phone is allowed away from home. The screen can still turn off. When this is off, the computer sleeps as usual and a phone away from home cannot reach it then.')}
              below={awake.on && awake.onBattery ? <p className={styles.hint}>{t('On battery: the computer may sleep as usual.')}</p> : null}>
              <Switch checked={Boolean(awake.on)} disabled={busy === 'awake'} onChange={setKeepAwake} label={t('Keep this computer awake while phones may connect from away')} />
            </SettingRow>
          )}
        </div>
      )}

      {on && status.pairRequest && (
        <PhonePairRequest request={status.pairRequest} onAnswer={(id, allow) => run('answer', () => api.answerPairing(id, allow))} />
      )}

      {on && status.listening && (
        <div style={card}>
          <h4 style={{ margin: 0 }}>{t('Pair a phone')}</h4>
          {justPaired && <div style={note(true)}><CheckCircle size={18} style={{ flexShrink: 0 }} />{t('"{name}" is paired.', { name: justPaired })} {t('It may ask questions and read. You can allow more below.')}</div>}
          {!pairing && (
            <>
              <div className={styles.hint}>{t('Install the StarkLLM app on your Android phone, connect the phone to the same Wi-Fi as this computer, then show the QR code and scan it with the app.')}</div>
              <button className="btn-primary" style={{ width: 'fit-content' }} disabled={busy === 'pair'} onClick={pair}>
                {busy === 'pair' ? <Loader size={16} className="spinner" /> : <QrCode size={16} />} {t('Show QR code')}
              </button>
            </>
          )}
          {pairing && (
            <>
              <QrSquares matrix={pairing.qr} />
              <div className={styles.hint} style={{ textAlign: 'center' }}>
                {left > 0 ? t('Scan it with the StarkLLM app. The code works once and for {seconds} more seconds.', { seconds: left }) : t('The code has expired. Show a new one.')}
              </div>
              <div className={styles.hint} style={{ textAlign: 'center' }}>{t('Only show this code to your own phone: whoever scans it can use StarkLLM from the home network.')}</div>
              {left > 0 && pairing.uri && (
                <button type="button" className="btn-secondary" style={{ width: 'fit-content', alignSelf: 'center' }} onClick={copyLink}>
                  {copyFlash ? <Check size={16} /> : <Copy size={16} />} {copyFlash ? t('Copied') : t('Copy link')}
                </button>
              )}
              {left > 0 && copied === 'yes' && (
                <div role="status" style={note(true)}>
                  <CheckCircle size={18} style={{ flexShrink: 0 }} />
                  <span>{minutes > 1
                    ? t('Copied. Only open this link on your own phone. It works once and expires in {minutes} minutes.', { minutes })
                    : t('Copied. Only open this link on your own phone. It works once and expires in 1 minute.')}</span>
                </div>
              )}
              {left > 0 && copied === 'failed' && (
                <div role="alert" style={note(false)}><AlertTriangle size={18} style={{ flexShrink: 0 }} />{t('The link could not be copied.')}</div>
              )}
              <button className="btn-secondary" style={{ width: 'fit-content', alignSelf: 'center' }} onClick={left > 0 ? cancel : pair}>
                {left > 0 ? t('Cancel') : t('Show QR code')}
              </button>
            </>
          )}
        </div>
      )}

      {status && status.devices.length > 0 && (
        <div style={card}>
          <h4 style={{ margin: 0 }}>{t('Paired phones')}</h4>
          {status.devices.map((d) => (
            <div key={d.id} style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
              <Smartphone size={18} style={{ flexShrink: 0 }} />
              <div style={{ flex: '1 1 200px', minWidth: 0 }}>
                <div>{d.name}{d.user && d.user !== 'local' ? <span className={styles.hint}> · {t('account {name}', { name: d.user })}</span> : null}</div>
                <div className={styles.hint}>{t('Paired {time}', { time: when(d.created) })}{d.lastSeen ? ` · ${t('last seen {time}', { time: when(d.lastSeen) })}` : ''}</div>
                {d.expired && <div className={styles.hint} role="status">{t('Not used for half a year: pair this phone again to use it.')}</div>}
                {!d.expired && d.repair && <div className={styles.hint} role="status">{t('This computer renewed its connection for phones, and this phone did not follow in time: pair it again to use it.')}</div>}
                <label className={styles.hint} style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, marginTop: 6 }}>
                  {t('This phone may:')}
                  <select value={d.level || 'work'} disabled={busy === `level-${d.id}`} onChange={(e) => setLevel(d, e.target.value)}
                          style={{ maxWidth: '100%', background: 'transparent', color: 'inherit', colorScheme: 'light dark', border: '1px solid currentColor', borderRadius: 6, padding: '2px 6px' }}>
                    {LEVELS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                  </select>
                </label>
                <div className={styles.hint}>{LEVEL_HINTS[d.level || 'work']}</div>
                {status.away && status.relay && status.relay.available && (
                  <label className={styles.hint} style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 6 }}>
                    <input type="checkbox" checked={Boolean(d.away)} disabled={busy === `away-${d.id}`} onChange={(e) => setDeviceAway(d, e.target.checked)} />
                    {t('Also away from home (directly or through the relay)')}
                  </label>
                )}
              </div>
              <button className="btn-secondary" disabled={busy === `remove-${d.id}`} onClick={() => remove(d)} title={t('Remove')}>
                <Trash2 size={16} /> {t('Remove')}
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
    {on && status.relay && status.relay.available && status.away && direct && direct.available && (
      <Experts what={t('How a phone away from home reaches this computer')} alert={direct.enabled && direct.portMap && direct.portMap.enabled ? t('A port on the router is allowed.') : ''}>
        <SettingRow id="phone-direct" name={t('Try a direct connection first (faster; the relay stays the fallback)')}
          hint={t("The phone and this computer connect without the relay where the networks allow it (IPv6, UDP through the routers, or a port on the router). The encryption is the same: TLS with this computer's certificate, which the phone checked when it paired. This setting opens no port on the router. Once a phone has asked for the UDP way, this computer keeps one UDP port open until the setting is turned off; it answers only packets with a paired phone's key. For UDP, this computer and the phone each ask Cloudflare's public STUN server for their public address; Cloudflare sees that address, nothing else.")}
          below={direct.enabled && direct.active ? <p className={styles.hint}>{direct.ipv6
            ? t('This computer has an IPv6 address: direct connections work on networks that allow them, many mobile networks among them.')
            : t('This computer has no IPv6 address: a direct connection goes over UDP through the routers or the port on the router, otherwise the relay is used.')}</p> : null}>
          <Switch checked={Boolean(direct.enabled)} disabled={busy === 'direct'} onChange={setDirect} label={nameOf('phone-direct')} />
        </SettingRow>
        {direct.enabled && direct.portMap && direct.portMap.available && (
          <SettingRow id="router-port" name={t('Open a port on the router for direct connections (UPnP / NAT-PMP)')}
            hint={t('Off unless you turn it on. StarkLLM then asks the router of your home network to forward one port to this computer, and removes it again when you turn this off or quit StarkLLM.')}
            below={direct.portMap.enabled && portMapText(direct.portMap.state) ? <p className={styles.hint}>{portMapText(direct.portMap.state)}</p> : null}>
            <Switch checked={Boolean(direct.portMap.enabled)} disabled={busy === 'portmap'} onChange={setPortMap} label={nameOf('router-port')} />
          </SettingRow>
        )}
      </Experts>
    )}
    </>
  );
}
