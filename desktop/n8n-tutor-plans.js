// The n8n tutor (docs/n8n-tutor.md): the designed steps of each template and the sentences the chat shows for them.
// The AI chooses only the template and its values (time, feed, name); WHERE it clicks is written here, once, and was
// tried against a real n8n (tools/n8n-tutor-try.js). The targets are names of the data file of the n8n version
// (n8n-tutor/n8n-<version>.json), never selectors made up at run time.
//
// A step: { do, target, text, value, enter, say }
//   do      'click' | 'type' (value into the field) | 'saved' (wait until n8n has saved the workflow) |
//           'run' (wait until the run has ended) | 'output' (read what the last step gave) | 'unless' (skip the next
//           step when the target is already there)
//   text    the step's own words for the target (the name of a node, an option): see n8n-tutor-page.js
//   say     the plain sentence the chat shows after the step: what was done and why
//
// Every sentence is in the language of the chat (t is bound to it, see textsIn); English is the key.
const fs = require('fs');
const path = require('path');
const i18n = require('./i18n');

const dictionaries = {};
// t of one language: the chat's language when the app has it, else the language of the app
function textsIn(lang) {
  const code = i18n.supported(lang);
  if (!code) return (text, values) => i18n.t(text, values);
  if (code !== 'en' && !dictionaries[code]) {
    try { dictionaries[code] = JSON.parse(fs.readFileSync(path.join(__dirname, 'locales', `${code}.json`), 'utf8')); } catch { dictionaries[code] = {}; }
  }
  const dict = code === 'en' ? {} : dictionaries[code];
  return (text, values) => i18n.format(dict[text] || text, values);
}

const two = (n) => String(n).padStart(2, '0');

// "News of the day as text": Schedule Trigger (every day at HH:MM) -> RSS Read (the feed) -> Aggregate (the headlines
// as one list). Saved by n8n itself, run once, the result shown in n8n's own Logs. Never switched on (Publish).
function newsPlan({ time, url, name }, data, t) {
  const [hour, minute] = time.split(':').map(Number);
  const n = data.nodes;
  const steps = [
    { do: 'click', target: 'workflowName' },
    { do: 'type', target: 'workflowNameInput', value: name, enter: true,
      say: t('I gave the new workflow a name: “{name}”. Under this name you find it later in the list of your workflows in n8n.', { name }) },
    { do: 'click', target: 'addFirstStep' },
    { do: 'type', target: 'nodeSearch', value: n.schedule },
    { do: 'click', target: 'nodeItem', text: n.schedule,
      say: t('Every workflow starts with a trigger: the event that starts it. I clicked the plus in the middle, searched for “{node}” and chose it. It starts the workflow at fixed times.', { node: n.schedule }) },
    { do: 'click', target: 'hourSelect' },
    { do: 'click', target: 'hourOption', text: data.hours[hour],
      say: t('In the settings of the trigger I chose the hour “{hour}”. “Days Between Triggers” stays at 1, so it runs every day.', { hour: data.hours[hour] }) },
  ];
  if (minute) steps.push({ do: 'type', target: 'minuteInput', value: String(minute), say: t('Then the minute: {minute}. Together: every day at {time}.', { minute: two(minute), time }) });
  steps.push(
    { do: 'click', target: 'closeSettings', say: t('I closed the settings. The trigger is now on the canvas.') },
    { do: 'click', target: 'addAfter', text: n.schedule },
    { do: 'type', target: 'nodeSearch', value: n.rss },
    { do: 'click', target: 'nodeItem', text: n.rss,
      say: t('The plus to the right of the trigger adds the next step. I chose “{node}”: it reads a news feed, the list of the latest headlines that a news site publishes.', { node: n.rss }) },
    { do: 'type', target: 'feedUrl', value: url, say: t('I typed the address of the feed: {url}', { url }) },
    { do: 'click', target: 'closeSettings' },
    { do: 'click', target: 'addAfter', text: n.rss },
    { do: 'type', target: 'nodeSearch', value: n.aggregate },
    { do: 'click', target: 'nodeItem', text: n.aggregate,
      say: t('Then “{node}”: it puts the headlines of all news items together into one list.', { node: n.aggregate }) },
    { do: 'type', target: 'fieldToAggregate', value: 'title',
      say: t('I typed “title”: that is the field of each news item that holds its headline. So only the headlines are kept, as text.') },
    { do: 'click', target: 'closeSettings' },
    { do: 'saved', say: t('The workflow is complete: trigger, feed and the list of headlines. n8n saves every change by itself; the address of the page now has the number of the workflow.') },
    { do: 'click', target: 'execute',
      say: t('I clicked “Execute” to run the workflow once now, so you see what it does. It is not switched on: it does not run by itself yet.') },
    { do: 'run', nodes: 3 },
    { do: 'unless', target: 'logsBody' },
    { do: 'click', target: 'logsHeader' },
    { do: 'output', target: 'logsOutput', say: t('Below, under “Logs”, n8n shows what came out of each step. At the end are the headlines.') },
  );
  return steps;
}

