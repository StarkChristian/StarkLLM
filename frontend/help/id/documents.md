---
title: Dokumen
summary: Tambahkan surat, hasil pindai, foto, dan rekaman ke ruang kerja, kelola semuanya, dan rekam rapat di komputer ini.
keywords: dokumen, unggah, tambahkan file, surat, pindai, scan, foto, PDF, Word, rekaman, audio, rapat, transkrip, indeks ulang, kondisi dokumen, hapus, sampah, halaman web, YouTube, catatan
---

Dokumen adalah surat, hasil pindai, foto, dan file yang dibaca StarkLLM untuk Anda. Setiap dokumen termasuk dalam satu ruang kerja. StarkLLM membacanya di komputer ini lalu dapat menjawab pertanyaan tentangnya.

## Tambahkan dokumen {#add}

Anda dapat menambahkan file dengan beberapa cara:

- Di **Dasbor**, tekan **Tambahkan surat atau dokumen**.
- Di chat, tekan **+** lalu **Tambah file**.
- Letakkan file di mana saja pada jendela StarkLLM.
- Di **Kelola Dokumen**, tekan **Unggah file**.
- Klik kanan sebuah file di Windows, pilih **Buka dengan** lalu **StarkLLM**. Lihat [Buka dengan StarkLLM](help:documents#open-with).

File masuk ke ruang kerja yang terbuka.

StarkLLM membaca file PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), EPUB, teks, Markdown, CSV, HTML, JSON, XML, dan log, serta gambar (PNG, JPEG, WebP, TIFF). Ukuran satu file bisa sampai 100 MB.

Sebuah e-mail yang tersimpan (file .eml) dapat ditambahkan seperti file lain. Lampirannya juga dibaca dan muncul sebagai dokumen tersendiri.

Rekaman seperti MP3, M4A, WAV, OGG, FLAC, MP4, MOV, atau WebM ditulis menjadi teks di komputer ini, lengkap dengan waktunya. Satu rekaman bisa sampai 500 MB dan sepanjang empat jam.

Selama sebuah file dibaca, Anda dapat terus memakai chat.

## Kelola dokumen Anda {#manage}

Di chat, buka bagian **Dokumen** di bilah sisi lalu tekan **Kelola Dokumen**. Jendela **Dokumen Ruang Kerja** mencantumkan setiap dokumen ruang kerja ini.

- Ketik di **Cari dokumen menurut nama...** atau pakai tab (**File**, **Web**, **YouTube**, **GitHub**, **Catatan**) untuk menemukan dokumen.
- Setiap dokumen menampilkan statusnya, misalnya **Terindeks** (siap), **Gagal**, atau **Tidak ada**.
- Pilih sebuah dokumen untuk melihat detailnya dan teks yang dibaca StarkLLM.

Untuk dokumen yang dipilih Anda dapat:

