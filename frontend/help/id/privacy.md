---
title: Mode privasi dan jaringan
summary: Pilih Online, Offline atau Rahasia, lihat apa yang diblokir setiap mode, dan periksa setiap koneksi yang dibuat StarkLLM.
keywords: privasi, mode privasi, offline, offline sepenuhnya, rahasia, online, terhubung, internet, jaringan, koneksi, telemetri, cookie, aturan situs, alat lokal, log jaringan, ekspor
---

StarkLLM tidak mengirim apa pun kecuali Anda mengaktifkan fitur online. Beberapa pengecualian disebutkan di sini: unduhan model saat pertama kali dimulai, pemeriksaan pembaruan (jika Anda mengizinkannya), tugas web yang Anda mulai, dan koneksi ponsel dari luar rumah melalui relay StarkLLM. Mode privasi di bilah atas memungkinkan Anda memutus semua koneksi sekaligus, dan **Pengaturan** > **Privasi dan izin** menampilkan setiap koneksi yang pernah dibuat aplikasi.

## Tiga mode privasi {#levels}

Pengalihnya ada di ujung bilah atas pada setiap halaman. Ada tiga posisi:

- **Online**: fitur internet yang Anda aktifkan diizinkan, misalnya pencarian web, tugas web, pembaruan, unduhan model, penyedia AI online dan koneksi ponsel.
- **Offline**: StarkLLM tidak mengirim apa pun ke internet. Pencarian web, tugas web, pembaruan, unduhan, penyedia AI online, server alat dan koneksi ponsel nonaktif. Semua yang ada di komputer ini tetap berfungsi: chat, dokumen, pencarian dan model AI.
- **Rahasia**: seperti Offline, dan StarkLLM juga tidak menjalankan tugas di folder proyek, dan tombol salinnya tidak menaruh apa pun di papan klip. StarkLLM tidak pernah mengirim dokumen Anda keluar dari komputer ini.

Tahan penunjuk di atas sebuah posisi untuk membaca apa yang diizinkannya. Mode yang lebih privat langsung diterapkan. Mode yang kurang privat bertanya lebih dulu: pilih **Beralih ke Online** (atau **Beralih ke Offline**) untuk mengonfirmasi, atau **Tetap privat** untuk mempertahankan mode saat ini. Offline dan Rahasia juga mengakhiri apa yang sedang berjalan saat itu: unduhan dan jawaban online langsung berhenti. Dua pengecualian: pencarian web yang sudah berjalan bisa memakan beberapa detik lagi, dan dengan Docker, unduhan mesin itu sendiri yang sudah dimulai berjalan sampai selesai. Pilihan mode privasi ini juga berupa lencana: tulisannya selalu menunjukkan mode yang sedang dipakai StarkLLM, **Online**, **Offline**, atau **Rahasia**. Teks petunjuknya berbunyi: “Online: fitur internet yang Anda aktifkan diizinkan (pencarian web, tugas web, pembaruan, unduhan model, penyedia AI online, koneksi ponsel). Setiap koneksi tercantum di Pengaturan > Privasi dan izin.” “Offline: tidak ada yang keluar ke internet. Tidak ada pencarian web, tugas web, pembaruan, unduhan, penyedia AI online, server alat, atau koneksi ponsel. Semua yang ada di komputer ini tetap berfungsi.” “Rahasia: seperti Offline, dan StarkLLM juga tidak menjalankan tugas di folder proyek dan tidak menyalin apa pun ke papan klip. Dokumen Anda tidak pernah keluar dari komputer ini.”

Mode ini tetap tersimpan setelah aplikasi dimulai ulang dan diterapkan oleh aplikasi dan mesinnya, bukan hanya oleh halamannya. Selama Anda berada dalam mode Offline atau Rahasia, tombol alih **Pencarian Web** dan mode **Tugas web** di chat ditampilkan nonaktif; apa yang sebelumnya Anda aktifkan kembali lagi saat Anda kembali ke Online.

> **Catatan:** Saat pertama dibuka, aplikasi memerlukan internet satu kali, untuk mengunduh mesin dan sebuah model AI. Lakukan ini sebelum Anda beralih ke Offline.

Di aplikasi desktop, menu baki sistem juga menampilkan mode saat ini.

## Halaman Privasi dan izin {#settings}

Buka **Pengaturan** > **Privasi dan izin**. Di sana Anda menemukan:

- **Mode privasi**: pengalih yang sama seperti di bilah atas, dengan penjelasan singkat.
- **Apa yang diblokir tiap mode**: tabel yang menunjukkan, fitur demi fitur, apa yang **Diizinkan** dan apa yang **Nonaktif** di setiap mode.
- Di aplikasi desktop, bagian untuk **Lucy by StarkLLM**, jendela browser yang digunakan untuk tugas web: **Hapus cookie dan data masuknya**, pilihan Anda untuk **Pemberitahuan cookie dalam tugas web** (**Terima**, **Hanya yang diperlukan**, atau belum diputuskan), aturan situs yang Anda tetapkan (“selalu diizinkan” atau “tidak pernah”, masing-masing dengan **Hapus**), **Alat lokal di komputer ini** dan **Tugas web terjadwal**. Lihat [Tugas web](help:web-tasks).
- **Koneksi**: daftar setiap koneksi keluar dari aplikasi dan mesinnya, dengan waktu, tujuan, keperluan, ukuran dan hasil.

Di atas daftar Anda dapat menampilkan **Semua** koneksi, hanya yang **Meninggalkan komputer ini**, atau hanya yang **Diblokir**. Hapus centang **Langsung** agar daftar berhenti diperbarui, gunakan **Muat ulang** untuk memperbaruinya secara manual, ekspor sebagai **CSV** atau **JSON**, atau hapus dengan **Kosongkan daftar**.

Daftar ini menampilkan host dan ukurannya, tidak pernah alamat halaman, kata pencarian atau nama file. Daftar ini hanya disimpan di komputer ini. StarkLLM tidak mengirim data penggunaan (telemetri) dalam mode apa pun.

Program yang tidak dikendalikan StarkLLM, seperti Ollama itu sendiri, Docker atau browser Anda sendiri, tidak ada dalam daftar ini.

Log mesin StarkLLM menyebut dokumen hanya dengan nomor, bukan dengan nama atau foldernya. Log mesin tanpa Docker hanya menyimpan tiga kali terakhir mesin itu dimulai.
