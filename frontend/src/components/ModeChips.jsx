import React from 'react';
import { Compass, Columns2, TerminalSquare, X } from 'lucide-react';
import styles from './InputBar.module.css';
import { t } from '../i18n';
import HintButton from './HoverHint';
import { splitAround } from '../utils/bidi';
import { activeModeChips } from '../utils/modeChips';
import { placeOf, withPlace } from '../utils/modelPlace';
import CloudMark from './CloudMark';

// the entry of the second-model list that turns comparing off (no model has this name)
const COMPARE_OFF = ' off';

// The modes that are on, as coloured chips inside the message box above the text (chat page F, issue #575): web task
// blue, compare violet, terminal amber. Each has a × of 24 px that turns it off. A model or folder name is isolated
// (<bdi>), so a Latin name keeps its order in Arabic and Persian. While the second model is being picked, the compare
// chip holds the list of models (§54: the list, its × and Esc always turn it off again).
export default function ModeChips({ useWebTask, onToggleWebTask, compareModel, onSetCompareModel, comparePicking, setComparePicking, installedModels = [], modelPlaces = {}, useTerminal, terminalFolder, onClearTerminalFolder }) {
  const chips = activeModeChips({ useWebTask, compareModel, comparePicking: Boolean(onSetCompareModel) && comparePicking, useTerminal, terminalFolder });
  if (!chips.length) return null;
  // the × explains itself like the other buttons of the box (HoverHint.jsx): its name, and what happens then
  const off = (label, action, then) => (
    <HintButton className={styles.chipX} onClick={action} name={label} text={then}><X size={14} aria-hidden="true" /></HintButton>
  );
  return (
    <div className={styles.modeChips}>
      {chips.map((chip) => {
        if (chip.id === 'webtask') {
          return (
            <span key="webtask" className={`${styles.modeChip} ${styles.toneWeb}`}>
              <Compass size={14} aria-hidden="true" className={styles.chipIcon} />
              <span className={styles.chipText}>{t('Web task')}</span>
              {off(t('Turn off web task'), onToggleWebTask, t('Your next message is a normal question again.'))}
            </span>
          );
        }
        if (chip.id === 'compare' && chip.picking) {
          return (
            <span key="compare" className={`${styles.modeChip} ${styles.toneCompare} ${styles.comparePicker}`}>
              <Columns2 size={14} aria-hidden="true" className={styles.chipIcon} />
              <select
                className={styles.chipSelect}
                autoFocus
                value=""
                aria-label={t('Second model')}
                onChange={(e) => {
                  const v = e.target.value;
                  if (v && v !== COMPARE_OFF) onSetCompareModel(v);
                  setComparePicking(false);
                }}
                onKeyDown={(e) => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); setComparePicking(false); } }}
              >
                <option value="" disabled>{t('Second model…')}</option>
                <option value={COMPARE_OFF}>{t('Turn comparing off')}</option>
                {installedModels.map(m => <option key={m} value={m}>{withPlace(m, placeOf(m, modelPlaces), t('Cloud'))}</option>)}
              </select>
              {off(t('Turn comparing off'), () => setComparePicking(false))}
            </span>
          );
        }
        if (chip.id === 'compare') {
          const [before, after] = splitAround(t('Compare with {model}'), 'model');
          return (
            <span key="compare" className={`${styles.modeChip} ${styles.toneCompare}`}>
              <Columns2 size={14} aria-hidden="true" className={styles.chipIcon} />
              <span className={styles.chipText}>{before}<bdi>{chip.model}</bdi>{after}</span>
              <CloudMark place={placeOf(chip.model, modelPlaces)} />
              {off(t('Stop comparing'), () => onSetCompareModel(''), t('The next answer comes from one model only.'))}
            </span>
          );
        }
        return (
          <span key="terminal" className={`${styles.modeChip} ${styles.toneTerminal}`} title={terminalFolder.folder}>
            <TerminalSquare size={14} aria-hidden="true" className={styles.chipIcon} />
            <span className={styles.chipText}>{t('Terminal')} · <bdi>{chip.folder}</bdi></span>
            {off(t('Stop using this folder'), onClearTerminalFolder, t('StarkLLM no longer works in this folder.'))}
          </span>
        );
      })}
    </div>
  );
}
