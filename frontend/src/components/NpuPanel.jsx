import React, { useEffect, useRef, useState } from 'react';
import { Cpu, Download, Trash2, Loader, Gauge } from 'lucide-react';
import styles from './Settings.module.css';
import { useToast } from './Toast';
import { megabytes, downloadPercent } from '../utils/documentHealth';
import { t } from '../i18n';

// The NPU of this PC (option 17, docs/npu.md; engine: services/npu.py), in the model picker and in Settings > Document
// search. Shown only when the PC has an NPU: on other PCs nothing changes. Downloads start only from the buttons that
// show what is downloaded.

const REASON_TEXT = {
  ready: () => t('Ready to use.'),
  not_windows: () => t('The engine runs in Docker here and cannot reach the NPU; search runs as before.'),
  arm64_needed: () => t('This NPU needs the ARM64 version of the engine, which is not available yet; search runs as before.'),
  runtime_missing: () => t('Windows ML is not available on this PC (Windows 11 24H2 or later is needed); search runs as before.'),
  runtime_error: () => t('Windows ML could not be started; search runs as before.'),
  component_missing: () => t('Windows has not installed the NPU support for StarkLLM yet.'),
  no_device: () => t('Windows ML does not offer this NPU to StarkLLM; search runs as before.'),
};

export function deviceLabel(device) {
  if (device === 'npu') return t('NPU');
  if (device === 'ollama') return t('Ollama (graphics card or processor)');
  return t('Processor');
}

export function partLabel(part) {
  if (part === 'search') return t('Search');
  if (part === 'rerank') return t('Reranking');
  return t('Speech');
}

