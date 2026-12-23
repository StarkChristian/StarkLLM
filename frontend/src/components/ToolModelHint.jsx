import React, { useEffect, useState } from 'react';
import { Wrench, X } from 'lucide-react';
import styles from './WebTaskBanner.module.css';
import { t } from '../i18n';
import { mcpBridge } from '../utils/mcpBridge';
import { sizeText } from '../utils/modelFit';
import { toolModelOf } from '../utils/toolModel';
import { toolModelText } from '../utils/modelLanguageText';
import { UI_LOCALE } from '../utils/locale';
import { isolate } from '../utils/bidi';

const CLOSED_KEY = 'starkllm_tool_hint_closed';
const closedFor = () => { try { return localStorage.getItem(CLOSED_KEY); } catch { return null; } };

// The chosen model cannot use tools, and a web task, a project folder (needed) or a connection that is on needs them: one
// line says which model can, with a button: use it when it is on this PC, else look at it in the Model Hub. Nothing is
// downloaded or changed by itself. For connections the line stays away once it was closed for the model.
export default function ToolModelHint({ model, token, needed, active, children, onUse, onOpenHub }) {
  const [hint, setHint] = useState(null);
  const [asked, setAsked] = useState('');
  const wanted = `${model}|${needed}`;
  useEffect(() => {
    let live = true;
    setHint(null);
    setAsked('');
    if (!active || !model || !token) { setAsked(wanted); return undefined; }
    (async () => {
      const on = needed || (closedFor() !== model && ((await mcpBridge()?.enabledTools({ model }))?.tools || []).length > 0);
      const toolModel = on ? await toolModelOf(model, token) : null;
      if (live && toolModel) setHint({ model, toolModel });
    })().catch(() => {}).finally(() => { if (live) setAsked(wanted); });
    return () => { live = false; };
  }, [model, token, needed, active, wanted]);
  if (!hint) return asked === wanted ? children || null : null; // the general line about web tasks, when this one has nothing to say
  const { toolModel } = hint;
  const close = () => {
    if (!needed) try { localStorage.setItem(CLOSED_KEY, model); } catch { /* private mode */ }
    setAsked('');
    setHint(null);
  };
  return (
    <div className={styles.banner} role="status">
      <Wrench size={14} aria-hidden="true" />
      <span className={styles.text}>{toolModelText(hint.model, toolModel)}</span>
      <button type="button" className={styles.button} onClick={() => (toolModel.installed ? onUse(toolModel.name) : onOpenHub())}>
        {toolModel.installed ? t('Use {model}', { model: isolate(toolModel.name) }) : t('Look at {model} ({size})', { model: isolate(toolModel.name), size: sizeText(toolModel.size_bytes, UI_LOCALE) })}
      </button>
      <button type="button" className={styles.button} onClick={close} aria-label={t('Dismiss')} title={t('Dismiss')}>
        <X size={13} />
      </button>
    </div>
  );
}
