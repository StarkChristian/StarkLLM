import React from 'react';
import { ScanText } from 'lucide-react';
import { tIn, language } from '../i18n';
import { directionOf } from '../i18n/locales.js';
import { listed } from '../utils/photoCheck';

// One line for figures that were read from a photo or scan (utils/photoCheck.js): under the answer, and in the window
// with its sources. numbers: those of them that were hard to read, named one by one. lang: the language of the answer;
// none: of the interface.
export default function PhotoCheckNote({ lang, numbers }) {
  const code = lang || language();
  return (
    <p role="note" lang={code} dir={directionOf(code)} style={{ display: 'flex', alignItems: 'flex-start', gap: 6, margin: '8px 0', fontSize: '0.85em', color: 'var(--text-secondary)' }}>
      <ScanText size={15} aria-hidden="true" style={{ flexShrink: 0, marginTop: 2 }} />
      <span>{tIn(code, 'Read from a picture: please check amounts, dates and numbers against the original.')}
        {numbers?.length > 0 && <> <strong>{tIn(code, 'Hard to read in the picture: {numbers}. A digit may be wrong.', { numbers: listed(numbers) })}</strong></>}
      </span>
    </p>
  );
}
