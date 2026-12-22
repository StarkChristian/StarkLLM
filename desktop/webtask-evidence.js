// Web tasks: a "done" of a task that creates or saves something needs evidence on the page (8 Dec 2026).
//
// On the n8n test PC, a 27b model (qwen3) ended "create the workflow 'daily news to Telegram', do not activate" with "Workflow created and
// saved ... inactive", and n8n had saved nothing. A model's own words are no proof. So, for a task that asks to create
// or save something, the loop (webtask-core.js) asks this file before it gives the answer, on a fresh look at the page
// after the last step that wrote something:
//  * a saved state that the page shows as a short text of its own ("Saved", "All changes saved", "Gespeichert", ...);
//  * the name the task gave the thing (in quotes) listed on another page than the one it was made on, where that page
//    did not show it before the task wrote anything;
//  * the address that changed during a step that wrote: to one with a new id (n8n 1.x: /workflow/new -> /workflow/AbC123),
//    or it lost the mark of a new thing (n8n 3.5: /workflow/AbC123?new=true -> /workflow/AbC123). n8n 3.5 shows no
//    "Saved" anywhere, so for it the address is the evidence.
// None of them: the model gets one more try (save it, or say plainly that it is not confirmed); after that the answer
// is given with facts.saved = 'unconfirmed', and the app puts "not confirmed" above it (webTaskText.js).
// Arabic and Persian words are \u escapes (docs/RULES.md, R2).
const { fold } = require('./webtask-words');

// The task asks to create or save something. Only these: "add to the basket", "change the address" or "send the form"
// have their own checks or none (a form that was sent shows no "saved").
const WRITE_LATIN = /(?<![\p{L}\p{N}])(create[sd]?|creating|save[sd]?|saving|set ?up|make a new|new (workflow|item|entry|page|note|document|contact|project|task|record|file|folder)|erstell\p{L}*|anleg\p{L}*|leg\p{L}* .{1,60}? an|neu\p{L}* (workflow|eintrag|seite|notiz|kontakt|projekt|aufgabe|datei|ordner)|speicher\p{L}*|abspeicher\p{L}*|crea|crear|cree|creen|creado|guarda\p{L}*|guarde|cr[eé]e[rz]?|cr[eé]ation|enregistr\p{L}*|sauvegard\p{L}*|creare|crei|salva\p{L}*|salvare|olu[sş]tur\p{L}*|kaydet\p{L}*|kaydedin)(?![\p{L}\p{N}])/u;
const WRITE_OTHER = [
  '\u0623\u0646\u0634\u0626', '\u0625\u0646\u0634\u0627\u0621', '\u0627\u0646\u0634\u0627\u0621', '\u0627\u062d\u0641\u0638', '\u062d\u0641\u0638', // ar: create, save
  '\u0628\u0633\u0627\u0632', '\u0627\u06cc\u062c\u0627\u062f', '\u0630\u062e\u06cc\u0631\u0647', '\u0628\u0633\u0627\u0632\u06cc\u062f', // fa: make, create, save
  '创建', '新建', '建立', '保存', '儲存', '作成', '新規',
].map(fold);

// ... unless it asks how to do it: "explain how to create a workflow" makes nothing
const ASKS_HOW = /(?<![\p{L}\p{N}])(explain\p{L}*|how (do|to|can|would)|describe|erklär\p{L}*|erkläre|wie (kann|man|erstelle|lege|speicher)|beschreib\p{L}*|expl[ií]ca\p{L}*|c[oó]mo (se )?(crea|guarda)|comment (cr[eé]er|enregistrer)|spiega\p{L}*|come (si )?(crea|salva)|nasıl|açıkla\p{L}*)(?![\p{L}\p{N}])/u;

function isWriteTask(task) {
  const t = fold(task);
  if (ASKS_HOW.test(t)) return false;
  return WRITE_LATIN.test(t) || WRITE_OTHER.some((w) => t.includes(w));
}