- **Buka**: melihatnya halaman demi halaman, mencari di dalamnya, atau menekan **Unduh file asli**.
- **Kondisi dokumen**: melihat apa yang dapat dibaca StarkLLM dan apa yang mungkin terlewat.
- **Indeks ulang**: membaca file lagi dan memperbarui pencarian.
- **Pindahkan ke sampah** atau **Hapus permanen**: lihat [Sampah](help:documents#trash).

Anda juga dapat menambahkan **+ URL Web**, **+ Video YouTube**, **+ Repositori GitHub**, dan **+ Catatan Baru**. Tiga yang pertama memerlukan internet, jadi hanya berfungsi saat mode privasi diatur ke **Online**.

## Tabel dalam PDF {#tables}

Jika sebuah PDF memiliki tabel dengan garis, StarkLLM dapat menampilkannya sebagai tabel dan menyimpannya sebagai file.

1. Di **Kelola Dokumen**, pilih PDF itu dan tekan **Buka**.
2. Tekan **Tabel** di bagian atas. Angka di sebelahnya menunjukkan berapa tabel yang ditemukan. **Teks** menampilkan halamannya lagi.
3. Kolom diberi huruf dan baris diberi angka, seperti di spreadsheet. **Unduh sebagai CSV** atau **Unduh sebagai Excel (XLSX)** menyimpan satu tabel, **Semua tabel sebagai Excel (XLSX)** menyimpan semuanya dalam satu file.

Jawaban tentang sebuah nilai dalam tabel menyebutkan selnya, misalnya “Tabel 1, B2”: kolom B, baris 2. Jadi Anda dapat menemukan nilai itu di tabel dan memeriksanya.

Untuk PDF yang Anda tambahkan sebelum versi 2.9.0, tekan **Indeks ulang** satu kali, agar jawaban dapat menyebutkan selnya. Tabel tanpa garis dibaca sebagai teks biasa.

## Buka dengan StarkLLM {#open-with}

Di aplikasi desktop di Windows, Anda dapat membuka file langsung dari foldernya: klik kanan file itu, pilih **Buka dengan** lalu **StarkLLM**. Ini berfungsi untuk PDF, Word (.docx), teks, Markdown, dan gambar sampai 100 MB. StarkLLM menampilkan nama file dan bertanya; sebelum itu, tidak ada yang dibaca atau ditambahkan.

- **Tambahkan dan tanya**: sebuah salinan masuk ke ruang kerja yang Anda pilih. Anda menemukannya lagi di sana dan dalam jawaban berikutnya.
- **Hanya bertanya**: Anda bertanya tentang file itu di jendela ini. Baik file maupun jawabannya tidak disimpan, dan file hanya dibaca di komputer ini. Dari file yang panjang, StarkLLM memakai bagian awal dan bagian yang cocok dengan pertanyaan Anda; untuk mencari di seluruh isinya, tambahkan file itu.

Salin dulu file dari komputer lain atau folder jaringan ke komputer ini.

## Sampah {#trash}

Chat dan dokumen yang Anda hapus masuk ke sampah lebih dulu. Anda dapat menghapus dokumen di **Kelola Dokumen**, di barisnya di kotak masuk, atau di pratinjaunya, dan menghapus chat di bilah sisi. Langsung tekan **Urungkan** jika itu keliru.

Tombol **Sampah** di bagian bawah bilah sisi menunjukkan apa yang ada di sana dan sejak kapan. Apa yang ada di sampah masih ada di komputer ini, tetapi StarkLLM tidak memakainya: tidak dalam daftar, pencarian, atau jawaban, tidak untuk tenggat, dan tidak di ponsel Anda.

- **Pulihkan** mengembalikan chat atau dokumen beserta semua yang Anda putuskan tentangnya.
- **Hapus permanen** dan **Kosongkan sampah** menghapusnya dari komputer ini. StarkLLM bertanya lebih dulu; ini tidak dapat diurungkan. Cadangan yang Anda buat sebelumnya mungkin masih memuatnya.
- Tidak ada yang dihapus dari sampah dengan sendirinya: hanya Anda yang mengosongkannya.

Jika Anda menyimpan fakta dari sebuah chat ke memori jangka panjang, StarkLLM bertanya sebelum menghapus chat itu secara permanen: **Simpan di memori** atau **Lupakan juga**. Setiap akun hanya melihat sampahnya sendiri. Chat yang Anda hapus di ponsel masuk ke sampah di komputer.

## Rekam rapat {#meeting}

1. Di **Kelola Dokumen**, tekan **Rekam rapat**.
2. Pilih **Ruang kerja untuk dokumen**.
3. Di aplikasi desktop di Windows, Anda dapat mencentang **Rekam juga suara komputer ini (panggilan online di komputer ini)**.
4. Beri tahu semua orang bahwa Anda merekam, lalu centang **Saya mengonfirmasi bahwa semua orang dalam rapat ini setuju untuk direkam.**
5. Tekan **Mulai merekam**. Pakai **Jeda** dan **Lanjutkan** sesuai kebutuhan, lalu **Hentikan dan tuliskan sebagai teks**.

Rekaman disimpan setiap 15 detik. Jika rekaman terputus, jendela ini menawarkan **Tuliskan sebagai teks** pada kesempatan berikutnya. Rapat yang sudah ditulis lalu muncul sebagai dokumen di ruang kerja.

Pilih rapat itu di **Kelola Dokumen** lalu tekan **Ringkas rapat** untuk mendapatkan **Keputusan**, **Hal yang belum selesai**, dan **Tugas**. Periksa setiap tugas lalu tekan **Tambahkan ke daftar** untuk memasukkannya ke daftar tenggat di kotak masuk, atau **Lewati**. **Hapus audio, simpan teks** menghapus rekaman tetapi menyimpan teksnya.

> **Catatan:** Semuanya tetap di komputer ini: rekaman, teks, dan ringkasannya.
