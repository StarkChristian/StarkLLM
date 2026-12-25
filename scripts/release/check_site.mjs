#!/usr/bin/env node
// The website check after a release (issue #556, docs/release-site-sync.md): the download page and the changelog in
// all languages of the site must show the published release exactly (eleven from 2.9.0, when Portuguese came).
//
//   node scripts/release/check_site.mjs --version 2.8.2 --base https://www.starkllm.com [--wait 900]
//   node scripts/release/check_site.mjs --version 2.8.2 --dist ../starkllm-website/dist     (a build, before deploy)
//
// Without --version it checks the latest release. The numbers come only from the GitHub release API of
// StarkChristian/StarkLLM (GITHUB_TOKEN or GH_TOKEN, if set, avoids the rate limit). Per language:
//   download page  the version and installer name; the SHA-256 equals the asset digest (64 hex, not all zeros) and no
//                  other SHA-256 is shown; the size in bytes; the publish date as the site writes it; the installer link
//                  is the asset URL, and that URL answers 200
//   changelog      an entry for the version, marked as the latest, and (except English) translated, not the English notes
// --wait N retries a live site for up to N seconds (GitHub Pages and the CDN need a moment after a deploy); every
// request carries a cache-busting query. Exit 0 when all languages pass, 1 otherwise, 2 on wrong arguments.
import { readFileSync, existsSync, appendFileSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

export const REPO = 'StarkChristian/StarkLLM';
// the order and the date locales of the website (src/i18n/ui.ts of starkllm-website: languages[lang].locale)
export const LANGS = { en: 'en-US', zh: 'zh-CN', es: 'es-ES', ar: 'ar-AR', fr: 'fr-FR', pt: 'pt-PT', de: 'de-DE', ja: 'ja-JP', tr: 'tr-TR', fa: 'fa-IR', it: 'it-IT' };
// languages the site has only from a version on (the pages of an older release do not exist in them)
export const SINCE = { pt: '2.9.0' };

const versionKey = (v) => String(v).split('.').map(Number);
const atLeast = (v, w) => { const a = versionKey(v), b = versionKey(w); for (let i = 0; i < 3; i++) if (a[i] !== b[i]) return a[i] > b[i]; return true; };

/** [[lang, date locale]] that the site shows for a release of this version. */
export function langsFor(version) {
  return Object.entries(LANGS).filter(([lang]) => !SINCE[lang] || atLeast(version, SINCE[lang]));
}

const pagePath = (lang, page) => (lang === 'en' ? `/${page}` : `/${lang}/${page}`);

/** Text for comparing: HTML entities decoded, bidi marks removed, Persian and Arabic-Indic digits as 0-9. */
export function normalize(html) {
  return html
    .replace(/&#x([0-9a-f]+);/gi, (_, h) => String.fromCodePoint(parseInt(h, 16)))
    .replace(/&#(\d+);/g, (_, d) => String.fromCodePoint(Number(d)))
    .replace(/&nbsp;/g, '\u00a0').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"')
    .replace(/[\u200e\u200f\u061c\u202a-\u202e\u2066-\u2069]/g, '')
    .replace(/[\u06f0-\u06f9]/g, (c) => String(c.charCodeAt(0) - 0x06f0))
    .replace(/[\u0660-\u0669]/g, (c) => String(c.charCodeAt(0) - 0x0660));
}

/** The digits of a page with the separators inside numbers taken out (1.234.567, 1,234,567, 1 234 567 or with Arabic separators). */
const joinNumbers = (text) => text.replace(/(?<=\d)[.,'\u00a0\u202f\u066b\u066c\u2009 ](?=\d)/g, '');

export function siteDate(published, locale) {
  return new Date(published + 'T12:00:00Z').toLocaleDateString(locale, { dateStyle: 'long', timeZone: 'UTC' });
}

/** {name, url, size, sha256, published, version} of the installer of a release (GitHub API object). */
export function installerOf(rel) {
  if (rel.draft || rel.prerelease) throw new Error(`${rel.tag_name} is a draft or pre-release`);
  const version = String(rel.tag_name ?? '').replace(/^v/, '');
  const a = (rel.assets ?? []).find((x) => x.name.endsWith('-Setup.exe'));
  if (!a) throw new Error(`${rel.tag_name} has no -Setup.exe asset`);
  const sha256 = a.digest?.startsWith('sha256:') ? a.digest.slice(7) : '';
  if (!/^[0-9a-f]{64}$/.test(sha256) || /^0+$/.test(sha256)) throw new Error(`GitHub gives no real SHA-256 for ${a.name}`);
  const others = (rel.assets ?? []).map((x) => (x.digest ?? '').replace(/^sha256:/, '')).filter(Boolean);
  return { version, name: a.name, url: a.browser_download_url, size: a.size, sha256, published: String(rel.published_at).slice(0, 10), others };
}

/** Problems of one download page (normalized text and raw HTML). */
export function checkDownload(html, inst, locale) {
  const text = normalize(html);
  const found = [];
  if (!text.includes(`v${inst.version}`)) found.push(`version v${inst.version} not shown`);
  if (!text.includes(inst.name)) found.push(`installer name ${inst.name} not shown`);
  if (!new RegExp(`<code[^>]*>\\s*${inst.sha256}\\s*</code>`).test(text)) found.push(`SHA-256 ${inst.sha256.slice(0, 12)}... not shown`);
  for (const h of new Set(text.match(/\b[0-9a-f]{64}\b/g) ?? [])) {
    if (/^0+$/.test(h)) found.push('a SHA-256 of zeros is shown');
    else if (h !== inst.sha256 && !inst.others.includes(h)) found.push(`another SHA-256 is shown: ${h.slice(0, 12)}...`);
  }
  if (!new RegExp(`(?<!\\d)${inst.size}(?!\\d)`).test(joinNumbers(text))) found.push(`size ${inst.size} bytes not shown`);
  const date = normalize(siteDate(inst.published, locale));
  if (!text.includes(date)) found.push(`date "${date}" not shown`);
  const hrefs = [...html.matchAll(/href="([^"]+-Setup\.exe)"/g)].map((m) => normalize(m[1]));
  if (!hrefs.includes(inst.url)) found.push(`no link to ${inst.url}`);
  for (const h of new Set(hrefs)) if (h !== inst.url) found.push(`link to another installer: ${h}`);
  return found;
}

/** Problems of one changelog page: an entry for the version, marked latest, translated outside English. */
export function checkChangelog(html, version, lang) {
  const id = 'v' + version.replaceAll('.', '-');
  const start = html.indexOf(`id="${id}"`);
  if (start < 0 || !/<article[^>]*$/.test(html.slice(Math.max(0, start - 300), start))) return [`no changelog entry ${id}`];
  const end = html.indexOf('</article>', start);
  const entry = html.slice(start, end < 0 ? undefined : end);
  const found = [];
  if (!/class="[^"]*\bbadge\b/.test(entry)) found.push(`entry ${version} is not marked as the latest`);
  if (lang !== 'en' && /class="log-body"[^>]*\blang="en"/.test(entry)) found.push(`entry ${version} is the English notes, not translated`);
  if (!/<h2[^>]*>[^<]*\S/.test(entry)) found.push(`entry ${version} has no title`);
  return found;
}

async function getJson(url) {
  const headers = { Accept: 'application/vnd.github+json', 'User-Agent': 'starkllm-site-check' };
  const token = process.env.GITHUB_TOKEN || process.env.GH_TOKEN;
  if (token) headers.Authorization = `Bearer ${token}`;
  const r = await fetch(url, { headers, signal: AbortSignal.timeout(20000) });
  if (!r.ok) throw new Error(`GitHub answered ${r.status} for ${url}`);
  return r.json();
}

function parseArgs(argv) {
  const o = { wait: 0 };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--version') o.version = String(argv[++i] ?? '').replace(/^v/, '');
    else if (k === '--base') o.base = String(argv[++i] ?? '').replace(/\/+$/, '');
    else if (k === '--dist') o.dist = argv[++i];
    else if (k === '--wait') o.wait = Number(argv[++i]);
    else throw new Error(`unknown argument ${k}`);
  }
  if (!o.base === !o.dist) throw new Error('give either --base <url> or --dist <folder>');
  if (o.version !== undefined && !/^\d+\.\d+\.\d+$/.test(o.version)) throw new Error(`"${o.version}" is not a version like 2.8.2`);
  if (!(o.wait >= 0)) throw new Error('--wait needs seconds');
  return o;
}

async function loader(o) {
  if (o.dist) {
    return async (path) => {
      for (const f of [join(o.dist, path + '.html'), join(o.dist, path, 'index.html')]) if (existsSync(f)) return readFileSync(f, 'utf8');
      throw new Error(`${path} is not in ${o.dist}`);
    };
  }
  return async (path) => {
    const r = await fetch(`${o.base}${path}?check=${Date.now()}`, { headers: { 'User-Agent': 'starkllm-site-check', 'Cache-Control': 'no-cache' }, signal: AbortSignal.timeout(20000) });
    if (!r.ok) throw new Error(`${path} answered ${r.status}`);
    return r.text();
  };
}

async function linkAnswers(url) {
  const r = await fetch(url, { method: 'HEAD', redirect: 'follow', headers: { 'User-Agent': 'starkllm-site-check' }, signal: AbortSignal.timeout(30000) });
  return r.status;
}

async function runOnce(o, inst, load) {
  const rows = [];
  for (const [lang, locale] of langsFor(inst.version)) {
    const problems = [];
    for (const [page, check] of [['download', (h) => checkDownload(h, inst, locale)], ['changelog', (h) => checkChangelog(h, inst.version, lang)]]) {
      try {
        problems.push(...check(await load(pagePath(lang, page))).map((p) => `${page}: ${p}`));
      } catch (e) {
        problems.push(`${page}: ${e.message}`);
      }
    }
    rows.push({ lang, problems });
  }
  return rows;
}

export async function main(argv) {
  let o;
  try {
    o = parseArgs(argv);
  } catch (e) {
    console.error(e.message);
    return 2;
  }
  const rel = await getJson(`https://api.github.com/repos/${REPO}/releases/${o.version ? `tags/v${o.version}` : 'latest'}`);
  const inst = installerOf(rel);
  console.log(`release v${inst.version} of ${inst.published}: ${inst.name}, ${inst.size} bytes, sha256 ${inst.sha256.slice(0, 12)}...`);
  const status = await linkAnswers(inst.url);
  const load = await loader(o);
  const deadline = Date.now() + o.wait * 1000;
  let rows;
  for (;;) {
    rows = await runOnce(o, inst, load);
    if (rows.every((r) => r.problems.length === 0) || Date.now() >= deadline) break;
    console.log(`not yet: ${rows.filter((r) => r.problems.length).map((r) => r.lang).join(' ')}; again in 30 s`);
    await new Promise((res) => setTimeout(res, 30000));
  }
  if (status !== 200) rows.push({ lang: 'link', problems: [`${inst.url} answered ${status}`] });
  const where = o.dist ?? o.base;
  const lines = [`### Website check: v${inst.version} on ${where}`, '', '| language | result |', '|---|---|'];
  for (const r of rows) {
    console.log(`${r.lang}: ${r.problems.length ? 'FAIL\n  ' + r.problems.join('\n  ') : 'ok'}`);
    lines.push(`| ${r.lang} | ${r.problems.length ? r.problems.join('; ') : 'ok'} |`);
  }
  if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, lines.join('\n') + '\n');
  const bad = rows.filter((r) => r.problems.length);
  if (bad.length) {
    console.log(`::error::website check failed for ${bad.map((r) => r.lang).join(', ')}`);
    return 1;
  }
  console.log(`website check: all ${rows.length} languages show v${inst.version} correctly`);
  return 0;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main(process.argv.slice(2)).then((code) => process.exit(code), (e) => { console.error(`::error::${e.message}`); process.exit(1); });
}