// the headlines in n8n's output of the list ("0:First headline", "1:Second ..."), at most 20
function headlinesOf(text) {
  return String(text || '').split('\n').map((l) => /^\s*\d{1,3}:\s*(.+)$/.exec(l)).filter(Boolean).map((m) => m[1].trim().slice(0, 200)).filter(Boolean).slice(0, 20);
}

const PLANS = {
  news_text: {
    plan: newsPlan,
    defaultName: (t) => t('News of the day'),
    done: ({ name, time }, headlines, t) => {
      const head = t('The workflow “{name}” is in your n8n now, saved, and it ran once. It is not switched on: when it should run every day at {time}, switch it on yourself in n8n with “Publish”.', { name, time });
      if (!headlines.length) return `${head}\n\n${t('n8n shows the result of the run under “Logs”.')}`;
      return `${head}\n\n${t('The headlines of this run:')}\n${headlines.map((h) => `- ${h}`).join('\n')}`;
    },
  },
};

// the runner's own texts (n8n-tutor-core.js): the first step, the questions and the stops
const TEXTS = {
  opened: (t) => t('I opened the editor of your n8n with a new, empty workflow. This is the page where you build workflows yourself.'),
  signin: (t) => t('Sign in to n8n'),
  notSignedIn: (t) => t('n8n asks you to sign in first. StarkLLM never types your n8n password: sign in yourself in the Lucy by StarkLLM window, then start again.'),
  unreachable: (t, base) => t('n8n does not answer at {address}. Is n8n running?', { address: base }),
  version: (t, version, known) => t('This n8n is version {version}. StarkLLM knows the editor of n8n {known} step by step, not this one, so it stopped before clicking anything there. It can create the workflow in the background instead: choose “Create it in the background” on the card above.', { version, known }),
  noVersion: (t, known) => t('StarkLLM could not tell which version of n8n this is. It knows the editor of n8n {known} step by step, so it stopped before clicking anything there. It can create the workflow in the background instead: choose “Create it in the background” on the card above.', { known }),
  mismatch: (t, step, total) => t('StarkLLM stopped at step {step} of {total}: the n8n editor does not look as expected there, so it clicked nothing. It can create the workflow in the background instead: choose “Create it in the background” on the card above.', { step, total }),
  runFailed: (t) => t('n8n says that the run did not work. You see which step failed in n8n: it is marked red on the canvas. The workflow is saved and not switched on.'),
  runSlow: (t) => t('The run did not end within a minute. The workflow is saved and not switched on; you see the run in n8n under “Executions”.'),
  invalid: (t) => t('StarkLLM cannot show this workflow in the n8n editor. It can create it in the background instead: choose “Create it in the background” on the card above.'),
};

module.exports = { PLANS, TEXTS, textsIn, headlinesOf };
