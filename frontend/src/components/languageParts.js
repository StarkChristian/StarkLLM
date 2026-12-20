import DictationLanguages from './DictationLanguages';
import VoicePackages from './VoicePackages';

// The parts of Settings > Look and language > Languages that come with a feature of their own (SettingsLanguages.jsx).
// null: the feature is not in this version. Then the page leaves the part out and the search does not know its settings
// (needs in settingsRegister.js). To add one: import the component here and put it in the place of null; it gets the
// token and draws its own heading. tests/settingsLanguages.test.mjs fails when the component exists and is not here.
export const LANGUAGE_PARTS = {
  // understanding speech: the languages of dictation and its speech model (DictationLanguages.jsx)
  speech: DictationLanguages,

  // reading aloud: a voice for each language, fetched and removed here (VoicePackages.jsx)
  voices: VoicePackages,
};

/** For settingsHere: { speech, voices }, true where the part is there. */
export const languagePartsHere = (parts = LANGUAGE_PARTS) => Object.fromEntries(Object.entries(parts).map(([id, Part]) => [id, Boolean(Part)]));
