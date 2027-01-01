import { useEffect, useRef, useState } from 'react';
import { language, t } from '../i18n';
import { microphoneProblem, outcome, recordingFile } from '../utils/dictation';
import { listVoices, localVoice, pickVoice, speechParts, spokenText, textLanguage, UNKNOWN } from '../utils/speech';
import { partsOf, playParts } from '../utils/playParts';
import { firstPart, wordsOf } from '../utils/readRest';
import { CHECK_MS, LONGEST_SECONDS, MIC_START_MS, SHORTEST_MS, answerAfter, earlyRelease, endsOnPause, nextTurn, noAnswerYet, questionAt, quietSince, sameConversation, saveTalkSettings, talkSettings, TALK_SETTINGS_EVENT, textForLanguage, turnsOffered } from '../utils/voiceTurn';
import { cancelAllEcho, createDetector, createSilence, echoCancels, interruptsVoice, rmsOf, speakingInterrupts } from '../utils/voiceLevel';
import { PLACE_WAIT_MS, answerMadeOnline, freshNotice, noticeDue, noticeKind, noticeSaid, talked, toolsOn, wentAway } from '../utils/aiNotice';
import { createEchoDetector, createReference, wavEnvelope } from '../utils/voiceEcho';
import { createPreRoll, decodeRecording, withPreRoll } from '../utils/preRoll';
import workletUrl from '../audio/pcm-worklet.js?url&no-inline';
import { mcpBridge } from '../utils/mcpBridge';
import { currentCloudHost, currentProvider } from '../utils/cloud';
import { setAnswerReader } from '../utils/announce';
import useLiveDictation from './useLiveDictation';
import useSpeechModelOffer from './useSpeechModelOffer';
import useSpeechPackOffer from './useSpeechPackOffer';

