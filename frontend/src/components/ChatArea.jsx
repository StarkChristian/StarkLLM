import React, { useEffect, useRef, useState, useCallback } from 'react';
import StartPage from './StartPage';
import WebTaskCard from './WebTaskCard';
import SiteOffer from './SiteOffer';
import styles from './ChatArea.module.css';
import { 
  User, Volume2, Square, Database, Copy, Check, Globe, RefreshCw, 
  Edit2, Download, FileText, AlertTriangle,
  ThumbsUp, ThumbsDown, Zap, Cloud, FileDown, BrainCircuit, MessageCircleQuestion, Layers, Search
} from 'lucide-react';
import { useChatFollow } from '../hooks/useChatFollow';
import { useSteady } from '../hooks/useSteady';
import NewestButton from './NewestButton';
import RenderedText from './RenderedText';
import ChatDots from './ChatDots';
import ChatFind from './ChatFind';
import { shortcutText } from '../utils/shortcuts';
import { useChatMemory, ChatMemoryMeter, SummaryDivider, SummaryDialog, PinButton } from './ChatMemory';
import { canSummariseAt, dividerAfter, isPinned } from '../utils/chatMemory';
import RememberThis from './RememberThis';
import { TemporaryBanner } from './TemporaryChat';
import { BranchMenu, RewindNote } from './MessageBranch';
import { canBranchAt } from '../utils/chatRewind';
import AnswerOffers from './AnswerOffers';
import { RecallChips, RecallOffer } from './RecallChips';
import { splitMemorySources } from '../utils/memory';
import MarkdownIt from 'markdown-it';
import hljs from 'highlight.js';
import 'highlight.js/styles/github-dark.css';
import { useToast } from './Toast';
import ToolCallCard from './ToolCallCard';
import ToolResultNote from './ToolResultNote';
import { answerEnd, messageKey, withTimeoutEnd } from '../utils/chatTurn';
import { tookTooLong } from '../utils/slowAnswer';
import HintButton from './HoverHint';
import ReportAnswer from './ReportAnswer';
import { TOOL_RESULT_HEADINGS, lastAskedOf, malformedOf, toolResultAt, toolRunsOf } from '../utils/toolTurns';
import { parseToolCallJson } from '../utils/toolCallJson';
import { N8N_CLAIM_NOTE, N8N_STEPS_NOTE, N8N_STEP_LABELS } from '../utils/n8nClaim';
import { serverDate } from '../utils/time';
import { citedSources, sourceParts } from '../utils/sources';
import { chatHasOutsideData } from '../utils/outsideData';
import WebServiceNote from './WebServiceNote';
import SourceChipText from './SourceChipText';
import PhotoCheckNote from './PhotoCheckNote';
import { photoCheckRows } from '../utils/photoCheck';
import SourcesModal from './SourcesModal';
import DocumentViewerModal from './DocumentViewerModal';
import DocumentWarnings from './DocumentWarnings';
import { UI_LOCALE } from '../utils/locale';
import { isolate, pageDirection, splitAround, textDirection } from '../utils/bidi';
import { answerDirections } from '../utils/answerBidi';
import { t, tIn, answerLanguage } from '../i18n';
import { directionOf } from '../i18n/locales.js';
import { useReadAloud } from '../hooks/useReadAloud';
import VoiceOffer from './VoiceOffer';
import { blockRemoteImages, escapeHtml } from '../utils/markdown';
import { cjkEmphasis } from '../utils/markdownCjk';
import { boundLinkify } from '../utils/boundLinkify';
import { answerReadAloud, chatAnnouncement } from '../utils/announce';
import { menuKeys } from '../utils/menuKeys';
import { letterInAnswer } from '../utils/letterInAnswer';
import { openSideQuestions } from '../utils/sideQuestion';
import { opensDown } from '../utils/menuPlace';
import MemoryCard from './MemoryCard';
import { useMemoryCard } from '../hooks/useMemoryCard';

// The text of a source chip under an answer: label, file names and places, each isolated, in the language and
// direction of the answer (components/SourceChipText.js)
function SourceChip({ label, labels, lang }) {
  return <SourceChipText label={label} sources={labels.map((l) => sourceParts(l, lang))} lang={lang} dir={directionOf(lang)} />;
}

// why an answer is not whole (utils/chatTurn.js, answerEnd)
// in the language of the answer (tIn), like the other notices inside it
const answerEndText = (ended, lang) => ({
  stopped: tIn(lang, 'You stopped this answer.'),
  'stopped-before': tIn(lang, 'You stopped this answer before it began.'),
  timeout: tIn(lang, 'This answer stopped because the AI model wrote nothing for three minutes. Please try again.'),
  incomplete: tIn(lang, 'This answer is not complete: StarkLLM was closed, or the connection ended, while it was being written.'),
  error: tIn(lang, 'This answer is not complete: the AI model ended with an error.'),
  generating: tIn(lang, 'This answer is still being written.'),
})[ended];


// The engine without Docker has no code runner (owner decision 2026-11-16): /api/v1/version says so, and the "Run"
// button is not shown. Until the answer is in, the button is shown; the engine refuses then with a clear message.
let codeRunnerAvailable = true;
fetch('/api/v1/version')
  .then((r) => (r.ok ? r.json() : null))
  .then((j) => { if (j && j.code_runner === false) codeRunnerAvailable = false; })
  .catch(() => {});

const md = new MarkdownIt({
  html: false,
  linkify: true,
  typographer: true,
  highlight: function (str, lang) {
    const validLang = lang && hljs.getLanguage(lang) ? lang : '';
    const displayLang = validLang || 'code';
    let highlightedCode = '';
    
    if (validLang) {
      try {
        highlightedCode = hljs.highlight(str, { language: validLang, ignoreIllegals: true }).value;
      } catch {
        highlightedCode = md.utils.escapeHtml(str);
      }
    } else {
      highlightedCode = md.utils.escapeHtml(str);
    }

    const encoded = encodeURIComponent(str);
    const isRunnable = codeRunnerAvailable && ['python', 'py', 'python3'].includes((validLang || '').toLowerCase());
    const runBtn = isRunnable ? `<button class="run-code-btn" data-lang="${validLang}" data-code="${encoded}" title="${escapeHtml(t('Run code in local Python sandbox'))}"><svg width="11" height="11" viewBox="0 0 24 24" fill="currentColor"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg><span>${escapeHtml(t('Run'))}</span></button>` : '';

    return `<div class="code-block-wrapper"><div class="code-block-header"><span class="code-block-lang">${displayLang}</span><div class="code-block-actions">${runBtn}<button class="copy-code-btn" data-code="${encoded}" title="${escapeHtml(t('Copy code'))}"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg><span>${escapeHtml(t('Copy'))}</span></button></div></div><pre><code class="hljs ${validLang}">${highlightedCode}</code></pre></div>`;
  }
});
// Only real links: with fuzzy links on, a file name like 'card.md' became http://card.md (a Moldovan domain).
md.linkify.set({ fuzzyLink: false, fuzzyEmail: false });
boundLinkify(md);
blockRemoteImages(md);
cjkEmphasis(md); // **bold** next to 「」、。 in Chinese and Japanese (§54)
// every paragraph, heading, list item, table cell and block quote of an answer gets its own direction, lists and
// tables theirs, and Latin terms, numbers with units, file names, addresses and quotations of the other direction
// stay in their order (utils/answerBidi.js)
answerDirections(md);

