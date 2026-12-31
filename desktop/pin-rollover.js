'use strict';

// The phone link's certificate, renewed without pairing the phones again (phonelink.js; the rules and cases the phone
// apps follow are in desktop/test/fixtures/pin-rollover.json):
//  * A certificate is planned to last CERT_YEARS (an older, longer one counts from when it was made). NOTICE_DAYS
//    before its planned end, plus a margin, the next certificate is made (its key sealed like the current one) and
//    hello names it to every paired phone: next_pin (its fingerprint) and pin_switch (the fixed latest date).
//  * A phone that holds it says so on hello (the header READY_HEADER). Once every paired phone in use has, the PC
//    switches to it; at the latest on the fixed date (the notice plus NOTICE_DAYS, always before the current
//    certificate ends). A phone that had not taken it by then is listed as needing to pair again.
//  * Which certificate is current is written in phone-link-rollover.json (written whole and flushed to the disk, then
//    renamed into place), so a switch is complete or not done at all. The files of the one before are removed at a
//    later start, once that file reads back; when it cannot be read, the newest certificate with complete files is used.
//  * When the key must be replaced at once there is no rollover: a new certificate is made and the phones pair again.

const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { createSelfSigned } = require('./selfcert');
const { loadCertificate, idleExpired } = require('./phone-keep');

const DAY = 24 * 60 * 60 * 1000;
const CERT_YEARS = 2;
const NOTICE_DAYS = 90;
const MARGIN_DAYS = 14;                 // between the fixed latest date and the planned end
const READY_HEADER = 'x-starkllm-next-pin';
const CHECK_MS = 6 * 60 * 60 * 1000;

const prefixOf = (gen) => (gen ? `phone-link-${gen}` : 'phone-link');
/** the certificate generations that have a file in dir */
const gens = (dir) => [...new Set((fs.existsSync(dir) ? fs.readdirSync(dir) : []).map((f) => f.match(/^phone-link(?:-(\d+))?-(?:cert\.pem|key\.pem|key\.sealed)$/)).filter(Boolean).map((m) => Number(m[1] || 0)))];
const complete = (dir, gen) => fs.existsSync(path.join(dir, `${prefixOf(gen)}-cert.pem`)) && ['key.pem', 'key.sealed'].some((e) => fs.existsSync(path.join(dir, `${prefixOf(gen)}-${e}`)));

/** when a certificate is planned to end and when it really does (ms) */
function lifetime(certPem) {
  const x = new crypto.X509Certificate(certPem);
  const from = Date.parse(x.validFrom);
  const to = Date.parse(x.validTo);
  const planned = new Date(from);
  planned.setUTCFullYear(planned.getUTCFullYear() + CERT_YEARS);
  return { plannedEnd: Math.min(to, planned.getTime()), notAfter: to };
}

/** the day the next certificate is made, and the latest switch for a notice given at `announced` */
function schedule(certPem, announced = null) {
  const { plannedEnd, notAfter } = lifetime(certPem);
  const announceAt = plannedEnd - (MARGIN_DAYS + NOTICE_DAYS) * DAY;
  return { announceAt, switchBy: announced === null ? null : Math.min(announced + NOTICE_DAYS * DAY, notAfter - DAY) };
}

/**
 * dir/seal/unseal/log: as for phonelink.js; now(): ms; devices(): the paired phones (phone-link.json);
 * onSwitch(): the certificate changed (the server listens again with current()). switchDelayMs: after the last phone
 * said it is ready, so its answer is sent first.
 */
