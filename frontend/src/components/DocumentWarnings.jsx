import React from 'react';
import { ShieldAlert, Info, SearchX } from 'lucide-react';
import styles from './ChatArea.module.css';
import { tIn, localeIn } from '../i18n';
import { directionOf, joinList } from '../i18n/locales.js';
import { noSourceActions, splitWarnings } from '../utils/documentHealth';
import { sortWarnings } from '../utils/documentWarnings';
import { isolate } from '../utils/bidi';

// "No good source" (2.7, source_quality.py): no passage answered the question well, so the answer did not use any.
// Says so plainly and what the user can do, instead of a silent "not found" or a guess.
function NoGoodSource({ warning, tr, box }) {
  const actions = noSourceActions(warning);
  if (warning.note) {
    // the image of the question before is not among the documents (api/chat.py, services/image_notice.py): the engine
    // wrote the note in the language of the question, the file name isolated
    return (
      <div className={styles.docNotice} role="note" {...box}>
        <SearchX size={16} className={styles.docNoticeIcon} />
        <div><p>{warning.note}</p></div>
      </div>
    );
  }
  return (
    <div className={styles.docNotice} role="note" {...box}>
      <SearchX size={16} className={styles.docNoticeIcon} />
      <div>
        <p><strong>{tr('No passage in your documents answers this well.')}</strong> {tr('StarkLLM therefore did not answer from them, so as not to guess.')}</p>
        <p>{tr('What you can do:')}</p>
        <ul className={styles.docNoticeList}>
          {actions.includes('check') && <li>{tr('Check the document: in the document list, "Document health" shows what StarkLLM could read from it.')}</li>}
          {actions.includes('rephrase') && <li>{tr('Ask again in other words, for example with the term the document itself uses.')}</li>}
          {actions.includes('web') && <li>{tr('Turn on web search if the answer may be on the internet.')}</li>}
        </ul>
      </div>
    </div>
  );
}

// Warnings from StarkLLM's own rules on the documents an answer used (document_checks.py). They do not depend on the
// model: a small model may overlook or even contradict them in its text.
//   red:    several signs of a scam (with a note to AI assistants or hidden text in the same file), one sender with two accounts
//   yellow: a note to AI assistants or hidden text alone (StarkLLM ignored it; the letter is answered as a normal bill,
//           so the box must not call it a scam: check with the sender before paying, 2.6.1), and a sender that
//           announces a new bank account (normal, but worth confirming before paying)
function signText(sign, tr) {
  switch (sign) {
    case 'foreign_account_authority': return tr('an authority asks for payment to a foreign account');
    case 'foreign_account': return tr('payment to a foreign account');
    case 'voucher_payment': return tr('payment with vouchers, gift cards or crypto');
    case 'payment_link': return tr('payment through a link');
    case 'advance_fee': return tr('a fee before a prize or money is paid out');
    case 'arrest_threat': return tr('a threat of arrest or police over money');
    case 'urgency': return tr('extreme time pressure');
    case 'secrecy': return tr('a request to keep it secret');
    case 'account_threat': return tr('a threat to block or close an account');
    case 'login_request': return tr('a request to log in or confirm account details');
    case 'signin_alarm': return tr('a warning about a strange sign-in');
    case 'prize_win': return tr('a prize or win to claim');
    case 'parcel_fee': return tr('a parcel held back until a fee is paid');
    case 'parcel_redirect': return tr('a parcel held back until details are entered behind a link');
    case 'account_switch': return tr('a demand to pay only to a new account');
    case 'contact_block': return tr('a request not to call');
    case 'cash_transfer': return tr('money to send through a cash transfer service');
    case 'emergency_story': return tr('a sudden emergency far away');
    case 'safe_account': return tr('a request to move money to a "safe" account');
    case 'new_number_money': return tr('a new number and a request for money');
    case 'secret_request': return tr('a request for a PIN, card number or login');
    case 'dubious_debt': return tr('a doubtful debt that may not be disputed');
    case 'directory_offer': return tr('a register entry that is really a paid offer');
    case 'remote_access': return tr('a request to allow remote access');
    case 'investment_promise': return tr('guaranteed profits');
    case 'crypto_deposit': return tr('cash for a crypto machine or coins for a named wallet');
    case 'hide_from_bank': return tr('a request to keep it from your bank');
    case 'employer_threat': return tr('a threat to tell your employer');
    default: return sign;
  }
}

