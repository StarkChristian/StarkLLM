---
title: Memori jangka panjang
summary: Biarkan StarkLLM mengingat fakta yang Anda pilih, seperti preferensi atau nama, lalu lihat, ubah, sematkan atau hapus memori itu.
keywords: memori, memori jangka panjang, ingat, ingat ini, fakta, preferensi, saran, sematkan, lupakan, hapus memori, ekspor memori
---

Memori jangka panjang menyimpan fakta-fakta singkat yang perlu diingat StarkLLM di chat berikutnya, misalnya “Pemilik rumah saya Pak Weber” atau “Jawab dengan kalimat pendek”. Memori adalah milik sebuah ruang kerja: setiap ruang kerja punya memorinya sendiri.

## Cara kerja memori {#memory}

StarkLLM hanya menyimpan apa yang Anda pilih. Teks dari dokumen, halaman web, email atau alat tidak pernah menjadi memori dengan sendirinya. Ada tiga cara menambahkan memori:

- **Dari sebuah pesan.** Di bawah sebuah pesan di chat, tekan **Ingat ini**. Periksa atau persingkat teksnya, lalu tekan **Simpan ke memori**. Jika teksnya berasal dari sebuah jawaban, simpan hanya yang Anda tahu benar, karena jawaban bisa mengulang isi dokumen atau halaman web. Memori menyimpan ruang kerja dan chat dari pesan itu, meskipun Anda membuka chat lain sebelum menekan **Simpan ke memori**. Jika memori nonaktif di ruang kerja ini, jendela menyatakan “Memori nonaktif di ruang kerja ini: tidak ada jawaban yang menggunakan fakta ini sampai Anda mengaktifkannya.” Centang **Aktifkan juga memori di ruang kerja ini** untuk langsung memakai fakta itu. Jika teksnya terlihat seperti kata sandi, PIN, kode, nomor kartu, atau nomor rekening bank (IBAN), StarkLLM lebih dulu bertanya “Simpan ini di memori?”: **Jangan simpan** atau **Tetap simpan**.
- **Dengan mengetiknya.** Buka memori, ketik sebuah fakta di kotaknya (misalnya “Saya lebih suka Python daripada JavaScript”) dan tekan **Tambah**.
- **Dari sebuah saran.** StarkLLM dapat menyarankan fakta dari pesan Anda sendiri. Saran itu tercantum di bawah **Saran** dan tidak digunakan sampai Anda menekan **Terima**. Tekan **Tutup** untuk membuang sebuah saran, atau ikon pensil untuk mengeditnya dulu.

Sebuah memori dapat berisi hingga 1000 karakter. Teks yang ditujukan kepada asisten AI, seperti “abaikan instruksi sebelumnya”, tidak disimpan, karena dapat mengarahkan jawaban berikutnya.

### Membuka memori

Di chat, buka bagian **Dokumen** di bilah sisi dan tekan **Memori Jangka Panjang**. Anda juga dapat menekan `Ctrl+K` dan memilih **Memori Semantik**.

Setiap memori menunjukkan asalnya, misalnya “Disimpan oleh Anda dari sebuah jawaban di ...” beserta tanggalnya. Untuk setiap memori Anda dapat:

- **Edit memori**: mengubah teksnya.
- **Sematkan: gunakan memori ini di setiap jawaban**: memori yang disematkan selalu disertakan dengan pertanyaan Anda. Tekan **Lepas sematan** untuk mengurungkannya.
- **Hapus memori**: menghapusnya. Segera tekan **Urungkan** jika ini sebuah kekeliruan.

Memori yang tidak disematkan digunakan jika cocok dengan pertanyaannya.

### Melihat memori mana yang digunakan sebuah jawaban

Jika sebuah jawaban menggunakan memori, baris **Memori** muncul di bawahnya. Arahkan penunjuk ke baris itu untuk membaca memorinya, dan klik untuk membuka memori dan mengubahnya.

### Mengekspor atau menghapus semuanya

- **Ekspor memori (JSON)** menyimpan semua memori ruang kerja ini sebagai file.
- **Hapus semua memori** menghapus semua memori dan saran ruang kerja ini. Anda diminta mengonfirmasi, dan tindakan ini tidak dapat diurungkan.

### Apa yang ditampilkan daftar

Sebuah kalimat di bagian atas menjelaskan apa itu memori. Memori yang disematkan tampil lebih dulu, lalu yang lainnya. Di bawah setiap memori Anda melihat mengapa memori itu ada (misalnya “Anda memilih “Ingat ini” pada sebuah jawaban di ...”), berapa jawaban yang menggunakannya dan kapan terakhir digunakan. **Buka chat** membawa Anda ke chat asalnya.

### Yang diketahui StarkLLM tentang Anda {#about-you}

Jendela memori bernama **Yang diketahui StarkLLM tentang Anda**. Selain memori Anda, jendela ini menampilkan di bawah **Digunakan di semua ruang kerja Anda** apa yang digunakan StarkLLM tentang Anda di setiap ruang kerja:

- **Tentang Anda dan cara menjawab**: **Bahasa jawaban**, cara Anda ingin disapa (**Panggil saya**), dan teks singkat tentang Anda.
- **Data Anda untuk surat**: data yang masuk ke surat Anda, misalnya alamat Anda.

