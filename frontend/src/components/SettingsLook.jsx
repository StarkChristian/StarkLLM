// Settings > Look and language (issue #704): every choice applies at once. The rows of the language
// and the calendar stand on the page Languages (SettingsLanguages.jsx).
import React, { useEffect, useState } from 'react';
import { Check } from 'lucide-react';
import styles from './SettingsParts.module.css';
import { SettingRow, Switch, Slider, ReloadSelect, Card, nameOf } from './SettingsParts';
import { Row } from './SettingsNav';
import { useLucyVisible } from './Lucy';
import { setHidden as setLucyHidden } from '../utils/lucy';
import { DEFAULT_DARK, DEFAULT_LIGHT } from '../utils/themeIds';
import { AVAILABLE_THEMES, applyTheme, getCurrentTheme, themeText } from '../utils/themes';
import { SUPPORTED_LANGUAGES } from '../utils/languages';
import { t, language, setLanguage, calendar, setCalendar, calendarExample } from '../i18n';
import { languageName, CALENDARS } from '../i18n/locales';
import { count, UI_LOCALE } from '../utils/locale';
import { shortcutText } from '../utils/shortcuts';
import { SIZES, DEFAULT_SIZE, FONTS, savedTextLook, setTextLook, stepSize, onTextLook } from '../utils/textLook';

const CALENDAR_NAMES = {
  auto: t('Automatic, by language'),
  gregory: t('Gregorian'),
  persian: t('Solar Hijri (Iran, Afghanistan)'),
  'islamic-umalqura': t('Islamic (Hijri)'),
};
// the sample of "Standard" shows Inter, the font of index.css (fonts.css), also while another font is chosen
const STANDARD_SAMPLE = "'Inter', var(--font-script), -apple-system, sans-serif";
const FONT_NAMES = {
  standard: t('Standard'),
  system: t('Font of the computer'),
  readable: t('Easy to read'),
  book: t('Book (serif)'),
  dyslexic: t('For dyslexia'),
};
const FIRST = 8;   // so many themes stand open; the chosen one is always among them

export function ThemeRow({ icon }) {
  const [theme, setTheme] = useState(getCurrentTheme);
  const [all, setAll] = useState(false);
  const [first] = useState(() => {
    const ids = [...new Set([DEFAULT_LIGHT, DEFAULT_DARK, ...AVAILABLE_THEMES.map((th) => th.id)])];   // the two defaults first
    return ids.indexOf(theme) < FIRST ? ids.slice(0, FIRST) : [...ids.slice(0, FIRST - 1), theme];
  });
  const shown = all ? AVAILABLE_THEMES : first.map((id) => AVAILABLE_THEMES.find((th) => th.id === id)).filter(Boolean);
  const pick = (newTheme) => { setTheme(newTheme); applyTheme(newTheme); };
  return (
    <SettingRow id="theme" icon={icon} hint={t('{count} themes, light and dark', { count: count(AVAILABLE_THEMES.length) })} below={(
      <div className={styles.themes} role="group" aria-labelledby="name-theme">
        {shown.map((th) => {
          const text = themeText(th.id);
          return (
            <button key={th.id} type="button" className={styles.theme} aria-pressed={theme === th.id} title={text.desc} onClick={() => pick(th.id)}>
              {/* a theme with a pattern shows its own: its CSS variables apply to this element */}
              <span className={styles.preview} aria-hidden="true" data-theme={th.pattern ? th.id : undefined}
                style={th.pattern ? { backgroundColor: th.bg, backgroundImage: 'var(--bg-pattern)', backgroundSize: 'var(--bg-pattern-size)' } : { background: th.bg }}>
                <i style={{ background: th.card }} /><i style={{ background: th.accent }} />
              </span>
              <span className={styles.themeName}>{text.name}{theme === th.id && <Check size={16} aria-hidden="true" />}</span>
            </button>
          );
        })}
      </div>
    )}>
      <button type="button" className={styles.button} aria-expanded={all} onClick={() => setAll(!all)}>
        {all ? t('Show fewer') : t('Show all {count}', { count: count(AVAILABLE_THEMES.length) })}
      </button>
    </SettingRow>
  );
}

// Settings > Look: the size of the text, 85 to 200 percent, and the font (utils/textLook.js). Both apply at once;
// the sample shows them on a short text.
function useTextLook() {
  const [look, setLook] = useState(() => savedTextLook(localStorage));
  useEffect(() => onTextLook(setLook), []);
  return [look, (change) => setLook(setTextLook(localStorage, document.documentElement, change))];
}

