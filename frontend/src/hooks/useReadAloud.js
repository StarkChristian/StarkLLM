import { useEffect, useRef, useState } from 'react';
import { listVoices, localVoice, pickVoice, spokenText, textLanguage, UNKNOWN } from '../utils/speech';
import { language, t } from '../i18n';

const SYSTEM = 'starkllm-system-voice';       // languages the user lets the voice of the computer read
const systemChosen = () => { try { return JSON.parse(localStorage.getItem(SYSTEM)) || []; } catch { return []; } };

// Reading an answer aloud: by StarkLLM's voice for the language of the text, else by the voice this computer has for
// that language, else not at all. What can be done then is shown under the answer (components/VoiceOffer.jsx).
export function useReadAloud({ token, toast }) {
  const [playingIndex, setPlayingIndex] = useState(null);
  const [voiceOffer, setVoiceOffer] = useState(null);     // { index, language, system }
  const active = useRef(null);
  const audio = useRef(null);
  const headers = token ? { Authorization: `Bearer ${token}` } : {};
  const synth = typeof window === 'undefined' ? null : window.speechSynthesis;

  const silence = () => {
    if (audio.current) audio.current.pause();
    audio.current = null;
    if (synth) synth.cancel();
  };
  useEffect(() => silence, []); // eslint-disable-line react-hooks/exhaustive-deps

  const finished = (index) => {
    if (active.current !== index) return;
    active.current = null;
    audio.current = null;
    setPlayingIndex(null);
  };

  const ask = async (url) => {
    const res = await fetch(url, { headers });
    if (!res.ok) throw new Error(String(res.status));
    return res.json();
  };

  const speakBySystem = (text, voice, index) => {
    const parts = text.split(/\n+/).filter((part) => /[\p{L}\p{N}]/u.test(part));
    if (!parts.length) { finished(index); return; }
    parts.forEach((part, n) => {
      const utterance = new SpeechSynthesisUtterance(part);
      utterance.voice = voice;
      utterance.lang = voice.lang;
      if (n === parts.length - 1) utterance.onend = () => finished(index);
      utterance.onerror = () => finished(index);
      synth.speak(utterance);
    });
  };

  // by: 'system' when the user chose the voice of the computer under the answer
  const playAudio = async (content, index, by = '') => {
    const again = active.current === index;
    silence();
    active.current = null;
    setPlayingIndex(null);
    setVoiceOffer(null);
    if (again) return;
    active.current = index;
    setPlayingIndex(index);
    const text = spokenText(content);
    const code = textLanguage(text, language());
    try {
      const { voices } = await ask('/api/v1/voice/voices');
      const voice = pickVoice(voices, text, language());
      if (!voice || by === 'system') {
        const own = code === UNKNOWN ? null : localVoice(await listVoices(synth), code);
        const { packages } = await ask('/api/v1/voice/packages').catch(() => ({ packages: [] }));
        if (active.current !== index) return;
        if (by === 'system') localStorage.setItem(SYSTEM, JSON.stringify([...new Set([...systemChosen(), code])]));
        if (own && (by === 'system' || !packages.some((p) => p.language === code) || systemChosen().includes(code))) {
          speakBySystem(text, own, index);
          return;
        }
        finished(index);
        setVoiceOffer({ index, language: code, system: Boolean(own) });
        return;
      }
      if (active.current !== index) return;
      const response = await fetch('/api/v1/voice/synthesize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...headers },
        body: JSON.stringify({ text, voice, language: code }),
      });
      if (active.current !== index) return;
      if (!response.ok) throw new Error(String(response.status));
      const url = URL.createObjectURL(await response.blob());
      if (active.current !== index) { URL.revokeObjectURL(url); return; }
      const sound = new Audio(url);
      sound.onended = () => { URL.revokeObjectURL(url); finished(index); };
      audio.current = sound;
      await sound.play();
    } catch (error) {
      if (active.current !== index) return;      // stopped by the user in the meantime
      finished(index);
      toast.error(t('Failed to play audio: ') + error.message);
    }
  };

  return { playingIndex, playAudio, voiceOffer, setVoiceOffer };
}
