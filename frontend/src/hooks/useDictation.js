import { useEffect, useRef, useState } from 'react';
import { t, language } from '../i18n';
import { useToast } from '../components/Toast';
import useLiveDictation from './useLiveDictation';
import { MAX_RECORDING_SECONDS, nextStep, recordingFile, microphoneProblem, outcome, addDictated, replaceDictated, keptIn, offersOtherLanguage, offerDeclined, declineOffer, beforeDictation, poorKey } from '../utils/dictation';
import useSpeechPackOffer from './useSpeechPackOffer';

// Dictation in the message box (InputBar.jsx). The steps of the record button are in utils/dictation.js (nextStep); the
// engine chooses the language among the user's languages (Settings, Language) and keeps the recording in memory for
// two minutes. A dictation belongs to the chat it was spoken in (`chat`; utils/drafts.js).
// What is shown beside the box is in components/DictationNotes.jsx; the words while speaking, if the user turned them
// on, in hooks/useLiveDictation.js and components/LiveTranscript.jsx.
export default function useDictation({ token, workspaceId, chat, textNow, setText, textareaRef }) {
  const toast = useToast();
  const liveText = useLiveDictation({ token, workspaceId });
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [duration, setDuration] = useState(0);
  const stepRef = useRef('idle');
  const streamRef = useRef(null);
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);
  const abortRef = useRef(null);
  const discardedRef = useRef(false);
  // the last dictated text: { id, text, language, alternatives, uncertain, outside, chat, textNow }
  const [dictation, setDictation] = useState(null);
  // a language heard often that is not among the user's languages
  const [proposal, setProposal] = useState(null);
  const [rewriting, setRewriting] = useState(false);
  // what the engine does: { dictation: { stage, done, seconds } | null, download: { model, state, received_mb, size_mb } | null }
  const [progress, setProgress] = useState(null);
  // a speech model worth fetching on this PC: { model, size_mb, slower, poor }; before: it is asked before the dictation,
  // { using, language } when the model in use writes this language with many mistakes
  const [offer, setOffer] = useState(null);
  const [following, setFollowing] = useState(false); // a download is watched
  // once, before the first dictation: { languages (ticked already), supported }
  const [question, setQuestion] = useState(null);
  const questionRef = useRef(false); // it was answered here
  const chosenRef = useRef(null); // the speech model the user asked for
  const lookedRef = useRef({ at: 0, answer: null, state: null }); // what lookForModel found, and when
  // what the callbacks of a recording see when it ends, not what was there when it began
  const dictationRef = useRef(null);
  dictationRef.current = dictation;
  const auth = token ? { Authorization: `Bearer ${token}` } : {};
  const jsonHeaders = { ...auth, 'Content-Type': 'application/json' };
  const { packOffer, answerPack, consider: considerPack, fetchingPack } = useSpeechPackOffer({ auth, toast });

  const problems = () => ({
    no_speech: t('Nothing was heard. Speak a little closer to the microphone and try again.'),
    unclear: t('The recording could not be understood. Please try again.'),
    too_large: t('The recording is too long. Please dictate in shorter parts.'),
    unreadable: t('The recording could not be read. Please try again.'),
    no_model: t('The speech model is not on this computer yet. It is downloaded once, the first time you dictate while StarkLLM may go online.'),
    gone: t('The recording is no longer in memory. Please dictate again.'),
    failed: t('The text could not be written down. Please try again.'),
  });
  const microphoneProblems = () => ({
    none: t('No microphone was found. Connect one and try again.'),
    denied: /Mac/.test(navigator.platform)
      ? t('StarkLLM may not use the microphone. Please allow it in the System Settings of the Mac (Privacy & Security > Microphone).')
      : t('StarkLLM may not use the microphone. Please allow it in the Windows settings (Privacy > Microphone).'),
    busy: t('The microphone could not be started. Another program may be using it.'),
    unsupported: t('Recording is not possible in this window.'),
  });

  const dictationEvent = (event) => {
    const [step, action] = nextStep(stepRef.current, event);
    if (step !== stepRef.current) {
      stepRef.current = step;
      setIsRecording(step === 'recording');
      setIsTranscribing(step === 'writing');
      // live text runs while recording; its words stay shown while the recording is written down
      if (step !== 'recording') liveText.stop();
      if (step === 'idle') liveText.clear();
    }
    return action;
  };
  const releaseMicrophone = () => {
    if (timerRef.current) { clearInterval(timerRef.current); timerRef.current = null; }
    streamRef.current?.getTracks().forEach(track => track.stop());
    streamRef.current = null;
  };
  // the message box is not on the page while recording: afterwards the cursor is back in it, at the end
  const focusMessage = () => setTimeout(() => {
    textareaRef.current?.focus();
    const el = textareaRef.current;
    if (el) el.setSelectionRange(el.value.length, el.value.length);
  }, 0);
  // nothing of the recording is sent: the recorder stops, a running request ends, the microphone is released
  const discardRecording = () => {
    discardedRef.current = true;
    abortRef.current?.abort();
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== 'inactive') { try { recorder.stop(); } catch { /* already stopped */ } }
    releaseMicrophone();
  };
  // leaving the chat while recording: the microphone must not stay on
  useEffect(() => () => { discardRecording(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const cancelRecording = () => {
    if (dictationEvent('cancel')) { discardRecording(); focusMessage(); }
  };

  const tellDone = (id, kept) => fetch('/api/v1/voice/done', { method: 'POST', headers: jsonHeaders, body: JSON.stringify({ id, kept }) })
    .then(r => (r.ok ? r.json() : null)).then(answer => { if (answer && answer.propose) setProposal(answer.propose); }).catch(() => {});
  // the message goes out: the engine drops the recording, and the language counts as used when the text was kept
  const dictationSent = (message) => {
    const said = dictationRef.current;
    if (!said || said.chat !== chat) return;
    tellDone(said.id, keptIn(message, said.text));
    setDictation(null);
  };
  // after two minutes the engine no longer has the recording: the offer to write it again goes
  useEffect(() => {
    if (!dictation || !offersOtherLanguage(dictation)) return undefined;
    const timer = setTimeout(() => setDictation(d => (d && d.id === dictation.id ? { ...d, settled: true } : d)),
      ((dictation.hold_seconds || 120) - 5) * 1000);
    return () => clearTimeout(timer);
  }, [dictation?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const writeDown = async (blob) => {
    const file = recordingFile(blob.type);
    const formData = new FormData();
    formData.append('file', blob, file.name);
    // the user's languages are stored in the engine; until a choice was made, the language of the app
    formData.append('languages', 'auto');
    formData.append('ui_language', language());
    // its names (documents, the workspace) help the speech model; the engine reads them itself
    if (workspaceId) formData.append('workspace_id', String(workspaceId));
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      const response = await fetch('/api/v1/voice/transcribe', { method: 'POST', headers: auth, body: formData, signal: controller.signal });
      const body = await response.json().catch(() => null);
      if (discardedRef.current) return;
      const result = outcome(response.status, body);
      if (result !== 'ok') {
        if (result === 'no_speech' || result === 'unclear') toast.info(problems()[result]); else toast.error(problems()[result]);
        return;
      }
      // dictated in several parts: the part before is settled now
      const before = dictationRef.current;
      if (before) tellDone(before.id, keptIn(before.textNow(), before.text));
      setText(prev => addDictated(prev, body.text));
      setDictation(body.id ? { ...body, text: body.text.trim(), alternatives: body.alternatives || [], chat, textNow } : null);
      const modelOffer = (body.offers || []).find(o => !offerDeclined(o.model)) || null;
      setOffer(modelOffer);
      // 2.11: a speech pack writes this language better (asked only when no speech model is offered)
      if (!modelOffer && body.pack_offer) considerPack(body.pack_offer, body.language);
    } catch (error) {
      if (!discardedRef.current) { console.error('Dictation', error); toast.error(problems().failed); }
    } finally {
      abortRef.current = null;
      if (!discardedRef.current) { dictationEvent('done'); focusMessage(); }
    }
  };

  // the same recording, written down in another of the user's languages
  const writeAgain = async (code) => {
    if (!dictation || rewriting) return;
    setRewriting(true);
    try {
      const response = await fetch('/api/v1/voice/again', { method: 'POST', headers: jsonHeaders, body: JSON.stringify({ id: dictation.id, language: code }) });
      const body = await response.json().catch(() => null);
      const result = outcome(response.status, body);
      if (result !== 'ok') {
        toast.error(problems()[result]);
        if (result === 'gone') setDictation(d => (d ? { ...d, settled: true } : d));
        return;
      }
      setText(prev => replaceDictated(prev, dictation.text, body.text));
      setDictation({ ...dictation, text: body.text.trim(), language: code, uncertain: true,
        alternatives: [dictation.language, ...dictation.alternatives.filter(c => c !== code && c !== dictation.language)] });
    } catch (error) {
      console.error('Dictation', error);
      toast.error(problems().failed);
    } finally {
      setRewriting(false);
      focusMessage();
    }
  };

  const answerProposal = (accept) => {
    const code = proposal;
    setProposal(null);
    fetch('/api/v1/voice/languages/proposal', { method: 'POST', headers: jsonHeaders, body: JSON.stringify({ language: code, accept, ui_language: language() }) })
      .then(r => { if (!r.ok) throw new Error(String(r.status)); })
      .catch(() => toast.error(t('Your languages could not be saved.')));
  };

  // The microphone was pressed: the engine loads its speech model while the user still speaks, and fetches it when it
  // is not on this PC yet (once).
  const prepare = () => {
    fetch(`/api/v1/voice/prepare?ui_language=${encodeURIComponent(language())}`, { method: 'POST', headers: auth }).then(r => (r.ok ? r.json() : null))
      .then(answer => { if (answer && !answer.here) setFollowing(true); }).catch(() => {});
  };
  // How far it is, asked once a second while the text is written or a speech model comes in.
  useEffect(() => {
    if (!isTranscribing && !following) { setProgress(null); return undefined; }
    let over = false;
    let timer = null;
    const ask = async () => {
      try {
        const r = await fetch('/api/v1/voice/progress', { headers: auth });
        const now = r.ok ? await r.json() : null;
        if (over) return;
        setProgress(now);
        const state = now?.download?.state;
        if (following && state && state !== 'running') {
          setFollowing(false);
          const asked = chosenRef.current && chosenRef.current === now.download.model;
          if (asked && state === 'done') toast.success(t('The speech model is here. Your next dictation uses it.'));
          if (asked && state === 'failed') toast.error(t('The speech model could not be fetched. Please try again later.'));
          chosenRef.current = null;
          lookedRef.current = { at: 0, answer: null, state: null }; // another model may be used now
        }
      } catch { /* asked again in a second */ }
      if (!over) timer = setTimeout(ask, 1000);
    };
    timer = setTimeout(ask, 400);
    return () => { over = true; clearTimeout(timer); };
  }, [isTranscribing, following]); // eslint-disable-line react-hooks/exhaustive-deps
  // The microphone is about to be used (the pointer or the keyboard is on it): is there something to say before? The
  // speech model is not here yet, or it is poor at the user's language (beforeDictation). Asked again after half a minute.
  const lookForModel = () => {
    if (Date.now() - lookedRef.current.at > 30000) {
      const state = fetch(`/api/v1/voice/languages?ui_language=${encodeURIComponent(language())}`, { headers: auth })
        .then(r => (r.ok ? r.json() : null)).catch(() => null);
      const answer = state.then(now => beforeDictation(now?.models));
      lookedRef.current = { at: Date.now(), answer, state };
      answer.then(found => { if (found && stepRef.current === 'idle' && !chosenRef.current) setOffer(found); });
    }
    return lookedRef.current.answer;
  };
  // "Which languages do you speak?": the ticked ones are the user's choice; null: skipped. It is not asked again, and
  // the dictation the microphone was pressed for goes on.
  const answerQuestion = async (languages) => {
    questionRef.current = true;
    setQuestion(null);
    try {
      const r = await fetch(`/api/v1/voice/languages?ui_language=${encodeURIComponent(language())}`,
        { method: 'PUT', headers: jsonHeaders, body: JSON.stringify(languages ? { languages } : { asked: true }) });
      if (!r.ok) throw new Error(String(r.status));
    } catch {
      if (languages) toast.error(t('Your languages could not be saved.'));
    }
    lookedRef.current = { at: 0, answer: null, state: null }; // another speech model may be right for them
    setOffer(null);
    toggleRecording();
  };
  const answerOffer = async (accept) => {
    const wanted = offer;
    setOffer(null);
    if (wanted.before && !accept) declineOffer(poorKey(wanted.before)); // told once: the user dictates with this model
    if (!accept) { declineOffer(wanted.model); if (wanted.before) record(); return; }
    try {
      const r = await fetch('/api/v1/voice/model/download', { method: 'POST', headers: jsonHeaders, body: JSON.stringify({ model: wanted.model }) });
      if (r.status === 409) { toast.info(t('StarkLLM is offline. Allow the internet for the download, then try again.')); return; }
      if (!r.ok) throw new Error(String(r.status));
      chosenRef.current = wanted.model;
      setFollowing(true);
    } catch {
      toast.error(t('The speech model could not be fetched. Please try again later.'));
    }
  };

  const toggleRecording = async () => {
    if (stepRef.current === 'idle' && !chosenRef.current) {
      // an engine that is busy must not hold up the microphone
      const inTime = (answer) => Promise.race([answer, new Promise(done => setTimeout(() => done(null), 1500))]);
      const found = await inTime(lookForModel());
      // before the very first dictation: which languages
      const now = questionRef.current ? null : await inTime(lookedRef.current.state);
      if (now?.ask) { setQuestion({ languages: now.languages, supported: now.supported }); return; }
      // before the first dictation in a language the speech model is poor at, the user hears of it and chooses
      if (found?.before && !offerDeclined(poorKey(found.before))) { setOffer(found); return; }
    }
    record();
  };
  const record = async () => {
    const action = dictationEvent('click');
    setOffer(o => (o && o.model === 'base' ? null : o)); // pressed: the model is fetched for this dictation
    if (action === 'stop') {
      if (timerRef.current) { clearInterval(timerRef.current); timerRef.current = null; }
      recorderRef.current?.stop(); // onstop sends the recording
      return;
    }
    if (action !== 'start') return; // a second click while the microphone opens or the text is written

    discardedRef.current = false;
    prepare();
    try {
      if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') throw new TypeError('no recorder');
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (discardedRef.current) { stream.getTracks().forEach(track => track.stop()); return; } // left meanwhile
      streamRef.current = stream;
      const mediaRecorder = new MediaRecorder(stream);
      recorderRef.current = mediaRecorder;
      chunksRef.current = [];

      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      mediaRecorder.onstop = () => {
        // the type the recorder really made (WebM in the desktop app; Ogg or MP4 in other browsers)
        const blob = new Blob(chunksRef.current, { type: mediaRecorder.mimeType || chunksRef.current[0]?.type || '' });
        chunksRef.current = [];
        releaseMicrophone();
        if (discardedRef.current) return;
        if (!blob.size) { dictationEvent('done'); toast.info(problems().no_speech); focusMessage(); return; }
        writeDown(blob);
      };
      const endEarly = () => {
        if (dictationEvent('limit') === 'stop' && mediaRecorder.state !== 'inactive') mediaRecorder.stop();
      };
      // the microphone was unplugged: what was said until then is written down
      stream.getTracks().forEach(track => { track.onended = endEarly; });
      mediaRecorder.onerror = endEarly;

      setDuration(0);
      let seconds = 0;
      timerRef.current = setInterval(() => {
        seconds += 1;
        setDuration(seconds);
        if (seconds >= MAX_RECORDING_SECONDS && stepRef.current === 'recording') {
          toast.info(t('The recording ended after {minutes} minutes. Dictate longer texts in parts.', { minutes: Math.round(MAX_RECORDING_SECONDS / 60) }));
          endEarly();
        }
      }, 1000);
      mediaRecorder.start();
      dictationEvent('ready');
      liveText.start(stream);
    } catch (error) {
      releaseMicrophone();
      dictationEvent('failed');
      if (discardedRef.current) return;
      console.error('Microphone', error);
      toast.error(microphoneProblems()[microphoneProblem(error)]);
    }
  };

  const keepText = () => setDictation(d => (d ? { ...d, settled: true } : d));
  return { isRecording, isTranscribing, duration, toggleRecording, cancelRecording, dictationSent, lookForModel, live: liveText.live,
    notes: { dictation: dictation?.chat === chat ? dictation : null, rewriting, writeAgain, keepText, proposal, answerProposal, offer, answerOffer, packOffer, answerPack, fetchingPack, question, answerQuestion, progress, isTranscribing } };
}
