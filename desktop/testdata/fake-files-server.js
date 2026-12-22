// A stand-in for the Files server (desktop/test/file-search.test.js): names only, and an edit that reports an error.
const readline = require('readline');

const send = (id, result) => process.stdout.write(`${JSON.stringify({ jsonrpc: '2.0', id, result })}\n`);
const tool = (name, description) => ({ name, description, inputSchema: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] } });
readline.createInterface({ input: process.stdin }).on('line', (line) => {
  let msg;
  try { msg = JSON.parse(line); } catch { return; }
  if (msg.method === 'initialize') send(msg.id, { protocolVersion: msg.params.protocolVersion, capabilities: { tools: {} }, serverInfo: { name: 'files', version: '1' } });
  else if (msg.method === 'tools/list') send(msg.id, { tools: [tool('search_files', 'Recursively search for files and directories matching a pattern.'), tool('read_text_file', 'Read a file.'), tool('edit_file', 'Edit a file.')] });
  else if (msg.method === 'tools/call') send(msg.id, { content: [{ type: 'text', text: 'Could not find exact match' }], isError: true });
});
