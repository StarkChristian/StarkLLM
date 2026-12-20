// Settings > Look and language > Languages: everything that is chosen per language on one page. First the app itself,
// then understanding speech, then reading aloud. The last two come from utils/languageParts.js.
import React from 'react';
import styles from './SettingsParts.module.css';
import { Card } from './SettingsParts';
import { LanguageRow, CalendarRow } from './SettingsLook';
import { LANGUAGE_PARTS } from '../utils/languageParts';
import { t } from '../i18n';

export default function SettingsLanguages({ token, parts = LANGUAGE_PARTS }) {
  return (
    <>
      <div className={styles.intro}>
        <h2>{t('Languages')}</h2>
        <p>{t('Which languages StarkLLM uses, and for what')}</p>
      </div>
      <Card>
        <LanguageRow />
        <CalendarRow />
      </Card>
      {Object.entries(parts).map(([id, Part]) => Part && <div key={id} className={styles.section} data-language-part={id}><Part token={token} /></div>)}
    </>
  );
}
