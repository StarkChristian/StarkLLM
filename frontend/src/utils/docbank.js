// The document bank (backend/app/api/docbank.py): what the page works out itself. No texts and no network here, so
// the tests can run it (tests/docbank.test.mjs).

// The files the bank keeps: scans, photos and PDFs. The same list as FILE_TYPES of the engine.
export const BANK_FILE_TYPES = ['pdf', 'png', 'jpg', 'jpeg', 'webp', 'tif', 'tiff'];
export const BANK_ACCEPT = BANK_FILE_TYPES.map((e) => `.${e}`).join(',');
// what the page itself can show; a TIFF is kept and exported, browsers do not draw it
const SHOWN_AS_PICTURE = ['image/png', 'image/jpeg', 'image/webp'];

export function isBankFile(name) {
  const ext = String(name || '').includes('.') ? String(name).split('.').pop().toLowerCase() : '';
  return BANK_FILE_TYPES.includes(ext);
}

/** 'picture', 'pdf' or 'none': how a file of the bank is shown inside the page. */
export function viewerFor(type) {
  if (SHOWN_AS_PICTURE.includes(type)) return 'picture';
  return type === 'application/pdf' ? 'pdf' : 'none';
}

/** The lock a new bank starts with: confirmation by this PC where the PC has one, else the protection of the app. */
export function defaultLockMode(info) {
  return info && info.available ? 'device' : 'app';
}

/** Every kind of the catalogue by its id, with its pack: { 'de.passport': { ...kind, pack, country, calendar } }. */
export function kindIndex(packs) {
  const out = {};
  for (const pack of packs || []) {
    for (const kind of pack.kinds || []) out[kind.id] = { ...kind, pack: pack.pack, country: pack.country, calendar: pack.calendar };
  }
  return out;
}

/** The documents by country pack and kind, in the order of the catalogue: [{ pack, country, kinds: [{ kind, docs }] }]. */
export function groupDocuments(docs, packs) {
  const groups = [];
  for (const pack of packs || []) {
    const kinds = [];
    for (const kind of pack.kinds || []) {
      const mine = (docs || []).filter((d) => d.kind === kind.id);
      if (mine.length) kinds.push({ kind, docs: mine });
    }
    if (kinds.length) groups.push({ pack: pack.pack, country: pack.country, kinds });
  }
  return groups;
}

const fold = (s) => String(s ?? '').toLocaleLowerCase().replace(/[\s./-]/g, '');

/** Search in the title, the name of the kind, the fields and the file names. Spaces and dots in numbers do not matter. */
export function matchesSearch(doc, kindName, query) {
  const q = fold(query);
  if (!q) return true;
  const texts = [doc.title, kindName, ...Object.values(doc.fields || {}), ...(doc.files || []).map((f) => f.name)];
  return texts.some((v) => fold(v).includes(q));
}

/** The badge of a card: { tone: 'ok' | 'soon' | 'expired', days } or null for a document without an end of validity. */
export function expiryBadge(doc) {
  if (!doc || !doc.state) return null;
  const tone = doc.state === 'expired' ? 'expired' : doc.state === 'soon' ? 'soon' : 'ok';
  return { tone, days: doc.days_left };
}

/** 'required', 'pattern' or null for a value the user typed, as the engine will judge it. */
export function fieldProblem(field, value) {
  const v = String(value ?? '').trim();
  if (!v) return field.required ? 'required' : null;
  if (field.type === 'date' || !field.pattern) return null;
  const pattern = new RegExp(field.pattern);
  const packed = v.replace(/[\s./-]/g, '');
  return pattern.test(v) || pattern.test(packed) || pattern.test(packed.toUpperCase()) ? null : 'pattern';
}

/** The fields of a kind filled from what the app read; values of fields the kind does not have are dropped. */
export function startFields(kind, values) {
  const out = {};
  for (const f of (kind && kind.fields) || []) out[f.id] = (values && values[f.id]) || '';
  return out;
}

// --- dates of the Solar Hijri calendar (the Persian interface types and reads them) ------------------------------------

/** { y, m, d } of an ISO day in the Solar Hijri calendar ("2026-12-02" -> 1405/9/11), or null. */
export function solarParts(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ''));
  if (!m) return null;
  const date = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]), 12));
  const parts = new Intl.DateTimeFormat('en-US-u-ca-persian-nu-latn', { timeZone: 'UTC', year: 'numeric', month: 'numeric', day: 'numeric' })
    .formatToParts(date);
  const pick = (type) => Number((parts.find((p) => p.type === type) || {}).value);
  const out = { y: pick('year'), m: pick('month'), d: pick('day') };
  return out.y && out.m && out.d ? out : null;
}

const latinDigits = (s) => String(s ?? '').replace(/[\u06f0-\u06f9]/g, (c) => String(c.charCodeAt(0) - 0x06f0))
  .replace(/[\u0660-\u0669]/g, (c) => String(c.charCodeAt(0) - 0x0660));

/** What is sent for a Solar Hijri day the user typed: "sh:1405-9-11" (the engine converts it), '' while incomplete. */
export function solarValue(y, m, d) {
  const [yy, mm, dd] = [y, m, d].map((v) => Number(latinDigits(v)));
  if (!(yy >= 1300 && yy <= 1499 && mm >= 1 && mm <= 12 && dd >= 1 && dd <= 31)) return '';
  return `sh:${yy}-${mm}-${dd}`;
}

/** The parts of a value in the form: an ISO day, or "sh:…" typed before. */
export function dateParts(value) {
  const sh = /^sh:(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(String(value || ''));
  if (sh) return { y: Number(sh[1]), m: Number(sh[2]), d: Number(sh[3]) };
  return solarParts(value);
}