// what the engine does before the first word of the answer (utils/streamStatus.js); null: it is only writing
function waitingFor(msg, t) {
  // after a minute it says how long it has been loading: the page waits up to ten (utils/streamStatus.js, 2.10 S1)
  if (msg.streamStatus === 'model_loading') {
    return msg.loadingMinutes >= 1 ? t('The model is loading… ({minutes} min so far)', { minutes: msg.loadingMinutes }) : t('The model is loading…');
  }
  // the older messages are summarised first, when they would leave what the model reads (long chats)
  if (msg.streamStatus === 'summarizing') return t('Summarizing… This takes about as long as an answer.');
  // Ollama stopped while the app was open: the engine starts it once and asks again (backend ollama_restart.py)
  if (msg.streamStatus === 'ollama_starting') return t('Starting Ollama (the local AI runtime)…');
  return null;
}

// "Keep the first answer (qwen3:8b)": the model name in <bdi>, so its brackets and colon stay with it in Arabic and
// Persian
function withModel(template, model) {
  const [before, after] = splitAround(template, 'model');
  return <>{before}<bdi>{model}</bdi>{after}</>;
}

function parseContentWithToolCalls(content) {
  if (!content || typeof content !== 'string') return [{ type: 'text', text: '' }];

  // Tight fence: ```tool_call\n{...}\n``` or <tool_call>{...}</tool_call>
  const toolRegex = /(?:```(?:tool_call)\s*\n?([\s\S]*?)\n?```|<tool_call>\s*([\s\S]*?)\s*<\/tool_call>)/;
  const match = content.match(toolRegex);

  if (!match) {
    return [{ type: 'text', text: content }];
  }

  const rawJson = (match[1] || match[2] || '').trim();
  const index = match.index;
  const matchLength = match[0].length;

  const before = content.slice(0, index);
  const after = content.slice(index + matchLength);

  let parsed = null;
  let isBroken = false;

  // near-misses of small models (a comma before }, ```json fences, a } missing at the end) are mended (toolCallJson.js)
  const read = rawJson ? parseToolCallJson(rawJson) : { error: 'empty' };
  parsed = read.error ? null : read.value;
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed) || !parsed.name || typeof parsed.name !== 'string') {
    isBroken = true;
    parsed = null;
  }

  const segments = [];
  if (before) segments.push({ type: 'text', text: before });
  segments.push({
    type: 'tool_call',
    raw: rawJson,
    parsed: parsed,
    isBroken: isBroken
  });
  if (after) {
    segments.push(...parseContentWithToolCalls(after));
  }

  return segments;
}

// written in the last minutes, not an old answer that was opened again
function isFresh(msg) {
  const at = msg.timestamp instanceof Date ? msg.timestamp : serverDate(msg.created_at || msg.timestamp);
  const ms = at ? Number(at) : NaN;
  return !Number.isFinite(ms) || Date.now() - ms < 5 * 60 * 1000;
}

// documents, mails or web pages were read for an answer of this chat
// documents, mails, web pages, web tasks or pictures were read into this chat (utils/outsideData.js)
const hasContent = chatHasOutsideData;

