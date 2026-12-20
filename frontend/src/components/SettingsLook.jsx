// Settings > Look and language (issue #704): every choice applies at once. The rows are also used by the overview.
import React, { useState } from 'react';
import { Check } from 'lucide-react';
import styles from './SettingsParts.module.css';
import { SettingRow, Switch, Segments, ReloadSelect, Card, nameOf } from './SettingsParts';
import { Row } from './SettingsNav';
import { useLucyVisible } from './Lucy';
import { setHidden as setLucyHidden } from '../utils/lucy';
import { DEFAULT_DARK, DEFAULT_LIGHT } from '../utils/themeIds';
import { AVAILABLE_THEMES, applyTheme, getCurrentTheme, themeText } from '../utils/themes';
import { SUPPORTED_LANGUAGES } from '../utils/languages';
import { t, language, setLanguage, calendar, setCalendar, calendarExample } from '../i18n';
import { languageName, CALENDARS } from '../i18n/locales';
import { count } from '../utils/locale';

const CALENDAR_NAMES = {
  auto: t('Automatic, by language'),
  gregory: t('Gregorian'),
  persian: t('Solar Hijri (Iran, Afghanistan)'),
  'islamic-umalqura': t('Islamic (Hijri)'),
};
const FONT_SIZES = [['small', t('Small')], ['medium', t('Medium')], ['large', t('Large')]];
const PIXELS = { small: '14px', medium: '16px', large: '18px' };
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

export function FontRow({ icon }) {
  const [size, setSize] = useState(() => localStorage.getItem('ui_font_size') || 'medium');
  const pick = (next) => {
    setSize(next);
    localStorage.setItem('ui_font_size', next);
    document.documentElement.style.fontSize = PIXELS[next];
  };
  return <SettingRow id="font-size" icon={icon}><Segments choices={FONT_SIZES} value={size} onChange={pick} label={nameOf('font-size')} /></SettingRow>;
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
        <SettingRow id="lucy" hint={t('Lucy explains the first steps and shows up on empty pages. She never covers buttons and never appears in error messages.')}>
          <Switch checked={lucyOn} onChange={(on) => setLucyHidden(!on)} label={nameOf('lucy')} />
        </SettingRow>
      </Card>
      <Card title={t('Language')}>
        <LanguageRow />
        <CalendarRow />
        <Row id="panel-dictation" label={nameOf('dictation-languages')} hint={t('For dictation, with its speech model')} onOpen={() => onOpen('dictation')} />
        <Row id="panel-voices" label={nameOf('reading-voices')} hint={t('The voice of each language')} onOpen={() => onOpen('voices')} />
      </Card>
      <Card title={t('Keyboard')}>
        <Row id="panel-shortcuts" label={nameOf('shortcuts')} hint={t('All shortcuts at a glance')} onOpen={() => onOpen('shortcuts')} />
      </Card>
    </>
  );
}
