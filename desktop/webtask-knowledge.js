// Notes about a local tool for the web task (docs/web-tasks.md, "Notes about local tools").
//
// A small local model does not know the editor of a tool such as n8n well enough to build something there by clicking.
// When the page of a task is a local tool the user allowed (an exact address of this PC in the user's own list) and
// the page says which tool it is, the step prompt gets a short reference of that tool (webtask-knowledge/<tool>.md)
// and the tool "paste_workflow", which puts a ready workflow of this folder on the canvas.
//
// Nothing here opens an address or widens what a task may reach: without an allowed address there are no notes and
// no extra tool. The notes are text of the app, not of the page.

const fs = require('fs');
const path = require('path');

const DIR = path.join(__dirname, 'webtask-knowledge');

const LOCAL_TOOLS = [
  {
    id: 'n8n',
    name: 'n8n',
    // the editor's title ends with "- n8n" ("My workflow - n8n", "Workflows - n8n"); the sign-in page says "n8n" too
    looksLike: (snap) => /(^|[\s\-|])n8n(\.io)?([\s\-|]|$)/i.test(String(snap.title || '')),
    notes: 'n8n.md',
    templates: ['daily-news-telegram', 'email-to-sheet', 'news-telegram-error-branch'],
    // clicks that run, switch on or publish a workflow, or delete one: the user decides, like "send" on a website
    risky: /(^|[^\p{L}])(execute|test (workflow|step)|run|activate|active|inactive|publish|unpublish|delete|archive)([^\p{L}]|$)/iu,
  },
];

// "http://127.0.0.1:5678" for an address of this PC, else ''. Only this PC: no home network, no other host.
function loopbackOrigin(url) {
  let u;
  try { u = new URL(String(url)); } catch (e) { return ''; }
  if (u.protocol !== 'http:' && u.protocol !== 'https:') return '';
  const h = u.hostname.toLowerCase();
  if (h !== '127.0.0.1' && h !== 'localhost' && h !== '[::1]') return '';
  return u.origin.toLowerCase();
}

// The local tool of this page, or null. allowedOrigins: the user's own list of exact addresses (origins) of this PC.
function localToolFor(snap, allowedOrigins) {
  if (!snap || !Array.isArray(allowedOrigins) || !allowedOrigins.length) return null;
  const origin = loopbackOrigin(snap.url);
  if (!origin) return null;
  if (!allowedOrigins.some((o) => loopbackOrigin(o) === origin)) return null;
  return LOCAL_TOOLS.find((tool) => tool.looksLike(snap)) || null;
}

const cache = new Map();
function notesOf(tool) {
  if (!tool) return '';
  if (!cache.has(tool.id)) cache.set(tool.id, fs.readFileSync(path.join(DIR, tool.notes), 'utf8').trim());
  return cache.get(tool.id);
}

// The text of a ready workflow, or '' when the tool has none of that name. model: the local AI model of this task,
// put where the template says MODEL_NAME (letters, digits and . : / _ - only).
function templateOf(tool, name, { model = '' } = {}) {
  const key = String(name || '').trim().toLowerCase();
  if (!tool || !tool.templates.includes(key)) return '';
  let text = fs.readFileSync(path.join(DIR, tool.id, `${key}.json`), 'utf8');
  const m = String(model || '');
  if (m && /^[\w.:/-]{1,80}$/.test(m)) {
    // the note on the canvas asked the user to put a model there: now it says which one is there
    text = text.replace(/In (\\"[^"\\]+\\") replace MODEL_NAME by a model of your local AI\./g, `$1 uses your local AI model ${m}, the one chosen in StarkLLM.`);
    text = text.split('MODEL_NAME').join(m);
  }
  return text;
}

function pasteTool(tool) {
  return {
    type: 'function',
    function: {
      name: 'paste_workflow',
      description: `Put a ready workflow on the canvas of ${tool.name} (like pasting it with Ctrl+V). Open an empty workflow first.`,
      parameters: {
        type: 'object',
        properties: { template: { type: 'string', description: `One of: ${tool.templates.join(', ')}` } },
        required: ['template'],
      },
    },
  };
}

module.exports = { localToolFor, notesOf, templateOf, pasteTool, loopbackOrigin, LOCAL_TOOLS };
