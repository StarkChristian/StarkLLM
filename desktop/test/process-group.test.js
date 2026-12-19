// Ending a connection's program ends everything it started (process-group.js), also when StarkLLM itself is killed.
const test = require('node:test');
const assert = require('node:assert');
const path = require('path');
const { spawn } = require('child_process');
const { StdioConnection } = require('../mcp-client');

const STUBBORN = path.join(__dirname, '..', 'testdata', 'stubborn-server.js');
const skip = process.platform === 'win32' ? 'Windows ends the tree with taskkill' : false;
const alive = (pid) => { try { process.kill(pid, 0); return true; } catch (e) { return false; } };
const firstLine = (stream) => new Promise((resolve) => {
  let text = '';
  stream.on('data', (b) => { text += b; if (text.includes('\n')) resolve(JSON.parse(text.split('\n')[0])); });
});
async function gone(pids, seconds = 8) {
  const end = Date.now() + seconds * 1000;
  while (Date.now() < end && pids.some(alive)) await new Promise((r) => setTimeout(r, 100));
  const left = pids.filter(alive);
  for (const pid of left) process.kill(pid, 'SIGKILL');
  return left.length === 0;
}

test('close() ends a server that ignores SIGTERM, and its child', { skip }, async () => {
  const conn = new StdioConnection({ command: process.execPath, args: [STUBBORN], env: process.env });
  const pids = await firstLine(conn.child.stdout);
  conn.close();
  assert.ok(await gone([pids.server, pids.child]), 'still running');
});

test('a server that ends by itself leaves nothing behind', { skip }, async () => {
  const conn = new StdioConnection({ command: process.execPath, args: [STUBBORN], env: process.env });
  const pids = await firstLine(conn.child.stdout);
  process.kill(pids.server, 'SIGKILL');
  assert.ok(await gone([pids.server, pids.child]), 'its child is still running');
});

test('StarkLLM is killed: its servers end too', { skip }, async () => {
  const code = `const { StdioConnection } = require(${JSON.stringify(path.join(__dirname, '..', 'mcp-client.js'))});
    const c = new StdioConnection({ command: process.execPath, args: [${JSON.stringify(STUBBORN)}], env: process.env });
    c.child.stdout.pipe(process.stdout);`;
  const app = spawn(process.execPath, ['-e', code], { stdio: ['ignore', 'pipe', 'inherit'] });
  const pids = await firstLine(app.stdout);
  app.kill('SIGKILL');
  assert.ok(await gone([pids.server, pids.child]), 'still running');
});