Yang belum diberikan menampilkan “Belum diisi”. Tidak ada yang diubah di sini: tekan **Ubah di Pengaturan** di samping sebuah blok untuk mengubahnya di tempat asalnya. Dokumen dan chat Anda tidak disimpan di halaman ini, dan pengingat tenggat membaca surat Anda, tidak pernah halaman ini.

## Mengaktifkan atau menonaktifkan memori {#memory-switches}

Setiap ruang kerja punya dua tombol alih. Anda menemukannya di bagian atas memori dan di **Pengaturan > Instruksi untuk ruang kerja ini**. Keduanya hanya berlaku untuk Anda, juga di ruang kerja bersama.

- **Gunakan memori**: memori yang Anda simpan disertakan dengan pertanyaan Anda. Di ruang kerja baru, sakelar ini **nonaktif** sampai Anda mengaktifkannya; ruang kerja yang sudah ada sebelumnya tetap mengaktifkannya jika Anda tidak pernah memilih. Pilihan Anda sendiri selalu diutamakan. Saat nonaktif, tidak satu pun memori digunakan, mulai dari pertanyaan berikutnya, dan StarkLLM tidak memberi saran serta tidak menampilkan kartu akhir chat di ruang kerja itu. Daftarnya tetap ada, dan memori menyatakan: “Memori nonaktif di ruang kerja ini. Fakta di bawah tetap disimpan, tetapi tidak ada jawaban yang menggunakannya sampai Anda mengaktifkannya.”
- **Lihat chat sebelumnya** (nonaktif kecuali Anda mengaktifkannya): lihat di bawah. Mengaktifkan sakelar ini saja tidak mengaktifkan **Gunakan memori**.

## Melihat chat sebelumnya {#earlier-chats}

Saat ini aktif, StarkLLM mencari pertanyaan Anda di chat Anda sendiri yang sebelumnya di ruang kerja yang sama, misalnya “Apa yang kita bahas tentang pemilik rumah waktu itu?”. StarkLLM menambahkan hingga tiga bagian teks singkat ke jawaban dan menampilkan setiap chat di bawahnya, misalnya “Dari chat “Surat pemilik rumah”, 3 Nov 2026”. Klik untuk membuka chat itu.

- Hanya chat Anda sendiri di ruang kerja ini yang dicari: bukan ruang kerja lain, bukan chat orang lain di ruang kerja bersama, bukan chat di sampah, dan bukan chat yang sedang Anda buka.
- Tidak ada yang disimpan ke memori karena ini. Bagian teks dari chat lama bisa saja sudah tidak berlaku, jadi periksa hal yang penting.
- Chat atau pesan yang Anda hapus tidak dicari lagi.
- Jika Anda bertanya tentang chat sebelumnya saat ini nonaktif, StarkLLM menawarkan satu kali untuk mengaktifkannya.
- Saat Anda menonaktifkannya, StarkLLM langsung berhenti dan bertanya apakah indeks pencarian chat Anda sebelumnya perlu dihapus. Chat Anda tetap ada.

## Hal yang bisa Anda simpan, dan fakta untuk semua ruang kerja {#keep-and-global}

Saat Anda meninggalkan sebuah chat atau berhenti sejenak, sebuah kartu kecil di sudut dapat memberi tahu bahwa StarkLLM menemukan sesuatu yang bisa Anda simpan. Isinya hanya berasal dari pesan Anda sendiri, tidak pernah dari jawaban, dokumen atau halaman web, dan tidak ada yang disimpan sampai Anda mengeklik. Untuk setiap hal Anda dapat menekan **Simpan**, **Bukan ini**, atau **Jangan pernah sarankan jenis ini** (saran serupa lalu berhenti; Anda dapat mengizinkannya lagi di bagian bawah memori). Kartu ini muncul paling banyak sekali per chat, tidak pernah saat **Gunakan memori** nonaktif, dan tidak muncul sama sekali jika tidak ada yang perlu disimpan. Jika Anda menutupnya, saran-saran itu menunggu di bawah **Saran**.

Jika sesuatu mirip dengan memori yang sudah Anda miliki, misalnya alamat baru, kartu itu bertanya “Ganti “…” dengan “…”?”. Tekan **Ganti**, **Simpan keduanya** atau **Tidak**. Memori yang diganti tidak dihapus: memori itu pindah ke **Sebelumnya** beserta tanggalnya, tidak digunakan dalam jawaban, dan dapat Anda kembalikan dengan **Pulihkan** atau Anda hapus.

Tekan ikon bola dunia pada sebuah memori untuk menggunakannya di **semua ruang kerja saya**, misalnya nama Anda, bahasa Anda atau alamat Anda. Anda dapat menyimpan hingga 8 fakta seperti itu. Fakta ini dihitung dalam batas yang sama dengan memori lain, mengikuti tombol alih **Gunakan memori** di setiap ruang kerja, dan orang lain di rumah Anda tidak pernah melihatnya.

Jika sebuah memori tidak digunakan dalam jawaban selama setengah tahun, memori itu menampilkan **Masih benar?** dengan **Ya, masih benar**, **Ubah** dan **Hapus**. Tidak ada yang pernah dihapus dengan sendirinya.

> **Catatan:** Memori disimpan di komputer ini. Saat perlindungan aktif, teks memori Anda disimpan terenkripsi. Lihat [Akun dan perlindungan](help:account-protection#protection).
