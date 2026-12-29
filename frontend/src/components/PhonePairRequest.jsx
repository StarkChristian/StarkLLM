import React, { useState } from 'react';
import { Smartphone } from 'lucide-react';
import { t } from '../i18n';

// A phone asks to be paired (desktop/pair-confirm.js): its name and the six-digit code its screen shows too.
// The phone waits until one of the buttons is clicked here, or two minutes have passed.

const box = { background: 'var(--bg-tertiary)', border: '2px solid var(--accent-color, #6366f1)', borderRadius: 12, padding: 20,
  display: 'flex', flexDirection: 'column', gap: 12 };
const digits = { fontSize: '2rem', fontWeight: 700, letterSpacing: '0.15em', textAlign: 'center', fontVariantNumeric: 'tabular-nums' };

// "372845" -> "372 845"
export const groupCode = (code) => (/^\d{6}$/.test(code || '') ? `${code.slice(0, 3)} ${code.slice(3)}` : '');

export default function PhonePairRequest({ request, onAnswer }) {
  const [busy, setBusy] = useState(false);
  if (!request) return null;
  const answer = async (allow) => {
    setBusy(true);
    try { await onAnswer(request.id, allow); } finally { setBusy(false); }
  };
  const code = groupCode(request.match);
  return (
    <div role="alertdialog" aria-labelledby="pair-request-title" style={box}>
      <h4 id="pair-request-title" style={{ margin: 0, display: 'flex', gap: 8, alignItems: 'center' }}>
        <Smartphone size={18} /> {t('A phone wants to connect')}
      </h4>
      {code ? (
        <>
          <div>{t('“{name}” wants to connect to this computer. Allow it only if your phone shows the same code:', { name: request.name })}</div>
          <div dir="ltr" style={digits} aria-label={request.match.split('').join(' ')}><bdi>{code}</bdi></div>
        </>
      ) : (
        <div>{t('“{name}” wants to connect to this computer.', { name: request.name })} {t('This phone shows no code. Allow it only if you are pairing it right now.')}</div>
      )}
      <div style={{ display: 'flex', gap: 8, justifyContent: 'center' }}>
        <button type="button" className="btn-primary" disabled={busy} onClick={() => answer(true)}>{t('Allow')}</button>
        <button type="button" className="btn-secondary" disabled={busy} onClick={() => answer(false)}>{t('Do not allow')}</button>
      </div>
    </div>
  );
}
