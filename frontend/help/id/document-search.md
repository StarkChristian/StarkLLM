---
title: Pengaturan pencarian dokumen
summary: Atur cara StarkLLM menemukan bagian teks yang tepat dalam dokumen Anda, dan tambahkan pemeringkat ulang opsional untuk hasil pencarian yang lebih baik.
keywords: pencarian dokumen, cari dokumen, pengaturan pencarian, retrieval, RAG, pencarian hibrida, pencarian kata kunci, penulisan ulang pertanyaan, pemadatan konteks, pemeringkat ulang, reranker, kutipan, jawaban lebih baik
---

Sebelum StarkLLM menjawab pertanyaan tentang dokumen Anda, StarkLLM mencari bagian teks yang paling cocok di dalamnya dan memberikannya kepada model AI. Di halaman ini Anda dapat mengatur pencarian itu. Pengaturan standar cocok untuk kebanyakan orang.

## Pengaturan pencarian {#rag}

Buka **Pengaturan** > **Dokumen dan surat** > **Pencarian dokumen**. Buka bagian **Untuk ahli**. Semua tombol aktif sampai Anda mengubahnya:

- **Cari berdasarkan kata dan makna**: menggabungkan pencarian menurut makna dengan pencarian kata-kata persis Anda. Ini membantu untuk nama, angka, dan kata yang jarang.
- **Ungkapkan pertanyaan dengan kata lain**: model AI menulis beberapa versi lain dari pertanyaan Anda, sehingga bagian teks dengan kata-kata berbeda juga ditemukan. Ini memakan sedikit waktu tambahan. Ini tidak dipakai selama pencarian web aktif.
- **Lewati kalimat yang berulang**: menghapus kalimat yang muncul lebih dari sekali dalam bagian teks yang ditemukan, sebelum diberikan kepada model AI.

Perubahan langsung berlaku. Pengaturan ini disimpan di komputer ini dan berlaku untuk pertanyaan Anda berikutnya.

Jika jawaban datang lambat di komputer lama, coba nonaktifkan **Ungkapkan pertanyaan dengan kata lain**. Jika jawaban melewatkan fakta yang ada dalam dokumen Anda, periksa apakah **Cari berdasarkan kata dan makna** aktif.

## Pemeringkat ulang {#reranker}

Di bagian atas halaman terdapat **Pencarian lebih baik dengan pemeringkat ulang (opsional)**. Pemeringkat ulang adalah langkah pencarian kedua di komputer ini: sebuah model kecil yang memahami banyak bahasa membaca bagian teks terbaik bersama pertanyaan Anda dan menempatkan yang paling cocok di urutan pertama.

1. Pilih **Unduh** (tombol menampilkan ukurannya). Ini diperlukan satu kali dan hanya berfungsi selama [mode privasi](help:privacy#levels) diatur ke Online.
2. Setelah siap, halaman ini menampilkan **Terinstal dan sedang dipakai** dan menunjukkan berapa lama pencarian terakhir berlangsung.

Setelah diunduh, pemeringkat ulang bekerja sepenuhnya offline, dan tidak ada apa pun tentang Anda atau dokumen Anda yang dikirim. Tanpa pemeringkat ulang, pencarian bekerja persis seperti sebelumnya.

Jika komputer sedang terlalu lambat untuk pemeringkat ulang, StarkLLM mencari tanpanya dan mencoba lagi nanti. Jika pemeringkat ulang tidak dapat dijalankan, halaman ini memberitahukannya: pilih **Hapus** lalu unduh lagi. **Hapus** juga menghapusnya jika Anda tidak lagi menginginkannya.

> **Catatan:** Pemeringkat ulang dipakai bersama oleh setiap akun di komputer ini. Hanya pemilik komputer (akun administrator) yang dapat mengunduh atau menghapusnya.

Untuk folder yang dicari, lihat [Basis pengetahuan](help:knowledge-base#kb).
