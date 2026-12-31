---
title: Memulai
summary: Apa yang terjadi saat pertama kali dibuka, cara kerja tur terpandu, di mana menemukan bantuan, dan siapa Lucy.
keywords: mulai, memulai, pertama kali, penyiapan, selamat datang, tur, panduan, bantuan, pusat bantuan, F1, Lucy, robot, pengenalan, pemula
---

StarkLLM adalah asisten pribadi untuk surat dan dokumen Anda. StarkLLM berjalan di komputer ini: file, chat, dan jawaban Anda tetap di sini.

## Pertama kali dibuka {#first-start}

Saat StarkLLM dibuka untuk pertama kali, halaman **Selamat datang di StarkLLM** memeriksa apakah semua yang diperlukan sudah siap: **Server API Backend**, **Mesin Ollama**, model teks, dan model embedding. Saat pertama kali dijalankan, mesin bisa memerlukan satu atau dua menit untuk mulai. Halaman ini menunggu dan membuka aplikasi dengan sendirinya begitu semuanya siap.

- **Periksa Ulang Status** menjalankan pemeriksaan lagi.
- **Lewati / Tetap lanjutkan** membuka aplikasi meskipun ada bagian yang belum siap.

StarkLLM lalu membuat ruang kerja pertama Anda, bernama “Dokumen saya”, sehingga Anda dapat langsung menambahkan surat. Sebuah kartu singkat, **Model AI dipilih untuk komputer ini**, menjelaskan satu kali model AI mana yang dipilih untuk komputer Anda. Anda dapat memilih model lain nanti di Pusat Model.

## Tur terpandu {#tour}

Tur ini menunjukkan tempat-tempat terpenting dalam delapan langkah singkat: chat, menambahkan dokumen, ruang kerja, mode privasi, tenggat dan kotak masuk, tugas web, ponsel Anda, serta pengaturan dan tema.

1. Baca langkahnya dan lihat bagian jendela yang ditunjuknya.
2. Tekan **Lanjut** untuk meneruskan, atau **Kembali** untuk melihat langkah sebelumnya lagi.
3. Tekan **Lewati** untuk menutup tur untuk saat ini.
4. Tekan **Jangan tampilkan lagi** jika Anda tidak ingin tur terbuka dengan sendirinya.

Anda dapat melihat tur lagi kapan saja: buka Pusat bantuan lalu tekan **Mulai tur lagi**.

## StarkLLM di Mac {#mac}

Mulai versi 2.9.0 StarkLLM tersedia untuk Mac. Ini adalah versi pertamanya.

- **Yang Anda perlukan**: Mac dengan Apple silicon (M1 atau lebih baru), macOS 15 atau lebih baru, memori 8 GB (16 GB atau lebih lebih baik), ruang kosong 15 GB, dan Ollama, yang menjalankan model AI. Mac Intel tidak didukung.
- **Pasang**: buka file .dmg dan seret StarkLLM ke folder Applications.
- **Saat pertama kali dimulai**: macOS mungkin menyatakan bahwa StarkLLM adalah aplikasi yang diunduh dari internet dan bertanya apakah Anda ingin membukanya. macOS menambahkan bahwa Apple sudah memeriksa aplikasi itu dari perangkat lunak berbahaya dan tidak menemukan apa pun. Tekan **Buka**. macOS hanya bertanya pada kali pertama. StarkLLM ditandatangani dan diperiksa oleh Apple, sehingga Anda tidak perlu mengubah pengaturan macOS apa pun.
- **Keychain**: macOS dapat bertanya apakah StarkLLM boleh memakai kuncinya di Keychain (“StarkLLM Safe Storage”). StarkLLM terbuka tanpa menunggu jawaban Anda. Sampai Anda memilih “Izinkan”, StarkLLM tidak dapat membuka atau menyimpan kata sandi dan kunci, dan memberi tahu Anda soal itu.
- **Belum ada di Mac**: tugas web di jendela browser StarkLLM sendiri, terminal, koneksi yang menjalankan program, merekam suara Mac itu sendiri dalam rapat, dan memasang pembaruan secara otomatis. StarkLLM memberi tahu Anda tentang versi baru dan menawarkan untuk membuka halaman unduhan.

## Mendapatkan bantuan {#help}

Pusat bantuan menjelaskan setiap bagian StarkLLM. Ada tiga cara untuk membukanya:

- tombol **?** di bagian bawah bilah sisi,
- tombol **?** di sebuah halaman atau dialog, yang membuka bantuan persis untuk tempat itu,
- tombol `F1`.

Halaman awal Pusat bantuan juga memiliki kartu **Apa lagi yang bisa saya lakukan?**: selain dokumen Anda, StarkLLM dapat mengerjakan tugas di situs web, bekerja dengan n8n Anda, dan menjawab di ponsel Anda. Setiap judul membuka artikel bantuannya. Pusat bantuan adalah bagian dari aplikasi dan berfungsi tanpa koneksi internet. Pakai kotak pencariannya untuk menemukan artikel: ketik beberapa kata, misalnya “tenggat” atau “cadangan”.

Anda juga dapat [bertanya kepada Lucy](help:support#ask-lucy) dengan pertanyaan “Bagaimana cara…?”, atau [mengirim pertanyaan ke dukungan](help:support#support).

## Lucy, robot asisten {#lucy}

Lucy adalah robot biru kecil milik StarkLLM. Saat tur terpandu selesai untuk pertama kali, Lucy menyapa Anda satu kali di **Dasbor** dengan tip singkat: pertanyaan seperti “Bagaimana cara…?” dijawab di bantuan, dengan tombol **?** atau `F1`. Tekan **Mengerti** untuk menutup pesannya; pesan itu tidak muncul lagi. Setelah itu Lucy hanya muncul di halaman kosong, misalnya saat Anda belum memiliki dokumen, dengan tip singkat tentang apa yang dapat dilakukan di sana.

Lucy tidak pernah menutupi tombol dan tidak pernah muncul dalam pesan kesalahan. Untuk menyembunyikannya, tekan **Sembunyikan Lucy** di balon ucapannya. Untuk menampilkannya lagi, buka **Pengaturan** > **Tampilan dan bahasa** lalu aktifkan **Tampilkan Lucy, robot asisten**.

> **Catatan:** StarkLLM adalah asisten AI. Jawabannya bisa mengandung kesalahan, jadi periksa informasi penting di dokumen asli.

Langkah berikutnya: [Ajukan pertanyaan pertama Anda](help:chat#ask) atau [tambahkan dokumen](help:documents#add).