function createCertKeeper({ dir, seal = null, unseal = null, log = () => {}, now = () => Date.now(), devices = () => [],
  onSwitch = () => {}, create = () => createSelfSigned({ years: CERT_YEARS, now: new Date(now()) }), switchDelayMs = 5000 }) {
  const statePath = path.join(dir, 'phone-link-rollover.json');
  let state = { gen: 0, next: null, ready: {}, behind: [] };
  let readBack = false;
  try {
    const s = JSON.parse(fs.readFileSync(statePath, 'utf8'));
    state = { gen: Number.isInteger(s.gen) && s.gen >= 0 ? s.gen : 0, next: s.next && Number.isInteger(s.next.gen) ? s.next : null,
      ready: s.ready && typeof s.ready === 'object' ? s.ready : {}, behind: Array.isArray(s.behind) ? s.behind : [] };
    readBack = true;
  } catch (e) {
    if (fs.existsSync(statePath)) {                  // damaged: the newest certificate with complete files
      state.gen = Math.max(0, ...gens(dir).filter((g) => complete(dir, g)));
      log(`phone link: certificate plan unreadable (${e.message}); using certificate ${state.gen}`);
    }
  }
  let clean = readBack && !fs.existsSync(`${statePath}.tmp`);   // removing older files: once, at this start
  let current = null;
  let next = null;
  let timer = null;
  let pending = null;
  let planning = false; // a check that still waits for the key store is not started twice

  function save() {
    fs.mkdirSync(dir, { recursive: true });
    const tmp = `${statePath}.tmp`;
    const fd = fs.openSync(tmp, 'w');
    try { fs.writeSync(fd, JSON.stringify(state, null, 2)); fs.fsyncSync(fd); } finally { fs.closeSync(fd); }
    fs.renameSync(tmp, statePath);
    try { const d = fs.openSync(dir, 'r'); try { fs.fsyncSync(d); } finally { fs.closeSync(d); } } catch { /* Windows: no folder flush */ }
  }
  const load = (gen, make) => loadCertificate({ dir, seal, unseal, log, create, prefix: prefixOf(gen), make });
  // a certificate's files on the disk before the plan names them (a power cut must not leave a named, empty file)
  function flushFiles(gen) {
    for (const end of ['cert.pem', 'key.pem', 'key.sealed']) {
      const f = path.join(dir, `${prefixOf(gen)}-${end}`);
      if (!fs.existsSync(f)) continue;
      const fd = fs.openSync(f, 'r+');
      try { fs.fsyncSync(fd); } finally { fs.closeSync(fd); }
    }
  }
  function removeFiles(gen) {
    for (const end of ['cert.pem', 'key.pem', 'key.sealed']) fs.rmSync(path.join(dir, `${prefixOf(gen)}-${end}`), { force: true });
  }
  function dropNext() {
    if (state.next) removeFiles(state.next.gen);
    state.next = null;
    state.ready = {};
    next = null;
  }
  const inUse = () => devices().filter((d) => !idleExpired(d, now()));
  const allReady = () => Boolean(next) && inUse().every((d) => state.ready[d.id] === next.fingerprint);

  // makes the next certificate when it is due, and switches when every phone is ready or the latest date came
  async function plan() {
    if (state.next && !next) {
      next = await load(state.next.gen, false);
      if (!next || next.created) {
        log('phone link: the next certificate could not be opened; it is made again');
        dropNext();
        save();
      }
    }
    if (!next && now() >= schedule(current.certPem).announceAt) {
      const gen = state.gen + 1;
      removeFiles(gen);
      next = await load(gen, true);
      flushFiles(gen);
      state.next = { gen, announced: now(), switchBy: schedule(current.certPem, now()).switchBy };
      state.ready = {};
      save();
      log(`phone link: next certificate made; the phones switch by ${new Date(state.next.switchBy).toISOString().slice(0, 10)}`);
      if (state.next.switchBy - now() < NOTICE_DAYS * DAY) log(`phone link: short notice (the computer was off); phones that do not take it in time pair again`);
    }
    if (next && (now() >= state.next.switchBy || allReady())) return switchNow();
    return false;
  }

  function switchNow() {
    const old = state.gen;
    state.behind = inUse().filter((d) => state.ready[d.id] !== next.fingerprint).map((d) => d.id);
    state.gen = state.next.gen;
    state.next = null;
    state.ready = {};
    save();                                            // from here on the new certificate is the current one
    current = next;
    next = null;
    log(`phone link: switched to the next certificate (${old} -> ${state.gen})${state.behind.length ? `; ${state.behind.length} phone(s) pair again` : ''}`);
    return true;
  }

  async function check() {
    if (!current || planning) return;
    planning = true;
    try {
      if (await plan()) onSwitch();
    } catch (e) {
      log(`phone link: certificate renewal (${e.message})`);
    } finally {
      planning = false;
    }
  }

  /** the certificate to listen with: { keyPem, certPem, fingerprint } */
  async function currentCertificate() {
    current = await load(state.gen, true);
    if (current.created) flushFiles(state.gen);
    if (clean && !current.created) for (const g of gens(dir)) if (g < state.gen) removeFiles(g);   // the ones before, once the plan read back
    clean = false;
    if (current.created && (state.next || state.behind.length)) {   // a new start (the key could not be opened)
      dropNext();
      state.behind = [];
      save();
    }
    planning = true;
    try {
      await plan();
    } catch (e) {
      log(`phone link: certificate renewal (${e.message})`);
    } finally {
      planning = false;
    }
    if (!timer) {
      timer = setInterval(check, CHECK_MS);
      if (timer.unref) timer.unref();
    }
    return current;
  }

  /** what hello adds for this phone (next_pin, pin_switch), after taking its ready mark */
  function hello(device, req) {
    if (state.behind.includes(device.id)) {          // it reached the current certificate after all
      state.behind = state.behind.filter((id) => id !== device.id);
      save();
    }
    if (!next) return {};
    const mark = String((req && req.headers && req.headers[READY_HEADER]) || '');
    if (mark === next.fingerprint && state.ready[device.id] !== mark) {
      state.ready[device.id] = mark;
      save();
      if (allReady() && !pending) {
        pending = setTimeout(() => { pending = null; check(); }, switchDelayMs);
        if (pending.unref) pending.unref();
      }
    }
    return { next_pin: next.fingerprint, pin_switch: new Date(state.next.switchBy).toISOString().slice(0, 10) };
  }

  return {
    current: currentCertificate,
    hello,
    check,
    behind: (device) => state.behind.includes(device.id),
    next: () => (next ? { fingerprint: next.fingerprint, switchBy: state.next.switchBy } : null),
    close: () => { clearInterval(timer); clearTimeout(pending); timer = null; pending = null; }
  };
}

module.exports = { createCertKeeper, lifetime, schedule, CERT_YEARS, NOTICE_DAYS, MARGIN_DAYS, READY_HEADER };
