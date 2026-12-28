// The run-time test certificate: how long it is valid, and that its key does not stay in the certificate store.
const test = require('node:test');
const assert = require('node:assert');
const { windowsScript } = require('../build/make-test-cert');

const base = { cn: 'Test', pfx: 'C:\\t\\a.pfx', cer: 'C:\\t\\a.cer', password: 'x' };

test('the certificate is valid for the days asked for', () => {
  assert.match(windowsScript({ ...base, days: 7 }), /-NotAfter \(Get-Date\)\.AddDays\(7\)/);
  assert.match(windowsScript({ ...base, days: 2 }), /AddDays\(2\)/);
});

test('days is a number, never text put into the script', () => {
  assert.match(windowsScript({ ...base, days: '3; Remove-Item x' }), /AddDays\(NaN\)/);
});

test('the key is removed from the certificate store together with the certificate', () => {
  assert.match(windowsScript({ ...base, days: 2 }), /Remove-Item \$c\.PSPath -DeleteKey/);
});
