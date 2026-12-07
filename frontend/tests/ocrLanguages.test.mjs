// §53: the reading languages of Settings › Reading photos and scans are named in the UI language.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { ocrLanguageName, TESSERACT_LANGUAGES, ocrFailure, ocrFailureDetail, languagesWith } from '../src/utils/ocrLanguages.js';

test('a Tesseract code is named by the browser in the UI language', () => {
  assert.equal(ocrLanguageName('nld', 'de'), 'Niederländisch');
  assert.equal(ocrLanguageName('por', 'en-GB'), 'Portuguese');
  assert.equal(ocrLanguageName('kor', 'ja'), '韓国語');
  assert.match(ocrLanguageName('fas', 'fa'), /\u0641\u0627\u0631\u0633\u06CC/);
  assert.match(ocrLanguageName('chi_sim', 'zh'), /简体中文/);
});

test('an unknown code keeps the name the engine gave', () => {
  assert.equal(ocrLanguageName('xyz', 'de', 'Xyz'), 'Xyz');
  assert.equal(ocrLanguageName('xyz', 'de'), 'xyz');
});

test('every language the engine offers has a tag (backend/app/services/ocr_languages.py CATALOG)', () => {
  for (const code of ['eng', 'deu', 'fra', 'spa', 'ita', 'tur', 'por', 'nld', 'pol', 'rus', 'ukr', 'ces', 'slk', 'hun', 'ron',
    'bul', 'ell', 'swe', 'dan', 'nor', 'fin', 'hrv', 'srp', 'slv', 'cat', 'lit', 'lav', 'est', 'sqi', 'ara', 'fas', 'heb',
    'hin', 'ben', 'urd', 'ind', 'msa', 'vie', 'tha', 'jpn', 'kor', 'chi_sim', 'chi_tra']) {
    assert.ok(TESSERACT_LANGUAGES[code], code);
  }
});

test('every way a click on the page can fail has its own text', () => {
  assert.equal(ocrFailure(403, 'Only the administrator of this StarkLLM can add languages.', true), 'admin');
  assert.equal(ocrFailure(409, 'Fully offline mode is on: turn it off ...', true), 'offline');
  assert.equal(ocrFailure(409, 'Text recognition (Tesseract) is not available on this installation.', true), 'no_ocr');
  assert.equal(ocrFailure(409, 'Not installed yet: fas. Download the language first.', false), 'not_installed');
  assert.equal(ocrFailure(502, 'The language pack could not be downloaded (x). Check the internet connection and try again.', true), 'download');
  assert.equal(ocrFailure(0, undefined, true), 'unreachable');
  assert.equal(ocrFailure(500, undefined, true), 'other');
});

test('the reason of a failed download is shown without the English sentence around it', () => {
  assert.equal(ocrFailureDetail('The language pack could not be downloaded (read timed out (120 s)). Check the internet connection and try again.'), 'read timed out (120 s)');
  assert.equal(ocrFailureDetail('This language is not offered.'), 'This language is not offered.');
  assert.equal(ocrFailureDetail([{ msg: 'Field required' }]), 'Field required');
  assert.equal(ocrFailureDetail(undefined), '');
});

test('the page shows a failure next to its button and tells other accounts before they click', () => {
  const src = fs.readFileSync(new URL('../src/components/OcrSettings.jsx', import.meta.url), 'utf8');
  assert.match(src, /lang\.code === failure\?\.key && <p [^>]*role="alert"/);
  assert.match(src, /failure\?\.key === 'save' && <p [^>]*role="alert"/);
  assert.match(src, /can_manage !== false/);
});

test('a language added from the hint joins the others while there is room', () => {
  assert.deepEqual(languagesWith(['eng', 'deu'], 'fas', 4), ['eng', 'deu', 'fas']);
  assert.deepEqual(languagesWith(['eng', 'fas'], 'fas', 4), ['eng', 'fas']);
  assert.equal(languagesWith(['eng', 'deu', 'fra', 'spa'], 'fas', 4), null);
});

test('the hint downloads only on a click and shows why it failed', () => {
  const src = fs.readFileSync(new URL('../src/components/AddReadingLanguage.jsx', import.meta.url), 'utf8');
  assert.match(src, /onClick=\{\(\) => add\(code\)\}/);
  assert.doesNotMatch(src, /useEffect/);
  assert.match(src, /role="alert"/);
});
