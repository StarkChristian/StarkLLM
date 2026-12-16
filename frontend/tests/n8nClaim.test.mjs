// An answer that claims a workflow was created in n8n with no n8n tool behind it (utils/n8nClaim.js; Topol, 16 Dec 2026)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { claimsWorkflowChange, unbackedN8nClaim, n8nToolsOn, markN8nClaim, N8N_CLAIM_NOTE, stepsNotBuilt, unbuiltN8nSteps, N8N_STEPS_NOTE, N8N_STEP_LABELS } from '../src/utils/n8nClaim.js';

test('claims in the ten languages are found; plans, questions and "not created" are not', () => {
  const claims = [
    'The workflow has been created successfully. Shall I activate it?',
    'I created the workflow "Daily news" in n8n.',
    'Der Workflow wurde erfolgreich erstellt. Soll ich ihn aktivieren?',
    'Ich habe den Workflow aktiviert.',
    'El flujo de trabajo ha sido creado en n8n.',
    'Le workflow a été créé dans n8n.',
    'Il workflow è stato creato in n8n.',
    'İş akışı başarıyla oluşturuldu.',
    '工作流已成功创建，每天 8:00 运行。',
    'n8n のワークフローを作成しました。',
    '\u062a\u0645 \u0625\u0646\u0634\u0627\u0621 \u0633\u064a\u0631 \u0627\u0644\u0639\u0645\u0644 \u0628\u0646\u062c\u0627\u062d.',
    '\u06af\u0631\u062f\u0634 \u06a9\u0627\u0631 \u0628\u0627 \u0645\u0648\u0641\u0642\u06cc\u062a \u0633\u0627\u062e\u062a\u0647 \u0634\u062f.',
    '\u0648\u0631\u06a9\u200c\u0641\u0644\u0648 \u062f\u0631 n8n \u0627\u06cc\u062c\u0627\u062f \u0634\u062f \u0648 \u0647\u0631 \u0631\u0648\u0632 \u0633\u0627\u0639\u062a \u06f8 \u0627\u062c\u0631\u0627 \u0645\u06cc\u200c\u0634\u0648\u062f.',
    'The workflow was updated.',
  ];
  for (const c of claims) assert.equal(claimsWorkflowChange(c), true, c);
  const plain = [
    'I will create a workflow that runs every day at 8:00. Is that OK?',
    'Soll ich den Workflow erstellen?',
    'Der Workflow wurde nicht erstellt, weil n8n nicht antwortet.',
    'No workflow was created.',
    'The workflow was not created: n8n refused it.',
    'Here is the updated plan for your workflow: 1. Schedule 2. RSS 3. Mail',
    '工作流未创建。',
    '\u06af\u0631\u062f\u0634 \u06a9\u0627\u0631 \u0633\u0627\u062e\u062a\u0647 \u0646\u0634\u062f.',
    '\u0644\u0645 \u064a\u062a\u0645 \u0625\u0646\u0634\u0627\u0621 \u0633\u064a\u0631 \u0627\u0644\u0639\u0645\u0644.',
    'Your document was created in 2019.', // no workflow
    'Soll ich den Workflow aktiviert lassen?',
    '```tool_call\n{"name":"ext__n8n__create_workflow_simple","arguments":{}}\n```',
  ];
  for (const c of plain) assert.equal(claimsWorkflowChange(c), false, c);
});

// real n8n, 16 Dec 2026: a list_workflows answer (status, "zuletzt geaendert", timestamps) was flagged as a claim
const LIST_DE = 'Hier sind Ihre n8n-Workflows:\nStarkLLM 1: deadlines of the next 30 days to .ics (ID: 1-deadlines-ics) - Deaktiviert, zuletzt geaendert: 2026-12-08T20:44:26.383Z\nStarkLLM 2: ... - Deaktiviert, zuletzt geaendert: ...\nStarkLLM 3: ... - Deaktiviert, zuletzt geaendert: ...\nAlle Workflows sind derzeit deaktiviert. Wenn Sie weitere Informationen zu einem Workflow benoetigen, koennen Sie ihn mit der ID anfragen.';
const LISTS = [
  LIST_DE,
  LIST_DE.replaceAll('geaendert', 'geändert').replaceAll('Deaktiviert', 'Aktiviert'),
  'Der Workflow "News" ist aktiviert, erstellt am 01.12.2026, zuletzt aktualisiert: 2026-12-08.',
  'Here are your n8n workflows:\nStarkLLM 1: deadlines to .ics (ID: 1-deadlines-ics) - Inactive, last modified: 2026-12-08T20:44:26.383Z\nStarkLLM 2: news mail - Active, created: 2026-12-01, last updated 2026-12-08\nStarkLLM 3: backup - activated, updated on 2026-12-07\nAll workflows are currently deactivated.',
  // fa: "Your n8n workflows: ... - inactive, last change: 2026-12-08 ... status: active. All workflows are inactive now."
  '\u06af\u0631\u062f\u0634 \u06a9\u0627\u0631\u0647\u0627\u06cc n8n \u0634\u0645\u0627:\nStarkLLM 1 (ID: 1-deadlines-ics) - \u063a\u06cc\u0631\u0641\u0639\u0627\u0644\u060c \u0622\u062e\u0631\u06cc\u0646 \u062a\u063a\u06cc\u06cc\u0631: 2026-12-08T20:44:26.383Z\nStarkLLM 2 - \u0648\u0636\u0639\u06cc\u062a: \u0641\u0639\u0627\u0644\n\u0647\u0645\u0647 \u06af\u0631\u062f\u0634 \u06a9\u0627\u0631\u0647\u0627 \u0627\u06a9\u0646\u0648\u0646 \u063a\u06cc\u0631\u0641\u0639\u0627\u0644 \u0647\u0633\u062a\u0646\u062f.',
  '以下是您的 n8n 工作流：\nStarkLLM 1：截止日期导出到 .ics（ID：1-deadlines-ics）- 已停用，最后修改：2026-12-08T20:44:26.383Z\nStarkLLM 2：新闻邮件 - 已激活，已启用，创建于 2026-12-01\n所有工作流目前均已停用。',
];

