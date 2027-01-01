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
- **Hapus permanen** dan **Kosongkan sampah** menghapusnya dari komputer ini, dan apa yang disimpan StarkLLM darinya ditimpa. StarkLLM bertanya lebih dulu; ini tidak dapat diurungkan. Cadangan yang Anda buat sebelumnya mungkin masih memuatnya.
- Tidak ada yang dihapus dari sampah dengan sendirinya: hanya Anda yang mengosongkannya.

Jika Anda menyimpan fakta dari sebuah chat ke memori jangka panjang, StarkLLM bertanya sebelum menghapus chat itu secara permanen: **Simpan di memori** atau **Lupakan juga**. Setiap akun hanya melihat sampahnya sendiri. Chat yang Anda hapus di ponsel masuk ke sampah di komputer. Di ruang kerja bersama, daftar aktivitas menampilkan “dokumen yang dihapus” sebagai ganti nama dokumen yang dihapus permanen. Mulai pertama setelah pembaruan bisa memakan beberapa menit: StarkLLM menulis ulang datanya sekali, setelah membuat salinannya, dan layar mulai memberi tahu hal ini.

## Rekam rapat {#meeting}

1. Di **Kelola Dokumen**, tekan **Rekam rapat**.
2. Pilih **Ruang kerja untuk dokumen**.
3. Di aplikasi desktop di Windows, Anda dapat mencentang **Rekam juga suara komputer ini (panggilan online di komputer ini)**.
4. Beri tahu semua orang bahwa Anda merekam, lalu centang **Saya mengonfirmasi bahwa semua orang dalam rapat ini setuju untuk direkam.**
5. Tekan **Mulai merekam**. Pakai **Jeda** dan **Lanjutkan** sesuai kebutuhan, lalu **Hentikan dan tuliskan sebagai teks**.

Rekaman disimpan setiap 15 detik. Jika rekaman terputus, jendela ini menawarkan **Tuliskan sebagai teks** pada kesempatan berikutnya. Rapat yang sudah ditulis lalu muncul sebagai dokumen di ruang kerja.

Pilih rapat itu di **Kelola Dokumen** lalu tekan **Ringkas rapat** untuk mendapatkan **Keputusan**, **Hal yang belum selesai**, dan **Tugas**. Periksa setiap tugas lalu tekan **Tambahkan ke daftar** untuk memasukkannya ke daftar tenggat di kotak masuk, atau **Lewati**. **Hapus audio, simpan teks** menghapus rekaman tetapi menyimpan teksnya.

> **Catatan:** Semuanya tetap di komputer ini: rekaman, teks, dan ringkasannya.

## Terjemahkan surat {#translate}

Untuk membaca seluruh surat dalam bahasa Anda sendiri, buka surat itu di pratinjau dan tekan **Terjemahkan**. Teks asli dan terjemahan dengan kata-kata sederhana, dalam bahasa StarkLLM, ditampilkan berdampingan, paragraf demi paragraf. Untuk bahasa Persia dan Arab, terjemahannya berjalan dari kanan ke kiri.

- Teks panjang dikirim ke model dalam beberapa bagian. Sebuah bilah menunjukkan berapa yang sudah selesai, misalnya “Menerjemahkan: 3 dari 8 bagian”. **Hentikan**, atau menutup tampilan, mengakhirinya; yang sudah diterjemahkan tetap ada.
- Setelah setiap bagian, StarkLLM memeriksa setiap paragraf: jumlah uang, tanggal, jam, IBAN, kode referensi, nama setelah gelar, nama perusahaan beserta bentuk badan hukumnya, serta alamat email dan web harus ada di terjemahan sama seperti di teks asli. Paragraf yang tidak lolos, atau yang dilewatkan model, dimintakan sekali lagi secara terpisah. Jika masih salah, sebuah baris di bawahnya berbunyi “Silakan periksa di teks asli: …” dan menampilkan nilainya. Tidak ada yang ditebak.
- Baris tanpa kata-kata, seperti nomor rekening, disalin tanpa model.

