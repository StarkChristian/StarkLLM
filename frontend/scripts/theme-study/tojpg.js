'use strict';
// tojpg.js <pngdir> <jpgdir> [width] [quality]: PNG screenshots -> smaller JPG (Chromium canvas; no image tools on this server)
const fs = require('fs'); const path = require('path');
const { chromium } = require('/home/modir/nightbuild/tour/tools/node_modules/playwright');
const [src, dst, W = '1200', Q = '0.8'] = process.argv.slice(2);
fs.mkdirSync(dst, { recursive: true });
(async () => {
  const b = await chromium.launch({ executablePath: process.env.HOME + '/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  const p = await b.newPage();
  let total = 0;
  for (const f of fs.readdirSync(src).filter((x) => x.endsWith('.png')).sort()) {
    const out = path.join(dst, f.replace(/\.png$/, '.jpg'));
    const data = 'data:image/png;base64,' + fs.readFileSync(path.join(src, f)).toString('base64');
    const jpg = await p.evaluate(async ({ data, W, Q }) => {
      const img = new Image(); img.src = data; await img.decode();
      const c = document.createElement('canvas'); c.width = W; c.height = Math.round(img.height * W / img.width);
      const x = c.getContext('2d'); x.imageSmoothingQuality = 'high'; x.drawImage(img, 0, 0, c.width, c.height);
      return c.toDataURL('image/jpeg', Q).split(',')[1];
    }, { data, W: Number(W), Q: Number(Q) });
    fs.writeFileSync(out, Buffer.from(jpg, 'base64')); total += fs.statSync(out).size;
  }
  console.log('jpg total', (total / 1e6).toFixed(1), 'MB');
  await b.close();
})();
