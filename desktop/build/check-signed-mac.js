// Fails when the Mac app is not signed as a release must be (docs/macos-port-plan.md 3.2-3.3):
//
//   node build/check-signed-mac.js <StarkLLM.app> [--team <TEAMID>] [--no-timestamp] [--notarized] [--adhoc]
//
// Every program file and bundle that sign.js signs (the same list) must carry a valid signature with the hardened
// runtime, all by one signer; with --team that signer's Team ID. A release signature has Apple's secure timestamp
// (--no-timestamp only for the dry run with a self-signed certificate, which gets none) and no entitlement beyond the
// planned ones: no disable-library-validation, no get-task-allow. --notarized also needs the stapled ticket and
// Gatekeeper's yes. --adhoc checks the test build instead (ad-hoc, its one extra entitlement allowed).
const { spawnSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const { signingPlan, releaseEntitlements, entitlementKeys } = require('./mac/sign');

const NEVER = ['com.apple.security.get-task-allow', 'com.apple.security.cs.allow-dyld-environment-variables', 'com.apple.security.cs.disable-executable-page-protection'];
const TEST_ONLY = 'com.apple.security.cs.disable-library-validation';

// the planned entitlement keys, by kind
const planned = () => Object.fromEntries(Object.entries(releaseEntitlements()).map(([k, f]) => [k, entitlementKeys(fs.readFileSync(f, 'utf8'))]));

// what `codesign -dvvv` says about one file
function parseInfo(text) {
  const t = String(text);
  const line = (k) => (t.match(new RegExp(`^${k}=(.*)$`, 'm')) || [])[1];
  return {
    signed: /^Identifier=/m.test(t) && !/code object is not signed/.test(t),
    adhoc: line('Signature') === 'adhoc',
    runtime: /^CodeDirectory .*flags=0x[0-9a-f]+\([^)]*\bruntime\b/m.test(t),
    signer: (t.match(/^Authority=(.*)$/m) || [])[1] || (line('Signature') === 'adhoc' ? 'adhoc' : undefined),
    team: line('TeamIdentifier'),
    timestamp: /^Timestamp=/m.test(t),
  };
}

// the problems of one file; `want` = { kind, team, timestamp, adhoc, signer }
function problemsOf(rel, info, keys, want, plan = planned()) {
  const p = [];
  if (!info.signed) return [`${rel}: not signed`];
  if (want.adhoc !== info.adhoc) p.push(`${rel}: ${info.adhoc ? 'signed ad-hoc' : 'not ad-hoc'}`);
  if (!info.runtime) p.push(`${rel}: without the hardened runtime`);
  if (want.signer && info.signer !== want.signer) p.push(`${rel}: signed by ${info.signer || 'nobody known'}, not ${want.signer}`);
  if (want.team && info.team !== want.team) p.push(`${rel}: Team ID ${info.team || 'not set'}, not ${want.team}`);
  if (want.timestamp && !info.timestamp) p.push(`${rel}: no secure timestamp`);
  const extra = keys.filter((k) => !plan[want.kind].includes(k) && !(want.adhoc && k === TEST_ONLY));
  const missing = plan[want.kind].filter((k) => !keys.includes(k));
  for (const k of extra) p.push(`${rel}: entitlement ${k}${NEVER.includes(k) || k === TEST_ONLY ? ' (never in a release)' : ' (not planned)'}`);
  for (const k of missing) p.push(`${rel}: entitlement ${k} is missing`);
  return p;
}

const tool = (cmd, args) => {
  const r = spawnSync(cmd, args, { encoding: 'utf8', maxBuffer: 16 * 1024 * 1024 });
  return { ok: r.status === 0, out: `${r.stdout || ''}${r.stderr || ''}`, stdout: r.stdout || '' };
};

function check(app, { team, timestamp = true, notarized = false, adhoc = false, run = tool } = {}) {
  const plan = signingPlan(app);
  const rows = [];
  const problems = [];
  let signer;
  for (const s of plan) {
    const rel = path.relative(app, s.path).split(path.sep).join('/') || path.basename(app);
    const info = parseInfo(run('/usr/bin/codesign', ['-dvvv', s.path]).out);
    const keys = entitlementKeys(run('/usr/bin/codesign', ['-d', '--entitlements', '-', '--xml', s.path]).stdout);
    signer = signer || info.signer;
    problems.push(...problemsOf(rel, info, keys, { kind: s.entitlements, team, timestamp: timestamp && !adhoc, adhoc, signer }));
    rows.push({ rel, ...info });
  }
  const deep = run('/usr/bin/codesign', ['--verify', '--deep', '--strict', '--verbose=2', app]);
  if (!deep.ok) problems.push(`the signature of the app does not hold: ${deep.out.trim().split('\n').filter((l) => !l.startsWith('--')).slice(-3).join(' / ')}`);
  if (notarized) {
    if (!run('/usr/bin/xcrun', ['stapler', 'validate', app]).ok) problems.push('no stapled notarization ticket');
    const gk = run('/usr/sbin/spctl', ['--assess', '--type', 'execute', '-vv', app]);
    if (!gk.ok || !/source=Notarized Developer ID/.test(gk.out)) problems.push(`Gatekeeper: ${gk.out.trim().split('\n').join(' / ')}`);
  }
  return { rows, problems, signer };
}

module.exports = { parseInfo, problemsOf, check, NEVER, TEST_ONLY };

if (require.main === module) {
  const args = process.argv.slice(2);
  const value = (name) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : undefined; };
  const app = args.find((a, i) => !a.startsWith('--') && args[i - 1] !== '--team');
  if (!app || !fs.existsSync(app)) {
    console.error('usage: node build/check-signed-mac.js <StarkLLM.app> [--team <TEAMID>] [--no-timestamp] [--notarized] [--adhoc]');
    process.exit(2);
  }
  const r = check(app, { team: value('--team'), timestamp: !args.includes('--no-timestamp'), notarized: args.includes('--notarized'), adhoc: args.includes('--adhoc') });
  console.log(`${r.rows.length} program files and bundles, signer: ${r.signer || 'none'}`);
  if (r.problems.length) {
    console.error(`${r.problems.length} problems:\n  ${r.problems.slice(0, 30).join('\n  ')}${r.problems.length > 30 ? `\n  (${r.problems.length - 30} more)` : ''}`);
    process.exit(1);
  }
  console.log(args.includes('--adhoc') ? 'every signature as the test build needs it' : 'every signature as a release needs it');
}
