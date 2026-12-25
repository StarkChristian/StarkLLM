import React, { useState, useEffect, useRef } from 'react';
import styles from './StudioModal.module.css';
import { 
  Headphones, FileText, BookOpen, Layers, Play, Pause, 
  Sparkles, Download, Copy, Check,
  Eye, EyeOff 
} from 'lucide-react';
import MarkdownIt from 'markdown-it';
import { t, language } from '../i18n';
import { aiMark, markFrontMatter } from '../utils/aiMark';
import HelpButton from './HelpButton';
import { speechLanguage, pageVoice, listVoices } from '../utils/speech';
import { useEscape } from '../utils/useEscape';
import { savedFileName } from '../utils/givenNames';
import { blockRemoteImages } from '../utils/markdown';
import { cjkEmphasis } from '../utils/markdownCjk';
import { answerDirections } from '../utils/answerBidi';
import { boundLinkify } from '../utils/boundLinkify';
import DialogBox from './DialogBox';

// Written out per tab so the German check sees every text (a template with the tab id was never translated).
const focusPlaceholder = (tab) => ({
  podcast: t('Optional: a question or angle for this podcast...'),
  briefing: t('Optional: a question or angle for this briefing...'),
  study_guide: t('Optional: a question or angle for this study guide...'),
  comparison: t('Optional: a question or angle for this comparison...'),
})[tab] || t('Optional: a question or angle for this briefing...');

const md = answerDirections(cjkEmphasis(blockRemoteImages(new MarkdownIt({ html: false, linkify: true, typographer: true }))));
// Only real links: with fuzzy links on, a file name like 'card.md' became http://card.md (a Moldovan domain).
md.linkify.set({ fuzzyLink: false, fuzzyEmail: false });
boundLinkify(md);


// the generate button names the tab: "Generate podcast"
const TAB_NAMES = { podcast: t('podcast'), briefing: t('briefing'), study_guide: t('study guide'), comparison: t('comparison') };

