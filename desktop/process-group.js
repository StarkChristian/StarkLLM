// Ending a program together with everything it started, on macOS and Linux (Windows: taskkill /T). The program is started
// as the leader of its own process group (spawn with detached: true). A small guard waits at a pipe that only StarkLLM
// holds open: when stop() closes it, and also when StarkLLM quits or crashes, the whole group gets SIGTERM, up to two
// seconds to end, then SIGKILL. A program that leaves the group on its own (setsid) is not reached.
const { spawn } = require('child_process');

const GUARD = `read -r _
kill -s TERM -- "-$1" 2>/dev/null || exit 0
i=0
while [ $i -lt 20 ] && kill -s 0 -- "-$1" 2>/dev/null; do sleep 0.1; i=$((i+1)); done
kill -s KILL -- "-$1" 2>/dev/null`;

const groups = process.platform !== 'win32';

// child: started with detached: true. Returns stop(), which may be called more than once.
function guardGroup(child) {
  if (!groups || !child.pid) return () => {};
  const guard = spawn('/bin/sh', ['-c', GUARD, 'starkllm-guard', String(child.pid)], { detached: true, stdio: ['pipe', 'ignore', 'ignore'], env: { PATH: '/bin:/usr/bin' } });
  guard.on('error', () => { try { process.kill(-child.pid, 'SIGKILL'); } catch (e) { /* gone */ } }); // no guard: nothing may run without one
  guard.stdin.on('error', () => {});
  guard.unref();
  const stop = () => { guard.stdin.end(); };
  // the program ended by itself: what it started ends too
  child.once('exit', stop);
  return stop;
}

module.exports = { guardGroup, groups };
