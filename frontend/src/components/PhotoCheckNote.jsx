import React from 'react';
import { ScanText } from 'lucide-react';
import { tIn, language } from '../i18n';
import { directionOf } from '../i18n/locales.js';
import { listed, unsureParts } from '../utils/photoCheck';

// One line for figures that were read from a photo or scan (utils/photoCheck.js): under the answer, and in the window
// with its sources. numbers: those of them that were hard to read, named one by one, or that they are many. lang: the language of the answer;
// none: of the interface.
export default function PhotoCheckNote({ lang, numbers }) {
  const code = lang || language();
  const { named, many } = unsureParts(numbers);
  return (
    <p role="note" lang={code} dir={directionOf(code)} style={{ display: 'flex', alignItems: 'flex-start', gap: 6, margin: '8px 0', fontSize: '0.85em', color: 'var(--text-secondary)' }}>
      <ScanText size={15} aria-hidden="true" style={{ flexShrink: 0, marginTop: 2 }} />
      <span>{tIn(code, 'Read from a picture: please check amounts, dates and numbers against the original.')}
        {many && <> <strong>{tIn(code, 'Many numbers on this page are uncertain.')}</strong></>}
        {named.length > 0 && <> <strong>{tIn(code, 'Hard to read in the picture: {numbers}. A digit or the order of the digits may be wrong.', { numbers: listed(named) })}</strong></>}
      </span>
    </p>
  );
}
