// An answer that claims a workflow was created in n8n with no n8n tool behind it (utils/n8nClaim.js; Topol, 16 Dec 2026)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { claimsWorkflowChange, unbackedN8nClaim, n8nToolsOn, markN8nClaim, N8N_CLAIM_NOTE } from '../src/utils/n8nClaim.js';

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
