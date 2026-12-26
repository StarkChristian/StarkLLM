import { t } from '../i18n';

// A quick look at a photo of a letter BEFORE it is read (backend services/photo_quality.py): too dark, too pale,
// blurred, part of the page cut off, a strong shadow, too small or strongly tilted. The app says it in one friendly line with "Use anyway" and "Choose another";
// it never stops the upload. Any trouble with the look itself (an older engine, no connection) says nothing.

const PHOTO = /\.(jpe?g|png|webp|tiff?)$/i;
const MAX_BYTES = 30 * 1024 * 1024; // as the engine's route: a larger picture is not looked at

export const isPhoto = (name) => PHOTO.test(String(name || ''));

/** The problems the engine sees in a picture file, in their order of weight; [] for anything else. */
export async function photoProblems(file, headers, fetchFn = fetch) {
  if (!file || !isPhoto(file.name) || !(file.size > 0) || file.size > MAX_BYTES) return [];
  try {
    const form = new FormData();
    form.append('file', file);
    const res = await fetchFn('/api/v1/photo-quality/check', { method: 'POST', headers, body: form });
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data && data.problems) ? data.problems.filter((p) => p in TEXTS) : [];
  } catch {
    return [];
  }
}

const TEXTS = {
  dark: () => t('The photo is too dark. Please take it again in more light.'),
  bright: () => t('The photo is too bright and the text is pale. Please take it again without flash or strong light.'),
  blurry: () => t('The photo is blurry. Please hold the phone still and take it again.'),
  cut: () => t('Part of the page is cut off in the photo. Please take it again with the whole page in the picture.'),
  shadow: () => t('Part of the page is in shadow. Please take the photo again in even light, with no shadow on the page.'),
  small: () => t('The photo is very small, so some words may not be readable. Please use a bigger photo or take it closer.'),
  tilted: () => t('The page is very crooked in the photo. Please hold the phone straight above the page.'),
};

/** The line for the weightiest problem (only one: a short hint, not a list). */
export const coachText = (problems) => (problems && problems[0] && TEXTS[problems[0]] ? TEXTS[problems[0]]() : '');

export const coachLabels = () => ({ title: t('Check the photo'), use: t('Use anyway'), other: t('Choose another') });