// One message. It is drawn again only when one of its props changed, so hand on nothing that is new with every drawing of
// the chat: no object or function made on the spot (useSteady), no state of another message.
const ChatMessageRenderer = React.memo(({
  msg: given,
  i,
  photoCheck,
  editing,
  editText,
  setEditText,
  handleCancelEdit,
  handleSaveEdit,
  copied,
  handleCopy,
  handleStartEdit,
  onEdit,
  onRegenerate,
  playing,
  playAudio,
  voiceOffer,
  setVoiceOffer,
  onRetryMessage,
  workspaceId,
  token,
  onSendToolResult,
  onFeedback,
  onInspectSources,
  webTaskActions,
  siteActions,
  onOpenModelHub,
  isGenerating,
  onExportAnswer,
  onKeepCompared,
  onRemember,
  onOpenMemory,
  onOpenChat,
  onSummariseUpTo,
  pinned,
  onPin,
  onRewind,
  onFork,
  chatId,
  isLatest,
  toolResult,
  chatContent,
  toolRuns,
  malformed = 0,
  asked = ''
}) => {
  const msg = withTimeoutEnd(given); // a timed-out answer: its own note, not "You stopped this answer"
  const [exportOpen, setExportOpen] = useState(false);
  const [exportDown, setExportDown] = useState(false);   // utils/menuPlace.js
  // the answer of a web task is text of the web and never a tool call
  const contentSegments = msg.role === 'assistant' && !msg.webTask && !(msg.sources && msg.sources.web_task) ? parseContentWithToolCalls(msg.content) : null;
  const [localFeedback, setLocalFeedback] = useState(msg.feedback || null);
  const mem = splitMemorySources(msg.memorySources);     // saved facts, quoted earlier chats, the offer to look into them

  const handleFeedback = useCallback(async (value) => {
    if (!msg.id || !token) return;
    const newVal = localFeedback === value ? null : value; // toggle off
    setLocalFeedback(newVal);
    try {
      await fetch(`/api/v1/chat/message/${msg.id}/feedback`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({ feedback: newVal }),
      });
      if (onFeedback) onFeedback(msg.id, newVal);
    } catch (e) {
      console.error('Feedback error', e);
    }
  }, [msg.id, token, localFeedback, onFeedback]);

  const shown = citedSources(msg);
  const ended = answerEnd(msg);
  // no text of the answer at all: the note stands in its place
  const endOnly = ended === 'stopped-before' || (ended === 'timeout' && !msg.content.trim());
  // The notices, warnings and tips of an answer follow the language of the answer (kept with it by the engine), not
  // of the interface; the bubble has its direction set explicitly (the direction of its words, else of that language),
  // never the browser's first-letter rule: a paragraph that began with a Latin file name became left to right.
  const lang = answerLanguage(msg);
  const bubbleDir = textDirection(msg.content, pageDirection()) || (msg.role === 'assistant' ? directionOf(lang) : pageDirection());

  // a tool result StarkLLM sent to the assistant: not a bubble of the user ("You wrote: …", §53), but a folded card
  if (toolResult) return <ToolResultNote tool={toolResult.tool} body={toolResult.body} />;

  return (
    <div className={`${styles.messageWrapper} ${msg.role === 'user' ? styles.user : ''} ${msg.role === 'system' ? styles.system : ''}`}>
      {msg.role !== 'system' && (
        msg.role === 'user' ? (
          <div className={styles.avatar} aria-hidden="true"><User size={20} /></div>
        ) : (
          // Lucy, the app's mascot, answers (owner, 2.8: not a generic robot icon); public/lucy-avatar.svg is her head
          <div className={`${styles.avatar} ${styles.assistantAvatar}`}>
            <img src="/lucy-avatar.svg" alt={t('Lucy, the StarkLLM robot')} width="30" height="30" className={styles.lucyAvatar} draggable="false" />
          </div>
        )
      )}
      
      <div 
        className={`${styles.content} ${msg.role !== 'system' && bubbleDir === 'rtl' ? styles.rtl : ''}`}
        dir={msg.role !== 'system' ? bubbleDir : undefined}
        style={msg.role === 'system' ? { fontStyle: 'italic', color: 'var(--text-secondary)', background: 'transparent', border: 'none', margin: '0 auto' } : {}}
      >
        {msg.role !== 'system' && <span className="sr-only">{msg.role === 'user' ? t('You wrote:') : t('StarkLLM answered:')}</span>}
        {msg.isError ? null : msg.role !== 'system' ? (
          editing ? (
            <div className={styles.editContainer}>
              <textarea 
                className={styles.editInput} 
                value={editText} 
                onChange={e => setEditText(e.target.value)}
                autoFocus
                rows={Math.min(10, editText.split('\n').length + 1)}
              />
              <div className={styles.editActions}>
                <button className={styles.editCancelBtn} onClick={handleCancelEdit}>{t('Cancel')}</button>
                <button className={styles.editSaveBtn} onClick={() => handleSaveEdit(i)}>{t('Save & Submit')}</button>
              </div>
            </div>
          ) : msg.webTask && msg.content === '' ? (
            <WebTaskCard task={msg.webTask} {...(webTaskActions || {})} />
          ) : endOnly ? (
            <div className={styles.answerEnd} lang={lang} dir={directionOf(lang)}>{answerEndText(ended, lang)}</div>
          ) : msg.role === 'assistant' && msg.content === '' ? (
            <div className={styles.thinking} role="img"
              aria-label={waitingFor(msg, t) || t('StarkLLM is writing the answer…')}>
              <span className={styles.dot}></span>
              <span className={styles.dot}></span>
              <span className={styles.dot}></span>
              {/* the engine waited 20 s for the model's first word (utils/streamStatus.js, 2.8.1) */}
              {waitingFor(msg, t) && <span className={styles.loadingNote} aria-hidden="true">{waitingFor(msg, t)}</span>}
            </div>
          ) : (
            <>
              {msg.webTask && <WebTaskCard task={msg.webTask} {...(webTaskActions || {})} />}
              {msg.role === 'assistant' && msg.warnings && msg.warnings.length > 0 && (
                <DocumentWarnings warnings={msg.warnings} lang={lang} />
              )}
              {msg.image && <img src={msg.image} alt={msg.imageName || ''} className={styles.questionImage} />}
              {msg.imageModel && <div className={styles.imageModel}>{tIn(lang, 'Answered from the image by {model}', { model: isolate(msg.imageModel) })}</div>}
              {contentSegments ? (
                contentSegments.map((seg, sIdx) => {
                  if (seg.type === 'tool_call') {
                    return (
                      <ToolCallCard
                        key={sIdx}
                        parsedCall={seg.parsed}
                        isBrokenJson={seg.isBroken}
                        rawCallText={seg.raw}
                        workspaceId={workspaceId}
                        token={token}
                        onSendToolResult={onSendToolResult}
                        chatId={chatId}
                        isLatest={isLatest}
                        content={chatContent}
                        fresh={isFresh(msg)}
                        toolRuns={toolRuns}
                        asked={asked}
                        malformed={malformed}
                        lang={lang}
                      />
                    );
                  }
                  return seg.text ? (
                    <RenderedText key={sIdx} dir={bubbleDir} lang={msg.role === 'assistant' ? lang : undefined} data-side-ask={msg.role === 'assistant' ? '' : undefined} md={md} text={seg.text} />
                  ) : null;
                })
              ) : (
                <RenderedText dir={bubbleDir} lang={msg.role === 'assistant' ? lang : undefined} data-side-ask={msg.role === 'assistant' ? '' : undefined} md={md} text={msg.content} />
              )}
              {msg.webTaskOffer && webTaskActions && webTaskActions.onRunAsTask && <div className={styles.compareButtons}><button type="button" className={styles.comparePrimary} onClick={() => webTaskActions.onRunAsTask(msg.webTaskOffer)}>{t('Run as a web task')}</button></div>}
              {siteActions && msg.role === 'assistant' && (msg.siteOffer || (msg.webProblem && !msg.isError && msg.content)) && <SiteOffer offer={msg.siteOffer} search={msg.webProblem} actions={siteActions} disabled={isGenerating} />}
              {msg.answeredBy && <div className={styles.compareNote}>{withModel(t('Answer of {model}'), msg.answeredBy)}</div>}
              {msg.compare && (
                <div className={styles.compareBox}>
                  <div className={styles.compareHead}>
                    <strong>{withModel(t('Second answer: {model}'), msg.compare.model)}</strong>
                    {msg.compare.status === 'done' && <span>{t('{sec} s · {speed} tok/s', { sec: Number(msg.compare.timeSec), speed: Number(msg.compare.tokPerSec) })}</span>}
                    {msg.compare.status === 'running' && !msg.compare.content && <span>{t('Waiting for the second model…')}</span>}
                    {msg.compare.status === 'error' && <span>{t('The second model did not answer.')}</span>}
                    {msg.compare.status === 'stopped' && <span>{t('Stopped')}</span>}
                  </div>
                  {msg.compare.content && <RenderedText dir="auto" md={md} text={msg.compare.content} />}
                  {msg.compare.status !== 'running' && onKeepCompared && (
                    <div className={styles.compareButtons}>
                      <button type="button" onClick={() => onKeepCompared(i, false)}>
                        {msg.compare.primaryModel ? withModel(t('Keep the first answer ({model})'), msg.compare.primaryModel) : t('Keep the first answer')}
                      </button>
                      {/* 2.7.0 rc6: this button was an empty white box (white text on a light accent); its text now
                          names the second model and uses the text colour of each theme for the accent (--on-accent) */}
                      {msg.compare.status === 'done' && (
                        <button type="button" className={styles.comparePrimary} onClick={() => onKeepCompared(i, true)}>
                          {msg.compare.model ? withModel(t('Keep the second answer ({model})'), msg.compare.model) : t('Keep the second answer')}
                        </button>
                      )}
                    </div>
                  )}
                </div>
              )}

              {msg.role === 'assistant' && ((shown.ws && shown.ws.length > 0) || (shown.kb && shown.kb.length > 0) || (msg.webSources && msg.webSources.length > 0) || msg.webService || msg.cloudHost || mem.memories.length > 0 || mem.chats.length > 0) && (
                <div className={styles.sourcesContainer}>
                  {mem.memories.length > 0 && (
                    <button
                      type="button"
                      className={`${styles.sourceGroup} ${styles.memorySource}`}
                      title={`${t('Memories this answer used. Click to see and change them.')}\n${mem.memories.map((m) => `• ${m.text}`).join('\n')}`}
                      onClick={() => onOpenMemory && onOpenMemory()}
                    >
                      <BrainCircuit size={11} className={styles.sourceIcon} />
                      <span>{t('Memory')}: {mem.memories.map((m) => (m.text.length > 60 ? `${m.text.slice(0, 60)}…` : m.text)).join(' | ')}</span>
                    </button>
                  )}
                  <RecallChips chats={mem.chats} onOpenChat={onOpenChat} />
                  {msg.cloudHost && (
                    <div className={styles.sourceGroup} title={t('This answer was generated by a cloud model provider, not on this computer')}>
                      <Cloud size={11} className={styles.sourceIcon} />
                      <span>{t('Answered by {host} (cloud)', { host: isolate(msg.cloudHost) })}</span>
                    </div>
                  )}
                  {shown.ws && shown.ws.length > 0 && (
                    <button
                      type="button"
                      className={styles.sourceGroup}
                      title={t('Show the passages this answer is based on')}
                      onClick={() => onInspectSources && onInspectSources(msg, shown.ws)}
                    >
                      <Database size={11} className={styles.sourceIcon} />
                      <SourceChip label={tIn(lang, 'Documents')} labels={shown.ws} lang={lang} />
                    </button>
                  )}
                  {shown.kb && shown.kb.length > 0 && (
                    <button
                      type="button"
                      className={styles.sourceGroup}
                      title={t('Show the passages this answer is based on')}
                      onClick={() => onInspectSources && onInspectSources(msg, shown.kb)}
                    >
                      <Database size={11} className={styles.sourceIcon} />
                      <SourceChip label={tIn(lang, 'Knowledge base')} labels={shown.kb} lang={lang} />
                    </button>
                  )}
                  {msg.webSources && msg.webSources.length > 0 && (
                    msg.webSources.map((src, si) => {
                      const title = typeof src === 'string' ? src : src.title;
                      const url = typeof src === 'string' ? '' : src.url;
                      let domain = '';
                      try { domain = new URL(url).hostname.replace('www.', ''); } catch {}
                      return url ? (
                        <a
                          key={si}
                          href={url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className={styles.webSourceLink}
                          title={url}
                        >
                          <Globe size={11} />
                          <span className={styles.webSourceTitle} dir="auto">{title}</span>
                          {domain && <bdi className={styles.webSourceDomain}>{domain}</bdi>}
                        </a>
                      ) : (
                        <div key={si} className={styles.sourceGroup} style={{ backgroundColor: 'rgba(16, 185, 129, 0.06)', borderColor: 'rgba(16, 185, 129, 0.2)', color: 'var(--success)' }}>
                          <Globe size={11} style={{ color: 'var(--success)' }} />
                          <span>{title}</span>
                        </div>
                      );
                    })
                  )}
                  <WebServiceNote own={msg.webService} lang={lang} styles={styles} />
                </div>
              )}
              {msg.role === 'assistant' && mem.offer && <RecallOffer workspaceId={workspaceId} token={token} />}
            </>
          )
        ) : (
          msg.content
        )}

        {photoCheck && <PhotoCheckNote lang={lang} numbers={msg.photoUnsure} />}
        {msg.role === 'assistant' && msg.unverifiedQuotes?.length > 0 && (
          <div className={styles.chatErrorBox} lang={lang} dir={directionOf(lang)} style={{ borderColor: 'rgba(245,158,11,0.35)', background: 'rgba(245,158,11,0.08)', color: '#b45309' }}>
            <AlertTriangle size={14} className={styles.chatErrorIcon} />
            <span style={{ flex: 1 }}>
              {tIn(lang, 'StarkLLM did not find these quoted words in the documents. Check them before you rely on them:')}
              {msg.unverifiedQuotes.map((q, qi) => <bdi key={qi} dir="auto" style={{ display: 'block', fontStyle: 'italic', marginTop: 4 }}>“{q}”</bdi>)}
            </span>
          </div>
        )}

        {msg.role === 'assistant' && msg.n8nClaim && (
          <div className={styles.chatErrorBox} role="note" lang={lang} dir={directionOf(lang)} style={{ borderColor: 'rgba(245,158,11,0.35)', background: 'rgba(245,158,11,0.08)', color: '#b45309' }}>
            <AlertTriangle size={14} className={styles.chatErrorIcon} />
            <span style={{ flex: 1 }}>{tIn(lang, N8N_CLAIM_NOTE)}</span>
          </div>
        )}

        {msg.role === 'assistant' && !msg.n8nClaim && Array.isArray(msg.n8nSteps) && msg.n8nSteps.length > 0 && (
          <div className={styles.chatErrorBox} role="note" lang={lang} dir={directionOf(lang)} style={{ borderColor: 'rgba(245,158,11,0.35)', background: 'rgba(245,158,11,0.08)', color: '#b45309' }}>
            <AlertTriangle size={14} className={styles.chatErrorIcon} />
            <span style={{ flex: 1 }}>{tIn(lang, N8N_STEPS_NOTE, { steps: msg.n8nSteps.map((k) => tIn(lang, N8N_STEP_LABELS[k] || k)).join(', ') })}</span>
          </div>
        )}

        {ended && !endOnly && <div className={styles.answerEnd} role="note" lang={lang} dir={directionOf(lang)}>{answerEndText(ended, lang)}</div>}
        {/* the answer took too long on this computer: a faster model is one click away (utils/slowAnswer.js) */}
        {onOpenModelHub && !isGenerating && tookTooLong(msg) && <button type="button" className={styles.chatRetryBtn} onClick={onOpenModelHub}>{t('Open StarkLLM Model Hub')}</button>}

        {msg.isError && (
          <div className={styles.chatErrorBox}>
            <AlertTriangle size={14} className={styles.chatErrorIcon} />
            <span style={{flex: 1}}>{msg.content}</span>
            {onRetryMessage && msg.failedText && (
              <button 
                className={styles.chatRetryBtn} 
                onClick={() => onRetryMessage(msg.failedText)}
              >
                <RefreshCw size={12} /> {t('Retry')}
              </button>
            )}
          </div>
        )}
        
        {msg.role !== 'system' && !msg.isError && msg.content.length > 0 && (
          <div className={styles.messageActions}>
              <HintButton 
                className={`${styles.actionBtn} ${copied ? styles.success : ''}`}
                onClick={() => handleCopy(msg.content, i)}
                name={t('Copy to clipboard')}
              >
                {copied ? <Check size={14} /> : <Copy size={14} />}
              </HintButton>
              
              {onRemember && !msg.greeting && (
                <HintButton
                  className={styles.actionBtn}
                  onClick={() => onRemember(msg)}
                  name={t('Remember this')} text={t('StarkLLM keeps this text and uses it in later chats. You can shorten it first.')}
                >
                  <BrainCircuit size={14} />
                </HintButton>
              )}

              {msg.role === 'user' && !editing && onEdit && (
                <HintButton 
                  className={styles.actionBtn} 
                  onClick={() => handleStartEdit(i, msg.content)}
                  name={t('Edit message')}
                >
                  <Edit2 size={14} />
                </HintButton>
              )}

              {onSummariseUpTo && (
                <HintButton className={styles.actionBtn} onClick={() => onSummariseUpTo(msg.id)} name={t('Summarize everything up to here')} text={t('From then on, the AI reads a short summary of the older messages. They all stay here for you.')}>
                  <Layers size={14} />
                </HintButton>
              )}
              {onPin && <PinButton pinned={pinned} onPin={onPin} id={msg.id} className={styles.actionBtn} />}
              {onRewind && <BranchMenu index={i} isQuestion={msg.role === 'user'} onRewind={onRewind} onFork={onFork} />}

              {msg.role === 'assistant' && onRegenerate && (
                <HintButton 
                  className={styles.actionBtn} 
                  onClick={() => onRegenerate(i)}
                  name={t('Regenerate response')} text={t('The AI answers the same question once more.')}
                >
                  <RefreshCw size={14} />
                </HintButton>
              )}

              {msg.role === 'assistant' && msg.content.length > 0 && (
                <>
                  <HintButton
                    className={`${styles.actionBtn} ${localFeedback === 'positive' ? styles.feedbackActive : ''}`}
                    onClick={() => handleFeedback('positive')}
                    name={t('Good response')}
                    style={localFeedback === 'positive' ? { color: 'var(--success)', background: 'rgba(16,185,129,0.12)' } : {}}
                  >
                    <ThumbsUp size={14} />
                  </HintButton>
                  <HintButton
                    className={`${styles.actionBtn} ${localFeedback === 'negative' ? styles.feedbackActive : ''}`}
                    onClick={() => handleFeedback('negative')}
                    name={t('Bad response')}
                    style={localFeedback === 'negative' ? { color: 'var(--danger)', background: 'rgba(239,68,68,0.12)' } : {}}
                  >
                    <ThumbsDown size={14} />
                  </HintButton>
                  <ReportAnswer msg={msg} token={token} className={styles.actionBtn} />
                </>
              )}
              
              {msg.role === 'assistant' && onExportAnswer && (
                <span style={{ position: 'relative', display: 'inline-flex' }}>
                  <HintButton
                    className={styles.actionBtn}
                    onClick={(e) => { setExportDown(opensDown(e.currentTarget, 160)); setExportOpen(!exportOpen); }}
                    name={t('Save this answer as Word or PDF')}
                    aria-haspopup="menu"
                    aria-expanded={exportOpen}
                  >
                    <FileDown size={14} />
                  </HintButton>
                  {exportOpen && (
                    <span className={`${styles.answerExportMenu} ${exportDown ? styles.answerMenuDown : ''}`} role="menu" aria-label={t('Save this answer as Word or PDF')} onKeyDown={(e) => menuKeys(e, () => setExportOpen(false))}>
                      <button role="menuitem" onClick={() => { setExportOpen(false); onExportAnswer(i, 'docx'); }}>{t('Word document (.docx)')}</button>
                      <button role="menuitem" onClick={() => { setExportOpen(false); onExportAnswer(i, 'pdf'); }}>{t('PDF (.pdf)')}</button>
                      {letterInAnswer(msg.content) && (
                        <>
                          <button role="menuitem" onClick={() => { setExportOpen(false); onExportAnswer(i, 'docx', true); }}>{t('Only the letter, Word (.docx)')}</button>
                          <button role="menuitem" onClick={() => { setExportOpen(false); onExportAnswer(i, 'pdf', true); }}>{t('Only the letter, PDF (.pdf)')}</button>
                        </>
                      )}
                    </span>
                  )}
                </span>
              )}

              {msg.role === 'assistant' && msg.content.length > 0 && (
                <HintButton 
                  className={`${styles.actionBtn} ${playing ? styles.playing : ''}`} 
                  onClick={() => playAudio(msg.content, i)}
                  name={playing ? t('Stop audio') : t('Play audio')}
                >
                  {playing ? <Square size={14} fill="currentColor" /> : <Volume2 size={14} />}
                </HintButton>
              )}
            </div>
          )}
        </div>
      {voiceOffer && <VoiceOffer offer={voiceOffer} token={token} onClose={() => setVoiceOffer(null)} onReady={(voice) => playAudio(msg.content, i, voice)} />}
      {msg.role !== 'system' && (
        <div className={styles.metaRow} data-find-skip>
          {msg.timestamp && (
            <span className={styles.timestamp}>
              {serverDate(msg.timestamp).toLocaleTimeString(UI_LOCALE, { hour: '2-digit', minute: '2-digit' })}
            </span>
          )}
          {msg.speedStats && msg.role === 'assistant' && (
            <span className={styles.speedBadge} title={t('Speed: {speed} tok/s, about {tokens} tokens in {sec} s', { speed: Number(msg.speedStats.tokPerSec), tokens: Number(msg.speedStats.tokens), sec: Number(msg.speedStats.timeSec) })}>
              <Zap size={11} className={styles.speedZap} />
              <bdi>{t('{speed} tok/s', { speed: Number(msg.speedStats.tokPerSec) })}</bdi>
              <span className={styles.speedDot}>•</span>
              <bdi>{t('{count} tok', { count: Number(msg.speedStats.tokens) })}</bdi>
            </span>
          )}
          {msg.role === 'assistant' && msg.content && (() => {
            const wordCount = msg.content.trim().split(/\s+/).filter(Boolean).length;
            if (wordCount < 80) return null;
            return (
              <span className={styles.speedBadge} style={{ background: 'rgba(140, 20, 252,0.08)', borderColor: 'rgba(140, 20, 252,0.2)', color: 'var(--accent-bright)' }}>
                {t('{count} words', { count: wordCount.toLocaleString(UI_LOCALE) })}
              </span>
            );
          })()}
        </div>
      )}
    </div>
  );
});

