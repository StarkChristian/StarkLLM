// Settings > Answers and AI model: the texts StarkLLM reads before every answer. What it should know about the user and
// how it should answer (all workspaces), and the instructions of one workspace. Texts keep a Save button.
import React, { useEffect, useState } from 'react';
import { BrainCircuit, CheckCircle, FileText, Save } from 'lucide-react';
import styles from './Settings.module.css';
import { t, language } from '../i18n';
import { ANSWER_LANGUAGES, CALL_ME_LIMIT, TEXT_LIMIT, counterText, languageNameIn } from '../utils/answerPersona';
import MemorySwitches from './MemorySwitches';

// puts the texts where the engine keeps them; saved: "Saved!" for a moment, failed: the text is still only here
function useTextSaver(token) {
  const [state, setState] = useState('');
  const put = async (url, body) => {
    setState('saving');
    try {
      const r = await fetch(url, { method: 'PUT', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify(body) });
      setState(r.ok ? 'saved' : 'failed');
      if (r.ok) setTimeout(() => setState((s) => (s === 'saved' ? '' : s)), 2000);
    } catch { setState('failed'); }
  };
  return { state, put };
}
const failedNote = (state) => state === 'failed' && <p className={`${styles.msg} ${styles.msgError}`} role="alert">{t('This could not be saved. Please try again.')}</p>;

export function InstructionsPanel({ token }) {
  const [profileContext, setProfileContext] = useState('');
  const [customInstructions, setCustomInstructions] = useState('');
  const [answerLanguage, setAnswerLanguage] = useState('');
  const [callMe, setCallMe] = useState('');
  const { state, put } = useTextSaver(token);
  useEffect(() => {
    fetch('/api/v1/auth/me', { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.json())
      .then((d) => {
        setProfileContext(d.profile_context || ''); setCustomInstructions(d.custom_instructions || '');
        setAnswerLanguage(d.answer_language || ''); setCallMe(d.call_me || '');
      }).catch(() => {});
  }, [token]);
  const saveInstructions = () => put('/api/v1/auth/instructions', { profile_context: profileContext, custom_instructions: customInstructions, answer_language: answerLanguage, call_me: callMe });
  const instructionsLoading = state === 'saving';
  const instructionsSaved = state === 'saved';
  // the short "Saved" note stays under the button until something is changed again (the button label is back after 2 s)
  const values = JSON.stringify([profileContext, customInstructions, answerLanguage, callMe]);
  const [savedValues, setSavedValues] = useState(null);
  useEffect(() => { if (state === 'saved') setSavedValues(values); }, [state]); // eslint-disable-line react-hooks/exhaustive-deps
  const showSavedNote = savedValues === values;
  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <FileText size={18} />
        <h2>{t('About you and how to answer')}</h2>
      </div>
      <p className={styles.panelDesc}>
        {t('Personalize how StarkLLM interacts with you globally. These settings shape the AI\'s default behavior and persona.')}
      </p>

      <div className={styles.formGroup}>
        <label className={styles.label} htmlFor="set-answer-language">{t('Answer language')}</label>
        <select id="set-answer-language" className="input-field" value={answerLanguage} onChange={(e) => setAnswerLanguage(e.target.value)}>
          <option value="">{t('The language of my question')}</option>
          {ANSWER_LANGUAGES.map((code) => <option key={code} value={code}>{languageNameIn(code, language())}</option>)}
        </select>
        <p className={styles.hint}>{t('With a fixed language, StarkLLM answers in it whatever language you write in. Quotes from your documents stay in their own language. If you ask for another language in a message, that message gets it.')}</p>
      </div>

      <div className={styles.formGroup}>
        <label className={styles.label} htmlFor="set-call-me">{t('Call me')}</label>
        <input id="set-call-me" className="input-field" type="text" maxLength={CALL_ME_LIMIT} value={callMe}
          placeholder={t('For example: Anna, or Mr. Weber')} onChange={(e) => setCallMe(e.target.value)} />
        <p className={styles.hint}>{t('StarkLLM uses this when it greets you. Letters you send to others stay letters from you.')}</p>
      </div>

      <div className={styles.formGroup}>
        <label className={styles.label} htmlFor="set-field-3">{t('About you')}</label>
        <textarea id="set-field-3"
          className="input-field"
          placeholder={t('For example: I live in Munich and have two children. I work part-time in a bakery.')}
          rows={4}
          maxLength={TEXT_LIMIT}
          value={profileContext}
          onChange={e => setProfileContext(e.target.value)}
          style={{ resize: 'vertical' }}
        />
        <p className={styles.hint} aria-live="polite">{counterText(profileContext, TEXT_LIMIT, t)}</p>
      </div>

      <div className={styles.formGroup}>
        <label className={styles.label} htmlFor="set-field-4">{t('How StarkLLM should answer')}</label>
        <textarea id="set-field-4"
          className="input-field"
          placeholder={t('For example: Please answer briefly and in simple words. Explain official letters step by step.')}
          rows={4}
          maxLength={TEXT_LIMIT}
          value={customInstructions}
          onChange={e => setCustomInstructions(e.target.value)}
          style={{ resize: 'vertical' }}
        />
        <p className={styles.hint} aria-live="polite">{counterText(customInstructions, TEXT_LIMIT, t)}</p>
      </div>

      <button 
        className="btn-primary" 
        onClick={saveInstructions} 
        disabled={instructionsLoading}
        style={{ width: 'fit-content' }}
      >
        {instructionsLoading ? t('Saving…') : instructionsSaved ? <><CheckCircle size={14} /> {t('Saved!')}</> : <><Save size={14} /> {t('Save Instructions')}</>}
      </button>
      {showSavedNote && <p className={`${styles.msg} ${styles.msgSuccess}`} role="status"><CheckCircle size={14} aria-hidden="true" /> {t('Saved')}</p>}
      {failedNote(state)}
    </div>
  );
}

