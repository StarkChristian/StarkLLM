// The help articles, built into the app (no network: the help works offline). The text lives in frontend/help/
// (one markdown file per article and language, utils/help.js); this file only collects them for the interface.
// Each file is its own small part of the build, loaded from the app itself when the help centre opens: only the
// interface language and English (where an article is missing) are read, not all ten languages at every start.
import features from '../../help/features.json';
import { articlesFor } from './help';
import { language, ON_MAC } from '../i18n';
import { macHelp } from '../i18n/thisComputer.js';

const FILES = import.meta.glob('../../help/*/*.md', { query: '?raw', import: 'default' });

let cache = null;
/** The articles in the interface language (English where one is missing), in the order of features.json. */
export async function loadHelpArticles() {
  const lang = language();
  if (cache && cache.lang === lang) return cache.list;
  const wanted = Object.keys(FILES).filter((p) => p.includes(`/help/${lang}/`) || p.includes('/help/en/'));
  const texts = await Promise.all(wanted.map((p) => FILES[p]()));
  const mac = ON_MAC ? (await import('../../help/mac.json')).default : null;  // lines of their own for the Mac
  const onMac = (p, text) => { const [code, file] = p.split('/').slice(-2); return macHelp(text, mac[code]?.[file.replace('.md', '')]); };
  const files = Object.fromEntries(wanted.map((p, i) => [p, mac ? onMac(p, texts[i]) : texts[i]]));
  cache = { lang, list: articlesFor(files, lang, features.order, 'en') };
  return cache.list;
}

/** The article (and anchor) that explains a feature or settings page: helpTopicOf('settings.system'). */
export function helpTopicOf(featureId) {
  return features.features.find((f) => f.id === featureId)?.help || '';
}
