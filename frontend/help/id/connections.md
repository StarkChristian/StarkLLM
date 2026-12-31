---
title: Koneksi, alat lokal, dan aplikasi lain
summary: Hubungkan StarkLLM ke aplikasi di komputer ini, tambahkan server alat (MCP) Anda sendiri, dan izinkan program lain memakai StarkLLM dengan kunci.
keywords: koneksi, hubungkan, aplikasi, MCP, server alat, alat, alat lokal, mcpb, paket, instal, Obsidian, Zotero, Blender, aplikasi lain, API, VS Code, Cursor, kunci, integrasi, n8n
---

StarkLLM dapat bekerja sama dengan program lain di komputer ini. Ada tiga halaman untuk ini di **Pengaturan** > **Aplikasi dan alat**: **Koneksi**, **Alat Lokal**, dan **Aplikasi lain**. Koneksi dan server alat memerlukan aplikasi desktop, dan dihentikan selama mode privasi diatur ke Offline atau Rahasia.

## Hubungkan aplikasi {#connections}

**Koneksi** mencantumkan koneksi siap pakai ke aplikasi populer. StarkLLM menginstal sendiri apa yang diperlukan. Setiap entri menampilkan sistem tempat koneksi itu berjalan, dan daftarnya mencakup, misalnya, Paperless-ngx, Nextcloud, Time, MarkItDown, dan Docling. Koneksi yang membaca file hanya mendapat file di folder yang Anda pilih. Nextcloud di internet hanya diizinkan dengan https.

1. Buka **Pengaturan** > **Aplikasi dan alat** > **Koneksi**.
2. Cari aplikasinya lalu klik **Instal**. Baca **Sebelum Anda mulai**: beberapa aplikasi memerlukan satu langkah di sisi aplikasi itu lebih dulu.
3. Isi formulirnya, misalnya pilih folder dengan **Pilih folder…**, lalu klik **Instal dan hubungkan**.
4. Setelah penginstalan, setiap alat dari koneksi itu nonaktif. Aktifkan hanya alat yang Anda inginkan.

Saat AI ingin memakai sebuah alat dalam chat, AI bertanya kepada Anda lebih dulu. Alat yang hanya membaca dapat diizinkan untuk satu sesi. Alat yang mengubah, menjalankan, mengirim, atau menghapus bertanya setiap kali dan menampilkan semua yang akan dikirimnya. Kata sandi dan kunci disimpan di Windows Credential Manager.

Jika sebuah jawaban di chat menggunakan dokumen Anda, halaman web, atau pencarian web, StarkLLM bertanya lebih hati-hati di chat itu: alat yang mengubah, menjalankan, mengirim, atau menghapus sesuatu juga memerlukan centang di kotak **Saya sudah memeriksa argumennya dan ingin ini dijalankan.**, dan alat yang hanya membaca bertanya lagi, meskipun Anda sudah mengizinkannya untuk sesi ini. Sejak versi 2.9.1 hal ini juga berlaku untuk jawaban yang baru saja Anda terima, bukan hanya untuk chat yang Anda buka lagi nanti.

Anda juga dapat menginstal koneksi dalam bentuk paket (file .mcpb) dengan **Pilih file .mcpb…** atau dengan meletakkannya di halaman. StarkLLM menampilkan isinya lebih dulu; instal hanya jika Anda memercayai asalnya.

**Tampilkan log panggilan** mencantumkan setiap panggilan alat. **Hentikan semua koneksi** mengakhiri semua koneksi yang berjalan sekaligus dan melupakan alat yang Anda izinkan untuk sesi ini.

## Alat lokal {#local-tools}

**Pengaturan** > **Aplikasi dan alat** > **Alat Lokal** adalah untuk server alat (MCP) yang Anda tambahkan sendiri.

- **AI boleh meminta alat** mengizinkan AI meminta alat baca-saja milik StarkLLM sendiri, seperti menampilkan daftar file sebuah ruang kerja atau mencari di basis pengetahuan. Setiap panggilan memerlukan konfirmasi Anda.
- Di bawah **Server alat (MCP) di komputer ini**, klik **Tambah server alat**. Beri **Nama** dan pilih **Program yang dijalankan StarkLLM** atau **Server yang sudah berjalan di komputer ini (alamat)**. Klik **Tambahkan dan mulai**.

Server alat adalah program tersendiri: program itu berjalan dengan hak Anda dan dapat memakai internet. Tambahkan hanya server yang Anda percayai. Setiap server dapat dihentikan dengan **Hentikan**, dijalankan dengan **Mulai**, dan dihapus dengan **Hapus**. Jika alat sebuah server berubah, alat itu dinonaktifkan sampai Anda mengeklik **Saya sudah memeriksa perubahannya**.

## Izinkan aplikasi lain memakai StarkLLM {#other-apps}

