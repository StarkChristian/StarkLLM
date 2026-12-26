import { useEffect, useRef, useState } from 'react';
import { language } from '../i18n';
import { applyLive, emptyLive, liveAddress, liveTextEnabled } from '../utils/liveSegments';
// a file of its own on the same server (never inlined as data: the page's rules allow scripts only from 'self')
import workletUrl from '../audio/pcm-worklet.js?url&no-inline';

// Live text while dictating (docs/design/live-voice.md §9), beside the recording of hooks/useDictation.js: the same
// microphone stream goes through an AudioWorklet (audio/pcm-worklet.js) as 16 kHz PCM16 to the engine's live session
// (backend/app/api/voice_live.py), which answers with committed and partial words. Only a preview: when the speaker
// stops, the session ends and the recording is written down as before. If anything here fails, the dictation goes on
// without live text. The sound is only sent to the engine on this computer and is not kept.
export default function useLiveDictation({ token, workspaceId }) {
  const [live, setLive] = useState(null); // null: no live text; else utils/liveSegments.js state
  const runRef = useRef(null); // { socket, context, source, node } of the session that runs
  const turnRef = useRef(0); // a stop while the session still opens ends that session

  const close = () => {
    const run = runRef.current;
    runRef.current = null;
    if (!run) return;
    try { run.source?.disconnect(); } catch { /* already gone */ }
    if (run.node) run.node.port.onmessage = null;
    run.context?.close().catch(() => {});
    if (run.socket) {
      run.socket.onmessage = null;
      run.socket.onclose = null;
      try { run.socket.close(1000); } catch { /* already closed */ }
    }
  };

  /** Starts live text for a recording that has started. Returns at once; the words come as they are heard.
   *  turns: also ask where speech starts and the turn ends (Talk mode, "Send when I stop speaking"); onSpeech gets
   *  those events. With turns the session runs even when the words are not shown; the words then are not asked for.
   *  onLost: the session could not start or ended before stop() (no engine events will come any more). */
  const start = async (stream, { turns = false, onSpeech = null, onLost = null } = {}) => {
    const words = liveTextEnabled();
    if (!(words || turns)) return;
    if (!stream || typeof WebSocket === 'undefined' || typeof AudioWorkletNode === 'undefined') { onLost?.(); return; }
    close();
    const turn = ++turnRef.current;
    const stale = () => turn !== turnRef.current;
    const lost = () => { if (!stale()) { close(); onLost?.(); } };
    const run = {};
    runRef.current = run;
    try {
      const r = await fetch('/api/v1/voice/live', {
        method: 'POST',
        headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), 'Content-Type': 'application/json' },
        body: JSON.stringify({ languages: 'auto', ui_language: language(), workspace_id: workspaceId ?? null, turns }),
      });
      if (!r.ok || stale()) { lost(); return; }
      const { session, ticket } = await r.json();
      if (stale()) return;
      let context;
      try { context = new AudioContext({ sampleRate: 16000 }); } catch { context = new AudioContext(); }
      run.context = context;
      await context.audioWorklet.addModule(workletUrl);
      if (stale()) return;
      const socket = new WebSocket(liveAddress(window.location, session));
      socket.binaryType = 'arraybuffer';
      run.socket = socket;
      socket.onopen = () => socket.send(JSON.stringify({ ticket }));
      socket.onmessage = (message) => {
        if (stale() || typeof message.data !== 'string') return;
        let event;
        try { event = JSON.parse(message.data); } catch { return; }
        if (event.type === 'speech') { onSpeech?.(event); return; }
        if (event.type === 'error') { if (words) setLive(state => applyLive(state, event)); lost(); return; }
        if (!words) return;
        if (event.type === 'ready') { setLive(emptyLive()); return; }
        setLive(state => applyLive(state, event));
      };
      socket.onclose = () => lost();
      const node = new AudioWorkletNode(context, 'starkllm-pcm16', { numberOfInputs: 1, numberOfOutputs: 0 });
      node.port.onmessage = (frame) => { if (socket.readyState === WebSocket.OPEN) socket.send(frame.data); };
      run.node = node;
      run.source = context.createMediaStreamSource(stream);
      run.source.connect(node);
      if (context.state === 'suspended') await context.resume();
    } catch (error) {
      console.warn('Live text', error?.name || error);
      lost();
    }
  };

  /** The recording ended: the session ends, and the words shown so far stay until clear(). */
  const stop = () => {
    turnRef.current += 1;
    close();
  };

  const clear = () => {
    stop();
    setLive(null);
  };

  useEffect(() => () => { turnRef.current += 1; close(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return { live, start, stop, clear };
}
