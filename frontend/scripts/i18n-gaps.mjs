// What a missing t() looks like on screen (§53), found in the source, for scripts/check-i18n.mjs and its test:
//  * English text written straight into JSX ("Podcast • Briefing • Quiz"), into a text attribute (title="Pause") or
//    into a label property of a list (badge: 'Storage' in the command palette);
//  * a key of the network layers without a name in Settings › Privacy and permissions (the raw "connection_install");
//  * a connection of the catalog (desktop/connections/catalog.json) without a text in one of the UI languages.
// Pure functions of the source text: tests/i18nGaps.test.mjs feeds them examples.

// Names and technical words that are the same in every language
const ALLOWED = /^(StarkLLM|Ctrl K|JSON|CSV|ZIP|PDF|API|URL|OK|Ollama|MCP|GitHub|YouTube|https?:\/\/\S+|www\.\S+)$/;

const technical = (s) => /[:@/\\]|^[^\s]*\.[^\s]+$|^[A-Z0-9_\-–…]+$|^[a-z]+(?:-[a-z]+)+$|\{|\}/.test(s);
const english = (s) => {
  const v = s.trim();
  if (!v || ALLOWED.test(v) || technical(v)) return false;
  // two words, or one capitalised word ("Storage", "Pause"); "px" or "x" alone is not text
  return /[A-Za-z]{3,}/.test(v) && (/[A-Za-z]{2,}[^A-Za-z]+[A-Za-z]{2,}/.test(v) || /^[A-Z][a-z]{2,}$/.test(v));
};

/** [{ line, text }] of English written straight into a component (a .jsx file). */
export function hardCodedEnglish(source) {
  const found = [];
  const lines = source.split('\n');
  lines.forEach((raw, i) => {
    const line = raw.trim();
    if (line.startsWith('//') || line.startsWith('*') || line.startsWith('/*')) return;
    // JSX text between two tags: <span>Podcast • Briefing • Quiz</span>
    for (const m of raw.matchAll(/>([^<>{}`]*)<\//g)) if (english(m[1]) && !/=>|\)\s*$/.test(m[1])) found.push({ line: i + 1, text: m[1].trim() });
    // JSX text with a value in it: <div>No folders match "{search}"</div>, or the same text on a line of its own
    const alone = /^[A-Z][^<>`;=]*\{[^<>`;=]*$/.test(line) && />$/.test((lines[i - 1] || '').trim()) && /^</.test((lines[i + 1] || '').trim());
    for (const text of [...[...raw.matchAll(/[^=]>([^<>`;=]*\{[^<>`;=]*)<\//g)].map((m) => m[1]), ...(alone ? [line] : [])]) {
      let words = text;
      for (let before = ''; before !== words;) { before = words; words = words.replace(/\{[^{}]*\}/g, ' '); }
      words = words.replace(/:(?=\s)/g, ' ').replace(/[:.!?]?\s*$/, '');
      if (!/[{}()|&?]/.test(words) && english(words)) found.push({ line: i + 1, text: text.trim() });
    }
    // a text attribute: title="Pause", placeholder="Your name"
    for (const m of raw.matchAll(/\b(?:title|placeholder|aria-label|alt|label)="([^"]*)"/g)) if (english(m[1])) found.push({ line: i + 1, text: m[1] });
    // a template text in an attribute: title={`Speed: ${x} tok/s`}
    for (const m of raw.matchAll(/\b(?:title|placeholder|aria-label|alt|label)=\{`([A-Z][a-z]+[ :][^`$]*)/g)) found.push({ line: i + 1, text: m[1].trim() });
    // a choice of two texts in an attribute: title={isPlaying ? "Pause" : "Play"}
    for (const m of raw.matchAll(/=\{[^{}]*\?\s*(["'])([^"']*)\1\s*:\s*(["'])([^"']*)\3\s*\}/g)) {
      for (const v of [m[2], m[4]]) if (english(v)) found.push({ line: i + 1, text: v });
    }
    // a label of a list: badge: 'Storage', subtitle: 'Recent chats'
    for (const m of raw.matchAll(/\b(?:badge|label|title|subtitle|hint|tag)\s*:\s*'([^'\\]*)'/g)) if (english(m[1])) found.push({ line: i + 1, text: m[1] });
  });
  return found;
}

/** The keys of the network layers (FEATURES of desktop/netguard.js, backend/app/core/netguard.py). */
export function featureKeys(source) {
  const block = (source.match(/FEATURES[^=]*=\s*\{([\s\S]*?)\n\}/) || [])[1] || '';
  return [...block.matchAll(/^\s*['"]?([a-z][a-z0-9_]*)['"]?\s*:/gm)].map((m) => m[1]);
}

/** Keys that featureLabel() of the privacy page has no case for: they would be shown raw. */
export function unnamedFeatures(panelSource, keys) {
  return [...new Set(keys)].filter((k) => !panelSource.includes(`case '${k}':`));
}

/** Texts of the connections catalog that lack a language: ["entries/0/description: fa", ...]. */
export function unlocalizedCatalog(catalog, languages) {
  const out = [];
  const walk = (v, where) => {
    if (Array.isArray(v)) { v.forEach((x, i) => walk(x, `${where}/${i}`)); return; }
    if (!v || typeof v !== 'object') return;
    if (typeof v.en === 'string') {
      for (const l of languages) if (typeof v[l] !== 'string' || !v[l].trim()) out.push(`${where}: ${l}`);
      return;
    }
    for (const [k, x] of Object.entries(v)) walk(x, where ? `${where}/${k}` : k);
  };
  walk(catalog, '');
  return out;
}

// Errors of the engine (backend/app): a sentence the user can see is raised as UserError("code", ...), and the page has
// the sentence of that code in every language (src/utils/engineTexts.js). A plain HTTPException with an English
// sentence is allowed only when it stands in scripts/engine-errors-without-code.json (not seen in normal use, or
// translated by its sentence in engineTexts.js, the older way). A single lower-case word ("busy") is a code already.
const RAISED = /\b(HTTPException|UserError)\(/g;

/** The English sentences an engine file raises as a plain HTTPException: [{ line, text }] (text up to the first value). */
export function plainEngineErrors(pySource) {
  const found = [];
  const starts = [...pySource.matchAll(RAISED)];
  starts.forEach((m, i) => {
    if (m[1] !== 'HTTPException') return;
    const call = pySource.slice(m.index, Math.min(i + 1 < starts.length ? starts[i + 1].index : pySource.length, m.index + 700));
    const d = call.match(/(?:\bdetail\s*=\s*|^HTTPException\(\s*[\w.]+\s*,\s*)f?(["'])((?:\\.|(?!\1).)*)\1/s);
    if (!d) return;
    const text = d[2].replace(/\\(["'])/g, '$1').split('{')[0].trim();
    if (!text || /^[a-z_]+$/.test(text)) return;
    found.push({ line: pySource.slice(0, m.index).split('\n').length, text });
  });
  return found;
}

/** The codes an engine file raises with UserError("code", ...). */
export function engineErrorCodes(pySource) {
  return [...pySource.matchAll(/\bUserError\(\s*["']([a-z0-9_]+)["']/g)].map((m) => m[1]);
}

/** The codes the page has a sentence for (the CODED list of src/utils/engineTexts.js). */
export function knownEngineCodes(engineTextsSource) {
  const list = engineTextsSource.split('const CODED = {')[1]?.split('\n};')[0] || '';
  return [...list.matchAll(/^ {2}([a-z0-9_]+): /gm)].map((m) => m[1]);
}
