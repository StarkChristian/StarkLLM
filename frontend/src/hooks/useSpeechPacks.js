import { useEffect, useState } from 'react';

// The TinyASR speech packs of this computer (backend/app/services/speech_packs.py, 2.11): what is there, fetch one,
// remove one. While one is being fetched the state is asked for again every second. The same shape of hook as the
// voices (useVoicePackages.js).
export function useSpeechPacks(token) {
  const [state, setState] = useState(null);      // { packs, library, offline, can_manage, credits }
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState('');
  const headers = token ? { Authorization: `Bearer ${token}` } : {};

  const load = async () => {
    try {
      const res = await fetch('/api/v1/voice/speech-packs', { headers });
      if (!res.ok) throw new Error(String(res.status));
      setState(await res.json());
    } catch {
      setState((s) => s || { packs: [], library: false, offline: false, can_manage: false, credits: [] });
    }
  };
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const running = (state?.packs || []).some((p) => p.download?.state === 'downloading');
  useEffect(() => {
    if (!running) return undefined;
    const timer = setInterval(load, 1000);
    return () => clearInterval(timer);
  }, [running]); // eslint-disable-line react-hooks/exhaustive-deps

  const call = async (method, path) => {
    setBusy(true);
    setFailure('');
    try {
      const res = await fetch(`/api/v1/voice/speech-packs/${path}`, { method, headers });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof body.detail === 'string' ? body.detail : String(res.status));
      setState(body);
    } catch (err) {
      setFailure(err.message);
    } finally {
      setBusy(false);
    }
  };
  return {
    state, busy, failure,
    install: (pack) => call('POST', `${encodeURIComponent(pack)}/install`),
    remove: (pack) => call('DELETE', encodeURIComponent(pack)),
  };
}
