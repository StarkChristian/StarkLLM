// The change alert of a scheduled web task (schedule-values.js) with answers from Indonesia: rupiah in its signs and
// names (Rp, Rp., IDR, rupiah), with or without a space before the number, and the status words of Indonesian pages
// (schedule-words/id.json). Without them a new price next to a date or a status word was not noticed.
const test = require('node:test');
const assert = require('node:assert/strict');
const s = require('../schedule-core');
const { valuesOf } = require('../schedule-values');

const keys = (answer) => valuesOf(answer).values.map((v) => v.key);
const all = (answer) => { const v = valuesOf(answer); return [...v.values, ...v.numbers].map((x) => x.key); };

test('rupiah is one currency however it is written', () => {
  assert.deepEqual(keys('Harganya Rp 1.500.000.'), ['money:IDR:1500000']);
  for (const other of ['Masih Rp1.500.000', 'Rp1.500.000,00', 'Rp. 1.500.000', 'IDR 1.500.000', '1.500.000 rupiah', 'Rp1.500.000,-', 'RP 1.500.000', 'IDR 1,500,000']) assert.equal(s.changed('Harganya Rp 1.500.000.', other), false, other);
  assert.deepEqual(s.changeOf('Tiket Rp 250.000', 'Tiket sekarang Rp 275.000'), { before: ['Rp 250.000'], after: ['Rp 275.000'] });
  assert.deepEqual(keys('Rp99.000 atau Rp 15.500,50'), ['money:IDR:99000', 'money:IDR:15500.5']);
  // a date in the answer: the new price is still noticed
  assert.equal(s.changed('Pada 14/12/2026 harganya Rp 499.000', 'Pada 14/12/2026 harganya Rp 599.000'), true);
  assert.deepEqual(keys('50 USD atau Rp 800.000'), ['money:USD:50', 'money:IDR:800000']);
});

test('the status words of Indonesian pages are values', () => {
  assert.equal(s.changed('Buku tersedia', 'Buku tidak tersedia'), true);
  assert.equal(s.changed('Buku tersedia', 'The book is available.'), false);
  assert.equal(s.changed('Tiket terjual habis', 'Tickets are sold out'), false);
  assert.deepEqual(s.changeOf('Ponsel ini tersedia', 'Ponsel ini stok habis'), { before: ['tersedia'], after: ['stok habis'] });
  assert.equal(s.changed('Kereta tepat waktu', 'Status kereta: tepat waktu'), false);
  assert.deepEqual(keys('Penerbangan dibatalkan'), ['status:cancelled']);
  assert.deepEqual(keys('Kereta terlambat 20 menit'), ['status:delayed']);
  assert.deepEqual(keys('Jadwal ditunda'), ['status:delayed']);
  assert.deepEqual(keys('Barang belum tersedia dan toko tutup'), ['status:unavailable', 'status:closed']);
  assert.deepEqual(keys('Habis'), ['status:soldout']);
  // whole words only
  assert.deepEqual(keys('menghabiskan, menutup, pembatalan'), []);
});

test('answers in the other languages read as before', () => {
  assert.deepEqual(all('The RP2040 costs 5'), ['number:2040', 'number:5']);
  assert.deepEqual(all('erp 500, harp 3 and corp 7'), ['number:500', 'number:3', 'number:7']);
  assert.deepEqual(all('Rs. 499 and 499 rupees'), ['money:INR:499', 'money:INR:499']);
  assert.deepEqual(all('1,234 EUR and 71,50 EUR'), ['money:EUR:1234', 'money:EUR:71.5']);
  assert.deepEqual(all("CHF 1'234.50, 12,5 % und 1 234,56 \u20ac"), ['percent:12.5', 'money:CHF:1234.5', 'money:EUR:1234.56']);
  assert.deepEqual(keys('ausverkauft, agotado, t\u00fckendi'), ['status:soldout', 'status:soldout', 'status:soldout']);
  // the Indian grouping is still read only with rupees or Hindi script, not with rupiah
  assert.deepEqual(all('Rp 1,20,300'), ['money:IDR:1.2']);
});
