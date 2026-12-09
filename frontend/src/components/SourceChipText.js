import { createElement as h, Fragment } from 'react';

// The text of a source chip under an answer (ChatArea.jsx): "Documents: file · place | file · place", in the language
// and direction of the answer. Each part is an isolate of its own (bdi):
// - the label with its colon, in the answer's direction, so the colon stays with its word;
// - each file name in its own direction (dir="auto"): a Latin name stays one left-to-right island, a Persian one reads
//   right to left;
// - each place ("Part 1", "Page 2") in the answer's direction.
// The separators between the isolates take the direction of the chip, so in Persian and Arabic the order is
// label, file, place from right to left. One isolate around file and place together took the direction of a Latin file
// name and turned the pair around (rc3: the Persian "Documents: rc2-test-anbar.txt · Part 1" read as "Part 1" before the file).
// Plain JavaScript (no JSX), so the tests render it with react-dom/server.
// sources: [{ file, place }] (utils/sources.js, sourceParts); dir: 'rtl' or 'ltr' of the answer's language.
export default function SourceChipText({ label, sources, lang, dir }) {
  return h('span', { lang, dir },
    h('bdi', { dir }, `${label}:`), ' ',
    sources.map((s, i) => h(Fragment, { key: i },
      i > 0 ? ' | ' : null,
      h('bdi', { dir: 'auto' }, s.file),
      s.place ? ' · ' : null,
      s.place ? h('bdi', { dir }, s.place) : null)));
}
