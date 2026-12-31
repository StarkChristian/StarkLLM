import { useEffect, useId, useRef, useState } from 'react';
import { Mic, Square, X, Loader, Volume2, Settings2 } from 'lucide-react';
import { language, t } from '../i18n';
import { languageLabel, workingText } from '../utils/dictation';
import { checkText, engineNote, stepText, waitsForPause } from '../utils/voiceTurn';
import { destinationList, onlineDestinations } from '../utils/aiNotice';
import { currentCloudHost } from '../utils/cloud';
import { liveTextEnabled, talkShowsLive } from '../utils/liveSegments';
import LiveTranscript from './LiveTranscript';
import ModelOfferText from './ModelOfferText';
import PackOfferText from './PackOfferText';
import TalkOptions from './TalkOptions';
import styles from './TalkPanel.module.css';

// Talk mode above the message box (hooks/useTalkMode.js): hold the button or the space bar and speak; the answer is
// written in the chat and read aloud. A strip as wide as the message box and drawn like it: the button and the step on
// one line, the AI notice as one short line below; the options are in the "Talk settings" popover (gear) and in
// Settings (TalkOptions.jsx). Every step is said in words (aria-live) and not only shown by colour; Esc
// stops, a second Esc closes. "Tap to start and stop" is for people who cannot hold a key. "You are talking to a
// computer program (AI)" stays written at the top (with the reminder after a pause), and "Computer voice" is shown
// whenever StarkLLM's voice speaks (utils/aiNotice.js).
// "Show the words while I speak" is the same setting as for dictating in the message box.
const CLICK_AFTER_MS = 600;   // a click this soon after a pointer or the space bar let go belongs to that press

