// The parts of theme-contrast.mjs that run in the page (handed to page.evaluate, so each function stands alone).
//
// collect(): every visible text with its colour and size, the placeholders and the values of fields, the icons of
// buttons without text, the edges of fields and the large surfaces. It marks the small icons (data-tc-icon) and the
// texts filled with a gradient (data-tc-grad), so that the picture without text (HIDE) leaves out exactly the text.
// sample(): reads that picture and measures each text against the pixels that are really behind it.

/** the style for the picture of the backgrounds: no text, no small icons, no caret, no movement */
export const HIDE = `
*, *::before, *::after { color: transparent !important; -webkit-text-fill-color: transparent !important; text-shadow: none !important;
  caret-color: transparent !important; text-decoration-color: transparent !important; }
::placeholder { color: transparent !important; -webkit-text-fill-color: transparent !important; }
[data-tc-icon] { visibility: hidden !important; }
[data-tc-grad] { background-image: none !important; }`;
export const STILL = '*, *::before, *::after { transition: none !important; animation: none !important; caret-color: transparent !important; }';

export function collect() {
  const cv = document.createElement('canvas'); cv.width = cv.height = 1;
  const cx = cv.getContext('2d', { willReadFrequently: true });
  const cache = new Map();
  // any CSS colour (rgb, color(srgb), oklch, color-mix…) as [r, g, b, a] in sRGB 0-255, a 0-1
  const rgba = (c) => {
    if (cache.has(c)) return cache.get(c);
    let out = null;
    if (c && c !== 'none' && !c.startsWith('url')) {
      cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0, 0, 1, 1);
      const d = cx.getImageData(0, 0, 1, 1).data;
      const m = /\/\s*([\d.]+%?)\s*\)$|rgba\([^,]+,[^,]+,[^,]+,\s*([\d.]+)\)/.exec(c);
      const a = m ? (m[1] ? (m[1].endsWith('%') ? parseFloat(m[1]) / 100 : parseFloat(m[1])) : parseFloat(m[2])) : d[3] / 255;
      out = [d[0], d[1], d[2], a];
      if (c === 'transparent') out = [0, 0, 0, 0];
    }
    cache.set(c, out); return out;
  };
  const W = innerWidth; const H = innerHeight;
  const clipOf = (el) => {
    let r = { l: 0, t: 0, r: W, b: H };
    for (let a = el; a && a !== document.documentElement; a = a.parentElement) {
      const s = getComputedStyle(a);
      if (s.overflowX !== 'visible' || s.overflowY !== 'visible' || s.clipPath !== 'none') {
        const b = a.getBoundingClientRect();
        r = { l: Math.max(r.l, b.left), t: Math.max(r.t, b.top), r: Math.min(r.r, b.right), b: Math.min(r.b, b.bottom) };
      }
      if (s.position === 'fixed') break;
    }
    return r;
  };
  const cut = (b, c) => {
    const x = { l: Math.max(b.left, c.l), t: Math.max(b.top, c.t), r: Math.min(b.right, c.r), b: Math.min(b.bottom, c.b) };
    return x.r - x.l >= 2 && x.b - x.t >= 2 ? x : null;
  };
  const opacityOf = (el) => { let o = 1; for (let a = el; a; a = a.parentElement) o *= parseFloat(getComputedStyle(a).opacity); return o; };
  // a dimming layer over the page (behind a side panel or a dialog, often without pointer events): what it covers is
  // put back on purpose and not measured
  const dimmers = [...document.querySelectorAll('body *')].filter((d) => {
    const s = getComputedStyle(d); if (s.position !== 'fixed') return false;
    const b = d.getBoundingClientRect(); const bg = rgba(s.backgroundColor);
    return b.width * b.height > 0.85 * W * H && bg && bg[3] >= 0.1 && bg[3] <= 0.95;
  });
  const dimmed = (el) => dimmers.some((d) => !d.contains(el) && !el.contains(d) && !el.closest('[role="dialog"], [role="alertdialog"], dialog, [aria-modal="true"]'));
  // small floating things (a round "to the end" button, a badge): a text they lie on is covered, not badly coloured
  const floaters = [...document.querySelectorAll('body *')].filter((d) => {
    const s = getComputedStyle(d); if (!['fixed', 'absolute', 'sticky'].includes(s.position) || s.visibility === 'hidden') return false;
    const b = d.getBoundingClientRect(); return b.width * b.height > 0 && b.width * b.height < 0.25 * W * H;
  }).map((d) => [d, d.getBoundingClientRect()]);
  const covered = (el, rect) => floaters.some(([d, b]) => {
    if (d.contains(el) || el.contains(d)) return false;
    const l = Math.max(b.left, rect.l); const r = Math.min(b.right, rect.r); const t = Math.max(b.top, rect.t); const bt = Math.min(b.bottom, rect.b);
    if (r - l < 2 || bt - t < 2) return false;
    const hit = document.elementFromPoint((l + r) / 2, (t + bt) / 2);
    return Boolean(hit && (hit === d || d.contains(hit)));
  });
  const seen = (el, rect) => {
    if (dimmed(el) || covered(el, rect)) return false;
    // the text is on top at five points along the line, at three heights (not under a dialog's backdrop, a round
    // floating button or another layer: a covered text is a question of the layout, not of the colours)
    const w = rect.r - rect.l; const h = rect.b - rect.t;
    return [0.2, 0.5, 0.8].every((fy) => [0.02, 0.25, 0.5, 0.75, 0.98].every((fx) => {
      const hit = document.elementFromPoint(rect.l + w * fx, rect.t + h * fy);
      return Boolean(hit && (hit === el || el.contains(hit) || hit.contains(el)));
    }));
  };
  const sig = (el) => {
    const part = (e) => {
      const cls = [...e.classList].filter((c) => !c.startsWith('__')).slice(0, 2).map((c) => c.replace(/_[A-Za-z0-9-]{5,}$/, '').replace(/^_/, '')).join('.');
      const role = e.getAttribute('role');
      return `${e.tagName.toLowerCase()}${cls ? `.${cls}` : ''}${role ? `[${role}]` : ''}`;
    };
    const out = []; let e = el;
    for (let i = 0; i < 3 && e && e !== document.body; i++, e = e.parentElement) out.unshift(part(e));
    return out.join(' > ');
  };
  const kindOf = (el) => {
    if (el.closest('pre, code, kbd')) return 'code';
    if (el.closest('a[href]')) return 'link';
    if (el.closest('button, [role="button"], [role="menuitem"], [role="menuitemcheckbox"], [role="menuitemradio"], [role="tab"], [role="option"], [role="switch"], summary')) return 'button';
    if (el.closest('th, td')) return 'table';
    if (el.closest('[role="alert"], [role="status"]')) return 'notice';
    return 'text';
  };
  const disabled = (el) => Boolean(el.closest(':disabled, [aria-disabled="true"]'));
  const texts = []; const fields = []; const icons = []; const surfaces = [];
  for (const el of document.querySelectorAll('[data-tc-icon], [data-tc-grad]')) { el.removeAttribute('data-tc-icon'); el.removeAttribute('data-tc-grad'); }
  // ── texts ──
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  const byEl = new Map();
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (!/\S/.test(n.data)) continue;
    const el = n.parentElement;
    if (!el || el.closest('script, style, noscript, template, title, option, .sr-only, [data-tc-skip]')) continue;
    if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    range.selectNodeContents(n);
    const clip = clipOf(el);
    const rects = [...range.getClientRects()].map((r) => cut(r, clip)).filter(Boolean);
    if (!rects.length) continue;
    const item = byEl.get(el) || { el, rects: [], text: '' };
    item.rects.push(...rects); item.text += n.data;
    byEl.set(el, item);
  }
  for (const { el, rects: all, text } of byEl.values()) {
    const rects = all.filter((r) => seen(el, r));   // only the pieces of the text that are on top
    if (!rects.length) continue;
    const s = getComputedStyle(el);
    let fg = rgba(s.color); let grad = false;
    const fill = s.webkitTextFillColor;
    if (fill && fill !== s.color) {
      const f = rgba(fill);
      if (f && f[3] > 0) fg = f;
      else if (s.backgroundClip === 'text' || s.webkitBackgroundClip === 'text') { grad = true; el.setAttribute('data-tc-grad', ''); }
    }
    if (!fg) continue;
    // a text filled with a gradient: each colour of the gradient is measured, the weakest counts
    const stops = grad ? (s.backgroundImage.match(/(?:rgba?|color|oklch|oklab|lab|lch|hsla?)\([^()]*\)|#[0-9a-f]{3,8}\b/gi) || []).map(rgba).filter(Boolean) : null;
    const size = parseFloat(s.fontSize); const weight = parseInt(s.fontWeight, 10) || 400;
    const op = opacityOf(el);
    texts.push({
      i: texts.length, kind: kindOf(el), sig: sig(el), text: text.trim().replace(/\s+/g, ' ').slice(0, 60),
      fg: [fg[0], fg[1], fg[2], fg[3] * op], grad, size, weight, large: size >= 24 || (size >= 18.66 && weight >= 700),
      disabled: disabled(el), rects: rects.slice(0, 8), sel: null, stops: stops && stops.length ? stops.map((c) => [c[0], c[1], c[2], c[3] * op]) : null,
    });
    // the colours of selected text (not on buttons, where nobody selects)
    if (texts.length <= 400 && texts[texts.length - 1].kind !== 'button' && el.closest('main, [role="log"], [role="dialog"]')) {
      const sl = getComputedStyle(el, '::selection');
      const sb = rgba(sl.backgroundColor); const sc = rgba(sl.color);
      if (sb && sb[3] > 0) texts[texts.length - 1].sel = { bg: sb, fg: sc && sc[3] > 0 ? sc : fg };
    }
  }
  // ── fields: the value, or the placeholder when empty; and the edge of the field ──
  const FIELD = 'input:not([type]), input[type="text"], input[type="search"], input[type="email"], input[type="password"], input[type="number"], input[type="url"], input[type="tel"], textarea, select';
  for (const el of document.querySelectorAll(FIELD)) {
    if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    const b = el.getBoundingClientRect(); const clip = clipOf(el);
    const box = cut(b, clip); if (!box || b.width < 30 || b.height < 14) continue;
    if (!seen(el, box)) continue;
    const s = getComputedStyle(el);
    const value = el.tagName === 'SELECT' ? (el.selectedOptions[0]?.text || '') : el.value;
    const ph = !value && el.placeholder;
    const col = rgba(ph ? getComputedStyle(el, '::placeholder').color : s.color);
    const shown = value || el.placeholder || '';
    if (col && shown.trim()) {
      cx.font = `${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
      const lineH = Math.min(b.height - 4, parseFloat(s.fontSize) * 1.4);
      const padS = parseFloat(s.paddingInlineStart || s.paddingLeft) + parseFloat(s.borderLeftWidth);
      const wText = Math.min(cx.measureText(shown.split('\n')[0]).width, b.width - padS * 2);
      const rtl = s.direction === 'rtl';
      const top = el.tagName === 'TEXTAREA' ? b.top + parseFloat(s.paddingTop) + parseFloat(s.borderTopWidth) : b.top + (b.height - lineH) / 2;
      const r = cut({ left: rtl ? b.right - padS - wText : b.left + padS, right: rtl ? b.right - padS : b.left + padS + wText, top, bottom: top + lineH }, clip);
      const size = parseFloat(s.fontSize);
      if (r) texts.push({ i: texts.length, kind: ph ? 'placeholder' : 'field', sig: sig(el), text: shown.trim().slice(0, 60), fg: [...col.slice(0, 3), col[3] * opacityOf(el)], grad: false, size, weight: 400, large: size >= 24, disabled: disabled(el), rects: [r], sel: null });
    }
    // the edge: the field itself, or the nearest of 3 parents that draws a border or a ground of its own
    let host = el;
    for (let a = el, k = 0; a && k < 4; a = a.parentElement, k++) {
      const st = getComputedStyle(a);
      const bc = rgba(st.borderTopColor);
      if ((parseFloat(st.borderTopWidth) >= 1 && bc && bc[3] > 0) || (rgba(st.backgroundColor)?.[3] ?? 0) > 0.05) { host = a; break; }
    }
    const hb = host.getBoundingClientRect(); const hs = getComputedStyle(host);
    const hbox = cut(hb, clipOf(host));
    // a field without an edge of its own inside a dialog (the search line of a palette): the dialog is its edge
    if (hbox && hb.width >= 30 && !host.matches('[role="dialog"], [role="alertdialog"], dialog')) fields.push({ sig: sig(host), field: sig(el), box: hbox, border: parseFloat(hs.borderTopWidth) >= 1 ? rgba(hs.borderTopColor) : null, disabled: disabled(el), placeholder: el.placeholder || '' });
  }
  // ── icons of buttons that have no text (WCAG 1.4.11: 3:1) ──
  for (const svg of document.querySelectorAll('svg')) {
    const b = svg.getBoundingClientRect();
    if (b.width > 64 || b.height > 64 || b.width < 6) continue;
    svg.setAttribute('data-tc-icon', '');
    const btn = svg.closest('button, a[href], [role="button"]');
    if (!btn || btn.innerText.trim() || !svg.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    const box = cut(b, clipOf(svg)); if (!box || !seen(btn, box)) continue;
    const s = getComputedStyle(svg);
    const paint = [s.stroke, s.fill].map(rgba).find((c) => c && c[3] > 0);
    if (!paint) continue;
    icons.push({ sig: sig(btn), name: (btn.getAttribute('aria-label') || btn.title || '').slice(0, 60), fg: [...paint.slice(0, 3), paint[3] * opacityOf(svg)], box, disabled: disabled(btn) });
  }
  // ── large surfaces (cards, panels, dialogs, menus, fields): their brightness ──
  for (const el of document.querySelectorAll('body *')) {
    if (/^(IMG|CANVAS|VIDEO|SVG|svg|IFRAME|PICTURE)$/.test(el.tagName)) continue;
    const b = el.getBoundingClientRect();
    if (b.width < 160 || b.height < 60) continue;
    const s = getComputedStyle(el);
    const bg = rgba(s.backgroundColor);
    if (!(bg && bg[3] >= 0.5) && s.backgroundImage === 'none') continue;
    const box = cut(b, clipOf(el)); if (!box || !seen(el, { l: box.l + 4, r: box.l + 6, t: box.t + 4, b: box.t + 6 })) continue;
    // the dimmed layer behind a dialog covers the window: not a surface of its own
    if ((box.r - box.l) * (box.b - box.t) > 0.85 * W * H && (s.position === 'fixed' || s.position === 'absolute')) continue;
    surfaces.push({ sig: sig(el), box, area: Math.round((box.r - box.l) * (box.b - box.t)) });
  }
  return { texts, fields, icons, surfaces, scheme: document.documentElement.dataset.scheme || '', dir: document.documentElement.dir || 'ltr' };
}

/** the picture of the backgrounds (a PNG as data URL) against the collected items: ratios and colours */
export async function sample({ png, data }) {
  const img = new Image(); img.src = png; await img.decode();
  const cv = new OffscreenCanvas(img.width, img.height); const cx = cv.getContext('2d', { willReadFrequently: true });
  cx.drawImage(img, 0, 0);
  const px = cx.getImageData(0, 0, img.width, img.height).data; const W = img.width; const H = img.height;
  const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  const lum = (c) => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
  const ratio = (a, b) => { const x = lum(a); const y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const over = (f, b) => [0, 1, 2].map((i) => f[i] * f[3] + b[i] * (1 - f[3]));
  const hex = (c) => `#${c.slice(0, 3).map((v) => Math.round(v).toString(16).padStart(2, '0')).join('')}`;
  const pixels = (rects, max = 1600) => {
    const out = [];
    const area = rects.reduce((n, r) => n + (r.r - r.l) * (r.b - r.t), 0);
    const step = Math.max(1, Math.floor(Math.sqrt(area / max)));
    for (const r of rects) {
      for (let y = Math.max(0, Math.floor(r.t)); y < Math.min(H, Math.ceil(r.b)); y += step) {
        for (let x = Math.max(0, Math.floor(r.l)); x < Math.min(W, Math.ceil(r.r)); x += step) {
          const k = (y * W + x) * 4; out.push([px[k], px[k + 1], px[k + 2]]);
        }
      }
    }
    return out;
  };
  const median = (cols) => { const s = cols.map((c) => [lum(c), c]).sort((a, b) => a[0] - b[0]); return s.length ? s[Math.floor(s.length / 2)][1] : null; };
  // the ratio that 90 % of the background behind the text reaches, the lowest, and the background at those points
  const measure = (fg, bgs) => {
    const r = bgs.map((b) => [ratio(over(fg, b), b), b]).sort((a, b) => a[0] - b[0]);
    if (!r.length) return null;
    const p10 = r[Math.floor(r.length * 0.1)];
    return { ratio: +p10[0].toFixed(2), min: +r[0][0].toFixed(2), median: +r[Math.floor(r.length / 2)][0].toFixed(2), bg: hex(p10[1]), fgHex: hex(over(fg, p10[1])) };
  };
  // the middle of each line box, where the letters are: a tall line box (Persian and Arabic fonts) reaches the edge of
  // the bubble or card above or below, which no letter touches
  const core = (r) => { const h = (r.b - r.t) * 0.2; return { ...r, t: r.t + h, b: r.b - h }; };
  const texts = data.texts.map((t) => {
    const bgs = pixels(t.rects.map(core));
    const m = (t.stops || [t.fg]).map((fg) => measure(fg, bgs)).filter(Boolean).sort((a, b) => a.ratio - b.ratio)[0]; if (!m) return null;
    const out = { ...t, ...m, need: t.large ? 3 : 4.5 };
    if (t.sel) {
      const under = median(bgs); const sbg = over(t.sel.bg, under);
      out.selRatio = +ratio(over(t.sel.fg, sbg), sbg).toFixed(2); out.selBg = hex(sbg); out.selFg = hex(over(t.sel.fg, sbg));
    }
    delete out.sel; delete out.stops; return out;
  }).filter(Boolean);
  const icons = data.icons.map((ic) => { const m = measure(ic.fg, pixels([ic.box])); return m && { ...ic, ...m, need: 3 }; }).filter(Boolean);
  const fields = data.fields.map((f) => {
    const { box } = f;
    const inside = median(pixels([{ l: box.l + 4, r: box.r - 4, t: box.t + 4, b: box.b - 4 }]));
    const ring = pixels([{ l: box.l - 6, r: box.r + 6, t: box.t - 6, b: box.t - 2 }, { l: box.l - 6, r: box.r + 6, t: box.b + 2, b: box.b + 6 },
      { l: box.l - 6, r: box.l - 2, t: box.t, b: box.b }, { l: box.r + 2, r: box.r + 6, t: box.t, b: box.b }]);
    const outside = median(ring);
    if (!inside || !outside) return null;
    const fill = ratio(inside, outside);
    const edge = f.border && f.border[3] > 0 ? ratio(over(f.border, outside), outside) : 1;
    return { ...f, inside: hex(inside), outside: hex(outside), border: f.border && hex(over(f.border, outside)), ratio: +Math.max(fill, edge).toFixed(2), need: 3 };
  }).filter(Boolean);
  const surfaces = data.surfaces.map((s) => {
    const c = median(pixels([{ l: s.box.l + 2, r: s.box.r - 2, t: s.box.t + 2, b: s.box.b - 2 }], 900));
    return c && { ...s, color: hex(c), lum: +lum(c).toFixed(3) };
  }).filter(Boolean);
  return { texts, icons, fields, surfaces };
}