export default function StudioModal({
  isOpen,
  onClose,
  workspaceId,
  token,
  selectedModel = "",
  offline = false // the privacy switch is not on Connected: only the voices of this PC read aloud
}) {
  const [activeTab, setActiveTab] = useState('podcast'); // 'podcast' | 'briefing' | 'study_guide' | 'comparison'
  useEscape(onClose, isOpen);
  const [focusQuery, setFocusQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  // Results cache per tab
  const [results, setResults] = useState({
    podcast: null,
    briefing: null,
    study_guide: null,
    comparison: null
  });

  // Podcast Audio Playback State
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTurnIndex, setCurrentTurnIndex] = useState(0);
  const [playbackSpeed, setPlaybackSpeed] = useState(1.0);
  const [revealedQuiz, setRevealedQuiz] = useState({});
  const [copied, setCopied] = useState(false);

  const synthRef = useRef(window.speechSynthesis);
  const activeUtteranceRef = useRef(null);
  // read at every turn: a podcast that is playing when the switch closes goes on only with a voice of this PC
  const offlineRef = useRef(offline);
  offlineRef.current = offline;

  // Stop speech synthesis on modal close or unmount
  useEffect(() => {
    return () => {
      if (synthRef.current) {
        synthRef.current.cancel();
      }
    };
  }, []);

  const handleGenerate = async (typeOverride) => {
    const targetType = typeOverride || activeTab;
    setLoading(true);
    setError(null);

    try {
      const res = await fetch(`/api/v1/studio/${workspaceId}/synthesize`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {})
        },
        body: JSON.stringify({
          type: targetType,
          model: selectedModel || undefined,
          focus: focusQuery.trim() || undefined,
          language: language()
        })
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || t('Failed to synthesize studio overview'));
      }

      const data = await res.json();
      setResults(prev => ({
        ...prev,
        [targetType]: data.data || data.content || data.raw
      }));

      // Reset audio playback if podcast generated
      if (targetType === 'podcast') {
        if (synthRef.current) synthRef.current.cancel();
        setIsPlaying(false);
        setCurrentTurnIndex(0);
      }
    } catch (err) {
      setError(err.message || t('Generation failed'));
    } finally {
      setLoading(false);
    }
  };

  // Speak turn sequentially
  const speakTurn = (index, dialogueList, voices = []) => {
    if (!dialogueList || index >= dialogueList.length) {
      setIsPlaying(false);
      setCurrentTurnIndex(0);
      return;
    }

    if (!synthRef.current) return;
    synthRef.current.cancel();

    const turn = dialogueList[index];
    const utterance = new SpeechSynthesisUtterance(turn.text);
    utterance.rate = playbackSpeed;
    utterance.lang = speechLanguage(turn.text, language());  // the voice of the text's language, not of the system
    const voice = pageVoice(voices, utterance.lang, offlineRef.current);
    if (voice === null) {
      setIsPlaying(false);
      setError(offlineRef.current ? t('There is no voice on this PC that can read this aloud. Voices that work over the internet are not used.')
        : t('There is no voice on this PC for the language of this text.'));
      return;
    }
    utterance.voice = voice;

    // Use distinct pitch for Alex vs Taylor
    if (turn.speaker === 'Taylor') {
      utterance.pitch = 1.15;
    } else {
      utterance.pitch = 0.95;
    }

    utterance.onend = () => {
      if (index + 1 < dialogueList.length) {
        setCurrentTurnIndex(index + 1);
        speakTurn(index + 1, dialogueList, voices);
      } else {
        setIsPlaying(false);
        setCurrentTurnIndex(0);
      }
    };

    utterance.onerror = () => {
      setIsPlaying(false);
    };

    activeUtteranceRef.current = utterance;
    synthRef.current.speak(utterance);
  };

  const playFrom = async (index, dialogue) => {
    setIsPlaying(true);
    setError(null);
    speakTurn(index, dialogue, await listVoices(synthRef.current));
  };

  const togglePlayPodcast = () => {
    const dialogue = results.podcast?.dialogue;
    if (!dialogue || dialogue.length === 0) return;

    if (isPlaying) {
      if (synthRef.current) synthRef.current.cancel();
      setIsPlaying(false);
    } else {
      playFrom(currentTurnIndex, dialogue);
    }
  };

  const handleCopyText = (text) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownloadMarkdown = (content, filename) => {
    // EU AI Act Art. 50(2): the saved file says in a machine-readable way that it was made by AI
    // and for people: the visible line after the head (docs/design/ai-notices.md)
    const marked = `---\n${markFrontMatter(aiMark({ kind: 'studio' }))}\n---\n\n> ${t('Created with AI assistance (StarkLLM)')}\n\n${content}`;
    const blob = new Blob([marked], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  if (!isOpen) return null;

  return (
    <div className={styles.overlay} onClick={onClose}>
      <DialogBox className={styles.modal} onClick={e => e.stopPropagation()} onClose={onClose} labelledBy="dlg-studio-title">
        <div className={styles.header}>
          <div className={styles.headerTitleArea}>
            <Sparkles size={22} color="#c084fc" />
            <h2 id="dlg-studio-title" className={styles.title}>
              {t('StarkLLM Studio')}
            </h2>
            <span className={styles.studioBadge}>{t('AI Studio Mode')}</span>
          </div>
          <HelpButton topic="studio#studio" label={t('AI Studio')} className={styles.closeBtn} />
          <button className={styles.closeBtn} onClick={onClose}>✕</button>
        </div>

        <div className={styles.tabBar}>
          <button
            className={`${styles.tabBtn} ${activeTab === 'podcast' ? styles.activeTab : ''}`}
            onClick={() => setActiveTab('podcast')}
          >
            <Headphones size={16} /> {t('Audio Overview (Podcast)')}
          </button>
          <button
            className={`${styles.tabBtn} ${activeTab === 'briefing' ? styles.activeTab : ''}`}
            onClick={() => setActiveTab('briefing')}
          >
            <FileText size={16} /> {t('Executive Briefing')}
          </button>
          <button
            className={`${styles.tabBtn} ${activeTab === 'study_guide' ? styles.activeTab : ''}`}
            onClick={() => setActiveTab('study_guide')}
          >
            <BookOpen size={16} /> {t('Study Guide & Quiz')}
          </button>
          <button
            className={`${styles.tabBtn} ${activeTab === 'comparison' ? styles.activeTab : ''}`}
            onClick={() => setActiveTab('comparison')}
          >
            <Layers size={16} /> {t('Comparative Analysis')}
          </button>
        </div>

        <div className={styles.body}>
          {/* Generation Focus Control */}
          <div className={styles.controlBar}>
            <input
              type="text"
              className={styles.focusInput}
              placeholder={focusPlaceholder(activeTab)}
              value={focusQuery}
              onChange={e => setFocusQuery(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && handleGenerate()}
            />
            <button
              className={styles.genBtn}
              onClick={() => handleGenerate()}
              disabled={loading}
            >
              <Sparkles size={16} />
              {loading ? t('Synthesizing...') : t('Generate {what}', { what: TAB_NAMES[activeTab] || activeTab })}
            </button>
          </div>

          {error && (
            <div style={{ padding: '0.8rem 1rem', background: 'rgba(239, 68, 68, 0.15)', border: '1px solid rgba(239, 68, 68, 0.3)', borderRadius: '8px', color: '#fca5a5', marginBottom: '1rem', fontSize: '0.88rem' }}>
              ⚠️ {error}
            </div>
          )}

          {(results[activeTab]) && (
            <p className={styles.aiNote}>
              {activeTab === 'podcast'
                ? t('Made by AI on this PC, read by computer voices. Check important details in the original document.')
                : t('Made by AI on this PC. Check important details in the original document.')}
            </p>
          )}

          {/* TAB 1: PODCAST AUDIO OVERVIEW */}
          {activeTab === 'podcast' && (
            <div>
              {results.podcast?.dialogue ? (
                <>
                  <div className={styles.playerDeck}>
                    <div className={styles.playerHeader}>
                      <div className={styles.playerInfo}>
                        <div className={styles.playerTitle}>{results.podcast.title || t('Workspace Deep Dive')}</div>
                        <div className={styles.playerSubtitle}>{results.podcast.summary}</div>
                      </div>
                      <div className={styles.playerControls}>
                        {isPlaying && (
                          <div className={styles.waveform}>
                            <span className={styles.waveBar}></span>
                            <span className={styles.waveBar}></span>
                            <span className={styles.waveBar}></span>
                            <span className={styles.waveBar}></span>
                            <span className={styles.waveBar}></span>
                          </div>
                        )}
                        <select
                          className={styles.speedSelector}
                          value={playbackSpeed}
                          onChange={e => setPlaybackSpeed(parseFloat(e.target.value))}
                        >
                          <option value="0.9">{t('0.9x Speed')}</option>
                          <option value="1.0">{t('1.0x Normal')}</option>
                          <option value="1.2">{t('1.2x Speed')}</option>
                          <option value="1.4">{t('1.4x Fast')}</option>
                        </select>
                        <button className={styles.playPauseBtn} onClick={togglePlayPodcast} title={isPlaying ? t('Pause') : t('Play')}>
                          {isPlaying ? <Pause size={20} /> : <Play size={20} style={{ marginInlineStart: 2 }} />}
                        </button>
                      </div>
                    </div>
                  </div>

                  <div className={styles.transcriptFeed}>
                    {results.podcast.dialogue.map((turn, idx) => (
                      <div
                        key={idx}
                        className={`${styles.dialogueCard} ${currentTurnIndex === idx && isPlaying ? styles.activeDialogueCard : ''}`}
                        onClick={() => {
                          setCurrentTurnIndex(idx);
                          playFrom(idx, results.podcast.dialogue);
                        }}
                      >
                        <span className={`${styles.speakerBadge} ${turn.speaker === 'Alex' ? styles.speakerAlex : styles.speakerTaylor}`}>
                          {turn.speaker}
                        </span>
                        <p className={styles.dialogueText}>{turn.text}</p>
                      </div>
                    ))}
                  </div>
                </>
              ) : (
                <div className={styles.emptyState}>
                  <Headphones size={48} color="#9a3cff" />
                  <h3>{t('Offline Audio Overview')}</h3>
                  <p style={{ maxWidth: 460 }}>
                    {t('Transform your workspace documents into an engaging 2-speaker podcast discussion (Alex & Taylor) completely offline.')}
                  </p>
                  <button className={styles.genBtn} onClick={() => handleGenerate('podcast')} disabled={loading}>
                    <Sparkles size={16} /> {t('Generate Audio Overview')}
                  </button>
                </div>
              )}
            </div>
          )}

          {/* TAB 2: EXECUTIVE BRIEFING */}
          {activeTab === 'briefing' && (
            <div>
              {results.briefing ? (
                <div>
                  <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.6rem', marginBottom: '1rem' }}>
                    <button className={styles.tabBtn} onClick={() => handleCopyText(results.briefing)}>
                      {copied ? <Check size={14} color="#10b981" /> : <Copy size={14} />} {copied ? t('Copied') : t('Copy')}
                    </button>
                    <button className={styles.tabBtn} onClick={() => handleDownloadMarkdown(results.briefing, savedFileName(t('Executive Briefing'), 'md'))}>
                      <Download size={14} /> {t('Download .md')}
                    </button>
                  </div>
                  <div
                    dir="auto"
                    className={`${styles.markdownContent} bidi-text`}
                    dangerouslySetInnerHTML={{ __html: md.render(results.briefing) }}
                  />
                </div>
              ) : (
                <div className={styles.emptyState}>
                  <FileText size={48} color="#b78cff" />
                  <h3>{t('Executive Strategic Briefing')}</h3>
                  <p style={{ maxWidth: 460 }}>
                    {t('Synthesizes all workspace files into an executive briefing covering Strategic Highlights, Risk Matrix, and Action Items.')}
                  </p>
                  <button className={styles.genBtn} onClick={() => handleGenerate('briefing')} disabled={loading}>
                    <Sparkles size={16} /> {t('Generate Briefing')}
                  </button>
                </div>
              )}
            </div>
          )}

          {/* TAB 3: STUDY GUIDE & QUIZ */}
          {activeTab === 'study_guide' && (
            <div>
              {results.study_guide?.quiz ? (
                <div>
                  <h3 style={{ color: '#fff', marginBottom: '0.4rem' }}>{results.study_guide.title || t('Interactive Master Study Guide')}</h3>
                  <p style={{ color: '#a1a1aa', fontSize: '0.9rem', marginBottom: '1.5rem' }}>{results.study_guide.overview}</p>

                  {results.study_guide.concepts?.length > 0 && (
                    <div style={{ marginBottom: '2rem' }}>
                      <h4 style={{ color: '#c084fc', marginBottom: '0.8rem' }}>{t('Core Concepts & Glossary')}</h4>
                      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1rem' }}>
                        {results.study_guide.concepts.map((c, i) => (
                          <div key={i} style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: '10px', padding: '1rem' }}>
                            <strong style={{ color: '#fff' }}>{c.name}</strong>
                            <p style={{ margin: '0.4rem 0 0', color: '#a1a1aa', fontSize: '0.85rem' }}>{c.definition}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  <h4 style={{ color: '#38bdf8', marginBottom: '1rem' }}>{t('Flashcard Self-Test Quiz')}</h4>
                  <div className={styles.quizGrid}>
                    {results.study_guide.quiz.map((q, idx) => (
                      <div key={idx} className={styles.quizCard}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                          <span style={{ fontSize: '0.75rem', fontWeight: 700, color: '#b78cff', textTransform: 'uppercase' }}>{t('Question {number}', { number: idx + 1 })}</span>
                          <button
                            className={styles.revealBtn}
                            onClick={() => setRevealedQuiz(prev => ({ ...prev, [idx]: !prev[idx] }))}
                          >
                            {revealedQuiz[idx] ? <EyeOff size={14} /> : <Eye size={14} />} {revealedQuiz[idx] ? t('Hide') : t('Reveal Answer')}
                          </button>
                        </div>
                        <p className={styles.quizQuestion}>{q.question}</p>
                        {revealedQuiz[idx] && (
                          <p className={styles.quizAnswer}>{q.answer}</p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className={styles.emptyState}>
                  <BookOpen size={48} color="#38bdf8" />
                  <h3>{t('Master Study Guide & Flashcard Quiz')}</h3>
                  <p style={{ maxWidth: 460 }}>
                    {t('Generates core concept definitions and an interactive question-and-answer quiz derived strictly from your documents.')}
                  </p>
                  <button className={styles.genBtn} onClick={() => handleGenerate('study_guide')} disabled={loading}>
                    <Sparkles size={16} /> {t('Generate Study Guide')}
                  </button>
                </div>
              )}
            </div>
          )}

          {/* TAB 4: COMPARATIVE ANALYSIS */}
          {activeTab === 'comparison' && (
            <div>
              {results.comparison ? (
                <div>
                  <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.6rem', marginBottom: '1rem' }}>
                    <button className={styles.tabBtn} onClick={() => handleCopyText(results.comparison)}>
                      {copied ? <Check size={14} color="#10b981" /> : <Copy size={14} />} {copied ? t('Copied') : t('Copy')}
                    </button>
                    <button className={styles.tabBtn} onClick={() => handleDownloadMarkdown(results.comparison, savedFileName(t('Comparative Analysis'), 'md'))}>
                      <Download size={14} /> {t('Download .md')}
                    </button>
                  </div>
                  <div
                    dir="auto"
                    className={`${styles.markdownContent} bidi-text`}
                    dangerouslySetInnerHTML={{ __html: md.render(results.comparison) }}
                  />
                </div>
              ) : (
                <div className={styles.emptyState}>
                  <Layers size={48} color="#4ade80" />
                  <h3>{t('Cross-Document Comparative Analysis')}</h3>
                  <p style={{ maxWidth: 460 }}>
                    {t('Examines divergent themes, conflicting facts, and synergies across all indexed documents in this workspace.')}
                  </p>
                  <button className={styles.genBtn} onClick={() => handleGenerate('comparison')} disabled={loading}>
                    <Sparkles size={16} /> {t('Generate Comparison')}
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </DialogBox>
    </div>
  );
}
