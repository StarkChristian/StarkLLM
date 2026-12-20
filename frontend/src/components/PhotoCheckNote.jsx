import React from 'react';
import { ScanText } from 'lucide-react';
import { tIn, language } from '../i18n';
import { directionOf } from '../i18n/locales.js';

// One line for figures that were read from a photo or scan (utils/photoCheck.js): under the answer, and in the window
// with its sources. lang: the language of the answer; none: of the interface.
export default function PhotoCheckNote({ lang }) {
  const code = lang || language();
  return (
    <p role="note" lang={code} dir={directionOf(code)} style={{ display: 'flex', alignItems: 'flex-start', gap: 6, margin: '8px 0', fontSize: '0.85em', color: 'var(--text-secondary)' }}>
      <ScanText size={15} aria-hidden="true" style={{ flexShrink: 0, marginTop: 2 }} />
      <span>{tIn(code, 'Read from a picture: please check amounts, dates and numbers against the original.')}</span>
    </p>
  );
}