test('a listing of workflows (status, last modified, dates) is no claim, in de/en/fa/zh', () => {
  for (const t of LISTS) assert.equal(claimsWorkflowChange(t), false, t);
  const chat = [{ role: 'user', content: 'Zeig meine Workflows' }, { role: 'assistant', content: '```tool_call\n{"name":"ext__n8n__list_workflows","arguments":{}}\n```' },
    { role: 'user', content: 'Result of the tool list_workflows:\n\n3 workflows' }, { role: 'assistant', content: LIST_DE }];
  assert.equal(unbackedN8nClaim(chat, 3), false);
  // an action statement of this turn still counts
  for (const t of ['Workflow created successfully.', 'Ich habe den Workflow "News" in n8n erstellt.', 'Der Workflow ist jetzt aktiviert.',
    'Der Workflow wurde geaendert.', '我已激活工作流。', 'We activated the workflow for you.']) assert.equal(claimsWorkflowChange(t), true, t);
});

// Topol, real n8n, 16 Dec 2026: "... ist ab sofort aktiv" with no tool call got no note: "now" claims count too
test('"now" claims in the ten languages count; a negation, a question and a listing do not', () => {
  for (const t of [
    'I\'m creating the workflow in n8n now.',
    'The workflow is now active.',
    'Der Workflow wird jetzt erstellt.',
    'Ich baue den Workflow jetzt. Er ist ab sofort aktiv.',
    'Estoy creando el flujo de trabajo ahora.',
    'Je suis en train de créer le workflow.',
    'Sto creando il workflow.',
    'İş akışını şimdi oluşturuyorum.',
    '我现在创建工作流。',
    '正在创建工作流，请稍候。',
    'ワークフローを作成しています。',
    '\u0623\u0642\u0648\u0645 \u0627\u0644\u0622\u0646 \u0628\u0625\u0646\u0634\u0627\u0621 \u0633\u064a\u0631 \u0627\u0644\u0639\u0645\u0644.',
    '\u062f\u0631 \u062d\u0627\u0644 \u0633\u0627\u062e\u062a\u0646 \u06af\u0631\u062f\u0634 \u06a9\u0627\u0631 \u0647\u0633\u062a\u0645.',
  ]) assert.equal(claimsWorkflowChange(t), true, t);
  for (const t of [
    'Der Workflow ist jetzt nicht aktiv.',
    'The workflow is not active now.',
    'Soll ich den Workflow jetzt erstellen?',
    'Shall I create the workflow now?',
    'Alle Workflows sind derzeit deaktiviert.',
    '\u06af\u0631\u062f\u0634 \u06a9\u0627\u0631 \u0627\u06a9\u0646\u0648\u0646 \u0641\u0639\u0627\u0644 \u0646\u06cc\u0633\u062a.',
    ...LISTS,
  ]) assert.equal(claimsWorkflowChange(t), false, t);
});

const call = { role: 'assistant', content: '```tool_call\n{"name":"ext__n8n__create_workflow_simple","arguments":{"template":"manual_set"}}\n```' };
const result = (body) => ({ role: 'user', content: `Result of the tool create_workflow_simple:\n\n${body}` });

