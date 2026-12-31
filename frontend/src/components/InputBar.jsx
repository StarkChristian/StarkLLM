import React, { useState, useRef, useEffect, useLayoutEffect } from 'react';
import styles from './InputBar.module.css';
import { Mic, Send, Square, Loader, Settings, Cloud, Compass, TerminalSquare, ImagePlus, Columns2, X, Globe, Database, AudioLines } from 'lucide-react';
import PromptTemplateModal from './PromptTemplateModal';
import AddMenu from './AddMenu';
import ModeChips from './ModeChips';
import DictationNotes from './DictationNotes';
import LiveTranscript from './LiveTranscript';
import HintButton from './HoverHint';
import NoticeQuestion from './NoticeQuestion';
import { useToast } from './Toast';
import { UPLOAD_ACCEPT } from '../utils/uploadTypes';
import { t, language } from '../i18n';
import { isSingular } from '../utils/taxPack';
import { isWebTaskTemplate, webTaskBridge, webTasksOffHere, terminalChip } from '../utils/webTask';
import { boxDirection, isolate, pageDirection, withLineMarks, withoutLineMarks, plainIndex, shownIndex } from '../utils/bidi';
import { sendButtonAction } from '../utils/sendButton';
import { webToggle, terminalToggle } from '../utils/privacyToggles';
import { terminalEnabled } from '../utils/terminalSetting';
import { useDraft } from '../hooks/useDraft';
import { draftKey } from '../utils/drafts';
import { workingText } from '../utils/dictation';
import useDictation from '../hooks/useDictation';
import ConfirmDialog from './ConfirmDialog';
import { secretKind } from '../utils/secretGuard';
import useTalkMode from '../hooks/useTalkMode';
import TalkPanel from './TalkPanel';
import { isTalkKey, shortcutText } from '../utils/shortcuts';
import { currentProvider } from '../utils/cloud';