export default function ChatArea({
  messages,
  onRegenerate,
  onEdit,
  onExport,
  onExportAnswer,
  onKeepCompared,
  onSummarize,
  onRetryMessage,
  onSelectStarter,
  workspaceId,
  chatId,
  temporary,
  onUpload,
  newestDocument,
  token,
  webTaskActions,
  siteActions,
  onOpenMemory,
  onOpenModelHub,
  onOpenChat,
  onRewind,
  onFork,
  rewound,
  onUndoRewind,
  isGenerating = false
}) {
  const toast = useToast();
  // the AI's memory of a long chat: meter, divider where the summary ends, the summary dialog (ChatMemory.jsx)
  const memory = useChatMemory({ chatId, token, isGenerating, toast, onOpenChat, workspaceId });
  const dividerAt = dividerAfter(messages, memory.ctx);
  // memory step 3: when the user leaves this chat or pauses, a small card offers what StarkLLM noticed (MemoryCard.jsx)
  const memoryCard = useMemoryCard({ token, workspaceId, chatId, messageCount: messages.length });
  // screen readers: one line when an answer starts, the answer once when it is finished (not every streamed token)
  const [announcement, setAnnouncement] = useState('');
  const wasGenerating = useRef(isGenerating);
  const announcedChat = useRef(chatId);
  useEffect(() => {
    // another chat: what the line said belongs to the chat before (its answer goes on there)
    if (announcedChat.current !== chatId) {
      announcedChat.current = chatId;
      wasGenerating.current = isGenerating;
      setAnnouncement(isGenerating ? t('StarkLLM is writing the answer…') : '');
      return;
    }
    const said = chatAnnouncement(wasGenerating.current, isGenerating, messages[messages.length - 1], {
      writing: t('StarkLLM is writing the answer…'),
      answer: t('Answer: {answer}'),
    }, answerReadAloud());   // not over Talk mode's own voice
    wasGenerating.current = isGenerating;
    if (said !== null) setAnnouncement(said);
  }, [isGenerating, messages, chatId]);
  // the end stays in view while an answer grows, until the reader scrolls up; follow.goTo(key) goes to one message
  const follow = useChatFollow({ messages, chatId });
  const [finding, setFinding] = useState(false); // find in this chat (Ctrl+F, ChatFind.jsx)
  const openFind = useCallback(() => setFinding(true), []);
  const closeFind = useCallback(() => setFinding(false), []);
  
  const [buttons, setButtons] = useState(null); // the column of the chat buttons: the dots fold into it (ChatDots.jsx)
  const { playingIndex, playAudio, voiceOffer, setVoiceOffer } = useReadAloud({ token, toast, chatId, messages, isGenerating });
  const [copiedIndex, setCopiedIndex] = useState(null);
  const [showExportMenu, setShowExportMenu] = useState(false);
  const [editingIndex, setEditingIndex] = useState(null);
  // for the cards of tools: what is in this chat, and how many ran by themselves since the last question
  const chatContent = hasContent(messages);
  const toolRuns = toolRunsOf(messages);
  const asked = lastAskedOf(messages);
  const malformed = malformedOf(messages);
  const [editText, setEditText] = useState("");
  const [inspectingSource, setInspectingSource] = useState(null);
  const [viewing, setViewing] = useState(null);
  const [remembering, setRemembering] = useState(null); // the message "Remember this" was clicked on

  const loadEvidence = useCallback(async (msg) => {
    if (!chatId || !token) return null;
    const res = await fetch(`/api/v1/chat/session/${chatId}`, { headers: { Authorization: `Bearer ${token}` } });
    if (!res.ok) return null;
    const data = await res.json();
    const answers = (data.messages || []).filter((m) => m.role === 'assistant' && m.sources && m.sources.evidence);
    const same = answers.filter((m) => (m.content || '').trim() === (msg.content || '').trim());
    const match = same[same.length - 1] || answers[answers.length - 1];
    return match ? match.sources.evidence : null;
  }, [chatId, token]);

  useEffect(() => {
    const handleCopyCodeClick = (e) => {
      const btn = e.target.closest('.copy-code-btn');
      if (!btn) return;
      const encoded = btn.getAttribute('data-code');
      if (!encoded) return;
      try {
        const code = decodeURIComponent(encoded);
        navigator.clipboard.writeText(code);
        const span = btn.querySelector('span');
        if (span) {
          const originalText = span.textContent;
          span.textContent = t('Copied!');
          btn.classList.add('copied');
          setTimeout(() => {
            span.textContent = originalText;
            btn.classList.remove('copied');
          }, 2000);
        }
      } catch (err) {
        console.error('Failed to copy code snippet:', err);
      }
    };

    const handleRunCodeClick = async (e) => {
      const btn = e.target.closest('.run-code-btn');
      if (!btn) return;
      const encoded = btn.getAttribute('data-code');
      const lang = btn.getAttribute('data-lang') || 'python';
      if (!encoded) return;

      const wrapper = btn.closest('.code-block-wrapper');
      if (!wrapper) return;

      const oldOutput = wrapper.querySelector('.code-output-box');
      if (oldOutput) oldOutput.remove();

      const span = btn.querySelector('span');
      const originalText = span ? span.textContent : 'Run';
      if (span) span.textContent = t('Running...');
      btn.disabled = true;

      try {
        const code = decodeURIComponent(encoded);
        const res = await fetch('/api/v1/system/execute-code', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            ...(token ? { 'Authorization': `Bearer ${token}` } : {})
          },
          body: JSON.stringify({ code, language: lang })
        });
        const data = await res.json();
        
        const isSuccess = res.ok && data.exit_code === 0;
        const outputText = (data.stdout || data.stderr || (typeof data.detail === 'string' ? data.detail : '') || '(No output returned)').replace(/\s+$/, '');
        const execTime = data.execution_time_ms ? `${data.execution_time_ms}ms` : '0ms';

        const outputEl = document.createElement('div');
        outputEl.className = `code-output-box ${isSuccess ? 'output-success' : 'output-error'}`;
        outputEl.innerHTML = `
          <div class="code-output-header">
            <div class="code-output-title-wrap">
              <span class="code-output-indicator"></span>
              <span>${escapeHtml(t('Output ({time})', { time: execTime }))}</span>
            </div>
            <button class="code-output-close" title="${escapeHtml(t('Close output'))}">✕</button>
          </div>
          <pre class="code-output-body">${escapeHtml(outputText)}</pre>
        `;

        wrapper.appendChild(outputEl);
      } catch (err) {
        console.error('Code execution failed:', err);
        const outputEl = document.createElement('div');
        outputEl.className = 'code-output-box output-error';
        outputEl.innerHTML = `
          <div class="code-output-header">
            <div class="code-output-title-wrap">
              <span class="code-output-indicator"></span>
              <span>${escapeHtml(t('Execution Error'))}</span>
            </div>
            <button class="code-output-close" title="${escapeHtml(t('Close output'))}">✕</button>
          </div>
          <pre class="code-output-body">${escapeHtml(err.message || err)}</pre>
        `;
        wrapper.appendChild(outputEl);
      } finally {
        if (span) span.textContent = originalText;
        btn.disabled = false;
      }
    };

    const handleCloseOutputClick = (e) => {
      const closeBtn = e.target.closest('.code-output-close');
      if (!closeBtn) return;
      const box = closeBtn.closest('.code-output-box');
      if (box) box.remove();
    };

    document.addEventListener('click', handleCopyCodeClick);
    document.addEventListener('click', handleRunCodeClick);
    document.addEventListener('click', handleCloseOutputClick);

    return () => {
      document.removeEventListener('click', handleCopyCodeClick);
      document.removeEventListener('click', handleRunCodeClick);
      document.removeEventListener('click', handleCloseOutputClick);
    };
  }, [token]);

  // an open edit box belongs to its chat: it stood open in the next chat at the same place (S02b)
  useEffect(() => { setEditingIndex(null); setEditText(''); }, [chatId]);

  const handleStartEdit = (index, text) => {
    setEditingIndex(index);
    setEditText(text);
  };

  const handleCancelEdit = () => {
    setEditingIndex(null);
    setEditText("");
  };

  const handleSaveEdit = (index) => {
    if (editText.trim() && onEdit) {
      onEdit(index, editText);
    }
    setEditingIndex(null);
    setEditText("");
  };

  const handleCopy = async (text, index) => {
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setCopiedIndex(index);
      setTimeout(() => setCopiedIndex(null), 2000);
    } catch (err) {
      console.error("Failed to copy text: ", err);
    }
  };

  // what the messages can do, as functions that stay the same: a new word draws the growing answer, not the whole chat
  const steady = useSteady({
    onEdit, onRegenerate, onRetryMessage, onExportAnswer, onKeepCompared, onOpenMemory, onOpenModelHub, onOpenChat, handleCancelEdit, handleSaveEdit, handleCopy, handleStartEdit, playAudio,
    summariseUpTo: memory.summariseUpTo, setPin: memory.setPin, inspect: (source, labels) => setInspectingSource({ msg: source, labels }),
    rewind: async (i) => { if (await onRewind(i)) memory.reload(); }, fork: onFork, undoRewind: async () => { await onUndoRewind(); memory.reload(); },
  });
  const taskActions = useSteady(webTaskActions);

  // The start page stays until the first question: upload notes ("… is ready") are shown on it, above the
  // suggestions, so "What does this letter want from me?" is one click away after adding a letter.
  const isWelcomeState = messages.every((m) => m.role === 'system');
  useEffect(() => { if (isWelcomeState) setFinding(false); }, [isWelcomeState]); // a new chat: the bar would come back with its first question and take the keyboard
  const notices = isWelcomeState ? messages : [];

  const photoRows = photoCheckRows(messages);
  return (
    <div className={styles.container}>
      <div className="sr-only" role="status" aria-live="polite" aria-atomic="true">{announcement}</div>
      {isWelcomeState ? (
        <StartPage notices={notices} newestDocument={newestDocument} onSelectStarter={onSelectStarter} onUpload={onUpload} temporary={temporary} />
      ) : (
        <>
          {temporary && temporary.isTemporary && <TemporaryBanner />}
          {(onExport || onSummarize) && messages.length > 1 && (
            <div className={styles.exportFloating} ref={setButtons}>
              <ChatMemoryMeter memory={memory} />
              <HintButton beside className={styles.exportBtn} onClick={openFind} name={t('Find in this chat')} shortcut={shortcutText(t('Ctrl+F'))} text={t('Searches for words in your questions and in the answers.')}>
                <Search size={18} />
              </HintButton>
              {/* side questions about a selected text (components/SideQuestion.jsx): the panel, also by keyboard */}
              <HintButton beside
                className={styles.exportBtn}
                onClick={openSideQuestions}
                name={t('Side questions')} text={t('Ask something in between without changing the chat. The answer opens in its own small window.')}
              >
                <MessageCircleQuestion size={18} />
              </HintButton>
              {onSummarize && messages.length >= 3 && (
                <HintButton beside
                  className={styles.exportBtn}
                  onClick={onSummarize}
                  name={t('Summarize this chat')} text={t('The AI writes down the most important points of this chat in short.')}
                >
                  <FileText size={18} />
                </HintButton>
              )}
              {onExport && (
                <>
                  <HintButton beside
                    className={styles.exportBtn}
                    onClick={() => setShowExportMenu(!showExportMenu)}
                    name={t('Export chat')} text={t('Saves this chat as Word, PDF or another file.')}
                    aria-haspopup="menu"
                    aria-expanded={showExportMenu}
                  >
                    <Download size={18} />
                  </HintButton>
                  {showExportMenu && (
                    <div className={styles.exportMenu} role="menu" aria-label={t('Export chat')} onKeyDown={(e) => menuKeys(e, () => setShowExportMenu(false))}>
                      <button role="menuitem" onClick={() => { onExport('docx'); setShowExportMenu(false); }}>
                        {t('📘 Word document (.docx)')}
                      </button>
                      <button role="menuitem" onClick={() => { onExport('pdf'); setShowExportMenu(false); }}>
                        {t('📕 PDF (.pdf)')}
                      </button>
                      <button role="menuitem" onClick={() => { onExport('md'); setShowExportMenu(false); }}>
                        {t('📄 Markdown (.md)')}
                      </button>
                      <button role="menuitem" onClick={() => { onExport('html'); setShowExportMenu(false); }}>
                        {t('🖨️ Printable HTML / PDF (.html)')}
                      </button>
                      <button role="menuitem" onClick={() => { onExport('json'); setShowExportMenu(false); }}>
                        {t('📋 Structured Data (.json)')}
                      </button>
                      <button role="menuitem" onClick={() => { onExport('txt'); setShowExportMenu(false); }}>
                        {t('📝 Plain Text (.txt)')}
                      </button>
                    </div>
                  )}
                </>
              )}
            </div>
          )}
          <h1 className="sr-only">{t('Chat')}</h1>
          <div
            className={styles.messages}
            ref={follow.boxRef}
            onScroll={follow.onScroll}
            role="log"
            aria-live="off"
            aria-busy={isGenerating}
            aria-label={t('Conversation')}
            tabIndex={0}
          >
          {messages.map((msg, i) => (
            <div key={messageKey(msg, i)} className={styles.messageAnchor} data-message-key={messageKey(msg, i)}>
            <ChatMessageRenderer
              msg={msg}
              i={i}
              photoCheck={photoRows.has(i)}
              editing={editingIndex === i}
              editText={editingIndex === i ? editText : ''}
              setEditText={setEditText}
              handleCancelEdit={steady.handleCancelEdit}
              handleSaveEdit={steady.handleSaveEdit}
              copied={copiedIndex === i}
              handleCopy={steady.handleCopy}
              handleStartEdit={steady.handleStartEdit}
              onEdit={steady.onEdit}
              onRegenerate={steady.onRegenerate}
              playing={playingIndex === i}
              playAudio={steady.playAudio}
              voiceOffer={voiceOffer?.index === i ? voiceOffer : null}
              setVoiceOffer={setVoiceOffer}
              onRetryMessage={steady.onRetryMessage}
              workspaceId={workspaceId}
              token={token}
              onSendToolResult={steady.onRetryMessage}
              onFeedback={null}
              onInspectSources={steady.inspect}
              webTaskActions={taskActions}
              siteActions={siteActions}
              onOpenModelHub={onOpenModelHub ? steady.onOpenModelHub : null}
              isGenerating={isGenerating && Boolean(msg.siteOffer || msg.webProblem)}
              onExportAnswer={steady.onExportAnswer}
              onKeepCompared={steady.onKeepCompared}
              onRemember={workspaceId && token && !(temporary && temporary.isTemporary) ? setRemembering : null}
              onOpenMemory={steady.onOpenMemory}
              onOpenChat={onOpenChat ? steady.onOpenChat : null}
              chatId={chatId}
              isLatest={i === messages.length - 1}
              chatContent={chatContent}
              toolRuns={i === messages.length - 1 ? toolRuns : 0}
              asked={i === messages.length - 1 ? asked : ''}
              malformed={i === messages.length - 1 ? malformed : 0}
              toolResult={toolResultAt(messages, i)}
              onSummariseUpTo={canSummariseAt(messages, i, isGenerating) ? steady.summariseUpTo : null}
              pinned={Boolean(msg.id) && isPinned(memory.ctx, msg.id)}
              onPin={msg.id && !isGenerating ? steady.setPin : null}
              onRewind={onRewind && !(temporary && temporary.isTemporary) && canBranchAt(messages, i, isGenerating) ? steady.rewind : null}
              onFork={steady.fork}
            />
            {i === messages.length - 1 && i > 0 && !isGenerating && msg.role === 'assistant' && !msg.isError && messages[i - 1].role === 'user'
              && <AnswerOffers token={token} question={messages[i - 1].content} answer={msg.content} />}
            {i === dividerAt && <SummaryDivider memory={memory} />}
            </div>
          ))}
        </div>
        <ChatDots key={chatId ?? 'new'} messages={messages} headings={TOOL_RESULT_HEADINGS} pinned={memory.ctx && memory.ctx.pins} box={follow.box} goTo={follow.goTo}
          isGenerating={isGenerating} buttons={buttons} />
        <ChatFind follow={follow} messages={messages} chatId={chatId} open={finding} onOpen={openFind} onClose={closeFind} />
        {follow.away && <NewestButton onClick={follow.toNewest} />}
        </>
      )}

      {rewound && !isGenerating && <RewindNote onUndo={steady.undoRewind} />}
      <SummaryDialog memory={memory} />
      {inspectingSource && (
        <SourcesModal
          labels={inspectingSource.labels}
          evidence={inspectingSource.msg.evidence}
          loadEvidence={() => loadEvidence(inspectingSource.msg)}
          onClose={() => setInspectingSource(null)}
          onOpenDocument={(e) => setViewing({ documentId: e.document_id, page: e.page || 1, highlight: (e.passages || [])[0], answer: inspectingSource.msg.content })}
        />
      )}
      {remembering && (
        <RememberThis
          msg={remembering}
          workspaceId={workspaceId}
          chatId={chatId}
          token={token}
          onClose={() => setRemembering(null)}
          onSaved={() => toast.success(t('Saved to memory.'))}
        />
      )}
      {viewing && (
        <DocumentViewerModal
          isOpen
          onClose={() => setViewing(null)}
          workspaceId={workspaceId}
          documentId={viewing.documentId}
          initialPage={viewing.page}
          highlight={viewing.highlight}
          answer={viewing.answer}
          token={token}
        />
      )}
      {memoryCard.card && <MemoryCard card={memoryCard.card} token={token} onDrop={memoryCard.drop} onClose={memoryCard.close} />}
    </div>
  );
}