// What a page shows as its saved state, as a short text of its own (compared whole, without punctuation).
const SAVED = new Set([
  'saved', 'all changes saved', 'changes saved', 'saved successfully', 'successfully saved', 'save successful', 'created successfully', 'successfully created', 'has been saved', 'was saved', 'draft saved', 'workflow saved',
  'gespeichert', 'alle änderungen gespeichert', 'änderungen gespeichert', 'erfolgreich gespeichert', 'wurde gespeichert', 'gespeichert!', 'erfolgreich erstellt', 'wurde erstellt', 'entwurf gespeichert',
  'guardado', 'guardada', 'cambios guardados', 'guardado correctamente', 'se ha guardado', 'creado correctamente',
  'enregistré', 'enregistrée', 'modifications enregistrées', 'enregistré avec succès', 'sauvegardé', 'créé avec succès',
  'salvato', 'salvata', 'modifiche salvate', 'salvato correttamente', 'creato correttamente',
  'kaydedildi', 'değişiklikler kaydedildi', 'başarıyla kaydedildi', 'oluşturuldu', 'başarıyla oluşturuldu',
  '\u062a\u0645 \u0627\u0644\u062d\u0641\u0638', '\u062a\u0645 \u062d\u0641\u0638 \u0627\u0644\u062a\u063a\u064a\u064a\u0631\u0627\u062a', '\u0645\u062d\u0641\u0648\u0638', '\u062a\u0645 \u0627\u0644\u0625\u0646\u0634\u0627\u0621', // ar
  '\u0630\u062e\u06cc\u0631\u0647 \u0634\u062f', '\u062a\u063a\u06cc\u06cc\u0631\u0627\u062a \u0630\u062e\u06cc\u0631\u0647 \u0634\u062f', '\u0630\u062e\u06cc\u0631\u0647 \u0634\u062f\u0647', '\u0627\u06cc\u062c\u0627\u062f \u0634\u062f', // fa
  '已保存', '保存成功', '已儲存', '儲存成功', '创建成功', '已创建',
  '保存しました', '保存済み', '保存されました', '作成しました', '作成されました',
].map((w) => fold(w)));
const whole = (s) => fold(s).replace(/[!.。！✓✔]+$/u, '').replace(/^[✓✔]\s*/u, '').trim();
function savedSign(snap) {
  if (!snap) return '';
  const texts = [...(Array.isArray(snap.shortTexts) ? snap.shortTexts : []), ...(snap.elements || []).map((e) => e && e.label)];
  return texts.find((x) => typeof x === 'string' && SAVED.has(whole(x))) || '';
}

// the names a task gives the thing it makes: the text in quotes ('...', "...", „...“, «...», 「...」)
function namesIn(task) {
  const out = [];
  const re = /'([^'\n]{3,80})'|"([^"\n]{3,80})"|„([^“”\n]{3,80})[“”]|“([^”\n]{3,80})”|‘([^’\n]{3,80})’|«\s?([^»\n]{3,80})\s?»|「([^」\n]{3,80})」|『([^』\n]{3,80})』/gu;
  for (let m = re.exec(String(task || '')); m; m = re.exec(String(task || ''))) {
    const name = m.slice(1).find(Boolean).trim();
    if (name && !out.includes(name)) out.push(name);
  }
  return out.slice(0, 5);
}
const shows = (snap, name) => {
  const n = fold(name);
  return [snap.title, snap.text, ...(snap.elements || []).map((e) => e && e.label)].some((x) => fold(x).includes(n));
};

const where = (url) => {
  try { const u = new URL(url); return { origin: u.origin, path: u.pathname.replace(/\/+$/, '') || '/', query: u.searchParams }; } catch { return null; }
};
// a part of an address that looks like the id of a thing that was just made: letters with digits, or a long code
const ID = /^(?=.*\d)[A-Za-z0-9_-]{4,64}$|^[A-Za-z0-9_-]{16,64}$/;
// what marks an address as a thing that is not saved yet: /new, /create, /draft, or ?new=true (n8n 3.5)
const NEW_PART = /^(new|create|draft|unsaved)$/i;
const NEW_KEY = /^(new|draft|unsaved|isnew)$/i;
const markedNew = (at) => at.path.split('/').some((p) => NEW_PART.test(p))
  || [...at.query.entries()].some(([k, v]) => NEW_KEY.test(k) && !/^(false|0|no)$/i.test(v));
// How the address changed during a step that wrote, as evidence of a save: '' when it did not. A new id in the path
// (n8n 1.x: /workflow/new -> /workflow/AbC123), or the mark of a new thing that went away (n8n 3.5 gives the id at
// once and only drops ?new=true when the workflow is saved: measured 8 Dec 2026).
function newId(before, after) {
  const a = where(before);
  const b = where(after);
  if (!a || !b || a.origin !== b.origin) return '';
  if (a.path !== b.path) {
    const old = new Set(a.path.split('/'));
    const id = b.path.split('/').find((part) => part && !old.has(part) && ID.test(part));
    if (id) return id;
  }
  return markedNew(a) && !markedNew(b) && (a.path === b.path || b.path.startsWith(a.path.replace(/\/(new|create|draft|unsaved)$/i, ''))) ? 'saved address' : '';
}