// Talk mode (components/TalkPanel.jsx, docs/design/live-voice.md): hold to speak, the words are written down on this
// PC (/voice/transcribe, the dictation of the message box) and sent as a message; the answer is read aloud while it is
// written, by StarkLLM's voice for its language, else the computer's voice, else it stays text. Pressing again while
// the answer is spoken stops it and listens; with "Interrupt by speaking" talking over the voice does the same, and the
// turn then ends after a pause; the last seconds before that are kept in memory meanwhile, so the first words of the
// turn are sent too (utils/preRoll.js). Nothing of the recording is kept: the engine drops it after /voice/done.
// A session starts with the spoken "Hello, this is StarkLLM. I am an AI voice, not a person. ..." and the written
// "You are talking to a computer program (AI). ..." (utils/aiNotice.js); after a long pause or a time in the background
// "This is still StarkLLM, a computer program." is said and written, and also after half an hour of unbroken talk.
// No setting turns this off.
// With "Show the words while I speak" on, the words appear while the button is held (hooks/useLiveDictation.js, the
// same microphone); they are only a preview: what is sent is the text written down once the button is let go.
export default function useTalkMode({ token, workspaceId, chatId, messages, isGenerating, onSendMessage, onStopGeneration, toast, cloudModel = false, reach = {} }) {
  const [step, setStep] = useState('idle');
  const [settings, setSettings] = useState(talkSettings);
  // changed in Settings (TalkOptions.jsx there): read again
  useEffect(() => {
    const again = () => { const saved = talkSettings(); shown.current.settings = saved; setSettings(saved); };
    window.addEventListener(TALK_SETTINGS_EVENT, again);
    return () => window.removeEventListener(TALK_SETTINGS_EVENT, again);
  }, []);
  const [heard, setHeard] = useState('');
  const [note, setNote] = useState('');
  // a long answer read up to a point (utils/readRest.js): { base, question, before, from }, or null
  const [rest, setRest] = useState(null);
  const [engines, setEngines] = useState(null);
  const [turns, setTurns] = useState(false);      // the engine can say where a turn ends (GET /voice/live)
  const [pauseLost, setPauseLost] = useState(false);  // this turn's live session could not start or ended early
  const [announcing, setAnnouncing] = useState(false);
  const [noticeShown, setNoticeShown] = useState(false);
  const notice = useRef(freshNotice(Date.now()));
  const held = useRef(false);
  const saying = useRef(false);      // the sentence is being said for a press: letting go waits for it
  const closings = useRef(0);       // counts closings of the panel (and Esc): a press from before one is over
  const stepRef = useRef('idle');
  const stream = useRef(null);
  const recorder = useRef(null);
  const chunks = useRef([]);
  const lead = useRef(null);         // the pre-roll taken when speech over the voice was heard: the turn's first words
  const dropped = useRef(0);         // counts discarded turns: a recording still being joined to its pre-roll is not sent
  const pressedAt = useRef(0);
  const opening = useRef(0);         // counts the openings of the microphone: one from before a newer one is over
  const limit = useRef(null);
  const request = useRef(null);
  const speaking = useRef(null);     // AbortController of the answer being read
  const audio = useRef(null);
  const shown = useRef({});
  const checked = useRef(null);      // { text, timer } of the text shown before it is sent
  const liveText = useLiveDictation({ token, workspaceId });
  // a better speech model for a language the one in use writes with many mistakes, offered before the first turn
  const modelOffer = useSpeechModelOffer({ token, toast });
  // while the voice plays: the microphone's loudness only, never a recording (utils/voiceLevel.js)
  const monitor = useRef(null);    // { stream, context, timer, start, detector, echo, silence }
  // how loud StarkLLM's voice is at each moment, while it reads (utils/voiceEcho.js); null for the computer's voice
  const reference = useRef(null);
  const [micOn, setMicOn] = useState(false);   // the panel shows "Microphone on" exactly while the monitor holds it open
  const systemVoice = useRef(false);   // the answer is read by the system's voice (speechSynthesis), not StarkLLM's own
  const echoMode = useRef(null);       // the echo cancellation the microphone had last time: 'all', 'page' or 'none'
  const [notOver, setNotOver] = useState(false);   // speaking does not interrupt the voice that plays now
  const [tools, setTools] = useState(false);   // tools of other apps (MCP servers, n8n) are on: a question can reach them
  const reachAll = { ...reach, tools };
  shown.current = { messages, isGenerating, settings, cloudModel, turns, reach: reachAll };
  const auth = token ? { Authorization: `Bearer ${token}` } : {};
  const packOffer = useSpeechPackOffer({ auth, toast });   // 2.11: a speech pack writes this language better
  const synth = typeof window === 'undefined' ? null : window.speechSynthesis;

  const go = (event) => {
    const was = stepRef.current;
    const [next, action] = nextTurn(was, event, shown.current.settings.tap);
    stepRef.current = next;
    setStep(next);
    // the text shown before sending is dropped by any way out of the check but sending (Esc, Cancel, closing,
    // another chat, speaking again)
    if (was === 'checking' && next !== 'checking' && action !== 'send') dropChecked(event === 'cancel');
    return action;
  };
  const dropChecked = (cancelled) => {
    if (checked.current) clearTimeout(checked.current.timer);
    checked.current = null;
    if (cancelled) { setHeard(''); setNote(t('Not sent.')); }
  };
  // the text was shown long enough, or "Send" was pressed
  const sendChecked = () => {
    const pending = checked.current;
    if (!pending || stepRef.current !== 'checking') return;
    clearTimeout(pending.timer);
    checked.current = null;
    if (shown.current.isGenerating) {      // one answer at a time in a chat: the question would not be taken
      setNote(t('An answer is still being written. Ask again when it is finished.'));
      go('empty');
      return;
    }
    if (go('send') !== 'send') return;
    const base = (shown.current.messages || []).length;
    onSendMessage(pending.text);
    speakAnswer(base, pending.text);
  };

  const stopMonitor = () => {
    const m = monitor.current;
    monitor.current = null;
    setMicOn(false);
    if (!m) return;
    clearInterval(m.timer);
    m.preRoll.clear();      // the voice ended, Talk stopped or the turn is over: the kept seconds are gone
    m.context.close().catch(() => {});
    if (!m.handedOver) m.stream.getTracks().forEach((track) => track.stop());
  };
  const startMonitor = async (gone) => {
    const over = (echo) => interruptsVoice(shown.current.settings, echo, systemVoice.current);
    // known from last time: the microphone would hear the system voice, so it is not opened at all
    if (echoMode.current && !over(echoMode.current)) { setNotOver(true); return; }
    let media;
    try {
      media = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
    } catch {
      return;       // no microphone now: interrupting by key still works
    }
    if (gone()) { media.getTracks().forEach((track) => track.stop()); return; }
    const [track] = media.getAudioTracks();
    echoMode.current = track ? await cancelAllEcho(track) : 'none';
    if (gone() || !over(echoMode.current)) {
      media.getTracks().forEach((track) => track.stop());
      if (!gone()) setNotOver(true);
      return;
    }
    let context;
    let analyser;
    let source;
    try {
      context = new AudioContext();
      analyser = context.createAnalyser();
      analyser.fftSize = 1024;
      source = context.createMediaStreamSource(media);
      source.connect(analyser);
    } catch {          // no way to listen: the microphone is closed again at once
      media.getTracks().forEach((track) => track.stop());
      if (context) context.close().catch(() => {});
      return;
    }
    const samples = new Float32Array(analyser.fftSize);
    const m = { stream: media, context, start: performance.now(), detector: createDetector(), echo: createEchoDetector(),
      silence: null, handedOver: false, preRoll: createPreRoll() };
    m.timer = setInterval(() => {
      analyser.getFloatTimeDomainData(samples);
      const level = rmsOf(samples);
      const at = performance.now() - m.start;
      const ref = reference.current;
      if (m.silence) {
        if (m.silence.feed(level, at) && go('silence') === 'stop') stopRecording();
      } else if (ref ? m.echo.feed(level, ref.levelAt(performance.now()), at) : m.detector.feed(level, at)) {
        m.silence = createSilence(ref ? m.echo.quiet : m.detector.threshold, undefined, at);
        act(go('voice'));
      }
    }, 20);
    keepPreRoll(m, source);
    monitor.current = m;
    setMicOn(true);
  };
  // the last seconds of the microphone while the voice plays, as 16 kHz PCM16 in memory only (utils/preRoll.js)
  const keepPreRoll = async (m, source) => {
    try {
      await m.context.audioWorklet.addModule(workletUrl);
      if (monitor.current !== m) return;
      const node = new AudioWorkletNode(m.context, 'starkllm-pcm16', { numberOfInputs: 1, numberOfOutputs: 0 });
      node.port.onmessage = (frame) => { if (monitor.current === m && !m.handedOver) m.preRoll.push(frame.data); };
      source.connect(node);
    } catch { /* no pre-roll: the turn's recording starts when speech over the voice is heard, as before */ }
  };
  const closeMicrophone = () => {
    stopMonitor();
    liveText.stop();     // the words heard so far stay shown until the written-down text replaces them
    if (limit.current) { clearTimeout(limit.current); limit.current = null; }
    stream.current?.getTracks().forEach((track) => track.stop());
    stream.current = null;
  };
  const silence = () => {
    speaking.current?.abort();
    speaking.current = null;
    if (audio.current) audio.current.pause();
    audio.current = null;
    if (synth) synth.cancel();
  };
  const discard = () => {
    request.current?.abort();
    request.current = null;
    const r = recorder.current;
    recorder.current = null;
    if (r && r.state !== 'inactive') { r.onstop = null; try { r.stop(); } catch { /* stopped */ } }
    dropped.current += 1;
    lead.current?.fill(0);
    lead.current = null;
    closeMicrophone();
    liveText.clear();
  };
  const interrupt = () => {
    silence();
    if (shown.current.isGenerating) onStopGeneration?.();
  };
  useEffect(() => () => { dropChecked(false); discard(); silence(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  // another chat: nothing goes on in the one that was left (a new chat getting its id with the answer is not another)
  const lastChat = useRef(chatId);
  useEffect(() => {
    const before = lastChat.current;
    lastChat.current = chatId;
    if (sameConversation(before, chatId, speaking.current)) return;
    dropChecked(false);   // a text shown before sending never goes to the other chat
    discard(); silence(); stepRef.current = 'idle'; setStep('idle');
    setRest(null);
  }, [chatId]); // eslint-disable-line react-hooks/exhaustive-deps
  // the window is left while the button is held: the letting go would never arrive
  useEffect(() => {
    const away = () => { if (!document.hasFocus() || document.visibilityState === 'hidden') leave(); };
    window.addEventListener('blur', away);
    document.addEventListener('visibilitychange', away);
    return () => { window.removeEventListener('blur', away); document.removeEventListener('visibilitychange', away); };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const microphoneText = (problem) => ({
    none: t('No microphone was found. Connect one and try again.'),
    denied: /Mac/.test(navigator.platform)
      ? t('StarkLLM may not use the microphone. Please allow it in the System Settings of the Mac (Privacy & Security > Microphone).')
      : t('StarkLLM may not use the microphone. Please allow it in the Windows settings (Privacy > Microphone).'),
    busy: t('The microphone could not be started. Another program may be using it.'),
    unsupported: t('Recording is not possible in this window.'),
  })[problem];
  const problemText = (result) => ({
    no_speech: t('Nothing was heard. Speak a little closer to the microphone and try again.'),
    unclear: t('The recording could not be understood. Please try again.'),
    too_large: t('The recording is too long. Please dictate in shorter parts.'),
    unreadable: t('The recording could not be read. Please try again.'),
    no_model: t('The speech model is not on this computer yet. It is downloaded once, the first time you dictate while StarkLLM may go online.'),
  })[result] || t('The text could not be written down. Please try again.');

  // the panel opens: the speech model is loaded now, and the engines for the user's languages are looked up
  // whether tools of other apps are on: App.jsx sends them with every question (with Ollama), so the notice names them
  const lookTools = () => {
    const bridge = mcpBridge();
    if (!bridge || currentProvider() !== 'ollama') { setTools(false); return; }
    Promise.resolve(bridge.enabledTools({ model: '' })).then((answer) => setTools(toolsOn(answer))).catch(() => setTools(false));
  };

  const opened = () => {
    lookTools();
    modelOffer.look();
    const query = `ui_language=${encodeURIComponent(language())}`;
    fetch(`/api/v1/voice/prepare?${query}`, { method: 'POST', headers: auth }).catch(() => {});
    fetch(`/api/v1/voice/engines?${query}`, { headers: auth })
      .then((r) => (r.ok ? r.json() : null)).then((found) => setEngines(found)).catch(() => {});
    fetch('/api/v1/voice/live', { headers: auth })
      .then((r) => (r.ok ? r.json() : null)).then((answer) => setTurns(turnsOffered(answer))).catch(() => setTurns(false));
    // answers read aloud: StarkLLM's voice for the language is loaded now, so the first sentence is heard sooner
    if (shown.current.settings.voice) {
      fetch('/api/v1/voice/speak/prepare', {
        method: 'POST', headers: { ...auth, 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: '', language: language() }),
      }).catch(() => {});
    }
    if (noticeDue(notice.current, Date.now())) sayNotice();
  };

  // StarkLLM's voice for the language of the text, else the computer's voice for it
  const voiceFor = async (text) => {
    const code = textLanguage(text, language());
    const { voices } = await fetch('/api/v1/voice/voices', { headers: auth }).then((r) => (r.ok ? r.json() : { voices: [] }));
    const voice = pickVoice(voices, text, language());
    const own = !voice && code !== UNKNOWN && synth ? localVoice(await listVoices(synth), code) : null;
    return { voice, own, code };
  };
  const players = (voice, own, code) => ({
    make: voice
      ? async (part, signal) => {
        const response = await fetch('/api/v1/voice/synthesize', {
          method: 'POST', headers: { ...auth, 'Content-Type': 'application/json' },
          body: JSON.stringify({ text: part, voice, language: code }), signal,
        });
        if (!response.ok) throw new Error(String(response.status));
        return response.blob();
      }
      : async (part) => part,
    play: voice
      ? async (blob, signal) => {
        const levels = wavEnvelope(await blob.arrayBuffer().catch(() => null));
        const url = URL.createObjectURL(blob);
        const sound = new Audio(url);
        audio.current = sound;
        try {
          await new Promise((resolve, reject) => {
            sound.onended = resolve;
            sound.onerror = () => reject(new Error('audio'));
            signal.addEventListener('abort', resolve);
            sound.play().then(() => reference.current?.play(levels, () => sound.currentTime * 1000)).catch(reject);
          });
        } finally {
          URL.revokeObjectURL(url);
          reference.current?.end(performance.now());
        }
      }
      : (part, signal) => new Promise((resolve) => {
        const utterance = new SpeechSynthesisUtterance(part);
        utterance.voice = own;
        utterance.lang = own.lang;
        utterance.onend = resolve;
        utterance.onerror = resolve;
        signal.addEventListener('abort', resolve);
        synth.speak(utterance);
      }),
  });

  // the AI notice (EU AI Act Art. 50(1)): always written in the panel; spoken whenever StarkLLM speaks in this
  // session (answers read aloud); with no voice for the language it stays written and a short note says why
  const sayNotice = async () => {
    const kind = noticeKind(notice.current);
    notice.current = noticeSaid(notice.current, Date.now());
    setNoticeShown(kind);
    if (!shown.current.settings.voice) return;
    // the engine says where the chat's model runs a moment after the app opens: the sentence waits for it (not longer
    // than PLACE_WAIT_MS; still not said, the model counts as maybe online)
    const mine = closings.current;
    for (let waited = 0; shown.current.reach.placePending && waited < PLACE_WAIT_MS; waited += 100) {
      await new Promise((done) => { setTimeout(done, 100); });
    }
    if (closings.current !== mine) return;                          // closed or cancelled meanwhile
    // "I run on your computer" only when the answer is made here; with an online provider it says where answers come from
    const online = answerMadeOnline({ cloudHost: currentCloudHost(), cloudModel: shown.current.cloudModel, ...shown.current.reach });
    const start = online
      ? t('Hello, this is StarkLLM. I am an AI voice, not a person. My answers come from an online AI service.')
      : t('Hello, this is StarkLLM. I am an AI voice, not a person. I run on your computer.');
    const text = kind === 'start' ? start : t('This is still StarkLLM, a computer program.');
    const stopped = new AbortController();
    speaking.current = stopped;
    setAnnouncing(true);
    try {
      const { voice, own, code } = await voiceFor(text);
      if (stopped.signal.aborted) return;
      if (!voice && !own) { setNote(t('There is no voice on this computer for the language of this text.')); return; }
      const { make, play } = players(voice, own, code);
      reference.current = voice ? createReference() : null;
      await play(await make(text, stopped.signal), stopped.signal);
    } catch {
      /* the sentence stays written in the panel */
    } finally {
      if (speaking.current === stopped) speaking.current = null;
      setAnnouncing(false);
    }
  };

  // from: the part to begin with (the rest of a long answer); earlier: the chat before that answer's question was sent
  const speakAnswer = async (base, question, from = 0, earlier = null) => {
    const stopped = new AbortController();
    speaking.current = stopped;
    // the question shows in the chat a moment after it is sent; once it was there and is gone, another chat was
    // opened before the answer came, and that chat's messages are not the answer to this question
    let seen = false;
    const before = new Set(shown.current.messages || []);   // the chat before the send: not the new question
    const at = () => questionAt(shown.current.messages, base, question, earlier || before);
    const here = () => { const asked = at() >= 0; seen = seen || asked; return asked; };
    const reply = () => answerAfter(shown.current.messages, at() + 1);   // the answer after the question's own place
    const left = () => !here() && seen;
    const latest = () => {
      if (!here()) return { content: '', writing: true };
      const answer = reply();
      // until the answer is there, it counts as still being written
      return { content: answer ? answer.content : '', writing: !answer || Boolean(shown.current.isGenerating) };
    };
    // the words still to read from part n on, as far as the answer is written, and whether more is coming
    const restOf = (n) => {
      const { content, writing } = latest();
      return { words: wordsOf(speechParts(spokenText(content)).slice(n).join(' ')), writing };
    };
    const { at: partAt, stop } = firstPart(partsOf(latest, stopped.signal), from, restOf);
    const done = () => {
      notice.current = talked(notice.current, Date.now());
      if (speaking.current === stopped) { speaking.current = null; go('finished'); }
    };
    // no answer comes when the chat did not take the question: stop waiting and say so
    let quiet = null;
    const watch = setInterval(() => {
      if (speaking.current !== stopped) { clearInterval(watch); return; }
      if (left()) { clearInterval(watch); stopped.abort(); done(); return; }   // left for another chat: nothing more
      const now = Date.now();
      quiet = quietSince(quiet, (here() && Boolean(reply())) || Boolean(shown.current.isGenerating), now);
      if (!noAnswerYet(quiet, now)) return;
      clearInterval(watch);
      stopped.abort();
      setNote(t('No answer came. Please try again.'));
      done();
    }, 250);
    try {
      const first = await partAt(0);
      if (stopped.signal.aborted) return;
      if (first === undefined || !shown.current.settings.voice) { done(); return; }
      // the language of the answer: of more of it, when its first lines do not show one yet (voiceTurn.js)
      const text = await textForLanguage({ read: () => spokenText(latest().content), language: (said) => textLanguage(said, language()),
        writing: () => Boolean(shown.current.isGenerating), unknown: UNKNOWN, signal: stopped.signal });
      const { voice, own, code } = await voiceFor(text);
      if (stopped.signal.aborted) return;
      if (!voice && !own) {
        setNote(t('There is no voice on this computer for the language of this text.'));
        done();
        return;
      }
      systemVoice.current = !voice;
      reference.current = voice ? createReference() : null;
      go('speaks');
      const { make, play } = players(voice, own, code);
      await playParts(partAt, make, play, stopped.signal);
      if (stop.at != null && !stopped.signal.aborted) await offerRest({ base, question, before: earlier || before, from: stop.at }, stopped.signal);
      done();
    } catch {
      if (stopped.signal.aborted) return;
      done();
      toast?.error(t('The answer could not be read aloud.'));     // the browser's own message is technical English
    }
  };

  // a long answer stopped after its first part: the voice asks, the panel offers "Read the rest"
  const offerRest = async (offer, signal) => {
    const ask = t('Shall I read the rest?');
    setRest(offer);
    setNote(ask);
    try {
      const { voice, own, code } = await voiceFor(ask);
      if (signal.aborted || (!voice && !own)) return;
      const { make, play } = players(voice, own, code);
      await play(await make(ask, signal), signal);
    } catch { /* the question stays written in the panel */ }
  };
  const readRest = () => {
    if (!rest || stepRef.current !== 'idle') return;
    const { base, question, before, from } = rest;
    setRest(null);
    setNote('');
    silence();
    go('rest');
    speakAnswer(base, question, from, before);
  };

  const writeDown = async (blob) => {
    const file = recordingFile(blob.type);
    const form = new FormData();
    form.append('file', blob, file.name);
    form.append('languages', 'auto');
    form.append('ui_language', language());
    if (workspaceId) form.append('workspace_id', String(workspaceId));
    const controller = new AbortController();
    request.current = controller;
    try {
      const response = await fetch('/api/v1/voice/transcribe', { method: 'POST', headers: auth, body: form, signal: controller.signal });
      const body = await response.json().catch(() => null);
      if (request.current !== controller) return;
      request.current = null;
      liveText.clear();
      const result = outcome(response.status, body);
      if (result !== 'ok') {
        setNote(problemText(result));
        go(result === 'no_speech' || result === 'unclear' ? 'empty' : 'failed');
        return;
      }
      const text = body.text.trim();
      setHeard(text);
      if (body.pack_offer && !modelOffer.offer) packOffer.consider(body.pack_offer, body.language);
      notice.current = talked(notice.current, Date.now());
      // the text is sent as it is: the engine may drop the recording, and the language counts as used
      if (body.id) fetch('/api/v1/voice/done', { method: 'POST', headers: { ...auth, 'Content-Type': 'application/json' }, body: JSON.stringify({ id: body.id, kept: true }) }).catch(() => {});
      if (shown.current.isGenerating) {      // one answer at a time in a chat: the question would not be taken
        setNote(t('An answer is still being written. Ask again when it is finished.'));
        go('empty');
        return;
      }
      // shown a moment (Esc or "Cancel" stops it), or until "Send" with "Always confirm before sending"
      if (go('heard') !== 'check') return;
      checked.current = { text, timer: shown.current.settings.confirm ? null : setTimeout(sendChecked, CHECK_MS) };
    } catch {
      if (controller.signal.aborted) return;
      liveText.clear();
      setNote(t('The text could not be written down. Please try again.'));
      go('failed');
    }
  };

  // given: the microphone that is already open (the user spoke over the voice); its first words are not lost
  const openMicrophone = async (given = null) => {
    setNote('');
    setHeard('');
    liveText.clear();
    opening.current += 1;
    const mine = opening.current;
    // a microphone that never opens: Talk stops waiting and says so (it is stopped if it still opens later)
    const late = given ? null : setTimeout(() => {
      if (opening.current !== mine || stepRef.current !== 'starting') return;
      setNote(microphoneText('busy'));
      go('failed');
    }, MIC_START_MS);
    try {
      const media = given || await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
      clearTimeout(late);
      if (!given && (stepRef.current !== 'starting' || opening.current !== mine)) { media.getTracks().forEach((track) => track.stop()); return; }
      stream.current = media;
      const r = new MediaRecorder(media);
      chunks.current = [];
      r.ondataavailable = (e) => { if (e.data && e.data.size) chunks.current.push(e.data); };
      r.onstop = () => {
        closeMicrophone();
        const blob = new Blob(chunks.current, { type: r.mimeType || 'audio/webm' });
        chunks.current = [];
        const first = lead.current;      // the words before speech over the voice was heard, if this turn has them
        lead.current = null;
        if (!first) { writeDown(blob); return; }
        const turn = dropped.current;
        withPreRoll(first, blob, decodeRecording).then((sound) => { if (dropped.current === turn) writeDown(sound); });
      };
      recorder.current = r;
      r.start();
      // live words if the user turned them on; with "Send when I stop speaking" the engine says when the turn is over
      setPauseLost(false);
      liveText.start(media, {
        turns: endsOnPause(shown.current.settings, shown.current.turns),
        onSpeech: (event) => {
          if (event.state === 'end' && endsOnPause(shown.current.settings, shown.current.turns) && go('silence') === 'stop') stopRecording();
        },
        onLost: () => setPauseLost(true),    // no end of speech will come: the second tap ends the turn
      });
      limit.current = setTimeout(() => { if (go('limit') === 'stop') stopRecording(); }, LONGEST_SECONDS * 1000);
      if (!given) go('ready');
    } catch (error) {
      clearTimeout(late);
      if (!given && opening.current !== mine) return;     // a newer press opens the microphone now
      closeMicrophone();
      setNote(microphoneText(microphoneProblem(error)));
      go('failed');
    }
  };

  const stopRecording = () => {
    const r = recorder.current;
    recorder.current = null;
    if (r && r.state !== 'inactive') r.stop();
    else if (!request.current) { closeMicrophone(); setNote(problemText('no_speech')); go('empty'); }
    // else the recording ended by itself (the microphone stopped) and is being written down: that ends the turn
  };

  const act = (action) => {
    if (action === 'open') openMicrophone();
    else if (action === 'interrupt') { interrupt(); if (stepRef.current === 'starting') openMicrophone(); }
    else if (action === 'interrupt-voice') {
      interrupt();
      const m = monitor.current;
      if (m) { m.handedOver = true; lead.current = m.preRoll.take(); openMicrophone(m.stream); }
    } else if (action === 'stop') stopRecording();
    else if (action === 'discard') discard();
  };

  const press = async () => {
    held.current = true;
    lookTools();         // turned on or off since the panel opened
    // after a long pause or a time in the background the session starts again with the sentence
    if (stepRef.current === 'idle' && !saying.current && noticeDue(notice.current, Date.now())) {
      const mine = closings.current;
      saying.current = true;
      silence();
      await sayNotice();
      saying.current = false;
      if (closings.current !== mine) return;                          // closed or cancelled during the sentence: no recording
      if (!shown.current.settings.tap && !held.current) return;     // let go during the sentence: nothing to send
    } else if (saying.current) {
      return;
    }
    if (stepRef.current === 'idle') silence();     // the opening sentence may still be playing: talking stops it
    notice.current = talked(notice.current, Date.now());
    pressedAt.current = Date.now();
    setRest(null);       // a new question: the rest of the last answer is no longer offered
    act(go('press'));
  };
  const release = () => {
    held.current = false;
    if (saying.current) return;
    // a short press in hold mode did not mean to speak
    if (!shown.current.settings.tap && stepRef.current === 'listening' && Date.now() - pressedAt.current < SHORTEST_MS) {
      discard();
      stepRef.current = 'idle';
      setStep('idle');
      setNote(t('Hold the button while you speak.'));
      return;
    }
    // let go before the microphone was open: nothing was recorded, and the panel says why
    if (!shown.current.settings.tap && stepRef.current === 'starting') {
      const why = earlyRelease(Date.now() - pressedAt.current);
      act(go('release'));
      setNote(why === 'microphone' ? microphoneText('busy') : t('Hold the button while you speak.'));
      return;
    }
    act(go('release'));
  };
  // closing the panel or Esc: a press still waiting for the opening sentence never opens the microphone
  const cancel = () => {
    closings.current += 1;
    held.current = false;
    if (stepRef.current === 'idle') silence();       // the opening sentence stops with the panel
    setRest(null);
    act(go('cancel'));
  };
  // the chat's screen-reader line does not read an answer over this voice (utils/announce.js)
  useEffect(() => setAnswerReader(() => Boolean(speaking.current && !speaking.current.signal.aborted && shown.current.settings?.voice)), []);
  useEffect(() => {
    const away = () => { if (document.hidden) notice.current = wentAway(notice.current); };
    document.addEventListener('visibilitychange', away);
    return () => document.removeEventListener('visibilitychange', away);
  }, []);
  // the voice plays: listen for the user speaking over it, if that is on
  useEffect(() => {
    if (step !== 'speaking' || !speakingInterrupts(settings)) return undefined;
    let gone = false;
    startMonitor(() => gone);
    return () => {
      gone = true;
      setNotOver(false);
      if (monitor.current && !monitor.current.handedOver) stopMonitor();
    };
  }, [step, settings.speak]); // eslint-disable-line react-hooks/exhaustive-deps
  // the window or the button was left while held: dropped, not sent
  function leave() {
    if (!shown.current.settings.tap) held.current = false;     // also during the opening sentence
    if (stepRef.current !== 'starting' && stepRef.current !== 'listening') return;
    if (go('left') !== 'discard') return;
    discard();
    setNote(t('Hold the button while you speak.'));
  }
  const change = (next) => {
    const merged = { ...shown.current.settings, ...next };
    saveTalkSettings(merged);
    setSettings(merged);
    shown.current.settings = merged;
    // reading aloud turned off while the answer is spoken: the voice stops now (and with it listening over it);
    // the answer is still written
    if (next.voice === false && stepRef.current === 'speaking') { silence(); go('finished'); }
  };

  return { step, settings, change, heard, note, engines, live: liveText.live, modelOffer, packOffer, opened, press, release, cancel, sendNow: sendChecked, leave, rest: Boolean(rest), readRest, micOn, announcing, noticeShown, cloudModel, reach: reachAll, turns, pauseLost,
    speakInterrupts: speakingInterrupts(settings), interruptsNow: speakingInterrupts(settings) && !notOver, echo: echoCancels() };
}
