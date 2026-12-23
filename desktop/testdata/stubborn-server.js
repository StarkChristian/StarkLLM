// a server that ignores SIGTERM and starts a program of its own that ignores it too (test/process-group.test.js)
const { spawn } = require('child_process');
process.on('SIGTERM', () => {});
const child = spawn(process.execPath, ['-e', "process.on('SIGTERM', () => {}); console.log('up'); setInterval(() => {}, 1000)"], { stdio: ['ignore', 'pipe', 'ignore'] });
child.stdout.once('data', () => console.log(JSON.stringify({ server: process.pid, child: child.pid })));
setInterval(() => {}, 1000);
