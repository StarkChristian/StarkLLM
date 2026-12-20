import { useEffect, useRef, useState } from 'react';
import { listVoices, localVoice, pickVoice, spokenText, textLanguage, UNKNOWN } from '../utils/speech';
import { partsOf, playParts, sameAnswer } from '../utils/playParts';
import { language, t } from '../i18n';

const SYSTEM = 'starkllm-system-voice';       // languages the user lets the voice of the computer read
const systemChosen = () => { try { return JSON.parse(localStorage.getItem(SYSTEM)) || []; } catch { return []; } };

// Reading an answer aloud: by StarkLLM's voice for the language of the text, else by the voice this computer has for
// that language, else not at all. What can be done then is shown under the answer (components/VoiceOffer.jsx).
export function useReadAloud({ token, toast, chatId, messages, isGenerating }) {
  const [playingIndex, setPlayingIndex] = useState(null);
  const [voiceOffer, setVoiceOffer] = useState(null);     // { index, language, system }
  const active = useRef(null);       // { index, start }: one object per click, so a click that was overtaken knows it
  const audio = useRef(null);
  const shown = useRef({});
  shown.current = { messages, isGenerating };       // the newest: an answer that is written while it is read
  const loading = useRef(null);      // stops what is still being made when the user stops
  const headers = token ? { Authorization: `Bearer ${token}` } : {};
  const synth = typeof window === 'undefined' ? null : window.speechSynthesis;

  const silence = () => {
    if (loading.current) loading.current.abort();
    loading.current = null;
    if (audio.current) audio.current.pause();
    audio.current = null;
    if (synth) synth.cancel();
  };
  useEffect(() => silence, []); // eslint-disable-line react-hooks/exhaustive-deps

  const stop = () => {
    silence();
    active.current = null;
    setPlayingIndex(null);
  };
  const finished = (run) => {
    if (active.current === run) stop();
  };

  // another chat is opened, or the answer is gone (written again, or the question before it changed)
  useEffect(() => { stop(); setVoiceOffer(null); }, [chatId]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const run = active.current;
    if (run && !sameAnswer(messages?.[run.index]?.content, run.start)) stop();
  }, [messages]); // eslint-disable-line react-hooks/exhaustive-deps

  const ask = async (url) => {
    const res = await fetch(url, { headers });
    if (!res.ok) throw new Error(String(res.status));
    return res.json();
  };

  const speakParts = (partAt, stopped, voice, code) => {
    const make = async (part, signal) => {
      const response = await fetch('/api/v1/voice/synthesize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...headers },
        body: JSON.stringify({ text: part, voice, language: code }),
        signal,
      });
      if (!response.ok) throw new Error(String(response.status));
      return response.blob();
    };
    const play = async (blob, signal) => {
      const url = URL.createObjectURL(blob);
      const sound = new Audio(url);
      audio.current = sound;
      try {
        await new Promise((resolve, reject) => {
          sound.onended = resolve;
          sound.onerror = () => reject(new Error('audio'));
          signal.addEventListener('abort', resolve);
          sound.play().catch(reject);
        });
      } finally {
        URL.revokeObjectURL(url);
      }
    };
    return playParts(partAt, make, play, stopped.signal);
  };

  const speakBySystem = (text, voice, run) => {
    const parts = text.split(/\n+/).filter((part) => /[\p{L}\p{N}]/u.test(part));
    if (!parts.length) { finished(run); return; }
    parts.forEach((part, n) => {
      const utterance = new SpeechSynthesisUtterance(part);
      utterance.voice = voice;
      utterance.lang = voice.lang;
      if (n === parts.length - 1) utterance.onend = () => finished(run);
      utterance.onerror = () => finished(run);
      synth.speak(utterance);
    });
  };

  // by: 'system' when the user chose the voice of the computer under the answer
  const playAudio = async (content, index, by = '') => {
    const again = active.current?.index === index;
    stop();
    setVoiceOffer(null);
    if (again) return;
    const run = { index, start: content };
    active.current = run;
    setPlayingIndex(index);
    const stopped = new AbortController();
    loading.current = stopped;
    // the last answer may still be written: then it is read along, part by part
    const latest = () => {
      const now = shown.current.messages?.[index]?.content;
      return { content: now || content, writing: Boolean(shown.current.isGenerating && index === shown.current.messages.length - 1) };
    };
    const partAt = partsOf(latest, stopped.signal);
    try {
      await partAt(0);                     // enough text to see its language
      if (active.current !== run) return;
      const text = spokenText(latest().content);
      const code = textLanguage(text, language());
      const { voices } = await ask('/api/v1/voice/voices');
      const voice = pickVoice(voices, text, language());
      if (!voice || by === 'system') {
        const own = code === UNKNOWN ? null : localVoice(await listVoices(synth), code);
        const { packages } = await ask('/api/v1/voice/packages').catch(() => ({ packages: [] }));
        if (active.current !== run) return;
        if (by === 'system') localStorage.setItem(SYSTEM, JSON.stringify([...new Set([...systemChosen(), code])]));
        if (own && (by === 'system' || !packages.some((p) => p.language === code) || systemChosen().includes(code))) {
          speakBySystem(text, own, run);
          return;
        }
        finished(run);
        setVoiceOffer({ index, language: code, system: Boolean(own) });
        return;
      }
      if (active.current !== run) return;
      if (await speakParts(partAt, stopped, voice, code)) finished(run);
    } catch (error) {
      if (active.current !== run) return;      // stopped by the user in the meantime
      finished(run);
      toast.error(t('Failed to play audio: ') + error.message);
    }
  };

  return { playingIndex, playAudio, voiceOffer, setVoiceOffer };
}
