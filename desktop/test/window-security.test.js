const test = require('node:test');
const assert = require('node:assert');
const { sameOrigin, isWebLink, isAppPage, navigation, permissionAllowed, displayCaptureAllowed, DISPLAY_ARM_MS } = require('../window-security');

const APP = 'http://localhost:5173';

test('only the app itself is the app: no prefix tricks, no other port', () => {
  assert.ok(sameOrigin('http://localhost:5173/settings', APP));
  assert.ok(!sameOrigin('http://localhost:51730/', APP));
  assert.ok(!sameOrigin('https://evil.example/?localhost:5173', APP));
  assert.ok(!sameOrigin('http://127.0.0.1:5173/', APP)); // another origin for the browser, so not the app's storage
  assert.ok(!sameOrigin('file:///C:/x.html', APP));
  assert.ok(!sameOrigin('data:text/html,hi', APP));
  assert.ok(!sameOrigin('not a url', APP));
});

test('web links', () => {
  assert.ok(isWebLink('https://starkllm.com'));
  assert.ok(!isWebLink('javascript:alert(1)'));
  assert.ok(!isWebLink('file:///etc/passwd'));
});

test('permissions only for the app page, and only what it uses', () => {
  assert.ok(permissionAllowed('media', `${APP}/chat`, APP, { mediaTypes: ['audio'] }));
  assert.ok(!permissionAllowed('media', `${APP}/chat`, APP, { mediaTypes: ['video'] }));
  assert.ok(permissionAllowed('clipboard-sanitized-write', `${APP}/`, APP));
  assert.ok(!permissionAllowed('geolocation', `${APP}/`, APP));
  assert.ok(!permissionAllowed('media', 'https://evil.example/', APP, { mediaTypes: ['audio'] }));
});

test('the sound of this PC for a meeting: Windows, the app page, and only right after the recorder armed it', () => {
  const now = 1_000_000;
  assert.ok(displayCaptureAllowed(`${APP}/`, APP, now - 500, now, 'win32'));
  assert.ok(!displayCaptureAllowed(`${APP}/`, APP, null, now, 'win32'), 'never without arming');
  assert.ok(!displayCaptureAllowed(`${APP}/`, APP, now - DISPLAY_ARM_MS - 1, now, 'win32'), 'an old arming has run out');
  assert.ok(!displayCaptureAllowed(`${APP}/`, APP, now + 10, now, 'win32'));
  assert.ok(!displayCaptureAllowed('https://evil.example/', APP, now - 500, now, 'win32'), 'no other page');
  assert.ok(!displayCaptureAllowed(`${APP}/`, APP, now - 500, now, 'linux'), 'loopback is Windows only');
  assert.ok(!permissionAllowed('display-capture', `${APP}/`, APP), 'not one of the standing permissions');
});

test('the window shows the page of the app and nothing else of its origin', () => {
  assert.ok(isAppPage(`${APP}/`, APP) && isAppPage(`${APP}/?x=1#y`, APP) && isAppPage(`${APP}/index.html`, APP));
  for (const p of ['/docs', '/redoc', '/openapi.json', '/api/v1/documents/1/1/file', '/v1/models', '/health', '/mcp', '/assets/x.svg', '//evil.example/']) assert.ok(!isAppPage(APP + p, APP), p);
  const nav = (url, current = `${APP}/`) => navigation(url, { current, appUrl: APP, ownPages: ['file:///C:/app/splash.html', 'file:///C:/app/unlock.html'] });
  assert.equal(nav(`${APP}/`), 'allow');
  assert.equal(nav(`${APP}/docs`), 'deny');
  assert.equal(nav(`${APP}/api/v1/x`), 'deny');
  assert.equal(nav('https://example.com/'), 'browser');
  assert.equal(nav('http://127.0.0.1:5173/docs'), 'browser');
  for (const u of ['file:///C:/Users/x/a.html', 'file://host/share/splash.html', 'file:///C:/other/splash.html', 'javascript:alert(1)', 'data:text/html,x', 'search-ms:query=x', 'ms-settings:', 'about:blank', 'blob:http://localhost:5173/x']) assert.equal(nav(u), 'deny', u);
});

test('the buttons of the start-problem page work on that page only', () => {
  const nav = (url, current) => navigation(url, { current, appUrl: APP, ownPages: ['file:///C:/app/splash.html'] });
  const problem = 'data:text/html;charset=utf-8,%3C!DOCTYPE';
  assert.equal(nav('starkllm-retry:', problem), 'retry');
  assert.equal(nav('starkllm-continue:', problem), 'continue');
  assert.equal(nav('starkllm-install-ollama:', problem), 'install-ollama');
  assert.equal(nav('starkllm-update:', problem), 'update');
  assert.equal(nav('starkllm-settings:', problem), 'settings');
  assert.equal(nav('starkllm-retry:', 'file:///C:/app/splash.html?x'), 'retry');
  for (const current of [`${APP}/`, 'https://example.com/', 'file:///C:/other/page.html', '', 'data:text/plain,x']) {
    for (const u of ['starkllm-retry:', 'starkllm-continue:', 'starkllm-install-ollama:go', 'starkllm-update:', 'starkllm-settings:']) assert.equal(nav(u, current), 'deny', `${u} from ${current}`);
  }
});