export default function TalkPanel({ talk, focusAsk = 0, onClose, otherAnswer = false, onStopOtherAnswer = () => {} }) {
  const button = useRef(null);
  const { step, settings, change, heard, live, note, engines, modelOffer, packOffer, opened, press, release, cancel, sendNow, leave, rest, readRest, micOn, speakInterrupts, interruptsNow, echo, announcing, noticeShown, turns, pauseLost } = talk;
  // every place on the internet the words can reach in this chat, for the notice (none is left out)
  const online = onlineDestinations({ cloudHost: currentCloudHost(), cloudModel: talk.cloudModel, ...talk.reach });
  const busy = step === 'hearing' || step === 'thinking';
  const listening = step === 'starting' || step === 'listening';
  // the microphone is open, or opens as the voice starts (to hear an interruption): the screen reader stays quiet then
  const micListens = listening || micOn || (step === 'speaking' && interruptsNow);
  const [liveOn, setLiveOn] = useState(() => liveTextEnabled());
  // the "Talk settings" popover: a disclosure (button with aria-expanded), closed by Esc, the gear or a click elsewhere
  const [optionsOpen, setOptionsOpen] = useState(false);
  const optionsId = useId();
  const gear = useRef(null);
  const popover = useRef(null);
  useEffect(() => {
    if (!optionsOpen) return undefined;
    const away = (e) => { if (!popover.current?.contains(e.target) && !gear.current?.contains(e.target)) setOptionsOpen(false); };
    document.addEventListener('pointerdown', away);
    return () => document.removeEventListener('pointerdown', away);
  }, [optionsOpen]);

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
    if (e.key === 'Escape' && optionsOpen) {      // first the popover, back on its gear
      e.preventDefault();
      setOptionsOpen(false);
      gear.current?.focus();
      return;
    }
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
          {listening ? <Square size={16} aria-hidden="true" /> : busy ? <Loader size={16} aria-hidden="true" className={styles.spin} /> : <Mic size={18} aria-hidden="true" />}
          <span>{label}</span>
        </button>
        {/* the step, and once the written-down text before it is sent: said once by a screen reader. Not while the
            microphone is open: the microphone would hear the screen reader's voice. */}
        <p aria-live={micListens ? 'off' : 'polite'} className={styles.step} dir="auto">{checking ? checkText(heard, settings.confirm, t)
          : step === 'speaking' && interruptsNow ? t('Speaking… Speak or press to interrupt.')
          : listening && waitsForPause(settings, turns, pauseLost) ? t('Listening… It is sent when you stop speaking.') : stepText(step, t, settings.tap)}</p>
        {(announcing || step === 'speaking') && <span className={styles.badge} role="note" aria-label={t("StarkLLM's AI voice is speaking")}><Volume2 size={14} aria-hidden="true" />{t('Computer voice')}</span>}
        {micOn && <span className={styles.mic}><Mic size={14} aria-hidden="true" />{t('Microphone on')}</span>}
        <button ref={gear} type="button" className={styles.icon} aria-expanded={optionsOpen} aria-controls={optionsId}
          aria-label={t('Talk settings')} title={t('Talk settings')} onClick={() => setOptionsOpen((open) => !open)}>
          <Settings2 size={16} aria-hidden="true" />
        </button>
        <button type="button" className={styles.icon} onClick={onClose} aria-label={t('Close')} title={t('Close')}>
          <X size={16} aria-hidden="true" />
        </button>
      </div>
      {noticeShown && <p className={styles.notice} role="note" dir="auto">{t('You are talking to a computer program (AI), not a person. Your voice stays on this computer.')}
        {online.length > 0 && <> {t('Your words go to {list} and the answers come from there.', { list: destinationList(online, t, language()) })}</>}</p>}
      {noticeShown === 'reminder' && <p className={styles.notice} role="note" dir="auto">{t('This is still StarkLLM, a computer program.')}</p>}
      {talkShowsLive(step, heard) && <LiveTranscript live={live} />}
      {heard && !checking && <p className={styles.heard} dir="auto">{heard}</p>}
      {/* the question waits while another chat's answer is still written (the model answers one after the other) */}
      {otherAnswer && step === 'thinking' && (
        <div className={styles.check}>
          <p className={styles.note} role="status" dir="auto">{t('StarkLLM is still writing an answer in another chat. Your question may have to wait until it is finished.')}</p>
          <button type="button" className={styles.checkCancel} onClick={() => onStopOtherAnswer()}>{t('Stop that answer')}</button>
        </div>
      )}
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
      {/* the speech model in use makes many mistakes in a language of the user: said before the first turn, with the
          better model one click away; fetched only when the user says so (hooks/useSpeechModelOffer.js) */}
      {modelOffer?.offer && step === 'idle' && (
        <div className={styles.check} role="group" aria-label={t('Speech model download')}>
          <p className={styles.note} dir="auto"><ModelOfferText offer={modelOffer.offer} /></p>
          <button type="button" className={styles.checkSend} onClick={() => modelOffer.answer(true)}>{t('Fetch it')}</button>
          <button type="button" className={styles.checkCancel} onClick={() => modelOffer.answer(false)}>{t('No, thanks')}</button>
        </div>
      )}
      {/* 2.11: a speech pack writes the language of the last turn better (hooks/useSpeechPackOffer.js) */}
      {packOffer?.packOffer && !modelOffer?.offer && step === 'idle' && (
        <div className={styles.check} role="group" aria-label={t('Speech pack download')}>
          <p className={styles.note} dir="auto"><PackOfferText offer={packOffer.packOffer} /></p>
          <button type="button" className={styles.checkSend} onClick={() => packOffer.answerPack(true)}>{t('Fetch it')}</button>
          <button type="button" className={styles.checkCancel} onClick={() => packOffer.answerPack(false)}>{t('No, thanks')}</button>
        </div>
      )}
      {packOffer?.fetchingPack && <p className={styles.note} role="status" dir="auto">{t('The speech pack is coming in…')}</p>}
      {modelOffer?.download && <p className={styles.note} role="status" dir="auto">{t(...workingText({ download: modelOffer.download }))}</p>}
      {/* always there, so a screen reader notices when a note appears in it */}
      <p className={styles.note} role="status">{note}</p>
      {!note && hint && <p className={styles.note}>{hint}</p>}
      {optionsOpen && (
        <div ref={popover} id={optionsId} className={styles.popover} role="group" aria-label={t('Talk settings')}>
          <TalkOptions settings={settings} change={change} turns={turns} speakInterrupts={speakInterrupts} echo={echo}
            live={{ on: liveOn, set: setLiveOn }} />
        </div>
      )}
    </section>
  );
}