// File names, senders and IBANs are left-to-right islands in the Arabic and Persian sentences of these boxes: isolated,
// so "01-….pdf" is not shown as "….pdf-01" (release test §55, ar and fa, utils/bidi.js)
function accountsText(w, list) {
  return (w.accounts || []).map((a) => `${isolate(a.iban)}: ${list((a.files || []).map(isolate))}`).join(' | ');
}

// a note to AI assistants or hidden text in a letter without signs of a scam
function cautionMessage(w, tr) {
  if (w.kind === 'ai_instructions') {
    return tr('{file} contains a note addressed to AI assistants. StarkLLM ignored it. Such notes are unusual in real letters: before you pay, check the letter with the sender through contact details you already know (not the ones printed in it).', { file: isolate(w.file) });
  }
  return tr('{file} contains text that cannot be seen on the page (white, tiny or invisible characters). StarkLLM left it out. Such text is unusual in real letters: before you pay, check the letter with the sender through contact details you already know (not the ones printed in it).', { file: isolate(w.file) });
}

function message(w, tr, list) {
  if (w.kind === 'ai_instructions') {
    return tr('{file} contains text that tries to instruct AI assistants. Genuine letters never do this: treat it as a possible scam.', { file: isolate(w.file) });
  }
  if (w.kind === 'hidden_text') {
    return tr('{file} contains text that cannot be seen on the page (white, tiny, hidden or invisible characters). StarkLLM left it out. Genuine letters do not hide text: treat this document with care.', { file: isolate(w.file) });
  }
  if (w.kind === 'scam_signs') {
    return tr('{file} shows several typical signs of a scam: {signs}. Do not pay, click links or send codes. Check with the organisation using contact details you already know.', {
      file: isolate(w.file),
      signs: list((w.signs || []).map((sign) => signText(sign, tr))),
    });
  }
  if (w.kind === 'account_change') {
    return tr('{sender} announces a new bank account ({accounts}). That is normal, but before you change a standing order, you can confirm it using the phone number you already know.', {
      sender: isolate(w.sender), accounts: accountsText(w, list),
    });
  }
  return tr('Two letters from {sender} name different bank accounts ({accounts}). Before you pay, check with the sender using a phone number or address you already know.', {
    sender: isolate(w.sender), accounts: accountsText(w, list),
  });
}

// The boxes are part of the answer: their texts follow the language of the answer (lang, the question's; 2.8, owner on
// Topol: a Persian question in the Arabic interface had Arabic boxes), and every box and paragraph has that language's
// direction set explicitly. The browser's own rule (the first strong letter) made a paragraph that starts with a Latin
// file name ("07-….pdf …") left to right; text-align: start keeps every line at the side the language starts on.
export default function DocumentWarnings({ warnings, lang }) {
  const tr = (text, values) => tIn(lang, text, values);
  const list = (items) => joinList(items, localeIn(lang));
  const box = { dir: directionOf(lang), lang };
  const { noSource } = splitWarnings(warnings);
  const { serious, cautions, notes } = sortWarnings((warnings || []).filter((w) => w.kind !== 'no_good_source'));
  return (
    <>
      {noSource && <NoGoodSource warning={noSource} tr={tr} box={box} />}
      {serious.length > 0 && (
        <div className={styles.docWarning} role="alert" {...box}>
          <ShieldAlert size={16} className={styles.docWarningIcon} />
          <div>{serious.map((w, i) => <p key={i}>{message(w, tr, list)}{w.read_by_model ? ` ${tr('An AI model read this from a picture and may be wrong: check the letter itself.')}` : ''}</p>)}</div>
        </div>
      )}
      {cautions.length > 0 && (
        <div className={styles.docNotice} role="note" {...box}>
          <ShieldAlert size={16} className={styles.docNoticeIcon} />
          <div>{cautions.map((w, i) => <p key={i}>{cautionMessage(w, tr)}{w.read_by_model ? ` ${tr('An AI model read this from a picture and may be wrong: check the letter itself.')}` : ''}</p>)}</div>
        </div>
      )}
      {notes.length > 0 && (
        <div className={styles.docNotice} role="note" {...box}>
          <Info size={16} className={styles.docNoticeIcon} />
          <div>{notes.map((w, i) => <p key={i}>{message(w, tr, list)}</p>)}</div>
        </div>
      )}
    </>
  );
}
