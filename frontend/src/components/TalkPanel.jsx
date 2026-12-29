import { useEffect, useRef, useState } from 'react';
import { Mic, Square, X, Loader, Volume2 } from 'lucide-react';
import { language, t } from '../i18n';
import { languageLabel } from '../utils/dictation';
import { checkText, endsOnPause, engineNote, stepText, waitsForPause } from '../utils/voiceTurn';
import { destinationList, onlineDestinations } from '../utils/aiNotice';
import { currentCloudHost } from '../utils/cloud';
import { liveTextEnabled, setLiveTextEnabled, talkShowsLive } from '../utils/liveSegments';
import LiveTranscript from './LiveTranscript';
import styles from './TalkPanel.module.css';

// Talk mode above the message box (hooks/useTalkMode.js): hold the button or the space bar and speak; the answer is
// written in the chat and read aloud. Every step is said in words (aria-live) and not only shown by colour; Esc
// stops, a second Esc closes. "Tap to start and stop" is for people who cannot hold a key. "You are talking to a
// computer program (AI)" stays written at the top (with the reminder after a pause), and "Computer voice" is shown
// whenever StarkLLM's voice speaks (utils/aiNotice.js).
// "Show the words while I speak" is the same setting as for dictating in the message box.
const CLICK_AFTER_MS = 600;   // a click this soon after a pointer or the space bar let go belongs to that press