**Pengaturan** > **Aplikasi dan alat** > **Aplikasi lain** mengizinkan program di komputer ini, seperti VS Code, Cursor, asisten AI yang mendukung MCP, atau skrip Anda sendiri, mencari di dokumen Anda dan mengajukan pertanyaan tentangnya. Program itu tidak dapat mengubah atau menghapus apa pun.

1. Aktifkan **Izinkan aplikasi lain**. Hanya administrator yang dapat mengubahnya.
2. Di bawah **Kunci**, ketik nama seperti “VS Code” lalu klik **Buat kunci**. Salin kunci itu sekarang: StarkLLM tidak dapat menampilkannya lagi.
3. Di bawah **Siapkan program**, salin pengaturan siap pakai untuk program Anda.

> **Catatan:** Apa yang dibaca sebuah program keluar dari StarkLLM. Asisten cloud mengirim kutipan yang dibacanya ke perusahaannya. Hubungkan hanya program yang Anda percayai.

Untuk memutus sebuah program, hapus kuncinya (**Hapus kunci**) atau nonaktifkan **Izinkan aplikasi lain**.

## n8n Anda sendiri {#n8n}

**Pengaturan** > **Aplikasi dan alat** > **Alat Lokal** > **n8n Anda sendiri** menghubungkan StarkLLM ke n8n Anda sendiri melalui akses MCP milik n8n. Asisten lalu bekerja di n8n untuk Anda, tanpa mengeklik di halaman n8n.

1. Di n8n, buka **Settings › AI › Instance level MCP** lalu klik **Enable**. Di bawah **Connect a client**, pilih token akses (API key), bukan OAuth, lalu salin. n8n hanya menampilkannya satu kali.
2. Di setiap alur kerja yang boleh dilihat asisten, aktifkan **Available in MCP** di pengaturan alur kerja. Alur kerja baru yang dibuat asisten sudah memilikinya. Jika asisten tidak menemukan alur kerja, belum ada yang tersedia di MCP; tidak ada yang rusak.
3. Di StarkLLM, masukkan alamat n8n (biasanya http://127.0.0.1:5678) dan tokennya, lalu klik **Hubungkan**. Anda juga dapat menempelkan seluruh JSON yang ditampilkan n8n di bawah **Connect a client** ke kolom alamat; StarkLLM mengambil alamat dan token dari situ.

Di chat, Anda sekarang dapat meminta asisten menampilkan daftar, menjelaskan, membuat, mengubah, menjalankan, dan menguji alur kerja. Menampilkan daftar, menjelaskan, membuat, dan mengubah berjalan tanpa pertanyaan. Menjalankan alur kerja, menjalankannya sebagai uji coba, mengaktifkannya, dan menghapusnya selalu menunggu **Konfirmasi dan jalankan** dari Anda di chat. Kartu menampilkan nama alur kerja dan menyebutkan apa yang akan terjadi: menjalankan memakai layanan Anda yang sebenarnya dan dapat mengirim, memposting, membayar, atau mengubah data; uji coba memakai data uji untuk pemicu, proses masuk, dan permintaan web, dan langkah-langkah lainnya berjalan sungguhan.

- **Cadangan:** sebelum setiap perubahan, penghapusan, atau pemulihan, StarkLLM menyimpan alur kerja sebagai file di folder datanya (20 versi terakhir dari setiap alur kerja). Di bawah hasil di chat, **Pulihkan versi sebelum perubahan ini** mengembalikannya. Halaman ini mencantumkan cadangan setiap alur kerja beserta waktunya; **Pulihkan** mengembalikan salah satunya setelah Anda mengonfirmasi. Alur kerja yang dihapus kembali sebagai alur kerja baru, dalam keadaan nonaktif; yang lama tetap di arsip n8n.
- **Diperiksa:** setelah setiap perubahan, StarkLLM membaca kembali alur kerja dari n8n dan hanya melaporkan apa yang dibacanya kembali.
- **Koneksi:** saat halaman ini dibuka, StarkLLM memeriksa apakah n8n menjawab; **Hubungkan ulang** memeriksa lagi. Jika n8n tadinya tidak berjalan, koneksi kembali dengan sendirinya dalam beberapa menit. Jika n8n menolak token yang disimpan (ini terjadi setelah n8n dimulai ulang), StarkLLM menghapusnya: buat token baru di n8n dan tempelkan di sini.
- **Di mana:** hanya alamat di komputer ini atau di jaringan rumah Anda, atau host yang Anda tambahkan di bawah **Host lain** (hanya https). Token disimpan di Windows Credential Manager.

> **Catatan:** n8n adalah program terpisah dari pembuatnya sendiri. StarkLLM tidak menyertakan atau menginstalnya; Anda menjalankan n8n Anda sendiri. Gunakan versi n8n yang terbaru (2.50.19 atau lebih baru, 3.7.5 atau lebih baru, atau 3.8.1 atau lebih baru) dan selalu perbarui: pembuatnya merilis perbaikan secara berkala.
