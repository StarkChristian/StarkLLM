// The topics of a settings page, as rows with their state: what is on, how many there are, when the last backup was.
// A state that cannot be read is left out; the row opens all the same.
import React, { useEffect, useState } from 'react';
import { Row, Rows } from './SettingsNav';
import { t } from '../i18n';
import { count, day } from '../utils/locale';
import { mcpBridge } from '../utils/mcpBridge';
import { serversOfKinds } from '../utils/connections';

const onOff = (on) => (on ? t('On') : t('Off'));
const howMany = (n, text) => (n ? text({ count: count(n) }) : t('None'));
const desktop = () => (typeof window === 'undefined' ? null : window.starkllmDesktop) || {};

// topic: (get) => its state. get asks the engine; the desktop app is asked directly.
const STATES = {
  ocr: async (get) => howMany((await get('/ocr/languages')).wanted.length, (n) => t('Languages: {count}', n)),
  watch: async (get) => howMany((await get('/watch-folders/')).length, (n) => t('Folders: {count}', n)),
  mail: async (get) => howMany((await get('/mail/accounts')).accounts.length, (n) => t('Accounts: {count}', n)),
  letters: async (get) => ((await get('/letters/profile')).full_name ? t('Filled in') : t('Empty')),
  connections: async () => howMany(serversOfKinds((await mcpBridge().list()).servers, ['catalog', 'bundle']).length, (n) => t('Installed: {count}', n)),
  'dev-api': async (get) => onOff((await get('/connections')).enabled),
  protection: async (get) => { const s = await get('/system/protection/status'); return s.locked ? t('Locked') : onOff(s.enabled); },
  system: async () => {
    const s = await desktop().backup.status();
    if (s.lastSuccess) return t('Last backup: {date}', { date: day(new Date(s.lastSuccess).toISOString().slice(0, 10)) });
    return s.enabled ? t('No backup yet') : t('Off');
  },
};

/** { topic: state } of these topics, filled as the answers arrive. */
export function useTopicStates(token, topics) {
  const [states, setStates] = useState({});
  const list = topics.join(' ');
  useEffect(() => {
    let here = true;
    const get = async (path) => {
      const r = await fetch(`/api/v1${path}`, { headers: { Authorization: `Bearer ${token}` } });
      if (!r.ok) throw new Error(String(r.status));
      return r.json();
    };
    for (const id of list.split(' ').filter((x) => STATES[x])) {
      STATES[id](get).then((text) => { if (here) setStates((s) => ({ ...s, [id]: text })); }).catch(() => {});
    }
    return () => { here = false; };
  }, [token, list]);
  return states;
}

export default function SettingsTopics({ token, topics, onOpen }) {
  const states = useTopicStates(token, topics.map((x) => x.id));
  return (
    <Rows>
      {topics.map((x) => <Row key={x.id} id={`panel-${x.id}`} label={x.label} hint={x.desc} state={states[x.id]} onOpen={() => onOpen(x.id)} />)}
    </Rows>
  );
}