// ── Tasks that send something (MSI test of 16 Dec 2026): "reserve a table for Friday" ended with "the reservation was sent
// successfully", and "Reservierung absenden" had never been pressed (no request left the page). Such a task ends as done
// only when a click, Enter or a background request that sends was allowed by the user in this task, and the page then
// shows a sign of success that it did not show before (a yes alone is not enough: in the English run the date field was
// invalid, the browser sent nothing, and the model wrote "I have submitted the table reservation"). Otherwise the model gets the one more try of the "unconfirmed"
// guard, and then the answer goes out with facts.saved = 'notsent' (nothing was sent) or 'nosuccess' (sent, no sign of
// success), which the app puts above the answer.
const SEND_LATIN = /(?<![\p{L}\p{N}])(book|booking|reserve|reservation|send|submit|order|buy|purchase|sign up|register|apply|make an appointment|buchen|buche|bucht|buchung|reservier\p{L}*|bestell\p{L}*|senden|sende|schick\p{L}*|absend\p{L}*|abschick\p{L}*|übermittel\p{L}*|kaufen|kaufe|anmelden|registrier\p{L}*|beantrag\p{L}*|vereinbar\p{L}*|reserv[ae]\p{L}*|envi[ae]\p{L}*|env[ií]e|compra|comprar|compre|pedido|pedir|solicit\p{L}*|r[ée]serv\p{L}*|envoy\p{L}*|envoi|command\p{L}*|ach[eè]t\p{L}*|inscri\p{L}*|soumet\p{L}*|prenot\p{L}*|invia\p{L}*|invii|ordina\p{L}*|acquist\p{L}*|iscriv\p{L}*|rezervasyon\p{L}*|rezerve\p{L}*|g[öo]nder\p{L}*|sipari[şs]\p{L}*|sat[ıi]n al\p{L}*|kaydol\p{L}*|ba[şs]vur\p{L}*|randevu al\p{L}*)(?![\p{L}\p{N}])/u;
const SEND_OTHER = [
  '\u0627\u062d\u062c\u0632', '\u062d\u062c\u0632', '\u0627\u0631\u0633\u0644', '\u0627\u0631\u0633\u0627\u0644', '\u0627\u0637\u0644\u0628', '\u0627\u0634\u062a\u0631', // ar: book, send, order, buy
  '\u0631\u0632\u0631\u0648', '\u0628\u0641\u0631\u0633\u062a', '\u0633\u0641\u0627\u0631\u0634', '\u0628\u062e\u0631', '\u062b\u0628\u062a \u0646\u0627\u0645', // fa: reserve, send, order, buy, sign up
  '预订', '预定', '预约', '預訂', '預約', '发送', '發送', '提交', '下单', '下單', '订购', '訂購', '购买', '購買', '报名',
  '予約', '送信', '注文', '購入', '申し込', '申込', '提出',
].map(fold);
function isSendTask(task) {
  const t = fold(task);
  if (ASKS_HOW.test(t)) return false;
  return SEND_LATIN.test(t) || SEND_OTHER.some((w) => t.includes(w));
}

// what a page shows when a booking, an order or a message went through
const SUCCESS_LATIN = /(?<![\p{L}\p{N}])(thank you|thanks|confirmed|confirmation|successfully|success|has been (sent|received|booked|submitted)|was (sent|received|booked|submitted)|we have received|vielen dank|danke|best[äa]tigt|best[äa]tigung|erfolgreich|wurde (gesendet|versendet|übermittelt|gebucht|reserviert|angenommen)|eingegangen|ist eingegangen|gracias|confirmad\p{L}*|enviad[oa]|recibid[oa]|reservad[oa]|merci|confirm[ée]e?s?|envoy[ée]e?s?|re[çc]u|r[ée]serv[ée]e?|grazie|confermat\p{L}*|inviat[oa]|ricevut[oa]|prenotat[oa]|te[şs]ekk[üu]r\p{L}*|onayland[ıi]|g[öo]nderildi|al[ıi]nd[ıi]|ba[şs]ar[ıi]l[ıi])(?![\p{L}\p{N}])/gu;
const SUCCESS_OTHER = [
  '\u0634\u0643\u0631\u0627', '\u062a\u0645 \u0627\u0644\u0627\u0631\u0633\u0627\u0644', '\u062a\u0645 \u0627\u0644\u062a\u0627\u0643\u064a\u062f', '\u062a\u0645 \u0627\u0644\u062d\u062c\u0632', // ar: thanks, sent, confirmed, booked
  '\u0645\u062a\u0634\u0643\u0631', '\u0633\u067e\u0627\u0633', '\u0627\u0631\u0633\u0627\u0644 \u0634\u062f', '\u062b\u0628\u062a \u0634\u062f', '\u062a\u0627\u064a\u064a\u062f \u0634\u062f', '\u0631\u0632\u0631\u0648 \u0634\u062f', // fa
  '谢谢', '感谢', '成功', '已提交', '已发送', '已確認', '已确认', 'ありがとう', '完了', '送信しました', '受け付け', '確定しました',
].map(fold);
function successSigns(snap) {
  if (!snap) return new Set();
  const t = fold([snap.title, ...(Array.isArray(snap.shortTexts) ? snap.shortTexts : []), String(snap.text || '').slice(0, 4000)].join(' \n '));
  return new Set([...[...t.matchAll(SUCCESS_LATIN)].map((m) => m[1]), ...SUCCESS_OTHER.filter((w) => t.includes(w))]);
}