export default function TalkPanel({ talk, focusAsk = 0, onClose }) {
  const button = useRef(null);
  const { step, settings, change, heard, live, note, engines, opened, press, release, cancel, sendNow, leave, rest, readRest, micOn, speakInterrupts, interruptsNow, echo, announcing, noticeShown, turns, pauseLost } = talk;
  // every place on the internet the words can reach in this chat, for the notice (none is left out)
  const online = onlineDestinations({ cloudHost: currentCloudHost(), cloudModel: talk.cloudModel, ...talk.reach });
  const busy = step === 'hearing' || step === 'thinking';
  const listening = step === 'starting' || step === 'listening';
  // the microphone is open, or opens as the voice starts (to hear an interruption): the screen reader stays quiet then
  const micListens = listening || micOn || (step === 'speaking' && interruptsNow);
  const [liveOn, setLiveOn] = useState(() => liveTextEnabled());

  useEffect(() => {
    opened();
    button.current?.focus();
    return () => cancel();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (focusAsk) button.current?.focus(); }, [focusAsk]);   // the shortcut again while open
  // "Always confirm before sending": the focus goes to "Send" (Enter sends, Esc cancels); afterwards back to the button
  const sendButton = useRef(null);
  const checking = step === 'checking';
  useEffect(() => {
    if (checking && settings.confirm) sendButton.current?.focus();
    else if (!checking && document.activeElement === document.body) button.current?.focus();
  }, [checking]); // eslint-disable-line react-hooks/exhaustive-deps

  // while the words are written down the button keeps the focus (so Esc still stops) but does nothing
  const hearing = step === 'hearing';
  const lastLetGo = useRef(0);    // when a pointer or the space bar last let go: the click after it is not a new one
  const letGo = () => { lastLetGo.current = Date.now(); release(); };
  const onKeyDown = (e) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      if (step === 'idle') onClose(); else cancel();
      return;
    }
    // tap mode: the button's own click (space or Enter) does it
    if (!settings.tap && e.key === ' ' && !e.repeat && e.target === button.current) {
      e.preventDefault();
      if (!hearing) press();
    }
  };
  const onKeyUp = (e) => {
    if (!settings.tap && e.key === ' ' && e.target === button.current) {
      e.preventDefault();
      letGo();
    }
  };
  // a pointer (mouse, finger, pen) holds the button; in tap mode a click does it. A screen reader in browse mode and
  // Enter only click: in hold mode such a click works like a tap (the first starts, the second sends).
  const holding = settings.tap ? {} : {
    onPointerDown: (e) => { e.preventDefault(); if (hearing) return; e.currentTarget.setPointerCapture?.(e.pointerId); press(); },
    onPointerUp: () => letGo(),
    onPointerCancel: () => letGo(),
    onBlur: () => leave(),
    onClick: () => {
      if (hearing || Date.now() - lastLetGo.current < CLICK_AFTER_MS) return;
      if (listening) release(); else press();
    },
  };
  const tapping = settings.tap ? { onClick: () => { if (!hearing) press(); } } : {};
  const mine = (engines && engines.languages && engines.languages[0] && engines.languages[0].language) || language();
  const hint = engineNote(engines, mine, t, (code) => languageLabel(code, language()));
  const label = listening ? (settings.tap ? t('Stop and send') : t('Let go to send'))
    : step === 'speaking' || step === 'thinking' ? t('Interrupt and speak') : t('Hold to speak');

  return (
    <section className={styles.panel} aria-label={t('Talk')} onKeyDown={onKeyDown} onKeyUp={onKeyUp}>
      <div className={styles.row}>
        <button
          ref={button}
          type="button"
          className={`${styles.talk} ${listening ? styles.listening : ''}`}
          aria-label={label}
          aria-disabled={hearing || undefined}
          {...holding}
          {...tapping}
        >
          {listening ? <Square size={22} aria-hidden="true" /> : busy ? <Loader size={22} aria-hidden="true" className={styles.spin} /> : <Mic size={24} aria-hidden="true" />}
          <span>{label}</span>
        </button>
        <div className={styles.status}>
          {noticeShown && <p className={styles.notice} role="note" dir="auto">{t('You are talking to a computer program (AI), not a person. Your voice stays on this computer.')}
            {online.length > 0 && <> {t('Your words go to {list} and the answers come from there.', { list: destinationList(online, t, language()) })}</>}</p>}
          {noticeShown === 'reminder' && <p className={styles.notice} role="note" dir="auto">{t('This is still StarkLLM, a computer program.')}</p>}
          {(announcing || step === 'speaking') && <span className={styles.badge} role="note" aria-label={t("StarkLLM's AI voice is speaking")}><Volume2 size={14} aria-hidden="true" />{t('Computer voice')}</span>}
          {micOn && <span className={styles.mic}><Mic size={14} aria-hidden="true" />{t('Microphone on')}</span>}
          {/* the step, and once the written-down text before it is sent: said once by a screen reader. Not while the
              microphone is open: the microphone would hear the screen reader's voice. */}
          <p aria-live={micListens ? 'off' : 'polite'} className={styles.step} dir="auto">{checking ? checkText(heard, settings.confirm, t)
            : step === 'speaking' && interruptsNow ? t('Speaking… Speak or press to interrupt.')
            : listening && waitsForPause(settings, turns, pauseLost) ? t('Listening… It is sent when you stop speaking.') : stepText(step, t, settings.tap)}</p>
          {talkShowsLive(step, heard) && <LiveTranscript live={live} />}
          {heard && !checking && <p className={styles.heard} dir="auto">{heard}</p>}
          {checking && (
            <div className={styles.check}>
              {settings.confirm && <button ref={sendButton} type="button" className={styles.checkSend} onClick={() => sendNow()}>{t('Send')}</button>}
              <button type="button" className={styles.checkCancel} onClick={() => cancel()}>{t('Cancel')}</button>
            </div>
          )}
          {/* a long answer was read up to a point: the voice asked "Shall I read the rest?" (utils/readRest.js) */}
          {rest && step === 'idle' && (
            <div className={styles.check}>
              <button type="button" className={styles.checkSend} onClick={() => readRest()}>{t('Read the rest')}</button>
            </div>
          )}
          {/* always there, so a screen reader notices when a note appears in it */}
          <p className={styles.note} role="status">{note}</p>
          {!note && hint && <p className={styles.note}>{hint}</p>}
        </div>
        <button type="button" className={styles.close} onClick={onClose} aria-label={t('Close')}>
          <X size={18} aria-hidden="true" />
        </button>
      </div>
      <div className={styles.options}>
        <label><input type="checkbox" checked={settings.tap} onChange={(e) => change({ tap: e.target.checked })} /> {t('Tap to start and stop')}</label>
        {turns && <label><input type="checkbox" checked={endsOnPause(settings, turns)} disabled={!settings.tap} aria-describedby={settings.tap ? undefined : 'talk-ends-hint'} onChange={(e) => change({ ends: e.target.checked })} /> {t('Send when I stop speaking')}</label>}
        {turns && !settings.tap && <span id="talk-ends-hint" className={styles.optionHint}>{t('Only with “Tap to start and stop”.')}</span>}
        <label><input type="checkbox" checked={Boolean(settings.confirm)} onChange={(e) => change({ confirm: e.target.checked })} /> {t('Always confirm before sending')}</label>
        <label><input type="checkbox" checked={settings.voice} onChange={(e) => change({ voice: e.target.checked })} /> {t('Read answers aloud')}</label>
        <label><input type="checkbox" checked={speakInterrupts} disabled={!settings.voice} onChange={(e) => change({ speak: e.target.checked })} /> {t('Interrupt by speaking')}</label>
        <label><input type="checkbox" checked={liveOn} onChange={(e) => { setLiveTextEnabled(e.target.checked); setLiveOn(e.target.checked); }} /> {t('Show the words while I speak')}</label>
      </div>
      {!echo && <p className={styles.privacy}>{t('Use headphones to interrupt by speaking: without them the voice itself may interrupt.')}</p>}
      <p className={styles.privacy}>{t('Your voice is written down on this computer and is not kept. The conversation is saved like a typed chat.')}</p>
    </section>
  );
}
