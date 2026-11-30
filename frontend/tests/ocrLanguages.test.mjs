// §53: the reading languages of Settings › Reading photos and scans are named in the UI language.
import test from 'node:test';
import assert from 'node:assert/strict';
import { ocrLanguageName, TESSERACT_LANGUAGES } from '../src/utils/ocrLanguages.js';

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
