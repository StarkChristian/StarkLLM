// build-report.mjs <jpgdir> <out-basename>: the Persian colour study report (HTML with everything inside, then PDF)
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { chromium } = require('/home/modir/nightbuild/tour/tools/node_modules/playwright');
const HOME = process.env.HOME;
const { STUDY_THEMES } = await import(HOME + '/wt-theme-study/frontend/src/utils/themesStudy.js');
const [JPG, OUT] = process.argv.slice(2);
const A = JSON.parse(fs.readFileSync(HOME + '/theme-study/audit.json', 'utf8'));
const FONT = (f) => fs.readFileSync(HOME + '/docker-apps/cloud-vps/report-fa/' + f).toString('base64');

// ---------- helpers ----------
const FA_DIG = '۰۱۲۳۴۵۶۷۸۹';
const fa = (x) => String(x).replace(/\d/g, (d) => FA_DIG[d]).replace(/\./g, '٫');
const n1 = (v) => fa((Math.round(v * 10) / 10).toFixed(1));
const img = (name) => { const f = path.join(JPG, name + '.jpg'); return fs.existsSync(f) ? `data:image/jpeg;base64,${fs.readFileSync(f).toString('base64')}` : ''; };
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
const ok = (good) => (good ? '<span class="ok">درست</span>' : '<span class="bad">کم</span>');
const ltr = (s) => `<span dir="ltr" class="en">${esc(s)}</span>`;
const lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const hexRgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const lum = (h) => { const [r, g, b] = hexRgb(h).map((v) => lin(v / 255)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };

const CURRENT = {
  dark: { fa: 'نیلی نیمه‌شب', en: 'Midnight Indigo', kind: 'تیره، پیش‌فرض فعلی',
    pro: 'متن‌ها خوانا هستند و نشان طلایی روی هالهٔ بنفش دیده می‌شود.',
    con: 'بنفش هم رنگ تأکید است، هم هاله، هم کارت‌های نوار کناری؛ هالهٔ پشت نشان پررنگ است.' },
  light: { fa: 'روز ساده', en: 'Daylight Minimal', kind: 'روشن، پیش‌فرض روشن فعلی',
    pro: 'روشن و تمیز، متن بسیار خوانا.',
    con: 'نشان بنفش روی هالهٔ بنفش و کنار دکمه‌های بنفش می‌نشیند؛ کهربایی هشدار روی کارت سفید فقط {warning_card} است.' },
  black: { fa: 'مشکی مطلق', en: 'OLED Pitch Black', kind: 'تیره، سیاه خالص',
    pro: 'سیاه واقعی و تضاد بسیار بالا؛ هیچ مشکل عددی ندارد.',
    con: 'دکمهٔ آبی با نوشتهٔ تیره کنار کارت‌های بنفش ثابت نوار کناری؛ دو رنگ تأکید با هم.' },
  amber: { fa: 'آتشفشان غروب', en: 'Sunset Volcano', kind: 'تیره، گرم',
    pro: 'گرم و پرانرژی؛ اعداد تضاد متن کافی‌اند.',
    con: 'طلایی همه‌جاست: نشان، هاله، زمینه، دکمه‌ها و حتی متن کم‌رنگ زرد است؛ نشان هم‌رنگ زمینه و هاله است.' },
  nord: { fa: 'یخبندان قطبی', en: 'Arctic Frost', kind: 'تیره، سرد',
    pro: 'سرد و آرام؛ نشان طلایی روی آبی خوب دیده می‌شود.',
    con: 'متن کم‌رنگ فیروزه‌ای است و با رنگ تأکید یکی می‌شود؛ هالهٔ پشت نشان پررنگ است ({mark_hero}).' },
  emerald: { fa: 'زمرد ماتریکس', en: 'Matrix Emerald', kind: 'تیره، سبز',
    pro: 'نشان طلایی روی سبز دیده می‌شود.',
    con: 'همهٔ متن‌ها سبز روشن‌اند؛ سبز تأکید و سبز «انجام شد» یکی‌اند؛ هاله پررنگ است.' },
  pink: { fa: 'رز سایبرپانک', en: 'Cyberpunk Rose', kind: 'تیره، صورتی',
    pro: 'شخصیت قوی و پرانرژی.',
    con: 'متن‌ها صورتی‌اند و رنگ تأکید سرخ‌صورتی است، نزدیک به سرخ هشدار؛ برای کار طولانی خسته‌کننده.' },
  glass: { fa: 'شیشهٔ مایع', en: 'Liquid Glass', kind: 'تیره، شفاف',
    pro: 'جلوهٔ امروزی و شفاف.',
    con: 'شیب دکمه سه رنگ دارد و سه هالهٔ رنگی پشت صفحه است؛ رنگ‌های تأکید زیادند؛ شفافیت روی برخی کارت‌های گرافیکی کند است.' },
  doodle: { fa: 'گفتگوی خط‌خطی', en: 'Doodle Chat', kind: 'روشن، با نقش',
    pro: 'گرم و صمیمی؛ نقش‌های پس‌زمینه دوست‌داشتنی‌اند.',
    con: 'نوشتهٔ سفید روی دکمهٔ سبزآبی فقط {button} است (حد: ۴٫۵)؛ کهربایی هشدار روی کارت {warning_card}.' },
  'doodle-night': { fa: 'شب خط‌خطی', en: 'Doodle Night', kind: 'تیره، با نقش',
    pro: 'آرام و خوانا.',
    con: 'نشان طلایی روی هاله کم‌جان است ({mark_hero})؛ کارت‌های بنفش ثابت نوار کناری با سبزآبی جور نیستند.' },
  flowers: { fa: 'دشت گل', en: 'Flower Meadow', kind: 'روشن، با نقش',
    pro: 'لطیف و شاد.',
    con: 'نوشتهٔ سفید روی دکمهٔ صورتی تا نارنجی فقط {button} است؛ سه رنگ تأکید؛ نشان بنفش کنار صورتی.' },
  matrix: { fa: 'کد ماتریکس', en: 'Matrix Code', kind: 'تیره، سبز، سرگرمی',
    pro: 'هویت روشن برای علاقه‌مندان.',
    con: 'همه‌چیز سبز است و خط ثابت‌عرض برای فارسی و نامه‌ها مناسب نیست.' },
  stars: { fa: 'شب پرستاره', en: 'Starry Night', kind: 'تیره، با نقش',
    pro: 'آسمان آرام و زیبا.',
    con: 'نشان طلایی، دکمهٔ طلایی و هالهٔ طلایی؛ شیب دکمه از نیلی به طلایی می‌رود.' },
};
const STUDY_TEXT = {
  midnight: { pro: 'آرام و خوانا؛ نشان طلایی روی هالهٔ آبی کم‌رنگ؛ بنفش فقط برای دکمه‌ها و انتخاب.', con: 'به تم فعلی نزدیک است؛ تفاوت را بیشتر در جزئیات می‌بینید.' },
  daylight: { pro: 'نشان بنفش تنها بنفش صفحه است؛ دکمه‌ها آبی و هالهٔ هلویی کم‌رنگ.', con: 'دکمه‌ها دیگر بنفش نیستند؛ اگر بنفش در دکمه‌ها برای برند لازم است، این تغییر بزرگی است.' },
  oled: { pro: 'بیشترین تضاد؛ نشان نقره‌ای ساده و آرام.', con: 'نشان رنگ برند ندارد.' },
  ember: { pro: 'گرم ولی بدون طلایی‌زدگی؛ نشان بنفش، مکمل نارنجی است.', con: 'سرخ هشدار و نارنجی تأکید هر دو گرم‌اند؛ نماد و متن هشدار آن‌ها را جدا می‌کند.' },
  fjord: { pro: 'سرد و آرام؛ نشان طلایی گرم برجسته است.', con: 'نشان روی هالهٔ کادر خوشامد {mark_hero} است، نزدیک حد ۳.' },
  forest: { pro: 'سبز آرام و چشم‌نواز، بدون نئون.', con: 'سبز تأکید و سبز «انجام شد» نزدیک به هم‌اند.' },
  paper: { pro: 'مثل کاغذ نامه؛ برای خواندن طولانی آرام؛ نشان جوهری.', con: 'نشان رنگی نیست؛ برای بعضی بیش از حد ساده است.' },
  'contrast-dark': { pro: 'بیشترین خوانایی؛ حلقهٔ تمرکز ضخیم زرد؛ مرزهای روشن.', con: 'زیبایی کمتر؛ برای کسی است که به آن نیاز دارد.' },
  'contrast-light': { pro: 'نسخهٔ روشن پرتضاد؛ سیاه روی سفید و آبی پررنگ.', con: 'خشک و رسمی؛ برای کسی است که به آن نیاز دارد.' },
  rose: { pro: 'گرم و لطیف بدون نئون؛ صورتی از سرخ هشدار جداست.', con: 'سلیقه‌ای‌تر از بقیه.' },
  mist: { pro: 'روشن و خنک؛ نشان مفرغی گرم روی زمینهٔ سرد.', con: 'رنگ مفرغی نشان تازه است؛ روی هاله {mark_hero}؛ باید روی رایانهٔ واقعی دیده شود.' },
  'doodle-plus': { pro: 'همان نقش‌های محبوب؛ دکمه‌ها حالا خوانا هستند ({button}).', con: 'نقش پس‌زمینه برای همه مناسب نیست.' },
};
const KIND_FA = { 'dark · cool': 'تیره، سرد', 'light · cool': 'روشن، سرد', 'dark · neutral': 'تیره، خنثی', 'dark · warm': 'تیره، گرم', 'dark · green': 'تیره، سبز',
  'light · warm': 'روشن، گرم', 'high contrast · dark': 'پرتضاد، تیره', 'high contrast · light': 'پرتضاد، روشن', 'light · pattern': 'روشن، با نقش' };
const MARK_FA = { gold: 'طلایی', violet: 'بنفش', 'violet (light edge)': 'بنفش با لبهٔ روشن', silver: 'نقره‌ای', white: 'سفید', ink: 'جوهری', bronze: 'مفرغی' };
const fill = (s, m) => s.replace(/\{(\w+)\}/g, (_, k) => n1(m[k]));

const METRICS = [
  ['text_card', 'متن روی کارت', 4.5], ['muted_card', 'متن کم‌رنگ روی کارت', 4.5], ['muted_tertiary', 'متن کم‌رنگ روی سرستون جدول', 4.5],
  ['accent_text_card', 'نوشته به رنگ تأکید', 4.5], ['link_page', 'پیوند روی زمینه', 4.5], ['button', 'نوشتهٔ دکمهٔ اصلی', 4.5],
  ['mark_hero', 'نشان روی کادر خوشامد', 3], ['mark_sidebar', 'نشان در نوار کناری', 3], ['mark_card', 'نشان روی کارت', 3],
  ['danger_card', 'سرخ هشدار روی کارت', 4.5], ['danger_badge', 'سرخ هشدار روی برچسب', 4.5], ['warning_card', 'کهربایی هشدار روی کارت', 3],
  ['focus_page', 'حلقهٔ تمرکز', 3],
];
function checks(a) {
  const h = a.hues; const cvd = Math.min(a.cvd.protan.danger_warning, a.cvd.deutan.danger_warning);
  return [
    ['فاصلهٔ رنگ نشان و هاله', h.mark_vs_glow === null ? 'نشان یا هاله بی‌رنگ' : `${fa(Math.round(h.mark_vs_glow))} درجه`, 'دست‌کم ۶۰ درجه', h.mark_vs_glow === null || h.mark_vs_glow >= 60],
    ['فاصلهٔ رنگ نشان و رنگ تأکید', h.mark_vs_accent === null ? 'نشان بی‌رنگ' : `${fa(Math.round(h.mark_vs_accent))} درجه`, 'دست‌کم ۴۰ درجه', h.mark_vs_accent === null || h.mark_vs_accent >= 40],
    ['فاصلهٔ رنگ نشان و زمینه', h.mark_vs_page === null ? 'زمینه بی‌رنگ' : `${fa(Math.round(h.mark_vs_page))} درجه`, 'دست‌کم ۴۵ درجه', h.mark_vs_page === null || h.mark_vs_page >= 45],
    ['قدرت هالهٔ پشت نشان', `${fa(Math.round(h.glow.alpha * 100))} درصد`, 'حداکثر ۱۶ درصد', h.glow.alpha <= 0.16],
    ['سرخ و کهربایی برای کوررنگی سرخ و سبز', n1(cvd * 100), 'دست‌کم ۸٫۰', cvd >= 0.08],
  ];
}
const tinted = (a) => ['text-secondary', 'text-muted'].some((k) => { const c = a.colours[k]; if (!/^#/.test(c)) return false; const [r, g, b] = hexRgb(c.slice(0, 7)); return Math.max(r, g, b) - Math.min(r, g, b) > 70; });
const fails = (a) => METRICS.filter(([k, , need]) => a.m[k] < need).length + checks(a).filter((c) => !c[3]).length;

function swatches(a, th) {
  const c = a.colours; const g = a.grounds;
  const items = [['زمینه', g.page], ['نوار کناری', g.sidebar], ['کارت', g.card], ['متن', c['text-primary']], ['متن کم‌رنگ', c['text-muted']],
    ['تأکید', c.accent], ['نوشتهٔ تأکید', c['accent-bright']], ['هاله', c['hero-glow']], ['موفق', c.success], ['کهربایی', c.warning], ['سرخ', c['danger-text']], ['تمرکز', c['focus-ring']]];
  return `<div class="sw">${items.map(([l, v]) => { const hex = String(v).slice(0, 7); const alpha = String(v).includes('/') ? Number(String(v).split('/')[1]) : 1;
    return `<div class="s"><i style="background:${hex};opacity:${Math.max(alpha * 3, alpha > 0 ? 0.35 : 0)}"></i><b>${l}</b><small dir="ltr">${esc(hex)}</small></div>`; }).join('')}
    <div class="s"><i class="markbox" style="background:${g.hero}"><img src="${MARKS[a.mark]}"></i><b>نشان: ${MARK_FA[a.mark]}</b><small>روی کادر خوشامد</small></div></div>`;
}
const MARKS = {};
const MARK_FILE = { gold: 'logo-gold.svg', violet: 'logo-f-on-light.svg', 'violet (light edge)': 'logo-f-on-dark.svg', silver: 'marks/mark-silver.svg', white: 'marks/mark-white.svg', ink: 'marks/mark-ink.svg', bronze: 'marks/mark-bronze.svg' };
for (const [k, f] of Object.entries(MARK_FILE)) MARKS[k] = 'data:image/svg+xml;base64,' + fs.readFileSync(HOME + '/wt-theme-study/frontend/public/' + f).toString('base64');

function themePage(id, meta, study) {
  const a = A[id];
  const rows = METRICS.map(([k, l, need]) => `<tr><td>${l}</td><td>${n1(a.m[k])}</td><td>${n1(need)}</td><td>${ok(a.m[k] >= need)}</td></tr>`).join('');
  const crow = checks(a).map(([l, v, need, good]) => `<tr><td>${l}</td><td>${v}</td><td>${need}</td><td>${ok(good)}</td></tr>`).join('');
  const shots = ['dash', 'chat', 'deadl', 'fa'].map((s) => [s, img(`${id}-${s}`)]).filter(([, d]) => d);
  const cap = { dash: 'پیشخوان', chat: 'گفتگو با هشدار کلاهبرداری', deadl: 'صندوق ورودی: مهلت‌ها، گذشته‌ها به سرخ', fa: 'پیشخوان فارسی، راست‌به‌چپ' };
  return `<section class="page theme">
    <header><div><h2>${meta.fa}</h2><div class="sub">${ltr(meta.en)} · ${meta.kind}${study ? ' · <span class="tag">پیشنهاد تازه</span>' : ' · <span class="tag cur">تم فعلی</span>'}</div></div>
    <div class="score ${fails(a) ? 'b' : 'g'}">${fails(a) ? `${fa(fails(a))} مورد کم` : 'همهٔ سنجه‌ها درست'}</div></header>
    ${meta.note ? `<p class="note">${meta.note}</p>` : ''}
    <div class="grid"><div class="shots">${shots.map(([s, d]) => `<figure><img src="${d}"><figcaption>${cap[s]}</figcaption></figure>`).join('')}</div>
    <div class="side">${swatches(a, meta)}
      <table class="m"><tr><th>سنجه</th><th>اندازه</th><th>حد</th><th></th></tr>${rows}${crow}</table>
      <p class="pc"><b class="p">خوبی:</b> ${fill(meta.pro, a.m)}</p><p class="pc"><b class="c">ضعف:</b> ${fill(meta.con, a.m)}</p>
    </div></div></section>`;
}

// ---------- the title bar: the Windows frame is the system's own; the window icon is the gold mark in every theme ----------
const gold = [...new Set([...fs.readFileSync(HOME + '/wt-theme-study/frontend/public/logo-gold.svg', 'utf8').matchAll(/#[0-9a-f]{6}\b/gi)].map((m) => m[0].toLowerCase()))];
const tb = (bar) => ({ min: Math.min(...gold.map((c) => contrast(c, bar))), max: Math.max(...gold.map((c) => contrast(c, bar))) });
const tbLight = tb('#ffffff'); const tbDark = tb('#202020');

const cur = Object.keys(CURRENT); const stu = STUDY_THEMES.map((t) => t.id);
const all = [...cur, ...stu];
const metaOf = (id) => (CURRENT[id] ? { ...CURRENT[id] } : (() => { const t = STUDY_THEMES.find((x) => x.id === id); return { fa: t.nameFa, en: t.nameEn, kind: KIND_FA[t.kind] || t.kind, note: t.noteFa, ...STUDY_TEXT[id] }; })());
const RECO = ['midnight', 'daylight', 'paper', 'oled', 'ember', 'contrast-dark'];
const RECO_WHY = {
  midnight: 'پیش‌فرض تیره: جانشین «نیلی نیمه‌شب»، آشنا برای کاربران فعلی.',
  daylight: 'پیش‌فرض روشن: نشان بنفش بدون بنفش در دکمه‌ها و هاله.',
  paper: 'برای خواندن نامه‌ها؛ آرام‌ترین تم روشن.',
  oled: 'سیاه خالص با نشان نقره‌ای؛ جانشین «مشکی مطلق».',
  ember: 'تنها تم گرم تیره؛ جانشین «آتشفشان غروب» بدون طلایی‌زدگی.',
  'contrast-dark': 'تم دسترس‌پذیر برای کم‌بینایی.',
};

const tableRows = all.map((id) => { const a = A[id]; const m = metaOf(id); const f = fails(a); const ch = checks(a);
  return `<tr class="${CURRENT[id] ? 'cur' : 'new'}"><td><b>${m.fa}</b> <small>${ltr(m.en)}</small></td><td>${m.kind}</td><td>${MARK_FA[a.mark]}</td>
    <td>${n1(Math.min(a.m.text_card, a.m.text_page))}</td><td>${n1(Math.min(a.m.muted_card, a.m.muted_tertiary))}</td><td>${n1(a.m.button)}</td>
    <td>${n1(Math.min(a.m.mark_hero, a.m.mark_sidebar, a.m.mark_card))}</td><td>${ok(ch.slice(0, 3).every((c) => c[3]))}</td><td>${ok(ch[3][3])}</td><td>${ok(ch[4][3])}</td>
    <td>${f ? `<span class="bad">${fa(f)}</span>` : '<span class="ok">۰</span>'}</td><td>${RECO.includes(id) ? '<span class="ok">پیشنهاد</span>' : ''}</td></tr>`; }).join('');

const curProblems = cur.filter((id) => fails(A[id]) || tinted(A[id]));
const date = '۱۶ آذر ۱۴۰۵';
const html = `<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><title>رنگ‌بندی برنامه</title><style>
@font-face{font-family:V;src:url(data:font/woff2;base64,${FONT('vazirmatn-arabic-wght-normal.woff2')}) format("woff2");font-weight:100 900;unicode-range:U+0600-06FF,U+200C-200F,U+FB50-FDFF,U+FE70-FEFF,U+066B-066C,U+06F0-06F9;}
@font-face{font-family:V;src:url(data:font/woff2;base64,${FONT('vazirmatn-latin-wght-normal.woff2')}) format("woff2");font-weight:100 900;}
@page{size:A4 landscape;margin:9mm 10mm}
*{box-sizing:border-box}body{font-family:V,sans-serif;color:#1d2330;font-size:9.6pt;line-height:1.65;margin:0}
.page{page-break-after:always;break-after:page}
h1{font-size:24pt;margin:0 0 4mm}h2{font-size:17pt;margin:0}h3{font-size:12.5pt;margin:5mm 0 2mm}
.en{font-family:V,sans-serif;unicode-bidi:isolate}
.cover{display:flex;flex-direction:column;justify-content:center;height:185mm}
.cover .lead{font-size:12pt;max-width:220mm}
ul{margin:1mm 0;padding-inline-start:6mm}li{margin:.8mm 0}
.theme header{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:2px solid #e3e6ee;padding-bottom:2mm;margin-bottom:2mm}
.sub{color:#5b6270;font-size:9.5pt}.tag{background:#e8f1ff;color:#0b4f9c;border-radius:3mm;padding:0 2mm}.tag.cur{background:#f1efe9;color:#6b5a2e}
.score{border-radius:3mm;padding:1mm 3mm;font-weight:700}.score.g{background:#e6f6ea;color:#14632d}.score.b{background:#fdeaea;color:#9f1239}
.note{margin:0 0 2mm;color:#3a4150}
.grid{display:grid;grid-template-columns:1.85fr 1fr;gap:4mm;align-items:start}
.shots{display:grid;grid-template-columns:1fr 1fr;gap:2.5mm;align-content:start}
figure{margin:0}figure img{width:100%;display:block;border:1px solid #d9dde6;border-radius:1.5mm}
figcaption{font-size:8pt;color:#5b6270;text-align:center}
.sw{display:grid;grid-template-columns:repeat(7,1fr);gap:1.2mm;margin-bottom:2mm}
.s{display:flex;flex-direction:column;align-items:center;font-size:6.8pt;line-height:1.25;text-align:center}
.s i{width:100%;height:7mm;border-radius:1.2mm;border:1px solid #cfd4de;display:block;margin-bottom:.6mm}
.s small{color:#6b7280;font-size:6.3pt}
.s i.markbox{height:13mm;display:flex;align-items:center;justify-content:center;opacity:1!important}.markbox img{height:11mm}
.sw .s:last-child{grid-column:span 2}
table{border-collapse:collapse;width:100%}
.m td,.m th{border-bottom:1px solid #eceef3;padding:.25mm 1.2mm;font-size:7.6pt;text-align:start}.m th{color:#6b7280;font-weight:600}
.m td:nth-child(2),.m td:nth-child(3){white-space:nowrap}
.ok{color:#14632d;font-weight:700}.bad{color:#9f1239;font-weight:700}
.pc{margin:1.2mm 0;font-size:8.6pt}.p{color:#14632d}.c{color:#9f1239}
.cmp td,.cmp th{border:1px solid #e1e4ea;padding:.35mm 1.3mm;font-size:7.4pt;line-height:1.45;text-align:center;white-space:nowrap}.cmp small{color:#6b7280}.cmp th{background:#f4f6fa}
.cmp td:first-child,.cmp td:nth-child(2){text-align:start}.cmp tr.new td{background:#fbfdff}.cmp tr.cur td{background:#fffdf8}
.box{border:1px solid #dfe3ea;border-radius:2mm;padding:3mm 4mm;margin:2mm 0}
.reco{display:grid;grid-template-columns:repeat(3,1fr);gap:3mm}.reco figure img{border-radius:1mm}
.reco .r{border:1px solid #dfe3ea;border-radius:2mm;padding:2mm}
.q li{margin:2.2mm 0;font-size:11pt}.q b{display:inline-block;width:7mm}
.two{display:grid;grid-template-columns:1fr 1fr;gap:5mm}
</style></head><body>

<section class="page cover">
  <div style="font-size:11pt;color:#5b6270">گزارش برای مدیر برنامه · ${date}</div>
  <h1>رنگ‌بندی برنامه: بررسی تم‌ها و پیشنهاد برای نسخهٔ بعد</h1>
  <p class="lead">در این گزارش همهٔ ${fa(cur.length)} تم فعلی برنامه سنجیده شده‌اند و ${fa(stu.length)} تم تازه پیشنهاد شده است. از هر تم تصویر واقعی برنامه آمده است: پیشخوان، گفتگو با هشدار کلاهبرداری، صندوق ورودی با مهلت‌های گذشته و پیشخوان فارسی. همهٔ نامه‌ها و نام‌ها ساختگی‌اند. هیچ چیزی در برنامهٔ اصلی تغییر نکرده است؛ تم‌های تازه فقط روی یک شاخهٔ آزمایشی هستند تا شما انتخاب کنید.</p>
  <p class="lead">در پایان یک پرسش چندگزینه‌ای است: کدام تم‌ها در فهرست تم‌های برنامه بمانند.</p>
</section>

<section class="page">
  <h2>خلاصه: امروز چه چیزی درست نیست</h2>
  <div class="two"><div>
  <h3>۱. رنگ نشان با رنگ زمینه و هاله یکی است</h3>
  <ul>
    <li>«آتشفشان غروب»: نشان طلایی روی زمینهٔ قهوه‌ای‌طلایی، با هالهٔ طلایی، دکمهٔ طلایی و حتی متن کم‌رنگ زرد. فاصلهٔ رنگ نشان و هاله فقط ${fa(Math.round(A.amber.hues.mark_vs_glow))} درجه است.</li>
    <li>«شب پرستاره»: نشان طلایی، دکمهٔ طلایی و هالهٔ طلایی (فاصلهٔ ${fa(Math.round(A.stars.hues.mark_vs_glow))} درجه).</li>
    <li>«روز ساده»: نشان بنفش روی هالهٔ بنفش و کنار دکمهٔ بنفش؛ همان مشکل نسخهٔ پیشین که نشان بنفش روی بنفش نشسته بود.</li>
    <li>ده تم از سیزده تم نشان طلایی دارند و سه تم روشن نشان بنفش؛ هیچ تمی نشان نقره‌ای، سفید یا جوهری ندارد.</li>
  </ul>
  <h3>۲. رنگ‌های تأکید زیاد</h3>
  <ul>
    <li>در ${fa(31)} پرونده از اجزای برنامه ${fa(136)} جا بنفش ثابت نوشته شده است، مثلاً کارت «استودیوی هوش مصنوعی» در نوار کناری. این‌ها در تم سبز، آبی و نارنجی هم بنفش می‌مانند.</li>
    <li>در «یخبندان قطبی»، «زمرد ماتریکس»، «آتشفشان غروب»، «رز سایبرپانک» و «کد ماتریکس» متن دوم و متن کم‌رنگ هم رنگی‌اند؛ پس همه‌چیز به رنگ تأکید درمی‌آید.</li>
    <li>«شیشهٔ مایع» و «دشت گل» در شیب دکمه سه رنگ دارند.</li>
    <li>نشانهٔ سبز «متصل» بالای صفحه و برچسب‌های «مهلت» در همهٔ تم‌ها رنگ ثابت دارند و از تم پیروی نمی‌کنند.</li>
    <li>هالهٔ پشت نشان در بیشتر تم‌ها پررنگ است (تا ${fa(Math.round(Math.max(...cur.map((id) => A[id].hues.glow.alpha)) * 100))} درصد). پیشنهاد: حداکثر ۱۶ درصد.</li>
  </ul></div><div>
  <h3>۳. خوانایی (حد: ۴٫۵ برای متن، ۳ برای نشان و اجزا)</h3>
  <ul>
    <li>«گفتگوی خط‌خطی»: نوشتهٔ سفید روی دکمهٔ اصلی ${n1(A.doodle.m.button)}؛ «دشت گل»: ${n1(A.flowers.m.button)}.</li>
    <li>کهربایی هشدار روی کارت سفید در «روز ساده»، «گفتگوی خط‌خطی» و «دشت گل» فقط ${n1(A.light.m.warning_card)} است.</li>
    <li>متن اصلی و متن کم‌رنگ در همهٔ تم‌ها درست است (کارهای پیشین). نشان در همهٔ تم‌ها از نظر عدد دست‌کم ۳ دارد؛ مشکل نشان، هم‌رنگی است نه تاریکی.</li>
    <li>کهربایی هشدار در تم‌های روشن همان کهربایی روشن تم‌های تیره است، پس روی سفید کم‌رنگ است. اگر فقط تیره‌اش کنیم، به سرخ نزدیک می‌شود و برای کوررنگی سرخ و سبز از سرخ جدا نمی‌ماند. در تم‌های تازه سرخ زرشکی و کهربایی تیره با روشنایی متفاوت آمده‌اند.</li>
  </ul>
  <h3>۴. نوار عنوان پنجره</h3>
  <ul>
    <li>نوار عنوان، نوار خود ویندوز است و نماد پنجره در همهٔ تم‌ها طلایی است. روی نوار عنوان روشن ویندوز، بخش‌های روشن طلایی تقریباً دیده نمی‌شوند (${n1(tbLight.min)}) و فقط لبهٔ تیرهٔ نوار نشان دیده می‌شود (${n1(tbLight.max)}). روی نوار تیره بهتر است (${n1(tbDark.min)} تا ${n1(tbDark.max)}).</li>
    <li>رنگ پس‌زمینهٔ پنجره هنگام باز شدن همیشه تیره است؛ در تم‌های روشن یک لحظه صفحهٔ تیره دیده می‌شود.</li>
  </ul>
  <h3>۵. ساختار</h3>
  <ul>
    <li>اینکه تمی روشن است در هفت پرونده با نام سه تم روشن نوشته شده است؛ هر تم روشن تازه باید در همهٔ آن‌ها اضافه شود. روی شاخهٔ آزمایشی یک نشانهٔ «روشن یا تیره» برای هر تم گذاشته شد که این کار را ساده می‌کند.</li>
  </ul></div></div>
</section>

<section class="page">
  <h2>قاعده‌های تم‌های تازه</h2>
  <div class="two"><div>
  <ul>
    <li>هر تم یک رنگ‌نامهٔ روشن دارد: سه لایهٔ زمینه، کارت، متن، متن کم‌رنگ، رنگ تأکید، رنگ نشان، سبز «انجام شد»، کهربایی، سرخ و حلقهٔ تمرکز.</li>
    <li>نشان همیشه با زمینه تضاد دارد و هیچ‌وقت هم‌رنگ زمینه یا هاله نیست: دست‌کم ۶۰ درجه فاصلهٔ رنگ با هاله و ۴۰ درجه با رنگ تأکید، یا نشانی بی‌رنگ (نقره‌ای، سفید، جوهری).</li>
    <li>نشان در هفت رنگ ساخته شد: طلایی، بنفش (با لبهٔ تیره برای زمینهٔ روشن)، بنفش با لبهٔ روشن (برای زمینهٔ تیره)، نقره‌ای، سفید، جوهری و مفرغی. همه از همان نقشهٔ نشان رنگ گرفته‌اند.</li>
    <li>هالهٔ کادر خوشامد کم‌رنگ است (حداکثر ۱۶ درصد) و رنگی دیگر از نشان دارد.</li>
    <li>همهٔ متن‌ها دست‌کم ۴٫۵ و نشان، حلقهٔ تمرکز و کهربایی هشدار دست‌کم ۳.</li>
  </ul></div><div><ul>
    <li>سرخ و کهربایی هشدار در روشنایی با هم فرق دارند تا برای کوررنگی سرخ و سبز هم جدا بمانند. در تم‌های روشن: سرخ زرشکی و کهربایی تیره.</li>
    <li>جزئیات: رنگ انتخاب متن، نوار پیمایش، سایه‌ها، مرزها، حالت روی‌رفتن و فشردن، و حلقهٔ تمرکز ضخیم‌تر در تم‌های پرتضاد.</li>
    <li>کارت «استودیوی هوش مصنوعی» در تم‌های تازه رنگ تأکید همان تم را می‌گیرد، نه بنفش ثابت.</li>
    <li>این قاعده‌ها با آزمون خودکار روی شاخهٔ آزمایشی بررسی می‌شوند؛ همهٔ آزمون‌های برنامه سبز هستند.</li>
    <li>تصویرها با برنامهٔ واقعی در اندازهٔ ۱۴۴۰ در ۹۰۰ گرفته شده‌اند؛ خط لاتین در تصویرها با خط ویندوز کمی فرق دارد.</li>
  </ul></div></div>
</section>

<section class="page"><h2>تم‌های تازه</h2><p>دوازده تم: تیره و روشن، گرم و سرد و خنثی، یک تم کاغذی برای نامه‌ها، دو تم پرتضاد، و نسخهٔ صیقل‌خوردهٔ بهترین تم‌های امروز. هر صفحه نام، رنگ‌نامه، چهار تصویر، سنجه‌ها و خوبی و ضعف را نشان می‌دهد.</p>
<table class="cmp"><tr><th>نام</th><th>نوع</th><th>نشان</th><th>جانشین</th></tr>
${STUDY_THEMES.map((t) => `<tr><td><b>${t.nameFa}</b> ${ltr(t.nameEn)}</td><td>${KIND_FA[t.kind]}</td><td>${MARK_FA[A[t.id].mark]}</td><td>${t.replaces ? CURRENT[t.replaces].fa : 'تازه'}</td></tr>`).join('')}
</table></section>
${stu.map((id) => themePage(id, metaOf(id), true)).join('\n')}

<section class="page"><h2>تم‌های فعلی برای مقایسه</h2><p>همان سنجه‌ها برای سیزده تم فعلی. تصویرها با همان داده‌های ساختگی گرفته شده‌اند.</p></section>
${cur.map((id) => themePage(id, metaOf(id), false)).join('\n')}

${[stu.slice(0, 6), stu.slice(6)].map((ids, i) => `<section class="page"><h2>تنظیمات، بخش ظاهر${i ? ' (ادامه)' : ''}</h2><p>فهرست تم‌ها در تنظیمات، در هر تم تازه، با همان تم انتخاب‌شده.</p>
<div class="reco">${ids.map((id) => `<div class="r"><b>${metaOf(id).fa}</b> ${ltr(metaOf(id).en)}<figure><img src="${img(`${id}-settings`)}"></figure></div>`).join('')}</div></section>`).join('')}

<section class="page"><h2>جدول مقایسه</h2>
<p>اعداد کمترین تضاد هستند. «رنگ‌ها جدا» یعنی نشان با هاله، رنگ تأکید و زمینه هم‌رنگ نیست. «کوررنگی» یعنی سرخ و کهربایی هشدار در شبیه‌سازی کوری رنگ سرخ و کوری رنگ سبز جدا می‌مانند.</p>
<table class="cmp"><tr><th>نام</th><th>نوع</th><th>نشان</th><th>متن</th><th>متن کم‌رنگ</th><th>دکمه</th><th>نشان (کمترین)</th><th>رنگ‌ها جدا</th><th>هالهٔ کم‌رنگ</th><th>کوررنگی</th><th>موارد کم</th><th></th></tr>${tableRows}</table>
</section>

<section class="page"><h2>پیشنهاد من: فهرست شش‌تایی</h2>
<p>پیشنهاد می‌کنم فهرست تم‌ها کوتاه‌تر شود: شش تم که هر کدام کاری روشن دارند. تم پیش‌فرض تیره «نیمه‌شب» و تم پیش‌فرض روشن «روز روشن». تم‌های فعلی کنار می‌روند و هر کاربری که یکی از آن‌ها را انتخاب کرده است، خودکار به نزدیک‌ترین تم تازه می‌رود (مثلاً «آتشفشان غروب» به «اخگر»، «یخبندان قطبی» به «نیمه‌شب» یا «آبدره»).</p>
<div class="reco">${RECO.map((id) => `<div class="r"><b>${metaOf(id).fa}</b> ${ltr(metaOf(id).en)}${id === 'midnight' ? ' · <span class="ok">پیش‌فرض تیره</span>' : id === 'daylight' ? ' · <span class="ok">پیش‌فرض روشن</span>' : ''}<figure><img src="${img(`${id}-dash`)}"></figure><div style="font-size:8.5pt">${RECO_WHY[id]}</div></div>`).join('')}</div>
<p>گزینه‌های خوب دیگر: «خط‌خطی» برای کسانی که نقش پس‌زمینه را دوست دارند، و «آبدره» به‌عنوان تم تیرهٔ سرد. «پرتضاد روشن» را هم می‌شود در بخش دسترس‌پذیری تنظیمات گذاشت، نه در فهرست اصلی.</p>
</section>

<section class="page"><h2>پرسش از شما</h2>
<p style="font-size:11pt">کدام تم‌ها در فهرست تم‌های نسخهٔ بعد باشند؟ یک گزینه را انتخاب کنید:</p>
<ol class="q" style="list-style:none;padding:0">
  <li><b>الف)</b> فهرست شش‌تایی پیشنهادی: نیمه‌شب (پیش‌فرض تیره)، روز روشن (پیش‌فرض روشن)، کاغذ، سیاه مطلق، اخگر، پرتضاد تیره.</li>
  <li><b>ب)</b> همان شش تم، به‌اضافهٔ «خط‌خطی» و «آبدره» (هشت تم).</li>
  <li><b>ج)</b> همهٔ دوازده تم تازه، و حذف همهٔ تم‌های فعلی.</li>
  <li><b>د)</b> فهرست دیگری: نام تم‌ها را بنویسید (از تم‌های تازه یا فعلی).</li>
</ol>
<div class="box">پس از پاسخ شما، تم‌های انتخاب‌شده با ترجمهٔ نام‌ها در همهٔ زبان‌های برنامه، تبدیل خودکار تم‌های قدیمی و آزمون‌ها در یک درخواست ادغام آماده می‌شوند. تا آن زمان هیچ چیزی در برنامهٔ اصلی تغییر نمی‌کند.</div>
</section>
</body></html>`;

fs.writeFileSync(OUT + '.html', html);
const b = await chromium.launch({ executablePath: HOME + '/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
const p = await b.newPage();
await p.goto('file://' + OUT + '.html', { waitUntil: 'load' });
await p.waitForTimeout(1000);
await p.pdf({ path: OUT + '.pdf', format: 'A4', landscape: true, printBackground: true, preferCSSPageSize: true });
await b.close();
console.log('html', (fs.statSync(OUT + '.html').size / 1e6).toFixed(1), 'MB; pdf', (fs.statSync(OUT + '.pdf').size / 1e6).toFixed(1), 'MB');