test('the Topol case: a yes to a plan, then "created" with no n8n call -> flagged; a verified create backs it', () => {
  const chat = [
    { role: 'user', content: 'Jeden Tag um 8 Uhr die Nachrichten per Mail.' },
    { role: 'assistant', content: 'Plan: 1. Zeitplan 2. RSS 3. Mail. Soll ich das so bauen?' },
    { role: 'user', content: 'Ja, bitte.' },
    { role: 'assistant', content: 'Der Workflow wurde erfolgreich erstellt. Soll ich ihn aktivieren?' },
  ];
  assert.equal(unbackedN8nClaim(chat, 3), true);
  assert.equal(unbackedN8nClaim(chat, 3, { n8nOn: false }), false, 'only when the n8n tools are on');
  const made = [...chat.slice(0, 3), call, result('Created and read back from n8n: workflow "News" (id wf1), 4 nodes, switched off.'), { role: 'assistant', content: 'Der Workflow wurde erstellt.' }];
  assert.equal(unbackedN8nClaim(made, 5), false);
  const failed = [...chat.slice(0, 3), call, result('NOT CREATED: step 2: url is missing\nverified: false.'), { role: 'assistant', content: 'Der Workflow wurde erstellt.' }];
  assert.equal(unbackedN8nClaim(failed, 5), true, 'a failed call backs nothing');
  // fa and zh, with a verified result of the turn before
  const fa = [{ role: 'user', content: '\u0628\u0633\u0627\u0632' }, call, result('Created and read back from n8n: workflow "A" (id wf2), 2 nodes, switched off.'), { role: 'assistant', content: '\u06af\u0631\u062f\u0634 \u06a9\u0627\u0631 \u0633\u0627\u062e\u062a\u0647 \u0634\u062f.' }, { role: 'user', content: '\u062e\u0648\u0628 \u0628\u0648\u062f\u061f' }, { role: 'assistant', content: '\u0628\u0644\u0647\u060c \u06af\u0631\u062f\u0634 \u06a9\u0627\u0631 \u0633\u0627\u062e\u062a\u0647 \u0634\u062f.' }];
  assert.equal(unbackedN8nClaim(fa, 5), false);
  const zh = [{ role: 'user', content: '创建' }, { role: 'assistant', content: '工作流已成功创建。' }];
  assert.equal(unbackedN8nClaim(zh, 1), true);
  // a claim about a workflow of three turns ago is not backed by it any more
  const old = [{ role: 'user', content: 'a' }, call, result('Created and read back from n8n: workflow "A" (id wf2), 2 nodes, switched off.'), { role: 'assistant', content: 'ok' }, { role: 'user', content: 'b' }, { role: 'assistant', content: 'ok' }, { role: 'user', content: 'c' }, { role: 'assistant', content: 'The workflow has been activated.' }];
  assert.equal(unbackedN8nClaim(old, 7), true);
});

test('n8n tools on; the note is in every language; the page sets and shows it', () => {
  assert.equal(n8nToolsOn([{ name: 'ext__files__read' }, { name: 'ext__n8n__list_workflows' }]), true);
  assert.equal(n8nToolsOn([{ name: 'ext__files__read' }]), false);
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa']) {
    const dict = JSON.parse(readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    assert.ok(dict[N8N_CLAIM_NOTE] && dict[N8N_CLAIM_NOTE] !== N8N_CLAIM_NOTE, lang);
  }
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /markN8nClaim\(prev, answer\.turnId, fullText, extraTools\)/);
  const msgs = [{ role: 'user', content: 'x', turnId: 't1' }, { role: 'assistant', content: '', turnId: 't1' }];
  const claim = 'The workflow has been created.';
  assert.equal(markN8nClaim(msgs, 't1', claim, [{ name: 'ext__n8n__list_workflows' }])[1].n8nClaim, true);
  assert.equal(markN8nClaim(msgs, 't1', claim, [{ name: 'ext__files__read' }]), msgs, 'without n8n tools nothing changes');
  assert.equal(markN8nClaim(msgs, 't1', 'Hello.', [{ name: 'ext__n8n__list_workflows' }]), msgs);
  const area = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.match(area, /msg\.n8nClaim/);
  assert.match(area, /N8N_CLAIM_NOTE/);
});

