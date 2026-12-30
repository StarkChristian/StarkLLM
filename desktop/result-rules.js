'use strict';
// What a connection's tool answers, checked before the assistant gets it (catalog field "emptyResult",
// docs/connections.md). Docling turns a page that is only a picture (a scan) into a document without text: the assistant
// would then say that the document is empty. A tool named by the rule whose text is empty or nearly empty gets a short
// note instead: no text found, the pages may be scans, add the file to StarkLLM directly. No Electron here:
// desktop/test/result-rules.test.js.

const { t } = require('./i18n');

// the note, in the language of StarkLLM (desktop/locales)
const emptyNote = () => t('No text was found in this document. Its pages may be scans or pictures: add the file to StarkLLM directly, which can read them.');
const FIELD = /^[A-Za-z_][\w-]{0,63}$/;
const glob = (pattern) => new RegExp(`^${String(pattern).replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*')}$`);

// the rules of an entry, checked with the catalog (connections-core.js validateCatalog) -> messages
function checkEmptyRules(entry) {
  const rules = entry.emptyResult;
  if (rules == null) return [];
  if (!Array.isArray(rules) || !rules.length) return ['emptyResult must be a list of rules'];
  const errors = [];
  rules.forEach((r, i) => {
    const at = `emptyResult[${i}]`;
    if (!r || typeof r.tool !== 'string' || !/^[\w*.-]{1,64}$/.test(r.tool)) errors.push(`${at}: tool`);
    if (r && r.field != null && (typeof r.field !== 'string' || !FIELD.test(r.field))) errors.push(`${at}: field is the name of a text in the answer`);
    if (!r || !Number.isInteger(r.minChars) || r.minChars < 1 || r.minChars > 1000) errors.push(`${at}: minChars is a whole number from 1 to 1000`);
  });
  return errors;
}

// the text of an answer: one field of a JSON answer ({"markdown": "..."}), or the whole answer
function textOf(result, field) {
  const s = String(result == null ? '' : result);
  if (!field) return s;
  try {
    const v = JSON.parse(s);
    if (v && typeof v === 'object' && typeof v[field] === 'string') return v[field];
  } catch { /* not JSON: the whole answer */ }
  return s;
}

// letters and digits, without markup: "<!-- image -->", "##", "|---|" count for nothing
const wordChars = (text) => (String(text).replace(/<!--[\s\S]*?-->/g, '').match(/[\p{L}\p{N}]/gu) || []).length;

// -> true when a rule names the tool and its text has fewer letters and digits than the rule asks for
function nearlyEmpty(rules, tool, result) {
  const list = (Array.isArray(rules) ? rules : []).filter((r) => r && typeof r.tool === 'string' && glob(r.tool).test(String(tool)));
  return list.some((r) => wordChars(textOf(result, r.field)) < r.minChars);
}

module.exports = { emptyNote, checkEmptyRules, textOf, wordChars, nearlyEmpty };
