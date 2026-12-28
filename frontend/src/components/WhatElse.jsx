// "What else can I do?" (owner, 2.10: documents first, agent second): a short card on the start page of the help
// centre with the three things StarkLLM does besides documents today. Each title opens the help article about it.
import React from 'react';
import { Globe, Workflow, Smartphone } from 'lucide-react';
import { WHAT_ELSE } from '../utils/whatElse';
import styles from './WhatElse.module.css';
import { t } from '../i18n';

const ICONS = { 'web-tasks': Globe, n8n: Workflow, phone: Smartphone };

function words(id) {
  switch (id) {
    case 'web-tasks': return [t('Web tasks'), t('On Windows, StarkLLM can do tasks on websites for you in its own browser window. It asks you before important steps.')];
    case 'n8n': return [t('n8n automations'), t('Connect your own n8n, and StarkLLM can explain, build and change your workflows. It stays off until you turn it on.')];
    default: return [t('Your phone'), t('Pair the StarkLLM app for Android to ask about your documents and send photos of letters from your phone.')];
  }
}

export default function WhatElse({ onOpen }) {
  return (
    <section className={styles.card} aria-labelledby="what-else-title">
      <h3 id="what-else-title" className={styles.title}>{t('What else can I do?')}</h3>
      <p className={styles.lead}>{t('StarkLLM is made for your documents first. It can also do this:')}</p>
      <ul className={styles.list}>
        {WHAT_ELSE.map(({ id, help }) => {
          const [name, text] = words(id);
          const Icon = ICONS[id];
          return (
            <li key={id} className={styles.item}>
              <Icon size={18} className={styles.icon} aria-hidden="true" />
              <div>
                <button type="button" className={styles.link} onClick={() => onOpen(help)} aria-describedby={`what-else-${id}`}>{name}</button>
                <p id={`what-else-${id}`} className={styles.text}>{text}</p>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