export function WorkspaceInstructionsPanel({ token, activeWorkspace }) {
  const [wsSystemPrompt, setWsSystemPrompt] = useState('');
  const { state, put } = useTextSaver(token);
  useEffect(() => {
    if (!activeWorkspace) return;
    fetch(`/api/v1/workspaces/${activeWorkspace.id}/system-prompt`, { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.json())
      .then((d) => setWsSystemPrompt(d.system_prompt || '')).catch(() => {});
  }, [token, activeWorkspace]);
  // text: what is saved. "Clear" hands over the empty text itself: the state of this render still holds the old one.
  const saveWsSystemPrompt = (text) => put(`/api/v1/workspaces/${activeWorkspace.id}/system-prompt`, { system_prompt: text });
  const wsPromptLoading = state === 'saving';
  const wsPromptSaved = state === 'saved';
  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <BrainCircuit size={18} />
        <h2>{t('Instructions for this workspace')}</h2>
      </div>
      <p className={styles.panelDesc}>
        {(() => {
          // the workspace name is shown in bold where the translation puts {name}
          const [before, after = ''] = t('Instructions for the workspace {name}: they replace StarkLLM\'s default instructions in this workspace only, for example for a coding assistant, a legal analyst or a language tutor.').split('{name}');
          return <>{before}<strong>{activeWorkspace?.name || t('active workspace')}</strong>{after}</>;
        })()}
      </p>

      {!activeWorkspace ? (
        <div className={styles.msg}>
          {t('No active workspace selected. Switch to a workspace to configure its AI persona.')}
        </div>
      ) : (
        <>
          <div className={styles.formGroup}>
            <label className={styles.label} htmlFor="set-field-5">{t('Workspace System Prompt')}</label>
            <textarea id="set-field-5"
              className="input-field"
              placeholder={t('Example:') + '\n' + t('You are a senior Python software engineer specializing in data pipelines and ML systems. Always provide production-ready code with error handling. Prefer asyncio for I/O-bound tasks. When reviewing code, highlight security issues first.')}
              rows={10}
              value={wsSystemPrompt}
              onChange={e => setWsSystemPrompt(e.target.value)}
              style={{ resize: 'vertical', fontFamily: 'monospace', fontSize: '0.85rem' }}
            />
            <p className={styles.hint}>
              {t('Leave empty to use the default StarkLLM personality. Changes apply to all new messages in this workspace.')}
            </p>
          </div>

          <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginTop: 12 }}>
            <button
              className="btn-primary"
              onClick={() => saveWsSystemPrompt(wsSystemPrompt)}
              disabled={wsPromptLoading}
            >
              {wsPromptLoading ? t('Saving…') : wsPromptSaved ? <><CheckCircle size={14} /> {t('Saved!')}</> : <><Save size={14} /> {t('Save Instructions')}</>}
            </button>
            {wsSystemPrompt && (
              <button
                className="btn-secondary"
                onClick={() => { setWsSystemPrompt(''); saveWsSystemPrompt(''); }}
                style={{ opacity: 0.7 }}
              >
                {t('Clear')}
              </button>
            )}
          </div>
          {failedNote(state)}
          {/* memory step 2: the memory switches of this workspace (also at the top of the memory panel) */}
          <div className={styles.formGroup} style={{ marginTop: 24 }}>
            <div className={styles.label}>{t('Memory in this workspace')}</div>
            <MemorySwitches workspaceId={activeWorkspace.id} token={token} />
          </div>
        </>
      )}
    </div>
  );
}
