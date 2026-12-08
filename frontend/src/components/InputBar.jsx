import React, { useState, useRef, useEffect, useLayoutEffect } from 'react';
import styles from './InputBar.module.css';
import { Mic, Send, Square, Loader, Database, Globe, Settings, Cloud, Compass, TerminalSquare, ImagePlus, Columns2, X } from 'lucide-react';
import PromptTemplateModal from './PromptTemplateModal';
import AddMenu from './AddMenu';
import { useToast } from './Toast';
import { UPLOAD_ACCEPT } from '../utils/uploadTypes';
import { t, language } from '../i18n';
import { isSingular } from '../utils/taxPack';
import { isWebTaskTemplate, webTaskBridge, webTasksOffHere, terminalChip } from '../utils/webTask';
import { boxDirection, isolate, pageDirection, splitAround, withLineMarks, withoutLineMarks, plainIndex, shownIndex } from '../utils/bidi';
import { sendButtonAction } from '../utils/sendButton';
import { webToggle, terminalToggle } from '../utils/privacyToggles';

// the entry of the second-model list that turns comparing off (no model has this name)
const COMPARE_OFF = ' off';

export default function InputBar({ onSendImage, imageFollowUp = '', onClearImageFollowUp, compareModel, onSetCompareModel, comparePicking = false, onSetComparePicking = () => {}, onSendMessage, onFileUpload, useKb, onToggleKb, useWebSearch, onToggleWebSearch, webTaskAvailable, useWebTask, onToggleWebTask, terminalFolder, useTerminal, onToggleTerminal, onChooseTerminalFolder, onClearTerminalFolder, offline, privacyLevel = offline ? 'offline' : 'connected', cloudHost, onOpenSettings, isGenerating, onStopGeneration, token, activeWorkspace, onOpenKbSettings }) {
  const toast = useToast();
  const terminalOff = terminalToggle(privacyLevel, t); // Confidential: the terminal chip is off, with the reason
  const [text, setText] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const [recordingDuration, setRecordingDuration] = useState(0);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [isTemplatesOpen, setIsTemplatesOpen] = useState(false);
  // the picker of the second model is a mode of the chat (App.jsx): a new chat closes it (§54)
  const setComparePicking = onSetComparePicking;
  const [installedModels, setInstalledModels] = useState([]);
  const openComparePicker = async () => {
    setComparePicking(true);
    try {
      const res = await fetch('/api/v1/chat/models', { headers: token ? { Authorization: `Bearer ${token}` } : {} });
      const j = await res.json();
      // chat models only: no embedding models
      setInstalledModels((j.models || []).filter(m => !/embed|bge-|nomic|clip/i.test(m)));
    } catch (e) {
      setInstalledModels([]);
    }
  };
  const fileInputRef = useRef(null);
  const imageInputRef = useRef(null);
  // an image for the next question (docs/roadmap-2026-12.md, R2): pasted, or chosen with the image button
  const [pendingImage, setPendingImage] = useState(null); // { file, url }
  const textareaRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);
  const recordingTimerRef = useRef(null);
  // more than one line in the message box: the pill shape softens to rounded corners
  const [multiline, setMultiline] = useState(false);

  // Auto-resize textarea
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 200) + 'px';
    setMultiline(el.scrollHeight > 44);
  }, [text]);

  const estimatedTokens = Math.max(1, Math.round(text.length / 4));
  // the direction of what is typed: most of its words decide, not the first letter (utils/bidi.js, boxDirection);
  // empty or without letters: the direction of the UI, so the placeholder reads right-to-left in Arabic and Persian
  const uiDir = pageDirection();
  const typed = boxDirection(text, uiDir);
  // what the box shows: a line whose first word has the other direction (a Persian line that starts with "StarkLLM",
  // an English line in Persian) gets an invisible mark in front, so each line reads in its own direction
  // (utils/bidi.js, withLineMarks); text itself never holds the marks
  const shown = withLineMarks(text, uiDir);
  const caretRef = useRef(null);
  const typeText = (e) => {
    const el = e.target;
    const raw = el.value;
    let next = withoutLineMarks(raw);
    let caret = plainIndex(raw, el.selectionStart);
    if (next === text && raw !== shown) {
      // only a mark went away: Backspace at the start of a line joins it to the line above, Delete takes the next letter
      const input = e.nativeEvent && e.nativeEvent.inputType;
      if (input === 'deleteContentBackward' && caret > 0) {
        next = text.slice(0, caret - 1) + text.slice(caret);
        caret -= 1;
      } else if (input === 'deleteContentForward' && caret < text.length) {
        next = text.slice(0, caret) + text.slice(caret + 1);
      }
    }
    if (next === text) {
      // nothing changed in the text: the box gets its marks back, the caret stays
      el.value = shown;
      const at = shownIndex(text, uiDir, caret);
      el.setSelectionRange(at, at);
      return;
    }
    caretRef.current = caret;
    setText(next);
  };
  // the caret after a change: where it was in the text, past the marks of the box
  useLayoutEffect(() => {
    const caret = caretRef.current;
    caretRef.current = null;
    const el = textareaRef.current;
    if (caret === null || !el || document.activeElement !== el) return;
    const at = shownIndex(text, pageDirection(), caret);
    if (el.selectionStart !== at || el.selectionEnd !== at) el.setSelectionRange(at, at);
  }, [text]);

  const formatDuration = (sec) => {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${m}:${s < 10 ? '0' : ''}${s}`;
  };

  const takeImage = (file) => {
    if (!file || !/^image\//.test(file.type)) return false;
    if (file.size > 20 * 1024 * 1024) { toast.error(t('This image cannot be used. Use a PNG, JPEG, WebP or GIF image of up to 20 MB.')); return true; }
    setPendingImage(prev => { if (prev) URL.revokeObjectURL(prev.url); return { file, url: URL.createObjectURL(file) }; });
    return true;
  };

  const clearImage = () => setPendingImage(prev => { if (prev) URL.revokeObjectURL(prev.url); return null; });

  const handleSend = () => {
    if (isGenerating) return;
    if (pendingImage && onSendImage) {
      onSendImage(text, pendingImage.file);
      setText('');
      clearImage();
      return;
    }
    if (text.trim()) {
      onSendMessage(text);
      setText('');
    }
  };

  // Send turns into Stop (and back) under the pointer: the second click of a double click does neither (B13)
  const buttonTimes = useRef({ startedAt: -Infinity, stoppedAt: -Infinity });
  useLayoutEffect(() => {
    if (isGenerating) buttonTimes.current.startedAt = performance.now();
  }, [isGenerating]);
  const pressSendOrStop = () => {
    const action = sendButtonAction({ isGenerating, now: performance.now(), ...buttonTimes.current });
    if (action === 'send') handleSend();
    if (action === 'stop') {
      buttonTimes.current.stoppedAt = performance.now();
      onStopGeneration();
    }
  };

  // a screenshot pasted into the message box becomes the image of the question
  const handlePaste = (e) => {
    if (!onSendImage) return;
    const item = [...(e.clipboardData?.items || [])].find(x => x.kind === 'file' && /^image\//.test(x.type));
    if (item && takeImage(item.getAsFile())) e.preventDefault();
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleFileClick = () => {
    fileInputRef.current?.click();
  };

  const handleFileChange = async (e) => {
    const files = [...(e.target.files || [])];
    if (!files.length) return;

    setIsUploading(true);
    try {
      // one after the other: each upload shows its own progress line in the chat
      for (const file of files) {
        try {
          await onFileUpload(file);
        } catch (error) {
          console.error("File upload failed", error);
          toast.error(t('Failed to upload {file}: {error}', { file: isolate(file.name), error: error.message }));
        }
      }
    } finally {
      setIsUploading(false);
      e.target.value = null; // reset
    }
  };

  const toggleRecording = async () => {
    if (isRecording) {
      if (recordingTimerRef.current) clearInterval(recordingTimerRef.current);
      mediaRecorderRef.current?.stop();
      setIsRecording(false);
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;
      audioChunksRef.current = [];

      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data);
      };

      mediaRecorder.onstop = async () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
        stream.getTracks().forEach(track => track.stop());

        const formData = new FormData();
        formData.append('file', audioBlob, 'recording.webm');

        setIsTranscribing(true);
        try {
          const response = await fetch('/api/v1/voice/transcribe', {
            method: 'POST',
            headers: token ? { Authorization: `Bearer ${token}` } : {},
            body: formData,
          });
          if (!response.ok) throw new Error("Transcription failed");

          const data = await response.json();
          if (data.text) {
            setText(prev => prev + (prev ? ' ' : '') + data.text);
          }
        } catch (error) {
          console.error(error);
          toast.error(t('Transcription failed: ') + error.message);
        } finally {
          setIsTranscribing(false);
        }
      };

      setRecordingDuration(0);
      recordingTimerRef.current = setInterval(() => {
        setRecordingDuration(prev => prev + 1);
      }, 1000);
      mediaRecorder.start();
      setIsRecording(true);
    } catch (error) {
      console.error("Microphone access denied", error);
      toast.error(t('Microphone access denied'));
    }
  };

  const handleInsertTemplate = (templateContent, template) => {
    setText(prev => prev ? prev + '\n' + templateContent : templateContent);
    // a saved web task: the message is a task for StarkLLM's browser window again
    if (isWebTaskTemplate(template) && webTaskAvailable && !useWebTask && !offline) onToggleWebTask();
  };

  return (
    <div className={styles.container}>
      {/* KB toggle row */}
      <div className={styles.toolbar}>
        <button
          id="kb-toggle-btn"
          className={`${styles.kbToggle} ${useKb ? styles.kbToggleOn : ''}`}
          onClick={onToggleKb}
          aria-pressed={Boolean(useKb)}
          title={useKb ? t('Knowledge Base active — click to disable') : t('Enable Knowledge Base retrieval')}
          type="button"
        >
          <Database size={16} />
          {useKb ? t('Knowledge Base ON') : t('Knowledge Base')}
        </button>
        {useKb && (
          <button 
            className={styles.kbSettingsBtn} 
            onClick={onOpenKbSettings}
            title={t('Configure Workspace Knowledge Base filters')}
            type="button"
          >
            {activeWorkspace?.active_kb_dir_ids ? (() => {
                try {
                  const ids = JSON.parse(activeWorkspace.active_kb_dir_ids);
                  if (Array.isArray(ids)) {
                    if (ids.length === 0) return t('Knowledge base search off (no folder chosen)');
                    return ids.length === 1 ? t('Searching 1 knowledge base folder') : t('Searching {count} knowledge base folders', { count: ids.length });
                  }
                  return t('Searching all knowledge base folders');
                } catch {
                  return t('Searching all knowledge base folders');
                }
              })()
            : t('Searching all knowledge base folders')}
            <Settings size={14} style={{ marginInlineStart: '6px' }} />
          </button>
        )}
        <button
          className={`${styles.kbToggle} ${useWebSearch ? styles.kbToggleOn : ''}`}
          onClick={onToggleWebSearch}
          aria-pressed={Boolean(useWebSearch)}
          disabled={offline}
          aria-description={webToggle(privacyLevel, 'search', t).reason || undefined}
          title={offline ? webToggle(privacyLevel, 'search', t).reason : useWebSearch ? t('Web Search active — click to disable') : t('Enable Web Search')}
          type="button"
        >
          <Globe size={16} />
          {useWebSearch ? t('Web Search ON') : t('Web Search')}
        </button>
        {useWebSearch && (
          <span className={styles.onlineNote} role="status">{t('Your question is sent to DuckDuckGo (if it does not answer, to Startpage, then Mojeek, then Wikipedia).')}</span>
        )}
        {webTasksOffHere() && (
          <button
            className={styles.kbToggle}
            onClick={() => toast.info(t('Web tasks and the terminal are not available on the Mac yet.'))}
            aria-disabled={true}
            style={{ opacity: 0.6 }}
            title={t('Web tasks and the terminal are not available on the Mac yet.')}
            type="button"
          >
            <TerminalSquare size={16} />
            {t('Web task')} · {t('Terminal')}
          </button>
        )}
        {webTaskAvailable && (
          <button
            data-tour="web-tasks"
            className={`${styles.kbToggle} ${useWebTask ? styles.kbToggleOn : ''}`}
            onClick={onToggleWebTask}
            aria-pressed={Boolean(useWebTask)}
            disabled={offline}
            aria-description={webToggle(privacyLevel, 'task', t).reason || undefined}
            title={offline ? webToggle(privacyLevel, 'task', t).reason : t('StarkLLM does the task on websites in its own browser, Lucy by StarkLLM')}
            type="button"
          >
            <Compass size={16} />
            {useWebTask ? t('Web task ON') : t('Web task')}
          </button>
        )}
        {useWebTask && (
          <span className={styles.onlineNote} role="status">{t('StarkLLM opens its own browser, Lucy by StarkLLM, and works on websites. It asks you before buying, booking or sending anything.')}</span>
        )}
        {useWebTask && webTaskBridge() && webTaskBridge().openBrowser && (
          <button
            className={styles.kbToggle}
            onClick={async () => { const r = await webTaskBridge().openBrowser(); if (r && r.error === 'offline') toast.error(t('Web tasks are off while StarkLLM is fully offline')); }}
            title={t("Open Lucy by StarkLLM and use it yourself, with its own address bar")}
            type="button"
          >
            <Globe size={16} />
            {t('Open Lucy by StarkLLM')}
          </button>
        )}
        {webTaskAvailable && onChooseTerminalFolder && !terminalFolder && (
          <button
            className={styles.kbToggle}
            onClick={async () => {
              const r = await onChooseTerminalFolder();
              if (r === 'unsuitable') toast.error(t('Choose a project folder, not a whole drive, your user folder or a system folder.'));
            }}
            disabled={terminalOff.disabled}
            aria-description={terminalOff.reason || undefined}
            title={terminalOff.reason || t('Choose a project folder: StarkLLM can then read and change its files and run commands there, each after your yes.')}
            type="button"
          >
            <TerminalSquare size={16} />
            {t('Terminal')}
          </button>
        )}
        {terminalChip({ terminalFolder, useTerminal }) === 'off' && (
          // §54: off looks like every other switch that is off; the kept folder is in the tooltip and is used on a click
          <button
            className={styles.kbToggle}
            onClick={onToggleTerminal}
            aria-pressed={false}
            disabled={terminalOff.disabled}
            aria-description={terminalOff.reason || undefined}
            title={`${terminalOff.reason || t('Terminal off: click to work in this folder')}\n${terminalFolder.folder}`}
            type="button"
          >
            <TerminalSquare size={16} />
            {t('Terminal')}
          </button>
        )}
        {terminalChip({ terminalFolder, useTerminal }) === 'on' && (
          <span className={`${styles.kbToggle} ${styles.kbToggleOn}`} title={terminalFolder.folder}>
            <button type="button" onClick={onToggleTerminal} aria-pressed={true}
              title={t('Terminal on: click to turn it off')}
              style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 6, padding: 0, font: 'inherit', minWidth: 0 }}>
              <TerminalSquare size={16} style={{ flexShrink: 0 }} />
              <span className={styles.chipText}>{t('Terminal ON: {folder}', { folder: terminalFolder.name })}</span>
            </button>
            <button type="button" onClick={onClearTerminalFolder} title={t('Stop using this folder')} aria-label={t('Stop using this folder')}
              style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', display: 'inline-flex', padding: 0, marginInlineStart: 4 }}>
              <X size={14} />
            </button>
          </span>
        )}
        {terminalFolder && useTerminal && (
          <span className={styles.onlineNote} role="status">{t('StarkLLM works in the folder {folder}. It asks you before each change of a file and each command.', { folder: terminalFolder.name })}</span>
        )}
        {onSetCompareModel && !compareModel && !comparePicking && (
          <button
            className={styles.kbToggle}
            onClick={openComparePicker}
            title={t('Ask a second local model the same question and compare the answers')}
            type="button"
          >
            <Columns2 size={16} />
            {t('Compare models')}
          </button>
        )}
        {onSetCompareModel && !compareModel && comparePicking && (
          // §54: with no model chosen yet the picker had no way off; now "Turn comparing off" in the list, the × and Esc
          <span className={styles.comparePicker}>
            <select
              className={styles.kbToggle}
              autoFocus
              value=""
              aria-label={t('Second model')}
              onChange={(e) => {
                const v = e.target.value;
                if (v && v !== COMPARE_OFF) onSetCompareModel(v);
                setComparePicking(false);
              }}
              onKeyDown={(e) => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); setComparePicking(false); } }}
            >
              <option value="" disabled>{t('Second model…')}</option>
              <option value={COMPARE_OFF}>{t('Turn comparing off')}</option>
              {installedModels.map(m => <option key={m} value={m}>{m}</option>)}
            </select>
            <button type="button" className={styles.kbToggle} onClick={() => setComparePicking(false)}
              title={t('Turn comparing off')} aria-label={t('Turn comparing off')}>
              <X size={14} />
            </button>
          </span>
        )}
        {compareModel && (
          <span className={`${styles.kbToggle} ${styles.kbToggleOn}`} role="status">
            <Columns2 size={16} style={{ flexShrink: 0 }} />
            {(() => { const [before, after] = splitAround(t('Compare with {model}'), 'model'); return <span className={styles.chipText}>{before}<bdi>{compareModel}</bdi>{after}</span>; })()}
            <button type="button" onClick={() => onSetCompareModel('')} title={t('Stop comparing')} aria-label={t('Stop comparing')}
              style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', display: 'inline-flex', padding: 0, marginInlineStart: 4 }}>
              <X size={14} />
            </button>
          </span>
        )}
        {cloudHost && (
          <button
            type="button"
            className={styles.cloudBadge}
            onClick={onOpenSettings}
            title={t('A cloud model provider is selected in Settings. Click to change it.')}
          >
            <Cloud size={14} />
            {t('Cloud: {host} receives your question and document passages', { host: cloudHost })}
          </button>
        )}
      </div>

      {pendingImage && (
        <div className={styles.imageChip} role="status">
          <img src={pendingImage.url} alt="" />
          <span>{t('The image goes with your question to a vision model on this PC.')}</span>
          <button type="button" onClick={clearImage} title={t('Remove the image')} aria-label={t('Remove the image')}><X size={14} /></button>
        </div>
      )}
      {!pendingImage && imageFollowUp && (
        <div className={styles.imageChip} role="status">
          <ImagePlus size={14} />
          <span>{t('Your next question is also about the image {name}.', { name: isolate(imageFollowUp) })}</span>
          {onClearImageFollowUp && (
            <button type="button" onClick={onClearImageFollowUp} title={t('Ask without the image')} aria-label={t('Ask without the image')}><X size={14} /></button>
          )}
        </div>
      )}
      <div className={`${styles.inputWrapper} ${multiline ? styles.multiline : ''}`}>
        {/* one "+" for everything that adds to the question: files, an image, a prompt template (AddMenu.jsx) */}
        <AddMenu
          uploading={isUploading}
          onAddFile={handleFileClick}
          onAddImage={onSendImage ? () => imageInputRef.current?.click() : undefined}
          onAddTemplate={() => setIsTemplatesOpen(true)}
        />
        <input
          type="file"
          ref={imageInputRef}
          style={{ display: 'none' }}
          accept="image/png,image/jpeg,image/webp,image/gif,image/bmp,image/tiff"
          onChange={(e) => { takeImage(e.target.files && e.target.files[0]); e.target.value = ''; }}
        />
        <input
          type="file"
          ref={fileInputRef}
          style={{ display: 'none' }}
          onChange={handleFileChange}
          accept={UPLOAD_ACCEPT}
          multiple
        />

        {isRecording ? (
          <div className={styles.recordingIndicator} role="status">
            <span className={styles.recordingPulseDot} />
            <span className={styles.recordingText}>{t('Listening… {time}', { time: formatDuration(recordingDuration) })}</span>
            <div className={styles.waveformBars} aria-hidden="true">
              <span className={styles.bar1} />
              <span className={styles.bar2} />
              <span className={styles.bar3} />
              <span className={styles.bar4} />
              <span className={styles.bar5} />
            </div>
          </div>
        ) : isTranscribing ? (
          <div className={styles.transcribingIndicator} role="status">
            <Loader size={16} className={styles.spinnerIcon} />
            <span>{t('Transcribing audio with Whisper...')}</span>
          </div>
        ) : (
          <textarea
            // empty: the direction of the UI; with text: the direction of most typed words, and each line its own
            // (perLine): the marks of the shown text make every line's first letter agree with its words
            dir={typed.dir || undefined}
            ref={textareaRef}
            className={`${styles.textarea} ${typed.dir ? styles.perLine : ''}`}
            value={shown}
            onChange={typeText}
            onKeyDown={handleKeyDown}
            onPaste={handlePaste}
            placeholder={pendingImage ? t('Ask about the image…') : t('Message StarkLLM or drop a file here...')}
            aria-label={t('Message to StarkLLM')}
            rows={1}
          />
        )}

        <div className={styles.actions}>
          {/* while recording, the button says "Stop" in words (2.5.0 acceptance test: a tester recorded 35 s before
              finding how to end it) */}
          <button
            type="button"
            className={`${styles.iconBtn} ${isRecording ? styles.recordingBtn : ''}`}
            onClick={toggleRecording}
            title={isRecording ? t('Stop recording') : t('Record voice message')}
            aria-label={isRecording ? t('Stop recording') : t('Record voice message')}
          >
            {isRecording ? (
              <><Square size={18} color="red" fill="red" /><span className={styles.recordingStopLabel}>{t('Stop')}</span></>
            ) : <Mic size={24} />}
          </button>
          {isGenerating ? (
            <button className={`${styles.iconBtn} ${styles.stopBtn}`} onClick={pressSendOrStop} title={t('Stop generating')} aria-label={t('Stop generating')}>
              <Square size={18} />
            </button>
          ) : (
            <button className={`${styles.iconBtn} ${styles.sendBtn}`} onClick={pressSendOrStop} title={t('Send message')} aria-label={t('Send message')}>
              <Send size={22} />
            </button>
          )}
        </div>
      </div>

      {/* Character / token counter */}
      {text.length > 0 && (
        <div className={styles.charCounter}>
          {/* in the UI language, the numbers in its digits (t() formats them); each part isolated, so "~" and the
              number stay together in Arabic and Persian */}
          <bdi className={text.length > 8000 ? styles.charCounterWarn : ''}>
            {isSingular(text.length, language()) ? t('{count} character', { count: text.length }) : t('{count} characters', { count: text.length })}
          </bdi>
          <span className={styles.charCounterDot}>·</span>
          <bdi>{isSingular(estimatedTokens, language()) ? t('~{count} token', { count: estimatedTokens }) : t('~{count} tokens', { count: estimatedTokens })}</bdi>
          {text.length > 8000 && (
            <span className={styles.charCounterOverLimit}> {t('· Long message — consider splitting')}</span>
          )}
        </div>
      )}

      {/* EU AI Act, Article 50(1): always visible under the message box, so every chat makes clear it is an AI */}
      <div className={styles.aiNote} role="note">
        <img src="/lucy-avatar.svg" alt="" width="14" height="14" aria-hidden="true" draggable="false" />
        <span>{t('AI assistant: answers are generated by AI and can contain mistakes.')}</span>
      </div>

      <PromptTemplateModal 
        isOpen={isTemplatesOpen} 
        onClose={() => setIsTemplatesOpen(false)} 
        token={token} 
        onInsertTemplate={handleInsertTemplate} 
      />
    </div>
  );
}
