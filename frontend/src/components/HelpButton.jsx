// The "?" of a page or a dialog: opens the help centre at the article that explains it (utils/help.js, topic
// "documents#manage"). In a dialog it opens the help on top of the dialog; closing the help returns to it.
import React from 'react';
import { CircleHelp } from 'lucide-react';
import { t } from '../i18n';
import { openHelp } from '../utils/help';

export default function HelpButton({ topic, label, className, size = 16, withText = false }) {
  const name = label ? t('Help: {title}', { title: label }) : t('Help');
  return (
    <button type="button" className={className || 'help-btn'} onClick={(e) => { e.stopPropagation(); openHelp(topic); }}
      title={name} aria-label={withText ? undefined : name} data-help-topic={topic}>
      <CircleHelp size={size} aria-hidden="true" />
      {withText && <span>{t('Help')}</span>}
    </button>
  );
}