**Salin terjemahan** menyalin terjemahan; Anda juga dapat menyimpannya sebagai Word atau PDF. Terjemahan itu memuat catatan “Terjemahan mesin dengan kata-kata sederhana. Yang berlaku adalah teks aslinya.” **Terjemahkan lagi** memulai dari awal.

Hanya model yang berjalan di komputer ini yang menerjemahkan, tidak pernah model cloud. Tanpa model seperti itu, Anda membaca “Terjemahan memerlukan model yang berjalan di komputer ini.” Tidak ada bagian terjemahan yang disimpan.

## Isi formulir PDF {#forms}

Buka formulir PDF di penampil: kolom-kolomnya tercantum di bawah **Kolom formulir ini**. Pilih sebuah kolom dan tekan **Apa yang saya isi di sini?** agar dijelaskan dengan kata-kata sederhana. Jika ragu, tanyakan kepada instansi yang mengirim formulir itu.

Tekan **Isi** agar StarkLLM mengusulkan nilai. StarkLLM hanya mengusulkan nilai jika ada dari memori Anda sendiri, dan menyebutkan asalnya, misalnya “Dari memori Anda: …”. Jika StarkLLM tidak tahu apa pun, kolom itu berbunyi “Tidak diketahui: mohon ketik sendiri”. Nomor pajak, asuransi, identitas, dan rekening tidak pernah diisikan sendiri: kolomnya menampilkan “Mohon periksa: …”, dan Anda menekan **Gunakan** untuk memakainya. Kolom tentang orang lain berbunyi “Tentang orang lain: mohon ketik sendiri”. Anda dapat mengubah setiap nilai. Tidak ada yang ditulis ke file asli, dan tanda tangan tidak pernah diisikan. **Simpan salinan yang sudah diisi** menyimpan hasilnya sebagai dokumen baru, dan **Buka salinan yang sudah diisi** menampilkannya. Pengisian formulir tetap di komputer ini: penjelasan berasal dari model AI di komputer ini, meskipun layanan online dipilih di Pengaturan, dan langkah-langkah lainnya tidak menggunakan model AI.

### Ingat untuk formulir berikutnya {#form-memory}

Setelah **Simpan salinan yang sudah diisi**, formulir menampilkan daftar apa yang Anda ketik tentang diri Anda, di bawah **Ingat untuk formulir berikutnya?**. Setiap baris pendek dan memakai kata-kata dari formulir, misalnya “Tanggal lahir: 12.08.1964”.

- Semua baris sudah dicentang. Hapus centang pada yang tidak ingin Anda simpan. Tidak ada yang disimpan sampai Anda menekan **Ingat yang dicentang**.
- Identitas, nomor pajak dan asuransi, nomor rekening (IBAN), kolom tentang orang lain, dan nilai yang berasal dari memori Anda tidak pernah ditawarkan.
- Jika memori nonaktif (**Gunakan memori**), tidak ada yang ditawarkan.
- Baris yang diingat adalah memori biasa. Anda melihatnya di bawah **Memori Jangka Panjang** (lihat [Memori jangka panjang](help:memory#memory)) dan dapat menghapusnya di sana dengan **Hapus memori**. Formulir berikutnya mengusulkannya.

### Cetak formulir {#form-print}

Tekan **Cetak** untuk mencetak formulir dengan nilai yang Anda lihat di kolom-kolomnya, juga sebelum Anda menyimpan salinan. StarkLLM menyiapkan halaman-halamannya di komputer ini dan membuka jendela cetak sistem Anda. Halaman-halaman itu tetap ada di memori jendela selama Anda mencetak dan dibuang sesudahnya; tidak ada file yang dibuat untuknya. Paling banyak 50 halaman pertama yang dicetak. Jika formulir memiliki lebih banyak, muncul tulisan “Hanya 50 halaman pertama yang dicetak.”
