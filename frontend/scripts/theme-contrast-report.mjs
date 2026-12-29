// The report of theme-contrast.mjs (Markdown): a summary per theme, then one row per kind of failure (theme, view,
// state, element and colours), with the languages it was found in and a picture of the first one.
const esc = (s) => String(s ?? '').replace(/\|/g, '\\|').replace(/\n/g, ' ');

function group(list) {
  const g = new Map();
  for (const f of list) {
    const k = `${f.theme}|${f.view}|${f.state}|${f.what}|${f.sig}|${f.fgHex || f.border || ''}|${f.bg || f.outside || ''}`;
    const e = g.get(k) || { ...f, langs: new Set(), worst: f.ratio, texts: new Set() };
    e.langs.add(f.lang); e.worst = Math.min(e.worst, f.ratio); if (f.text) e.texts.add(f.text);
    if (!e.shot && f.shot) e.shot = f.shot;
    g.set(k, e);
  }
  return [...g.values()];
}

export function report({ themes, langs, checked, textsMeasured, failures, notes, errors }) {
  const rows = group(failures); const noteRows = group(notes);
  let md = '# Theme contrast audit\n\n';
  md += `Themes ${themes.length}, languages ${langs.length} (${langs.join(', ')}), views checked ${checked}, texts measured ${textsMeasured}.\n`;
  md += 'Each text is measured against the pixels behind it (a picture of the page without its text): the ratio is the one 90 % of its background reaches. ';
  md += 'WCAG AA: 4.5:1 for text, 3:1 for large text, icons of buttons without text and the edges of fields.\n\n';
  md += `**Below AA: ${failures.length} measurements, ${rows.length} kinds.** Notes (disabled controls, brightness jumps): ${noteRows.length} kinds.\n\n`;
  md += '| Theme | Failures (kinds) | Worst ratio |\n|---|---|---|\n';
  for (const th of themes) {
    const r = rows.filter((x) => x.theme === th);
    md += `| ${th} | ${r.length} | ${r.length ? Math.min(...r.map((x) => x.worst)).toFixed(2) : '-'} |\n`;
  }
  const table = (list, title) => {
    if (!list.length) return '';
    let t = `\n## ${title}\n\n| Theme | Screen | State | What | Element | Text | Text colour / ground | Ratio (needed) | Languages | Picture |\n|---|---|---|---|---|---|---|---|---|---|\n`;
    for (const f of list.sort((a, b) => a.theme.localeCompare(b.theme) || a.worst - b.worst)) {
      const cols = f.what === 'field edge' ? `edge ${f.border || 'none'}, inside ${f.inside}, around ${f.outside}` : f.fgHex ? `${f.fgHex} on ${f.bg}` : f.bg;
      const lg = f.langs.size === langs.length ? 'all' : [...f.langs].join(' ');
      t += `| ${f.theme} | ${esc(f.view)} | ${f.state} | ${f.what} | \`${esc(f.sig)}\` | ${esc([...f.texts].slice(0, 2).join(' / ').slice(0, 70))} | ${cols} | ${f.worst} (${f.need}) | ${lg} | ${f.shot ? `![](${f.shot})` : ''} |\n`;
    }
    return t;
  };
  md += table(rows, 'Below WCAG AA');
  md += table(noteRows, 'Notes: disabled controls (WCAG leaves them out) and brightness jumps (luminance of the surface)');
  if (errors.length) md += `\n## Pages with errors\n\n${errors.map((e) => `- ${esc(e)}`).join('\n')}\n`;
  return md;
}
