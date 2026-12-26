// Settings > Look and language > Keyboard Shortcuts: all shortcuts at a glance.
import React from 'react';
import { Keyboard } from 'lucide-react';
import styles from './Settings.module.css';
import { keyName } from '../utils/shortcuts';
import { t } from '../i18n';

export default function SettingsShortcuts() {
  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <Keyboard size={18} />
        <h2>{t('Keyboard Shortcuts')}</h2>
      </div>
      <p className={styles.panelDesc}>
        {t('Quick reference for all keyboard shortcuts available in StarkLLM.')}
      </p>

      {[
        {
          category: t('Navigation & Search'),
          shortcuts: [
            { keys: [keyName('Ctrl'), 'K'], desc: t('Open Global Search / Command Palette') },
            { keys: ['Esc'], desc: t('Close modal, dialog, or dropdown') },
            { keys: ['F1'], desc: t('Help centre') },
          ]
        },
        {
          category: t('Font Size'),
          shortcuts: [
            { keys: [keyName('Ctrl'), '+'], desc: t('Bigger text') },
            { keys: [keyName('Ctrl'), '-'], desc: t('Smaller text') },
            { keys: [keyName('Ctrl'), '0'], desc: t('Normal size') },
          ]
        },
        {
          category: t('Chat'),
          shortcuts: [
            { keys: ['Enter'], desc: t('Send message') },
            { keys: ['Shift', 'Enter'], desc: t('Insert new line in message') },
            { keys: [keyName('Ctrl'), 'Enter'], desc: t('Insert new line in message') },
            { keys: [keyName('Ctrl'), 'F'], desc: t('Find in this chat') },
            { keys: [keyName('Ctrl'), 'Shift', 'Space'], desc: t('Talk with StarkLLM') },
            { keys: [keyName('Ctrl'), 'Z'], desc: t('Undo text in input field') },
          ]
        },
        {
          category: t('Message Actions'),
          shortcuts: [
            { keys: [t('Copy button')], desc: t('Copy message content to clipboard') },
            { keys: [t('Edit button ✏️')], desc: t('Edit a user message (re-runs from that point)') },
            { keys: [t('Regenerate button ↺')], desc: t('Regenerate the last AI response') },
          ]
        },
        {
          category: t('Input Bar'),
          shortcuts: [
            { keys: [t('Paperclip 📎')], desc: t('Attach a file') },
            { keys: [t('Microphone 🎙️')], desc: t('Start / stop voice input') },
            { keys: [t('Templates button 📝')], desc: t('Open Prompt Templates library') },
            { keys: [t('Knowledge base button 🗃️')], desc: t('Toggle Knowledge Base retrieval') },
            { keys: [t('Web search button 🌐')], desc: t('Toggle Web Search') },
          ]
        },
      ].map(group => (
        <div key={group.category} style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
          <div className={styles.panelSubheader} style={{ marginTop: '8px' }}>
            {group.category}
          </div>
          <div style={{
            background: 'var(--bg-tertiary)',
            border: '1px solid var(--border-color)',
            borderRadius: 'var(--radius-md)',
            overflow: 'hidden'
          }}>
            {group.shortcuts.map((s, si) => (
              <div key={si} style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '10px 16px',
                borderBottom: si < group.shortcuts.length - 1 ? '1px solid var(--border-subtle)' : 'none',
                gap: '16px'
              }}>
                <span style={{ fontSize: '0.88rem', color: 'var(--text-secondary)' }}>{s.desc}</span>
                <div style={{ display: 'flex', gap: '4px', flexShrink: 0 }}>
                  {s.keys.map((k, ki) => (
                    <React.Fragment key={ki}>
                      {ki > 0 && <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem', alignSelf: 'center' }}>+</span>}
                      <kbd style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        padding: '2px 8px',
                        background: 'var(--bg-primary)',
                        border: '1px solid var(--border-color)',
                        borderBottom: '2px solid var(--border-color)',
                        borderRadius: '6px',
                        fontSize: '0.78rem',
                        fontFamily: 'ui-monospace, monospace',
                        color: 'var(--text-primary)',
                        fontWeight: 500,
                        whiteSpace: 'nowrap'
                      }}>{k}</kbd>
                    </React.Fragment>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
