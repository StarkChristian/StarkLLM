// The small dialog that asks for the name of a new workspace (App.jsx).
import React from 'react';
import DialogBox from './DialogBox';
import { isolate } from '../utils/bidi';
import { workspaceNamed } from '../utils/workspaceNames';
import { t } from '../i18n';

export default function WorkspaceNameModal({ workspaces, value, onChange, onConfirm, onCancel, inputRef }) {
  const same = workspaceNamed(value, workspaces);
  const handleKey = (e) => {
    if (e.key === 'Enter') onConfirm();
    if (e.key === 'Escape') onCancel();
  };

  return (
    <div style={{
      position: 'fixed', inset: 0, zIndex: 9999,
      background: 'rgba(0,0,0,0.6)', backdropFilter: 'blur(4px)',
      display: 'flex', alignItems: 'center', justifyContent: 'center'
    }}>
      <DialogBox onClose={onCancel} labelledBy="dlg-newws-title" style={{
        background: 'var(--bg-secondary)',
        border: '1px solid var(--border-color)',
        borderRadius: 14,
        padding: '2rem',
        width: 380,
        maxWidth: 'calc(100vw - 24px)',
        boxSizing: 'border-box',
        display: 'flex',
        flexDirection: 'column',
        gap: '1rem',
        boxShadow: '0 24px 80px rgba(0,0,0,0.5)'
      }}>
        <h2 id="dlg-newws-title" style={{ margin: 0, color: 'var(--text-primary)', fontWeight: 700, fontSize: '1.17rem' }}>{t('New Workspace')}</h2>
        <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.875rem' }}>
          {t('Give your workspace a name to get started.')}
        </p>
        <input
          ref={inputRef}
          type="text"
          placeholder={t('e.g. Research, Work, Personal…')}
          aria-label={t('Workspace name')}
          value={value}
          onChange={e => onChange(e.target.value)}
          onKeyDown={handleKey}
          style={{
            padding: '0.65rem 1rem',
            background: 'var(--bg-primary)',
            border: '1px solid var(--border-color)',
            borderRadius: 8,
            color: 'var(--text-primary)',
            fontSize: '0.9rem',
            outline: 'none',
          }}
        />
        <p role="status" style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.825rem', lineHeight: 1.5 }} hidden={!same}>
          {same ? t('There is already a workspace named “{name}”. You can create this one too, but both look the same in the list.', { name: isolate(same.name) }) : ''}
        </p>
        <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'flex-end' }}>
          <button
            onClick={onCancel}
            style={{
              padding: '0.5rem 1.1rem',
              background: 'transparent',
              border: '1px solid var(--border-color)',
              borderRadius: 8,
              color: 'var(--text-secondary)',
              cursor: 'pointer',
              fontSize: '0.875rem'
            }}
          >
            {t('Cancel')}
          </button>
          <button
            onClick={onConfirm}
            className="btn-primary"
            style={{ padding: '0.5rem 1.3rem', fontSize: '0.875rem' }}
          >
            {t('Create')}
          </button>
        </div>
      </DialogBox>
    </div>
  );
}
