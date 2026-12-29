import React from 'react';
import { t } from '../i18n';
import styles from './WebTaskCard.module.css';

// Whether a terminal command runs walled off (desktop/terminal-box.js, desktop/sandbox-core.js): on its question card
// and on its step. extra.walled is true, false or absent; absent says nothing (the wall is switched off), so nothing
// new is shown. extra.outside: this computer has the wall, but this command cannot run in it. extra.network: the user
// said yes to the internet for this one command. extra.settings: the Windows wall, where such a command can also read
// Windows settings and the user's environment variables.
function wallTexts(x) {
  if (!x || typeof x.walled !== 'boolean') return null;
  if (!x.walled && x.outside === true) return { mark: t('Not walled off: runs with your full rights'), hint: t('This command runs with your full rights, outside the closed box.') };
  if (!x.walled) {
    return { mark: t('Not walled off on this computer'),
      hint: t('This computer cannot wall off commands. The command can reach your other files and the internet, like a program you start yourself.') };
  }
  return x.network
    ? { mark: t('Runs walled off: only this folder, with internet'),
      hint: t('This command can change only the files in this folder. It can use the internet, because you said yes for this command.'),
      also: x.settings === true ? t('With the internet, this command can also read Windows settings and your environment variables.') : '' }
    : { mark: t('Runs walled off: only this folder, no internet'),
      hint: t('This command can change only the files in this folder. It cannot see your other files or use the internet.') };
}

export default function WallMark({ extra }) {
  const w = wallTexts(extra);
  if (!w) return null;
  return (
    <div className={extra.walled ? styles.hint : styles.warn}>
      <strong>{w.mark}</strong>
      <br />
      <span>{w.hint}</span>
      {w.also ? <><br /><span>{w.also}</span></> : null}
    </div>
  );
}

// the line the app adds to the output of a walled-off command (extra.note): why it stopped or never started
export function WallNote({ note }) {
  if (note === 'timeout') return <p className={styles.warn}>{t('The command was stopped: it ran too long.')}</p>;
  if (note === 'box') return <p className={styles.warn}>{t('The command did not start: the wall around it could not be set up. Nothing was run.')}</p>;
  return null;
}
