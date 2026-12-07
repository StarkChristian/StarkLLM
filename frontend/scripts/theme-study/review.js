'use strict';
// review.js <html> <outdir> <i,j,...>: pictures of single report pages (print media) to check the layout
const { chromium } = require('/home/modir/nightbuild/tour/tools/node_modules/playwright');
const [html, outdir, which] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch({ executablePath: process.env.HOME + '/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  const p = await b.newPage({ viewport: { width: 1047, height: 740 } });
  await p.emulateMedia({ media: 'print' });
  await p.goto('file://' + html, { waitUntil: 'load' });
  const secs = await p.$$('section.page');
  console.log('pages', secs.length);
  for (const i of which.split(',').map(Number)) {
    if (!secs[i]) continue;
    await secs[i].screenshot({ path: `${outdir}/page-${i}.png` });
    const h = await secs[i].evaluate((e) => e.getBoundingClientRect().height);
    console.log(i, 'height', Math.round(h));
  }
  await b.close();
})();
