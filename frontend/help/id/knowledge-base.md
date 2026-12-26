---
title: Basis Pengetahuan
summary: Biarkan StarkLLM membaca seluruh folder dokumen di komputer ini, menjaganya tetap dapat dicari, dan menggunakannya dalam jawaban Anda.
keywords: basis pengetahuan, folder, indeks, pengindeksan, sinkronisasi, dokumen, file, cari file saya, tambah folder, jenis file, kb
---

Basis pengetahuan adalah sekumpulan folder di komputer ini yang dibaca StarkLLM dan dijaga tetap dapat dicari. Saat Anda mengaktifkannya di chat, jawaban dapat menggunakan isi dokumen-dokumen ini.

## Menambah dan mengelola folder {#kb}

Buka **Basis Pengetahuan** di navigasi utama.

Di bagian atas, kotak **Folder basis pengetahuan Anda** menampilkan folder yang dibuat StarkLLM untuk Anda. Masukkan dokumen ke dalamnya: StarkLLM membaca file baru dan file yang berubah dengan sendirinya. **Salin Jalur** menyalin lokasinya, dan di aplikasi desktop **Buka folder** membukanya. StarkLLM menambahkan folder ini ke daftar dengan sendirinya pada kali pertama; jika Anda menghapusnya dari daftar, **Tambahkan folder ini** menambahkannya lagi.

> **Catatan:** Jika folder ini disinkronkan dengan layanan cloud, StarkLLM memperingatkan Anda: file yang Anda masukkan ke sana juga diunggah ke layanan tersebut.

Untuk menambahkan subfoldernya sebagai entri tersendiri:

1. Pilih **Tambah Folder**.
2. Pilih folder di daftar (klik dua kali membuka folder, **Naik satu tingkat** kembali ke atas), atau pilih **Masukkan jalur secara manual** dan ketik jalurnya. Di aplikasi desktop Anda dapat menggunakan **Pilih folder…**.
3. Jika mau, ketik **Nama Folder**, lalu pilih **Tambah Folder**.

Hanya folder di dalam folder basis pengetahuan Anda yang dapat ditambahkan di sini. Untuk surat di folder lain, gunakan [Surat dari folder](help:letters-in#folder).

Buka sebuah folder di daftar untuk melihat dokumennya. Saat dibuka, perubahan di disk diperiksa secara diam-diam. Tombol-tombol sebuah folder:

- **Sinkronkan Sekarang**: mencari file yang ditambahkan, diubah dan dihapus.
- **Indeks Semua**: membaca setiap dokumen yang masih menunggu.
- **Hapus Folder**: menghapus folder dari basis pengetahuan. File di komputer Anda tidak dihapus.

Setiap dokumen menampilkan statusnya (**Terindeks**, **Tertunda**, **Mengindeks** atau **Gagal**). **Pratinjau** menampilkan teksnya, **Indeks** membaca ulang dokumen itu saja. Gunakan **Filter dokumen…** untuk menemukan file, dan **Cari folder…** di bagian atas untuk menemukan folder.

## Menggunakannya di chat {#use}

1. Di chat, aktifkan **Basis Pengetahuan** di kotak pesan.
2. Di sampingnya, ikon roda gigi kecil menunjukkan folder mana yang dicari, misalnya **Mencari di semua folder basis pengetahuan**. Pilih ikon itu untuk menentukan folder yang digunakan ruang kerja ini, lalu **Simpan Pengaturan**.

Dokumen yang Anda tambahkan ke sebuah ruang kerja tetap menjadi milik ruang kerja itu; pilihan ini hanya menyangkut folder basis pengetahuan.

## Pengaturan Basis Pengetahuan {#settings}

Buka **Pengaturan** > **Dokumen dan surat** > **Basis Pengetahuan**. Halaman ini mencantumkan **Jenis File yang Didukung**: PDF, TXT, MD, MARKDOWN, CSV, DOCX, XLSX, EPUB, PPTX, HTML, JSON, XML, LOG, PNG, JPG, JPEG, WEBP, TIF dan TIFF. Format lain tidak diindeks.

Cara dokumen dicari diatur di halaman tersendiri: lihat [Pencarian dokumen](help:document-search#rag).
