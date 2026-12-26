import React, { useEffect, useState } from 'react';
import { UserRound, Mail } from 'lucide-react';
import styles from './MemoryManager.module.css';
import { t, language } from '../i18n';
import { languageNameIn } from '../utils/answerPersona';
import { aboutYouLines } from '../utils/memoryAboutYou';

// "What StarkLLM knows about you" (docs/design/proactive.md 5.2): beside the facts of the memory, what StarkLLM uses
// about the user in all workspaces: how to answer (Settings > About you and how to answer) and the details for reply
// letters (Settings > Your details for letters). Shown here, changed where they live, so each value has one place.
export default function MemoryAboutYou({ token, onOpenSettings }) {
  const [me, setMe] = useState(null);
  const [profile, setProfile] = useState(null);

  useEffect(() => {
    let gone = false;
    const headers = { Authorization: `Bearer ${token}` };
    const get = (url, set) => fetch(url, { headers })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (!gone) set(d || {}); })
      .catch(() => { if (!gone) set({}); });
    get('/api/v1/auth/me', setMe);
    get('/api/v1/letters/profile', setProfile);
    return () => { gone = true; };
  }, [token]);

  if (!me || !profile) return null;
  const lines = aboutYouLines(me, profile, (code) => languageNameIn(code, language()));
  const change = (section) => onOpenSettings && (
    <button type="button" className={styles.linkBtn} onClick={() => onOpenSettings(section)}>{t('Change in Settings')}</button>
  );

  return (
    <section className={styles.aboutYou} aria-labelledby="memory-about-you">
      <h3 id="memory-about-you" className={styles.sectionTitle}>{t('Used in all your workspaces')}</h3>
      <div className={styles.aboutRow}>
        <UserRound size={16} aria-hidden="true" />
        <div className={styles.aboutText}>
          <strong>{t('About you and how to answer')}</strong>
          <span>{t('Answer language')}: {lines.language || t('The language of my question')}</span>
          <span>{t('Call me')}: {lines.callMe ? <bdi>{lines.callMe}</bdi> : t('Not set')}</span>
          {lines.about && <span className={styles.aboutQuote} dir="auto">{lines.about}</span>}
        </div>
        {change('instructions')}
      </div>
      <div className={styles.aboutRow}>
        <Mail size={16} aria-hidden="true" />
        <div className={styles.aboutText}>
          <strong>{t('Your details for letters')}</strong>
          <span dir="auto">{lines.address ? <bdi>{lines.address}</bdi> : t('Not set')}</span>
        </div>
        {change('letters')}
      </div>
      <p className={styles.aboutNote}>{t('Not kept here: your documents and chats stay in their own places. Deadline reminders read your letters, never this page.')}</p>
    </section>
  );
}
