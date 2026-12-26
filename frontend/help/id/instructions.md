---
title: Instruksi dan templat prompt
summary: Beri tahu StarkLLM tentang diri Anda dan cara menjawab yang Anda inginkan, beri ruang kerja peran sendiri, dan gunakan kembali prompt dengan templat prompt.
keywords: instruksi khusus, profil, persona, prompt sistem, instruksi ruang kerja, peran, nada, gaya, templat prompt, templat, variabel, gunakan kembali prompt
---

Instruksi mengubah cara StarkLLM menjawab tanpa Anda harus mengulang hal yang sama di setiap pesan. Instruksi khusus berlaku di mana saja; instruksi ruang kerja hanya berlaku di satu ruang kerja.

## Instruksi khusus {#instructions}

Buka **Pengaturan** > **Jawaban dan model AI** > **Tentang Anda dan cara menjawab**. Ada dua kolom:

- **Tentang Anda**: hal yang perlu diketahui StarkLLM tentang Anda, misalnya pekerjaan Anda atau kota tempat tinggal Anda.
- **Cara StarkLLM seharusnya menjawab**: misalnya “Selalu jawab dengan singkat”, “Gunakan poin-poin” atau “Gunakan nada formal”.

Pilih **Simpan Instruksi**. Instruksi ini dipakai untuk jawaban akun Anda di setiap ruang kerja.

## Instruksi untuk satu ruang kerja {#workspace}

Sebuah ruang kerja dapat memiliki peran sendiri, misalnya asisten pemrograman, analis hukum atau guru bahasa.

1. Beralihlah ke ruang kerja yang ingin Anda ubah. Halaman ini selalu bekerja pada ruang kerja yang aktif dan menampilkan namanya.
2. Buka **Pengaturan** > **Jawaban dan model AI** > **Instruksi untuk ruang kerja ini**.
3. Tulis instruksinya di **Prompt Sistem Ruang Kerja**.
4. Pilih **Simpan Instruksi**.

Instruksi ini berlaku untuk semua pesan baru di ruang kerja ini. Instruksi khusus Anda juga tetap berlaku. Untuk kembali ke perilaku normal StarkLLM, kosongkan kolomnya dan pilih **Simpan Instruksi** lagi.

Jika tidak ada ruang kerja yang aktif, halaman ini meminta Anda beralih ke salah satu ruang kerja terlebih dahulu.

## Templat prompt {#templates}

Templat prompt adalah teks yang sering Anda gunakan, disimpan agar dapat disisipkan dengan dua klik.

1. Di chat, pilih tombol **+** di samping kotak pesan, lalu **Tambah templat prompt**.
2. Di **Templat Prompt**, pilih **Buat**.
3. Masukkan **Judul**, **Isi Prompt** dan, jika mau, **Tag (opsional)** yang dipisahkan dengan koma.
4. Pilih **Simpan Templat**.

Untuk menggunakan templat prompt, klik templat itu di daftar. Teksnya ditambahkan ke kotak pesan, setelah apa pun yang sudah Anda ketik. Anda masih dapat mengubahnya sebelum mengirim.

Templat prompt dapat berisi bagian kosong dalam kurung kurawal ganda, misalnya `{{customer}}` atau `{{date}}`. Saat Anda memilih templat prompt seperti itu, StarkLLM meminta Anda mengisi setiap bagian kosong (**Isi Variabel Templat**); pilih **Sisipkan Prompt** untuk menambahkan teks yang sudah jadi.

Gunakan **Cari templat...** untuk menemukan templat prompt berdasarkan judul atau tagnya. **Edit** mengubah templat prompt; **Hapus** menghapusnya setelah Anda mengonfirmasi.
