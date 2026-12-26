import { t } from '../i18n';
import { UI_LOCALE, list } from './locale';
import { ocrLanguageName } from './ocrLanguages';
import { engineText } from './engineTexts';

// Texts of the engine about a document that could not be read, in the user's language (others stay as they are).
const INTERRUPTED = 'Reading this file was interrupted several times. It may be too large for this computer. Press "Re-index" to try again.';

// Why a document could not be read, in the user's language. The engine stores the reason in English
// (llm_service.describe_indexing_error, file_kind.py, readable_text.py); a reason that is not known here is shown as it is.
const MISSING_LANGUAGE = /^The writing on this picture is in a language StarkLLM does not read here yet \[([a-z_,]+)\]/;

/** The languages of a picture that could not be read, as a hint with download buttons (AddReadingLanguage); else null. */
export function missingLanguages(reason) {
  const m = String(reason || '').trim().match(MISSING_LANGUAGE);
  return m ? { state: 'missing', languages: m[1].split(',') } : null;
}

/** A picture model that hardly reads writing (llava), and the one that is recommended for this PC (picture_model.py). */
export const weakPictureModel = (model, better) => t('The picture model {model} can hardly read writing. Please install {better} in the Model Hub; StarkLLM recommends it for this computer. Then choose "Re-index" for this document.', { model, better });

const REASONS = [
  [/^The picture model (\S+) can hardly read writing, so this picture was not read\. Install (\S+) in the Model Hub/, (m) => weakPictureModel(m[1], m[2])],
  [/^This file could not be opened as ([A-Z0-9]+): it may be damaged, or another kind of file that was renamed to \.([a-z0-9]+)\.$/,
    (m) => t('This file could not be opened as {kind}: it may be damaged, or another kind of file that was renamed to .{ext}.', { kind: m[1], ext: m[2] })],
  [/^This file could not be opened: it is damaged/, () => t('This file could not be opened: it is damaged or incomplete, or another kind of file that was renamed. Please save or download it again.')],
  [/^The file is protected with a password/, () => t('The file is protected with a password, so StarkLLM cannot read its text. Save a copy without the password and upload it again.')],
  [/^This file is a program/, () => t('This file is a program, not a document, so it was not read.')],
  [/^This file is an archive/, () => t('This file is an archive. Unpack it and add the documents in it.')],
  [/^This file is protected with a password or saved in an old Office format/, () => t('This file is protected with a password or saved in an old Office format. Save a copy without the password as .docx, .xlsx or .pptx and add it again.')],
  [/^This kind of picture cannot be read/, () => t('This kind of picture cannot be read. Save it as JPG or PNG and add it again.')],
  [/^This file has no readable text/, () => t('This file has no readable text; it is not the kind of file its name says.')],
  [/^The text in this file cannot be read/, () => t('The text in this file cannot be read: the file is damaged or incomplete, or uses a font without readable letters. Please save or download it again, or scan it.')],
  [MISSING_LANGUAGE, (m) => t('The writing on this picture seems to be in one of these languages, which StarkLLM does not read here yet: {languages}. Add the right one in Settings > Reading photos and scans, then re-index the document.', { languages: list(m[1].split(',').map((code) => ocrLanguageName(code, UI_LOCALE, code))) })],
  [/^The writing on this picture could not be read/, () => t('The writing on this picture could not be read. Check the reading languages in Settings > Reading photos and scans, or add a clearer photo.')],
  [/^No text content could be extracted/, () => t('No text was found in this file.')],
  [/^Ollama is not reachable/, () => t('Ollama is not reachable, so the document could not be read into the search. Start Ollama, then re-index the document.')],
  [/^Ollama took too long/, () => t('Ollama took too long for this document. Try again, or use a smaller file.')],
  [/^The embedding model is not installed/, () => t('The embedding model is not installed in Ollama. Install it, then re-index the document.')],
  [/^The search index was made with another embedding model \((\d+) numbers per passage, now (\d+)\)/,
    (m) => t('The search index was made with another embedding model ({have} numbers per passage, now {got}), so this document was not added. Nothing else was changed. Choose the earlier embedding model again, or press Re-index on this document: then all documents here are moved to the new model.', { have: m[1], got: m[2] })],
  [/^Indexing was interrupted and the file is no longer/, () => t('Indexing was interrupted and the file is no longer on this computer. Delete this entry and upload the file again.')],
];

export function indexingError(reason) {
  if (reason === INTERRUPTED) return t('Reading this file was interrupted several times. It may be too large for this computer. Press “{button}” to try again.', { button: t('Re-index') });
  const text = String(reason || '').trim();
  for (const [pattern, say] of REASONS) {
    const m = text.match(pattern);
    if (m) return say(m);
  }
  return engineText(text);
}
