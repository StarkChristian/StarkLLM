---
title: Surat, hasil pindai, dan email
summary: Baca foto dan hasil pindai dalam bahasa Anda, impor surat dari folder pemindai atau dari email, dan isi data Anda untuk surat balasan.
keywords: OCR, pindai, scan, pemindai, scanner, foto, gambar, pengenalan teks, bahasa baca, folder yang dipantau, folder pemindai, email, IMAP, Gmail, kata sandi aplikasi, lampiran, surat, surat balasan, alamat, pengirim
---

StarkLLM dapat membaca surat yang Anda foto atau pindai, dan dapat mengumpulkan surat baru dengan sendirinya dari sebuah folder atau dari email. Semua halaman ini ada di **Pengaturan** > **Dokumen dan surat**.

## Membaca foto dan hasil pindai {#ocr}

Buka **Membaca foto dan hasil pindai**. StarkLLM membaca foto dan hasil pindai di komputer ini. Sepuluh bahasa sudah disertakan dalam program: Inggris, Mandarin, Spanyol, Arab, Prancis, Jerman, Jepang, Turki, Persia dan Italia. Sebelum Anda memilih, bahasa Inggris, Jerman dan bahasa aplikasi sudah dicentang.

1. Centang bahasa surat-surat Anda, paling banyak empat sekaligus. Lebih banyak bahasa membuat pembacaan lebih lambat dan kurang pasti.
2. Jika suatu bahasa belum terinstal, pilih dulu **Unduh** di sampingnya. Hanya unduhan ini yang menggunakan internet, dan tidak ada apa pun tentang Anda atau dokumen Anda yang dikirim.
3. Pilih **Simpan bahasa**.

Dokumen yang sudah dibaca baru dibaca lagi setelah **Indeks Ulang**. Jika sebuah surat tampaknya ditulis dalam bahasa yang belum diaktifkan, dokumen itu menampilkan tombol seperti **Aktifkan bahasa Spanyol** atau **Unduh bahasa Polandia**.

Foto yang tajam, lurus dan cukup cahaya dibaca paling baik. Surat berbahasa Arab dan Persia dibaca kurang andal dibandingkan surat berbahasa Inggris dan Jerman: mohon bandingkan nama, jumlah dan tanggal dengan suratnya.

Jika teksnya tidak dapat dikenali, sebuah model AI membaca gambarnya, dan StarkLLM tidak mengambil tanggal, jumlah atau tenggat apa pun darinya.

Jika angka dalam sebuah jawaban mungkin berasal dari foto atau hasil pindai, sebuah baris muncul di bawah jawaban pertama tentangnya dan di jendela sumbernya: “Dibaca dari gambar: mohon periksa jumlah, tanggal dan angka dengan dokumen aslinya.” Mohon lakukan itu untuk semua hal yang penting: angka yang salah dibaca tampak sama saja dengan angka yang benar.

> **Catatan:** Hanya administrator StarkLLM ini (akun pertamanya) yang dapat menambahkan bahasa atau memilih bahasa mana yang dibaca.

## Surat dari folder {#folder}

Buka **Surat dari folder** untuk memantau sebuah folder, misalnya folder tempat pemindai Anda menyimpan hasilnya.

1. Masukkan **Folder**, atau di aplikasi desktop gunakan **Pilih folder…**.
2. Pilih **Ruang kerja** yang kotak masuknya menerima surat-surat itu.
3. Jika mau, centang **Impor juga file yang sekarang sudah ada di folder** dan **Pindahkan file yang diimpor ke subfolder “imported”**. Tanpa pilihan kedua, file Anda tetap di tempatnya.
4. Pilih **Tambah folder**.

File PDF, gambar dan file Word yang langsung berada di folder itu diimpor (file di atas 100 MB tidak). Surat yang masuk saat StarkLLM ditutup diimpor pada saat StarkLLM dibuka berikutnya. **Riwayat impor** mencantumkan setiap file (**Coba lagi** mengulang file yang gagal); **Berhenti memantau** menghapus folder dari daftar.

## Surat dari email {#mail}

Buka **Surat dari email**. StarkLLM mengambil lampiran (PDF, gambar, Word) dari email baru dan menambahkannya ke sebuah ruang kerja. StarkLLM hanya membaca: tidak pernah memindahkan, menghapus atau mengirim email, dan teks email tidak disimpan. Akun hanya dapat ditambahkan di aplikasi desktop, yang menyimpan kata sandi di penyimpanan kunci Windows.

1. Pilih **Tambah akun email**.
2. Masukkan **Server email (IMAP)**, **Enkripsi**, **Port**, **Nama pengguna**, **Kata sandi atau kata sandi aplikasi** dan **Ruang kerja**. Untuk Gmail, gunakan kata sandi aplikasi. Outlook.com dan Microsoft 365 belum dapat digunakan.
3. Jika mau, ubah **Folder untuk dipantau** (**Tampilkan folder** mencantumkannya), filter pengirim dan subjek, serta **Periksa setiap (menit)**.
4. Pilih **Simpan akun**.

Hanya email yang masuk setelah Anda menambahkan akun yang diimpor. **Impor pesan yang lebih lama** mengambil email sebelumnya mulai dari hari yang Anda pilih. **Periksa sekarang** memeriksa saat itu juga. **Tandai email yang diimpor sebagai sudah dibaca** nonaktif secara default, sehingga tidak ada yang berubah di kotak surat Anda. Saat mode offline penuh aktif, tidak ada email yang diperiksa.

## Data Anda untuk surat {#details}

Buka **Data Anda untuk surat** dan isi **Nama lengkap**, **Jalan dan nomor rumah**, **Kode pos**, **Kota** dan, jika mau, **Negara (opsional)**. Pilih **Simpan**. Surat balasan dari [kotak masuk](help:inbox-deadlines#inbox) menggunakan data ini sebagai pengirim. Data ini hanya disimpan di komputer ini, terenkripsi saat perlindungan aktif. StarkLLM tidak pernah mengirim surat.