export default function NpuPanel({ token, isAdmin = true }) {
  const toast = useToast();
  const [info, setInfo] = useState(null);
  const [busy, setBusy] = useState('');
  const timer = useRef(null);
  const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };

  const load = async () => {
    try {
      const res = await fetch('/api/v1/npu', { headers });
      if (!res.ok) throw new Error(String(res.status));
      setInfo(await res.json());
    } catch (_) {
      setInfo(null);
    }
  };

  useEffect(() => {
    load();
    return () => clearTimeout(timer.current);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // while something runs in the background: look again every two seconds
  useEffect(() => {
    clearTimeout(timer.current);
    if (info?.model?.download?.state === 'downloading' || info?.component?.state === 'downloading' || info?.self_test_running) {
      timer.current = setTimeout(load, 2000);
    }
  }, [info]); // eslint-disable-line react-hooks/exhaustive-deps

  const call = async (what, method, url, body) => {
    setBusy(what);
    try {
      const res = await fetch(url, { method, headers, body: body ? JSON.stringify(body) : undefined });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || String(res.status));
      setInfo(data);
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy('');
    }
  };

  const npu = info?.detected?.npu;
  if (!info || !npu) return null;
  const reason = info.detected.reason;
  const model = info.model || {};
  const percent = downloadPercent(model.download);
  const size = megabytes(model.download_bytes);
  const choice = info.choice === true ? 'on' : info.choice === false ? 'off' : 'auto';
  const bench = info.benchmark;
  const ms = (v) => (v == null ? '-' : t('{ms} ms', { ms: v }));

  return (
    <div className={styles.infoBox}>
      <strong><Cpu size={14} /> {t('NPU: {name}', { name: npu.name || npu.vendor || t('unknown') })}</strong>
      <p className={styles.panelDesc}>
        {t('The NPU can run document search so the graphics card stays free for the chat. Your index stays as it is: the NPU uses the same search model.')}
      </p>
      <p className={styles.panelDesc}>{(REASON_TEXT[reason] || REASON_TEXT.no_device)()}</p>

      {reason === 'component_missing' && isAdmin && (
        <>
          {info.component?.state === 'failed' && <p className={styles.panelDesc}>{t('Windows could not add it: {error}', { error: info.component.error })}</p>}
          <button className="btn-secondary" disabled={!!busy || info.offline || info.component?.state === 'downloading'}
            onClick={() => call('component', 'POST', '/api/v1/npu/windows-component')}>
            {info.component?.state === 'downloading' ? <Loader size={14} className="spinner" /> : <Download size={14} />} {t('Let Windows add NPU support')}
          </button>
          <p className={styles.panelDesc}>{t('Windows downloads it from Microsoft. Nothing about you or your documents is sent.')}</p>
        </>
      )}

      {reason === 'ready' && (
        <>
          <label className={styles.panelDesc}>
            {t('Use the NPU for search and speech when available')}{' '}
            <select value={choice} disabled={!isAdmin || !!busy}
              onChange={(e) => call('choice', 'PUT', '/api/v1/npu', { enabled: e.target.value === 'auto' ? null : e.target.value === 'on' })}>
              <option value="auto">{info.default_on ? t('Automatic (on)') : t('Automatic (off)')}</option>
              <option value="on">{t('On')}</option>
              <option value="off">{t('Off')}</option>
            </select>
          </label>

          {model.installed ? (
            isAdmin && (
              <button className="btn-secondary" disabled={!!busy} onClick={() => call('remove', 'DELETE', '/api/v1/npu/model')}>
                <Trash2 size={14} /> {t('Remove the NPU search model')}
              </button>
            )
          ) : percent != null ? (
            <p className={styles.panelDesc}><Loader size={14} className="spinner" /> {t('Downloading... {percent} % of {size}', { percent, size })}</p>
          ) : isAdmin && (
            <>
              {model.download?.state === 'failed' && <p className={styles.panelDesc}>{t('The download did not work: {error}', { error: model.download.error })}</p>}
              {info.offline && <p className={styles.panelDesc}>{t('Fully offline mode is on, so the model cannot be downloaded now.')}</p>}
              <p className={styles.panelDesc}>{t('For search on the NPU, StarkLLM needs the search model in a form the NPU can run.')}</p>
              <button className="btn-primary" disabled={!!busy || info.offline} onClick={() => call('install', 'POST', '/api/v1/npu/install')}>
                {busy === 'install' ? <Loader size={14} className="spinner" /> : <Download size={14} />} {t('Download ({size})', { size })}
              </button>
            </>
          )}
          {info.self_test_running && <p className={styles.panelDesc}><Loader size={14} className="spinner" /> {t('Checking the NPU...')}</p>}
        </>
      )}

      <ul className={styles.panelDesc}>
        {['search', 'rerank', 'speech'].map((part) => (
          <li key={part}>{t('{part}: {device}', { part: partLabel(part), device: deviceLabel(info.devices?.[part]) })}</li>
        ))}
      </ul>
      {!info.speech_on_npu_possible && (
        <p className={styles.panelDesc}>{t('Speech to text stays on the processor: there is no NPU version of Whisper yet that works on every NPU.')}</p>
      )}
      {(info.fallback || []).map((f) => (
        <p key={f.part} className={styles.panelDesc}>
          {t('The NPU had a problem with {part}; StarkLLM went back to the processor or graphics card. Your work was not affected.', { part: partLabel(f.part) })}
        </p>
      ))}

      <button className="btn-secondary" disabled={!!busy} onClick={() => call('bench', 'POST', '/api/v1/npu/benchmark')}>
        {busy === 'bench' ? <Loader size={14} className="spinner" /> : <Gauge size={14} />} {t('Benchmark')}
      </button>
      {bench && (
        <p className={styles.panelDesc}>
          {t('{count} passages - search: NPU {npu}, Ollama {ollama}; reranking: NPU {rnpu}, processor {rcpu}.', {
            count: bench.passages, npu: ms(bench.search?.npu_ms), ollama: ms(bench.search?.ollama_ms),
            rnpu: ms(bench.rerank?.npu_ms), rcpu: ms(bench.rerank?.cpu_ms),
          })}
        </p>
      )}
    </div>
  );
}
