// Web tasks on an Indonesian page: the words on a button that mean "this cannot simply be undone"
// (webtask-risky/id.json), so the user decides before StarkLLM clicks it. The words are read by webtask-sitewords.js,
// like hi.json. Indonesian is written in Latin letters, so its words must not ask on a page in another language.
const test = require('node:test');
const assert = require('node:assert/strict');
const { isRisky } = require('../webtask-core');
const words = require('../webtask-risky/id.json');

test('buying, paying, booking, sending, deleting and signing up in Indonesian ask the user', () => {
  assert.ok(words.length >= 40);
  assert.equal(new Set(words).size, words.length, 'a word stands twice');
  for (const label of words) assert.ok(isRisky(label), label);
  // inside a longer label, with a price, in capitals
  for (const label of ['Beli Sekarang', 'Beli Rp 99.000', 'BAYAR', 'Lanjut ke Pembayaran', 'Pesan Sekarang', 'Buat Pesanan', 'Pesan tiket kereta', 'Kirim', 'KIRIM', 'Kirimkan', 'Kirim pesan', 'Kirim uang', 'Hapus akun saya', 'Konfirmasi Pembayaran', 'Daftar Sekarang', 'Buat akun baru', 'Transfer sekarang', 'Checkout', 'Tarik saldo', 'Berlangganan']) assert.ok(isRisky(label), label);
});

test('"Daftar" and "Pesan" ask as a whole label; as "list" and "message" inside a longer one they do not', () => {
  for (const label of ['Daftar', 'DAFTAR', 'Pesan', ' Daftar \u2192']) assert.ok(isRisky(label), label);
  for (const label of ['Daftar harga', 'Daftar isi', 'Daftar produk', 'Pesan masuk', 'Pesan baru', 'Riwayat pesanan', 'Pesanan saya']) assert.ok(!isRisky(label), label);
});

test('looking, searching and moving on an Indonesian page do not ask', () => {
  for (const label of ['Cari', 'Lihat semua', 'Selanjutnya', 'Kembali', 'Beranda', 'Menu', 'Lihat harga', 'Tersedia', 'Ganti bahasa', 'Hubungi kami', 'Bantuan', 'Masuk', 'Keranjang', 'Tentang kami', 'Syarat dan ketentuan']) assert.ok(!isRisky(label), label);
});

test('the Indonesian words do not ask on pages in other languages', () => {
  // Turkish: "K\u0131r\u0131m" (Crimea) is "kirim" once its letters are folded
  for (const label of ['K\u0131r\u0131m', 'K\u0131r\u0131m haberleri', 'Mehr erfahren', 'Weiter', 'Ver m\u00e1s', 'Suivant', 'Avanti', 'Devam', 'Learn more', 'Next page', 'Price list', 'Mensagens', 'Lista de pre\u00e7os']) assert.ok(!isRisky(label), label);
});
