import { useEffect, useRef, useState } from 'react';
import { Mic, Square, X, Loader } from 'lucide-react';
import { language, t } from '../i18n';
import { languageLabel } from '../utils/dictation';
import { endsOnPause, engineNote, stepText } from '../utils/voiceTurn';
import { answeredOnline } from '../utils/aiNotice';
import { currentCloudHost } from '../utils/cloud';
import { isolate } from '../utils/bidi';
import { liveTextEnabled, setLiveTextEnabled, talkShowsLive } from '../utils/liveSegments';
import LiveTranscript from './LiveTranscript';
import styles from './TalkPanel.module.css';

// Talk mode above the message box (hooks/useTalkMode.js): hold the button or the space bar and speak; the answer is
// written in the chat and read aloud. Every step is said in words (aria-live) and not only shown by colour; Esc
// stops, a second Esc closes. "Tap to start and stop" is for people who cannot hold a key. "You are talking to a
// computer program (AI)" stays written at the top (with the reminder after a pause), and "Computer voice" is shown
// whenever StarkLLM's voice speaks (utils/aiNotice.js).
// "Show the words while I speak" is the same setting as for dictating in the message box.
export default function TalkPanel({ talk, onClose }) {
  const button = useRef(null);
  const { step, settings, change, heard, live, note, engines, opened, press, release, cancel, speakInterrupts, echo, announcing, noticeShown } = talk;
  const online = answeredOnline(currentCloudHost());    // where the answer comes from, for the notice
  const busy = step === 'hearing' || step === 'thinking';
  const listening = step === 'starting' || step === 'listening';
  const [liveOn, setLiveOn] = useState(() => liveTextEnabled());

  useEffect(() => {
    opened();
    button.current?.focus();
    return () => cancel();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const onKeyDown = (e) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      if (step === 'idle') onClose(); else cancel();
      return;
    }
    // tap mode: the button's own click (space or Enter) does it
    if (!settings.tap && e.key === ' ' && !e.repeat && e.target === button.current) {
      e.preventDefault();
      press();
    }
  };
  const onKeyUp = (e) => {
    if (!settings.tap && e.key === ' ' && e.target === button.current) {
      e.preventDefault();
      release();
    }
  };
  // a pointer (mouse, finger, pen) holds the button; in tap mode a click does it
  const holding = settings.tap ? {} : {
    onPointerDown: (e) => { e.preventDefault(); e.currentTarget.setPointerCapture?.(e.pointerId); press(); },
    onPointerUp: () => release(),
    onPointerCancel: () => release(),
  };
  const tapping = settings.tap ? { onClick: () => press() } : {};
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
          aria-pressed={listening}
          aria-label={label}
          disabled={step === 'hearing'}
          {...holding}
          {...tapping}
        >
          {listening ? <Square size={22} aria-hidden="true" /> : busy ? <Loader size={22} aria-hidden="true" className={styles.spin} /> : <Mic size={24} aria-hidden="true" />}
          <span>{label}</span>
        </button>
        <div className={styles.status}>
          {noticeShown && <p className={styles.notice} dir="auto">{online
            ? t('You are talking to a computer program (AI). Your words are written down on this computer. The answer comes from {host}, like a typed message.', { host: isolate(online) })
            : t('You are talking to a computer program (AI). What you say stays on this computer.')}</p>}
          {noticeShown === 'reminder' && <p className={styles.notice} dir="auto">{t('This is still StarkLLM, a computer program.')}</p>}
          {(announcing || step === 'speaking') && <span className={styles.badge}>{t('Computer voice')}</span>}
          <p aria-live="polite" className={styles.step}>{step === 'speaking' && speakInterrupts ? t('Speaking… Speak or press to interrupt.')
            : listening && endsOnPause(settings) ? t('Listening… It is sent when you stop speaking.') : stepText(step, t, settings.tap)}</p>
          {talkShowsLive(step, heard) && <LiveTranscript live={live} />}
          {heard && <p className={styles.heard} dir="auto">{heard}</p>}
          {note && <p className={styles.note} role="status">{note}</p>}
          {!note && hint && <p className={styles.note}>{hint}</p>}
        </div>
        <button type="button" className={styles.close} onClick={onClose} aria-label={t('Close')}>
          <X size={18} aria-hidden="true" />
        </button>
      </div>
      <div className={styles.options}>
        <label><input type="checkbox" checked={settings.tap} onChange={(e) => change({ tap: e.target.checked })} /> {t('Tap to start and stop')}</label>
        <label><input type="checkbox" checked={endsOnPause(settings)} disabled={!settings.tap} onChange={(e) => change({ ends: e.target.checked })} /> {t('Send when I stop speaking')}</label>
        <label><input type="checkbox" checked={settings.voice} onChange={(e) => change({ voice: e.target.checked })} /> {t('Read answers aloud')}</label>
        <label><input type="checkbox" checked={speakInterrupts} disabled={!settings.voice} onChange={(e) => change({ speak: e.target.checked })} /> {t('Interrupt by speaking')}</label>
        <label><input type="checkbox" checked={liveOn} onChange={(e) => { setLiveTextEnabled(e.target.checked); setLiveOn(e.target.checked); }} /> {t('Show the words while I speak')}</label>
      </div>
      {!echo && <p className={styles.privacy}>{t('Use headphones to interrupt by speaking: without them the voice itself may interrupt.')}</p>}
      <p className={styles.privacy}>{t('Your voice is written down on this computer and is not kept. The conversation is saved like a typed chat.')}</p>
    </section>
  );
}