export function FontRow({ icon }) {
  const [look, change] = useTextLook();
  const at = SIZES.indexOf(look.size);
  const percent = (value) => new Intl.NumberFormat(UI_LOCALE, { style: 'percent' }).format(value / 100);
  return (
    <SettingRow id="font-size" icon={icon} hint={shortcutText(t('Also with Ctrl+Plus and Ctrl+Minus; Ctrl+0 sets it back.'))} below={(
      <p className="text-look-sample">{t('This is how your text looks. Choose what is easy for you to read.')}</p>
    )}>
      <span className={styles.sizeSteps}>
        <button type="button" className={styles.button} onClick={() => change({ size: stepSize(look.size, -1) })} dir="ltr" disabled={at <= 0} title={t('Smaller text')}>
          <span aria-hidden="true">A&minus;</span><span className="sr-only">{t('Smaller text')}</span>
        </button>
        <Slider id="set-text-size" min={0} max={SIZES.length - 1} step={1} value={at} text={percent(look.size)}
          onChange={(i) => change({ size: SIZES[i] })} aria-label={nameOf('font-size')} />
        <button type="button" className={styles.button} onClick={() => change({ size: stepSize(look.size, 1) })} dir="ltr" disabled={at >= SIZES.length - 1} title={t('Bigger text')}>
          <span aria-hidden="true">A+</span><span className="sr-only">{t('Bigger text')}</span>
        </button>
      </span>
      {look.size !== DEFAULT_SIZE && <button type="button" className={styles.button} onClick={() => change({ size: DEFAULT_SIZE })}>{t('Normal size')}</button>}
    </SettingRow>
  );
}

export function FontFaceRow({ icon }) {
  const [look, change] = useTextLook();
  return (
    <SettingRow id="font" icon={icon} hint={t('Persian, Arabic, Chinese and Japanese text keeps its own letters.')} below={(
      <div className={styles.themes} role="group" aria-labelledby="name-font">
        {Object.keys(FONTS).map((id) => (
          <button key={id} type="button" className={styles.theme} aria-pressed={look.font === id} onClick={() => change({ font: id })}>
            <span className={styles.fontSample} style={{ fontFamily: FONTS[id] || STANDARD_SAMPLE }} aria-hidden="true">Aa Bb 123</span>
            <span className={styles.themeName}>{FONT_NAMES[id]}{look.font === id && <Check size={16} aria-hidden="true" />}</span>
          </button>
        ))}
      </div>
    )} />
  );
}

export function LanguageRow({ icon }) {
  return (
    <SettingRow id="language" icon={icon} htmlFor="set-language" hint={t('The AI answers in the language of your question, whatever the interface language.')}>
      <ReloadSelect id="set-language" value={language()} onApply={setLanguage}>
        {SUPPORTED_LANGUAGES.map(({ code, nativeName }) => {
          const here = languageName(code, language());
          return <option key={code} value={code}>{here === nativeName ? nativeName : `${nativeName} \u00b7 ${here}`}</option>;
        })}
      </ReloadSelect>
    </SettingRow>
  );
}

export function CalendarRow({ icon }) {
  return (
    <SettingRow id="calendar" icon={icon} htmlFor="set-calendar" hint={t('The calendar of the dates StarkLLM writes. Today: {date}', { date: calendarExample(calendar()) })}>
      <ReloadSelect id="set-calendar" value={calendar()} onApply={setCalendar}>
        {CALENDARS.map((choice) => <option key={choice} value={choice}>{CALENDAR_NAMES[choice]}</option>)}
      </ReloadSelect>
    </SettingRow>
  );
}

export default function SettingsLook({ onOpen }) {
  const lucyOn = useLucyVisible();
  return (
    <>
      <Card title={t('Look')}>
        <ThemeRow />
        <FontRow />
        <FontFaceRow />
        <SettingRow id="lucy" hint={t('Lucy explains the first steps and shows up on empty pages. She never covers buttons and never appears in error messages.')}>
          <Switch checked={lucyOn} onChange={(on) => setLucyHidden(!on)} label={nameOf('lucy')} />
        </SettingRow>
      </Card>
      <Card title={t('Language')}>
        <Row id="panel-language" label={t('Languages')} hint={t('Which languages StarkLLM uses, and for what')} state={languageName(language(), language())} onOpen={() => onOpen('language')} />
      </Card>
      <Card title={t('Keyboard')}>
        <Row id="panel-shortcuts" label={nameOf('shortcuts')} hint={t('All shortcuts at a glance')} onOpen={() => onOpen('shortcuts')} />
      </Card>
    </>
  );
}
