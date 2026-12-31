import { useState } from 'react';
import { t } from '../i18n';
import { endsOnPause, saveTalkSettings, talkSettings } from '../utils/voiceTurn';
import { echoCancels, speakingInterrupts } from '../utils/voiceLevel';
import { setLiveTextEnabled } from '../utils/liveSegments';
import styles from './TalkPanel.module.css';

// The options of Talk mode, as a list of checkboxes: in the "Talk settings" popover of the Talk strip (TalkPanel.jsx)
// and in Settings > Look and language > Languages (DictationLanguages.jsx). The same settings in both places
// (utils/voiceTurn.js saves them and tells the other place). `live` ({ on, set }) is left out in Settings, where
// "Show the words while I speak" already stands for dictation; it is the same setting.
export default function TalkOptions({ settings, change, turns, speakInterrupts, echo, live = null }) {
  return (
    <div className={styles.options}>
      <label><input type="checkbox" checked={settings.tap} onChange={(e) => change({ tap: e.target.checked })} /> {t('Tap to start and stop')}</label>
      {turns && <label><input type="checkbox" checked={endsOnPause(settings, turns)} disabled={!settings.tap} aria-describedby={settings.tap ? undefined : 'talk-ends-hint'} onChange={(e) => change({ ends: e.target.checked })} /> {t('Send when I stop speaking')}</label>}
      {turns && !settings.tap && <span id="talk-ends-hint" className={styles.optionHint}>{t('Only with “Tap to start and stop”.')}</span>}
      <label><input type="checkbox" checked={Boolean(settings.confirm)} onChange={(e) => change({ confirm: e.target.checked })} /> {t('Always confirm before sending')}</label>
      <label><input type="checkbox" checked={settings.voice} onChange={(e) => change({ voice: e.target.checked })} /> {t('Read answers aloud')}</label>
      <label><input type="checkbox" checked={speakInterrupts} disabled={!settings.voice} onChange={(e) => change({ speak: e.target.checked })} /> {t('Interrupt by speaking')}</label>
      {!echo && <span className={styles.optionHint}>{t('Use headphones to interrupt by speaking: without them the voice itself may interrupt.')}</span>}
      {live && <label><input type="checkbox" checked={live.on} onChange={(e) => { setLiveTextEnabled(e.target.checked); live.set(e.target.checked); }} /> {t('Show the words while I speak')}</label>}
      <p className={styles.privacy}>{t('Your voice is written down on this computer and is not kept. The conversation is saved like a typed chat.')}</p>
    </div>
  );
}

/** The same options in Settings, without a Talk session: read and saved here (the strip reads them again). "Send when
 *  I stop speaking" is offered as in the strip of an engine that tells the end of a turn (every 2.10 engine). */
export function TalkSettings() {
  const [settings, setSettings] = useState(talkSettings);
  const change = (next) => {
    const merged = { ...settings, ...next };
    saveTalkSettings(merged);
    setSettings(merged);
  };
  return <TalkOptions settings={settings} change={change} turns speakInterrupts={speakingInterrupts(settings)} echo={echoCancels()} />;
}