export default function InputBar({ onSendImage, imageFollowUp = '', imageFollowUpCloud = '', onClearImageFollowUp, compareModel, compareCloud = false, onSetCompareModel, comparePicking = false, onSetComparePicking = () => {}, onSendMessage, onFileUpload, useKb, onToggleKb, useWebSearch, onToggleWebSearch, webTaskAvailable, useWebTask, onToggleWebTask, terminalFolder, useTerminal, onToggleTerminal, onChooseTerminalFolder, onClearTerminalFolder, offline, privacyLevel = offline ? 'offline' : 'connected', cloudHost, cloudModel = false, modelUnsure = false, placePending = false, compareUnsure = false, onOpenSettings, isGenerating, onStopGeneration, otherAnswer = false, onStopOtherAnswer = () => {}, token, activeWorkspace, chatId, onOpenKbSettings, messages = [] }) {
  const toast = useToast();
  // Talk mode: speak and hear the answer (TalkPanel.jsx)
  const [talking, setTalking] = useState(false);
  // where else the words of a spoken question can go in this chat, for Talk's notice (utils/aiNotice.js)
  const reach = {
    // where the engine says the comparison model runs (a cloud model can have another name); App.jsx compares only with Ollama
    compareCloud: Boolean(compareModel) && Boolean(compareCloud) && currentProvider() === 'ollama',
    // the engine cannot tell where the chat's model runs (Ollama at a host that is neither here nor a known service)
    modelUnsure: Boolean(modelUnsure) && currentProvider() === 'ollama',
    placePending: Boolean(placePending) && currentProvider() === 'ollama',   // the engine has not said it yet
    compareUnsure: Boolean(compareModel) && Boolean(compareUnsure) && currentProvider() === 'ollama',
    imageCloudHost: imageFollowUp ? imageFollowUpCloud || null : null,
    webSearch: Boolean(useWebSearch) && !offline,
    webTask: Boolean(useWebTask) && Boolean(webTaskAvailable) && !offline,
  };
  const talk = useTalkMode({ token, workspaceId: activeWorkspace?.id, chatId, messages, isGenerating, onSendMessage, onStopGeneration, toast, cloudModel, reach });
  const terminalOff = terminalToggle(privacyLevel, t); // Confidential: the terminal chip is off, with the reason
  // what is typed and the image of the next question, kept per chat until it is sent (utils/drafts.js); the image
  // (docs/roadmap-2026-12.md, R2): { file, url }, pasted or chosen with the image button
  const { text, setText, typeText: keepTyped, textNow, image: pendingImage, setImage: setPendingImage } = useDraft(activeWorkspace?.id, chatId);
  const [isUploading, setIsUploading] = useState(false);
  const [isTemplatesOpen, setIsTemplatesOpen] = useState(false);
  const [secretAsk, setSecretAsk] = useState(false); // the text looks like a password, PIN, code, card number or IBAN
  // the picker of the second model is a mode of the chat (App.jsx): a new chat closes it (§54)
  const setComparePicking = onSetComparePicking;
  const [installedModels, setInstalledModels] = useState([]);
  const [modelPlaces, setModelPlaces] = useState({});   // where each of them runs (utils/modelPlace.js)
  const openComparePicker = async () => {
    setComparePicking(true);
    try {
      const res = await fetch('/api/v1/chat/models', { headers: token ? { Authorization: `Bearer ${token}` } : {} });
      const j = await res.json();
      // chat models only: no embedding models
      setInstalledModels((j.models || []).filter(m => !/embed|bge-|nomic|clip/i.test(m)));
      setModelPlaces(j.places || {});
    } catch {
      setInstalledModels([]);
    }
  };
  const fileInputRef = useRef(null);
  const imageInputRef = useRef(null);
  const textareaRef = useRef(null);
  const { isRecording, isTranscribing, duration: recordingDuration, toggleRecording, cancelRecording, dictationSent, lookForModel, live: liveWords, notes: dictationNotes } =
    useDictation({ token, workspaceId: activeWorkspace?.id, chat: draftKey(activeWorkspace?.id, chatId), textNow, setText, textareaRef });
  // Ctrl+Shift+Space opens Talk mode from anywhere on the page; when it is open, the hold button gets the focus again
  // (docs/design/live-voice.md section 10). Not while a dialog is open.
  const [talkFocus, setTalkFocus] = useState(0);
  // closing Talk gives the focus back to what had it before (the Talk button, or the place of the shortcut)
  const talkReturn = useRef(null);
  const closeTalk = () => {
    setTalking(false);
    const back = talkReturn.current;
    setTimeout(() => { if (back && back.isConnected && document.activeElement === document.body) back.focus(); }, 0);
  };
  useEffect(() => {
    const onKey = (e) => {
      if (!isTalkKey(e) || document.querySelector('[aria-modal="true"]')) return;
      e.preventDefault();
      if (talking) { setTalkFocus((n) => n + 1); return; }
      talkReturn.current = document.activeElement;
      if (isRecording || isTranscribing) cancelRecording();    // one microphone at a time
      setTalking(true);
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [talking, isRecording, isTranscribing]); // eslint-disable-line react-hooks/exhaustive-deps
  // more than one line in the message box: the pill shape softens to rounded corners
  const [multiline, setMultiline] = useState(false);

  const estimatedTokens = Math.max(1, Math.round(text.length / 4));
  // the direction of what is typed: most of its words decide, not the first letter (utils/bidi.js, boxDirection);
  // empty or without letters: the direction of the UI, so the placeholder reads right-to-left in Arabic and Persian
  const uiDir = pageDirection();
  const typed = boxDirection(text, uiDir);
  // what the box shows: a line whose first word has the other direction (a Persian line that starts with "StarkLLM",
  // an English line in Persian) gets an invisible mark in front, so each line reads in its own direction
  // (utils/bidi.js, withLineMarks); text itself never holds the marks
  const shown = withLineMarks(text, uiDir);
  // The box keeps its own value (defaultValue) and the page follows it: keys without a pause between them never wait for
  // the page to be drawn, so none is lost (utils/drafts.js, typeText). drawn: what the box held after the last key.
  const caretRef = useRef(null);
  const drawn = useRef('');
  const typeText = (e) => {
    const el = e.target;
    const raw = el.value;
    const before = textNow();
    let next = withoutLineMarks(raw);
    let caret = plainIndex(raw, el.selectionStart);
    if (next === before && raw !== drawn.current) {
      // only a mark went away: Backspace at the start of a line joins it to the line above, Delete takes the next letter
      const input = e.nativeEvent && e.nativeEvent.inputType;
      if (input === 'deleteContentBackward' && caret > 0) {
        next = before.slice(0, caret - 1) + before.slice(caret);
        caret -= 1;
      } else if (input === 'deleteContentForward' && caret < before.length) {
        next = before.slice(0, caret) + before.slice(caret + 1);
      }
    }
    if (next === before) {
      // nothing changed in the text: the box gets its marks back, the caret stays
      el.value = drawn.current = withLineMarks(before, uiDir);
      const at = shownIndex(before, uiDir, caret);
      el.setSelectionRange(at, at);
      return;
    }
    drawn.current = raw;
    caretRef.current = caret;
    keepTyped(next);
  };
  // after every drawing: the text of the chat is in the box, and after a key the caret is where it was in the text, past
  // the marks of the box
  useLayoutEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    if (el.value !== shown) el.value = shown;
    drawn.current = shown;
    const caret = caretRef.current;
    caretRef.current = null;
    if (caret === null || document.activeElement !== el) return;
    const at = shownIndex(text, uiDir, caret);
    if (el.selectionStart !== at || el.selectionEnd !== at) el.setSelectionRange(at, at);
  });

  // Auto-resize textarea
  useLayoutEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 200) + 'px';
    setMultiline(el.scrollHeight > 44);
  }, [text]);

  const formatDuration = (sec) => {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${m}:${s < 10 ? '0' : ''}${s}`;
  };

  const takeImage = (file) => {
    if (!file || !/^image\//.test(file.type)) return false;
    if (file.size > 20 * 1024 * 1024) { toast.error(t('This image cannot be used. Use a PNG, JPEG, WebP or GIF image of up to 20 MB.')); return true; }
    setPendingImage({ file, url: URL.createObjectURL(file) });
    return true;
  };

  const clearImage = () => setPendingImage(null);

  // force: the user saw the question about a secret in the text and sends it all the same
  const handleSend = (force = false) => {
    if (isGenerating) return;
    const written = textNow();
    if (force !== true && secretKind(written)) { setSecretAsk(true); return; } // asked first; the text stays in the box
    if (pendingImage && onSendImage) {
      dictationSent(written);
      onSendImage(written, pendingImage.file);
      setText('');
      clearImage();
      return;
    }
    if (written.trim()) {
      dictationSent(written);
      onSendMessage(written);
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

  const handleInsertTemplate = (templateContent, template) => {
    setText(prev => prev ? prev + '\n' + templateContent : templateContent);
    // a saved web task: the message is a task for StarkLLM's browser window again
    if (isWebTaskTemplate(template) && webTaskAvailable && !useWebTask && !offline) onToggleWebTask();
  };

  // the modes of the "+" menu (chat page F, issue #575): web task, compare models and the terminal; the terminal only
  // when "Show the terminal in the + menu" is on in Settings (utils/terminalSetting.js)
  const terminalState = terminalChip({ terminalFolder, useTerminal });
  const chooseTerminal = async () => {
    if (terminalState !== 'choose') { onToggleTerminal(); return; }
    const r = await onChooseTerminalFolder();
    if (r === 'unsuitable') toast.error(t('Choose a project folder, not a whole drive, your user folder or a system folder.'));
  };
  const modes = {};
  if (webTaskAvailable) {
    modes.webtask = { icon: <Compass size={18} />, label: t('Web task'), checked: Boolean(useWebTask), action: onToggleWebTask,
      description: t('Lucy does the task on websites in her own browser and asks before buying or sending.'),
      disabled: offline ? webToggle(privacyLevel, 'task', t).reason : '' };
  }
  if (onSetCompareModel) {
    modes.compare = { icon: <Columns2 size={18} />, label: t('Compare models'), checked: Boolean(compareModel || comparePicking),
      description: t('Ask a second model on this computer and see both answers.'),
      action: () => { if (compareModel || comparePicking) { onSetCompareModel(''); setComparePicking(false); } else openComparePicker(); } };
  }
  if (webTaskAvailable && onChooseTerminalFolder && terminalEnabled()) {
    modes.terminal = { icon: <TerminalSquare size={18} />, label: t('Terminal'), checked: terminalState === 'on', action: chooseTerminal,
      description: t('Works in one folder you choose and asks before every change.'), disabled: terminalOff.reason };
  }
  // the folders the knowledge base searches (Settings of the workspace): the gear beside the switch says it
  const kbScope = (() => {
    try {
      const ids = activeWorkspace?.active_kb_dir_ids ? JSON.parse(activeWorkspace.active_kb_dir_ids) : null;
      if (!Array.isArray(ids)) return { text: t('Searching all knowledge base folders') };
      if (ids.length === 0) return { text: t('Knowledge base search off (no folder chosen)'), none: true };
      return { text: ids.length === 1 ? t('Searching 1 knowledge base folder') : t('Searching {count} knowledge base folders', { count: ids.length }) };
    } catch {
      return { text: t('Searching all knowledge base folders') };
    }
  })();
  const webOff = webToggle(privacyLevel, 'search', t);

  return (
    <div className={styles.container}>
      {talking && <TalkPanel talk={talk} focusAsk={talkFocus} onClose={closeTalk}
        otherAnswer={otherAnswer && isGenerating} onStopOtherAnswer={onStopOtherAnswer} />}
      {cloudHost && (
        <div className={styles.aboveBox}>
          <button
            type="button"
            className={styles.cloudBadge}
            onClick={onOpenSettings}
            title={t('A cloud model provider is selected in Settings. Click to change it.')}
          >
            <Cloud size={14} />
            {t('Cloud: {host} receives your question and document passages', { host: cloudHost })}
          </button>
        </div>
      )}

      {/* the chat's model is one of Ollama's cloud models: the same line as for an online AI provider */}
      {!cloudHost && cloudModel && (
        <div className={styles.aboveBox}>
          <button
            type="button"
            className={styles.cloudBadge}
            onClick={onOpenSettings}
            title={t("Runs on Ollama's servers, not on this computer")}
            data-testid="cloud-model-badge"
          >
            <Cloud size={14} />
            {t('Cloud: {host} receives your question and document passages', { host: 'ollama.com' })}
          </button>
        </div>
      )}

      {pendingImage && (
        <div className={styles.imageChip} role="status">
          <img src={pendingImage.url} alt="" />
          <span>{t('The image goes with your question to a vision model on this computer.')}</span>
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
      <DictationNotes {...dictationNotes} />
      <LiveTranscript live={liveWords} />
      <NoticeQuestion chatId={chatId} />
      <div className={`${styles.inputWrapper} ${multiline ? styles.multiline : ''}`}>
        <ModeChips
          useWebTask={useWebTask} onToggleWebTask={onToggleWebTask}
          compareModel={compareModel} onSetCompareModel={onSetCompareModel} comparePicking={comparePicking} setComparePicking={setComparePicking} installedModels={installedModels} modelPlaces={modelPlaces}
          useTerminal={useTerminal} terminalFolder={terminalFolder}
          onClearTerminalFolder={() => { onClearTerminalFolder(); if (useTerminal) onToggleTerminal(); }}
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
            <span>{t(...workingText(dictationNotes.progress))}</span>
          </div>
        ) : (
          <textarea
            // empty: the direction of the UI; with text: the direction of most typed words, and each line its own
            // (perLine): the marks of the shown text make every line's first letter agree with its words
            dir={typed.dir || undefined}
            ref={textareaRef}
            className={`${styles.textarea} ${typed.dir ? styles.perLine : ''}`}
            defaultValue=""
            onChange={typeText}
            onKeyDown={handleKeyDown}
            onPaste={handlePaste}
            placeholder={pendingImage ? t('Ask about the image…') : t('Message StarkLLM or drop a file here...')}
            aria-label={t('Message to StarkLLM')}
            rows={1}
          />
        )}

        <div className={styles.boxRow}>
          {/* one "+" for everything that adds to the question (a file, an image, a prompt template) and for the modes
              (AddMenu.jsx) */}
          <AddMenu
            uploading={isUploading}
            onAddFile={handleFileClick}
            onAddImage={onSendImage ? () => imageInputRef.current?.click() : undefined}
            onAddTemplate={() => setIsTemplatesOpen(true)}
            modes={modes}
            modesNote={webTasksOffHere() && (t('Web tasks and the terminal are not available on the Mac yet.'))}
            tour={webTaskAvailable ? 'web-tasks' : undefined}
          />
          {/* the two sources of the answer: small switches whose words never change, the knob shows on or off */}
          {/* every button of the box explains itself when pointed at, reached with Tab or pressed long (HoverHint.jsx) */}
          <HintButton
            id="kb-toggle-btn"
            role="switch"
            aria-checked={Boolean(useKb)}
            className={styles.switch}
            onClick={onToggleKb}
            name={t('Knowledge Base')}
            text={t('When this is on, StarkLLM looks for the answer in the documents of your Knowledge Base.')}
          >
            <Database size={15} aria-hidden="true" className={styles.switchIcon} />
            <span className={styles.track} aria-hidden="true"><span className={styles.knob} /></span>
            <span className={styles.switchLabel}>{t('Knowledge Base')}</span>
          </HintButton>
          {useKb && (
            <HintButton
              className={`${styles.kbGear} ${kbScope.none ? styles.kbGearWarn : ''}`}
              onClick={onOpenKbSettings}
              name={t('Configure Workspace Knowledge Base filters')}
              text={kbScope.text}
            >
              <Settings size={15} aria-hidden="true" />
              {kbScope.none && <span className={styles.kbGearText}>{kbScope.text}</span>}
            </HintButton>
          )}
          {/* switched off (fully offline) a button gets no pointer events: the browser's own text says why */}
          <HintButton
            role="switch"
            aria-checked={Boolean(useWebSearch)}
            className={styles.switch}
            onClick={onToggleWebSearch}
            disabled={offline}
            aria-description={webOff.reason || undefined}
            title={offline ? webOff.reason : undefined}
            name={t('Web Search')}
            text={t('When this is on, StarkLLM searches the web for the answer. Your question goes to the search service.')}
          >
            <Globe size={15} aria-hidden="true" className={styles.switchIcon} />
            <span className={styles.track} aria-hidden="true"><span className={styles.knob} /></span>
            <span className={styles.switchLabel}>{t('Web Search')}</span>
          </HintButton>
          <span className={styles.grow} />
          <div className={styles.actions}>
            <HintButton
              className={`${styles.iconBtn} ${talking ? styles.recordingBtn : ''}`}
              onClick={(e) => { if (talking) { closeTalk(); return; } if (isRecording || isTranscribing) cancelRecording(); talkReturn.current = e.currentTarget; setTalking(true); }}   // one microphone at a time
              aria-expanded={talking}
              name={t('Talk')}
              shortcut={shortcutText(t('Ctrl+Shift+Space'))}
              text={t('Talk with StarkLLM: hold a button and speak, and hear the answer. Your voice stays on this computer.')}
            >
              <AudioLines size={22} />
            </HintButton>
            {(isRecording || isTranscribing) && (
              <HintButton className={styles.iconBtn} onClick={cancelRecording} name={t('Cancel recording')}>
                <X size={20} />
              </HintButton>
            )}
            {/* while recording, the button says "Stop" in words (2.5.0 acceptance test: a tester recorded 35 s before
                finding how to end it) */}
            <HintButton
              className={`${styles.iconBtn} ${isRecording ? styles.recordingBtn : ''}`}
              onPointerEnter={lookForModel} onFocus={lookForModel} onClick={toggleRecording}
              disabled={isTranscribing || talking}
              name={isRecording ? t('Stop recording') : t('Record voice message')}
              text={isRecording ? undefined : t('Speak instead of typing. StarkLLM writes your words into the message box.')}
            >
              {isRecording ? (
                <><Square size={18} color="red" fill="red" /><span className={styles.recordingStopLabel}>{t('Stop')}</span></>
              ) : <Mic size={22} />}
            </HintButton>
            {isGenerating ? (
              <HintButton className={`${styles.iconBtn} ${styles.stopBtn}`} onClick={pressSendOrStop} name={t('Stop generating')} text={t('Stops the answer that is being written.')}>
                <Square size={18} />
              </HintButton>
            ) : (
              <HintButton className={`${styles.iconBtn} ${styles.sendBtn}`} onClick={pressSendOrStop} name={t('Send message')} text={t('Sends your message. The Enter key does the same.')}>
                <Send size={20} />
              </HintButton>
            )}
          </div>
        </div>
      </div>

      {/* what a mode or a source that is on does, one muted line each under the box */}
      {useWebSearch && (
        <p className={styles.onlineNote} role="status">{t('Your question is sent to DuckDuckGo (if it does not answer, to Startpage, then Mojeek, then Wikipedia).')}</p>
      )}
      {useWebTask && (
        <p className={styles.onlineNote} role="status">
          {t('StarkLLM opens its own browser, Lucy by StarkLLM, and works on websites. It asks you before booking or sending anything. Paying, buying, money transfers and signing in are always your own steps: the task stops when it recognizes one.')}
          {webTaskBridge() && webTaskBridge().openBrowser && (
            <button
              type="button"
              className={styles.noteLink}
              onClick={async () => { const r = await webTaskBridge().openBrowser(); if (r && r.error === 'offline') toast.error(t('Web tasks are off while StarkLLM is fully offline')); }}
              title={t("Open Lucy by StarkLLM and use it yourself, with its own address bar")}
            >
              <Globe size={13} aria-hidden="true" /> {t('Open Lucy by StarkLLM')}
            </button>
          )}
        </p>
      )}
      {terminalFolder && useTerminal && (
        <p className={styles.onlineNote} role="status">{t('StarkLLM works in the folder {folder}. It asks you before each change of a file and each command.', { folder: terminalFolder.name })}</p>
      )}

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
        <span>{t('You are talking to an AI, not to a person. Answers can contain mistakes.')}</span>
      </div>

      <PromptTemplateModal 
        isOpen={isTemplatesOpen} 
        onClose={() => setIsTemplatesOpen(false)} 
        token={token} 
        onInsertTemplate={handleInsertTemplate} 
      />
      {secretAsk && (
        <ConfirmDialog
          title={t('This looks like a password, PIN or code')}
          message={t('StarkLLM does not need it in the chat: what you send here goes to the AI model and is saved with the chat. If a website asks for it, type it only in the website window.')}
          confirmLabel={t('Send anyway')}
          cancelLabel={t('Change the message')}
          onConfirm={() => { setSecretAsk(false); handleSend(true); }}
          onCancel={() => setSecretAsk(false)}
        />
      )}
    </div>
  );
}
