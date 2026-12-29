// Settings > Apps and tools > Local Tools: the user's own n8n, and for experts the tools the AI may ask for on this PC
// (engine: /mcp/config) and tool servers of the user.
import React, { useEffect, useState } from 'react';
import { Terminal } from 'lucide-react';
import styles from './Settings.module.css';
import parts from './SettingsParts.module.css';
import { SettingRow, Switch, Experts, useSaved, nameOf } from './SettingsParts';
import McpServers from './McpServers';
import N8nPanel from './N8nPanel';
import { t } from '../i18n';

const TOOLS = [
  ['list_workspace_files', t('List your files'), t('The names and details of the files in the workspace you are in')],
  ['search_local_kb', t('Search your documents'), t('Finds passages in your documents')],
  ['fetch_cited_chunk', t('Read a passage'), t('The exact text of a passage an answer names as its source')],
];

export default function SettingsLocalTools({ token }) {
  const { save, note } = useSaved();
  const [config, setConfig] = useState(null);
  const hasN8n = Boolean(window.starkllmDesktop?.n8n);
  useEffect(() => {
    fetch('/api/v1/mcp/config', { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.json())
      .then((d) => { if (d.config) setConfig({ enabled: d.config.enabled !== false, tools: d.config.tools || {}, servers: d.config.servers || [] }); })
      .catch((e) => console.error('Failed to load MCP config:', e));
  }, [token]);
  const change = (id, part) => {
    const next = { ...config, ...part };
    setConfig(next);
    save(id, async () => (await fetch('/api/v1/mcp/config', { method: 'POST', headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }, body: JSON.stringify(next) })).ok);
  };
  return (
    <>
      {hasN8n && (
        <div className={styles.panel}>
          <div className={styles.panelHeader}>
            <Terminal size={18} />
            <h2>{t('Local Tools')}</h2>
          </div>
          <N8nPanel />
        </div>
      )}
      <Experts what={t('Tools the AI may ask for on this computer, and tool servers of your own')} open={!hasN8n}>
        {config && (
          <>
            <SettingRow id="tool-host" note={note('tool-host')} hint={t('Every call waits for your yes in the chat, where you see and can change what is asked. These tools only read.')}>
              <Switch checked={config.enabled} onChange={(on) => change('tool-host', { enabled: on })} label={nameOf('tool-host')} />
            </SettingRow>
            <SettingRow id="builtin-tools" note={note('builtin-tools')} hint={t('They run inside StarkLLM and send nothing out of this computer.')} below={(
              <div className={parts.inner}>
                {TOOLS.map(([id, name, hint]) => (
                  <SettingRow key={id} id={id} name={name} technical={id} hint={hint}>
                    <Switch checked={config.tools[id] !== false} onChange={(on) => change('builtin-tools', { tools: { ...config.tools, [id]: on } })} label={name} />
                  </SettingRow>
                ))}
              </div>
            )} />
          </>
        )}
        {window.starkllmDesktop?.mcp && <div className={parts.setting} data-setting="tool-servers"><McpServers /></div>}
      </Experts>
    </>
  );
}