// Topol, real n8n, 16 Dec 2026, S07: two nodes were built, the answer told of a field extracted and a file appended
test('an answer that tells of steps the created workflow does not have gets a note; steps that are there, offers and denials do not', () => {
  const built = 'Every day [scheduleTrigger]; Fetch page [httpRequest].';
  const created = `Created and read back from n8n: workflow "Prices" (id wf1), 2 nodes, switched off.\nSteps in n8n (read back): ${built}`;
  const S07 = 'Der Workflow "Prices" ist fertig: Er ruft jeden Tag die Seite ab, extrahiert den Preis und hängt ihn an die Datei preise.csv an.';
  const msgs = [{ role: 'user', content: 'Preis täglich in eine CSV schreiben' }, call, result(created), { role: 'assistant', content: S07, turnId: 't1' }];
  assert.deepEqual(unbuiltN8nSteps(msgs, 3), ['file']);
  const marked = markN8nClaim(msgs, 't1', S07, [{ name: 'ext__n8n__create_workflow_simple' }]);
  assert.deepEqual(marked[3].n8nSteps, ['file']);
  assert.ok(!marked[3].n8nClaim, 'backed: the create ran, only the steps are wrong');
  // the ten languages
  const tells = {
    mail: ['It mails you the headlines every morning.', 'Die Schlagzeilen kommen jeden Morgen per E-Mail.', 'Te envía un correo cada mañana.', 'Il vous envoie un courriel chaque matin.', 'Ti manda una posta elettronica.', 'Her sabah e-posta gönderir.', '每天早上给你发邮件。', '毎朝メールを送ります。', '\u0631\u0633\u0627\u0644\u0629 \u0628\u0631\u064a\u062f \u0643\u0644 \u0635\u0628\u0627\u062d.', '\u0647\u0631 \u0635\u0628\u062d \u0627\u06cc\u0645\u06cc\u0644 \u0645\u06cc\u200c\u0641\u0631\u0633\u062a\u062f.'],
    file: ['It appends the price to prices.csv.', '每天写入文件。', '\u0642\u06cc\u0645\u062a \u062f\u0631 \u0641\u0627\u06cc\u0644 \u0630\u062e\u06cc\u0631\u0647 \u0645\u06cc\u200c\u0634\u0648\u062f.', 'Fiyat dosyaya yazılır.', 'ファイルに保存します。'],
    filter: ['A filter keeps only prices under 100 euros.', 'Der Filter lässt nur neue Einträge durch.',
      // S08 (Topol, real n8n): six nodes, no IF, the answer told of a condition
      'It only continues when there are more than 5 entries.', 'The workflow checks whether the list has > 5 entries.', 'Nur wenn es mehr als 5 Einträge gibt, geht es weiter.',
      'Solo si hay más de 5 entradas, continúa.', 'Le workflow continue seulement si la liste a plus de 5 entrées.', '只有超过 5 条时才继续。', '\u0641\u0642\u0637 \u0627\u06af\u0631 \u0628\u06cc\u0634\u062a\u0631 \u0627\u0632 \u06f5 \u0645\u0648\u0631\u062f \u0628\u0627\u0634\u062f \u0627\u062f\u0627\u0645\u0647 \u0645\u06cc\u200c\u062f\u0647\u062f.'],
    telegram: ['You get the result on Telegram.'],
  };
  for (const [key, list] of Object.entries(tells)) for (const text of list) assert.deepEqual(stepsNotBuilt(text, built), [key], text);
  // what the workflow has, offers, plans, questions and the "not built" line: no note
  for (const text of [
    'It fetches the page every day at 8:00.',
    'It fetches more than 20 headlines every day.',
    'If you want, I can add a step that writes the price to a file.',
    'Not built: append to a file. Shall I add it?',
    'Soll ich noch eine E-Mail hinzufügen?',
    'Der Schritt "Datei schreiben" wurde nicht gebaut.',
    'Later you can add a Telegram step in n8n.',
    'Sending mail needs your SMTP account; you can add it in n8n.',
  ]) assert.deepEqual(stepsNotBuilt(text, built), [], text);
  assert.deepEqual(stepsNotBuilt('It writes the price to prices.csv.', `${built} Write [readWriteFile].`), []);
  assert.deepEqual(stepsNotBuilt('It writes the price to prices.csv.', ''), [], 'no read-back, nothing known');
  // only a create of this turn counts; an unverified one does not
  const older = [{ role: 'user', content: 'x' }, call, result(created), { role: 'assistant', content: 'ok' }, { role: 'user', content: 'Was macht er?' }, { role: 'assistant', content: S07, turnId: 't2' }];
  assert.deepEqual(unbuiltN8nSteps(older, 5), []);
  const unverified = [{ role: 'user', content: 'x' }, call, result(`NOT VERIFIED: n8n may have saved workflow wf1\nSteps in n8n (read back): ${built}`), { role: 'assistant', content: S07 }];
  assert.deepEqual(unbuiltN8nSteps(unverified, 3), []);
  // the note and the labels are translated (ChatArea shows them in the chat's language)
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa']) {
    const dict = JSON.parse(readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    assert.ok(dict[N8N_STEPS_NOTE] && dict[N8N_STEPS_NOTE].includes('{steps}'), lang);
    for (const label of Object.values(N8N_STEP_LABELS)) assert.ok(dict[label], `${lang}: ${label}`);
  }
  const area = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.match(area, /tIn\(lang, N8N_STEPS_NOTE, \{ steps: msg\.n8nSteps\.map/);
});
