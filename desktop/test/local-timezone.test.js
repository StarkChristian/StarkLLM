// The time zone the Time connection gets (--local-timezone): an IANA name from ICU, else the Windows name mapped with
// CLDR's table, else UTC; and the flag at the end of the launch of an entry that names it.
const test = require('node:test');
const assert = require('node:assert/strict');
const tz = require('../local-timezone');

const none = () => '';

test('the zone ICU reports is taken as it is', () => {
  assert.equal(tz.localTimezone({ intl: () => 'Europe/Berlin', tz: '', windowsName: none }), 'Europe/Berlin');
  assert.equal(tz.localTimezone({ intl: () => 'America/Argentina/Buenos_Aires', tz: '', windowsName: none }), 'America/Argentina/Buenos_Aires');
  assert.equal(tz.localTimezone({ intl: () => 'UTC', tz: '', windowsName: none }), 'UTC');
});

test('a Windows zone name becomes its IANA name', () => {
  // ICU gave the Windows name (a TZ variable with it), or nothing and TZ has it, or only tzutil knows it
  assert.equal(tz.localTimezone({ intl: () => 'W. Europe Standard Time', tz: '', windowsName: none }), 'Europe/Berlin');
  assert.equal(tz.localTimezone({ intl: () => undefined, tz: 'Iran Standard Time', windowsName: none }), 'Asia/Tehran');
  assert.equal(tz.localTimezone({ intl: () => 'Etc/Unknown', tz: '', windowsName: () => 'Tokyo Standard Time' }), 'Asia/Tokyo');
  assert.equal(tz.localTimezone({ intl: () => { throw new Error('no ICU'); }, tz: '', windowsName: () => 'Pacific Standard Time' }), 'America/Los_Angeles');
});

test('tzutil is asked only on Windows, and its "_dstoff" ending does not count', () => {
  const seen = [];
  const run = (cmd, args) => { seen.push([cmd, args]); return 'Romance Standard Time_dstoff\r\n'; };
  assert.equal(tz.windowsZoneName('win32', run), 'Romance Standard Time');
  assert.match(seen[0][0], /System32[\\/]tzutil\.exe$/i);
  assert.deepEqual(seen[0][1], ['/g']);
  assert.equal(tz.windowsZoneName('darwin', run), '');
  assert.equal(tz.windowsZoneName('win32', () => { throw new Error('no tzutil'); }), '');
});

test('nothing usable: UTC; offsets and made-up names are not taken', () => {
  assert.equal(tz.localTimezone({ intl: () => '+01:00', tz: 'Not A Zone', windowsName: () => 'Mars Standard Time' }), 'UTC');
  assert.equal(tz.isIana('Europe/Berlin'), true);
  for (const bad of ['', '+01:00', 'W. Europe Standard Time', 'Etc/Unknown', 'Europe/Atlantis', '../etc/passwd']) assert.equal(tz.isIana(bad), false, bad);
});

test('every name of the Windows table is a zone ICU knows', () => {
  assert.ok(Object.keys(tz.WINDOWS_ZONES).length > 130);
  for (const [win, iana] of Object.entries(tz.WINDOWS_ZONES)) assert.ok(tz.isIana(iana), `${win} -> ${iana}`);
});

test('the flag goes to the end of the launch, only for an entry that names it', () => {
  const launch = { command: 'python.exe', args: ['-P', '-c', 'run()'], env: { A: '1' } };
  const time = { package: { timezoneArg: '--local-timezone' } };
  assert.deepEqual(tz.withTimezone(launch, time, 'Asia/Tehran').args, ['-P', '-c', 'run()', '--local-timezone', 'Asia/Tehran']);
  assert.deepEqual(launch.args, ['-P', '-c', 'run()'], 'the launch itself is not changed');
  assert.equal(tz.withTimezone(launch, { package: {} }, 'Asia/Tehran'), launch);
  assert.equal(tz.withTimezone(null, time, 'Asia/Tehran'), null);
});