function createEvidence(task) {
  const write = isWriteTask(task);
  const send = !write && isSendTask(task);
  let sends = 0; // clicks, Enter and background requests that send, allowed by the user
  let beforeSend = null; // the signs of success the page showed when it was sent
  const names = namesIn(task);
  const before = new Set(); // path|name: a name the page showed before the task wrote anything
  let writes = 0;
  let firstPath = ''; // where the task wrote first (the editor)
  let pending = null; // the address before the last step that wrote; the next two looks say where it led
  let lookAfter = 0;
  let moved = ''; // the address changed to one with a new id during a step that wrote

  return {
    get writeTask() { return write; },
    get sendTask() { return send; },
    // something was typed (not a search), chosen or pressed with a yes: a form to send (MSI B2)
    get filled() { return writes > 0; },
    get sends() { return sends; },
    // a click, Enter or a background request that sends, with the user's yes (webtask-core.js); snap: the page before it
    sent(snap) { sends++; beforeSend = successSigns(snap); },
    // every look at the page (webtask-core.js, before each step)
    look(snap) {
      if (!snap || !snap.url) return;
      if (pending) {
        if (newId(pending, snap.url)) { moved = snap.url; pending = null; } else if (--lookAfter <= 0) pending = null;
      }
      if (!writes) {
        const at = where(snap.url);
        for (const n of names) if (at && shows(snap, n)) before.add(`${at.path}|${fold(n)}`);
      }
    },
    // a step that wrote: a click the user said yes to or that saves, typing (not a search), a choice, a paste
    wrote(url) {
      writes++;
      const at = where(url);
      if (!firstPath && at) firstPath = at.path;
      pending = url;
      lookAfter = 2; // a save can take a moment longer than one step
    },
    // On the newest look at the page: { ok, how } or { ok: false, why }. ok for every task that does not create or
    // save anything.
    check(snap) {
      if (send) {
        if (!sends) return { ok: false, kind: 'notsent', why: 'no button that sends, books or orders was pressed with the user\'s yes in this task' };
        const now = successSigns(snap);
        if ([...now].some((w) => !beforeSend.has(w))) return { ok: true, how: 'the page shows a sign of success after the send' };
        return { ok: false, kind: 'nosuccess', why: 'the button that sends was pressed with the user\'s yes, but the page shows no sign of success (no thanks, no confirmation), so the request may not have gone out, for example because the page did not accept a field' };
      }
      if (!write) return { ok: true, how: 'not a task that creates or saves' };
      if (!writes) return { ok: false, kind: 'unconfirmed', why: 'no step of this task wrote anything' };
      if (!snap) return { ok: false, kind: 'unconfirmed', why: 'no page' };
      if (pending && newId(pending, snap.url)) moved = snap.url;
      const sign = savedSign(snap);
      if (sign) return { ok: true, how: `the page shows "${sign}"` };
      const at = where(snap.url);
      const listed = names.find((n) => at && at.path !== firstPath && shows(snap, n) && !before.has(`${at.path}|${fold(n)}`));
      if (listed) return { ok: true, how: `"${listed}" is listed on ${at.path}` };
      if (moved) return { ok: true, how: `the address changed to ${moved}` };
      return { ok: false, kind: 'unconfirmed', why: 'the page shows no saved state, the thing is in no list, and the address did not change to a saved one' };
    },
  };
}

module.exports = { createEvidence, isWriteTask, isSendTask, successSigns, savedSign, namesIn, newId };
