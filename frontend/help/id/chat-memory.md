---
title: Chat panjang dan memori chat
summary: Lihat seberapa banyak memori AI yang terisi oleh sebuah chat, ringkas chat yang panjang, dan atur kapan StarkLLM melakukannya sendiri.
keywords: token, konteks, ukuran konteks, memori percakapan, memori chat, chat panjang, ringkasan, ringkas, meringkas, padatkan, lupa, pengukur, pengaturan chat
---

Model AI hanya dapat membaca teks dalam jumlah terbatas sekaligus: ukuran konteksnya, dihitung dalam token (masing-masing kira-kira tiga perempat kata). Pertanyaan Anda, instruksi, kutipan dari dokumen Anda, dan chat sejauh ini semuanya harus muat di dalamnya.

## Pengukur memori {#meter}

Di bawah model AI di bilah sisi, sebuah batang kecil menunjukkan seberapa banyak ukuran konteks model saat ini yang terisi oleh chat pada jawaban terakhir, misalnya “6.2k / 16k · 38 %”. Arahkan kursor ke batang itu untuk melihat apa yang mengisinya: riwayat chat, dokumen, ringkasan chat, dan instruksi. Klik untuk membuka ringkasan chat.

## Ringkasan chat yang panjang {#summary}

Saat memori hampir penuh, StarkLLM menulis ringkasan singkat dari bagian chat yang lebih lama untuk AI: hal yang Anda minta untuk dipatuhi, fakta yang Anda berikan, tujuan, keputusan, dokumen, dan pertanyaan yang belum terjawab. Pesan Anda tetap ada di chat; hanya apa yang dibaca AI yang berubah. Sebuah garis di chat menunjukkan di mana ringkasan berakhir.

- Di bawah sebuah jawaban, pilih **Ringkas semua sampai di sini** untuk melakukannya sendiri.
- Di jendela ringkasan, Anda dapat membaca dan memperbaiki ringkasan, mengurungkannya dengan **Urungkan ringkasan**, atau memilih **Mulai chat baru dengan ringkasan ini**.

StarkLLM membandingkan angka dan tanggal dalam ringkasan dengan pesan Anda. “(?)” setelah sebuah angka berarti angka itu tidak ditemukan di sana: mohon periksa. Jika sebuah pesan di chat tampak seperti penipuan, ringkasan mencatatnya di bawah **Peringatan**. Ringkasan tetap bisa melewatkan sesuatu, jadi sematkan hal yang penting.

Apakah Anda sedang mengerjakan pidato atau surat dalam chat yang panjang? Tanyakan “Tampilkan seluruh pidato seperti adanya sekarang”. StarkLLM lalu menampilkan versi terbaru kata demi kata seperti yang ada di chat; AI tidak menulisnya ulang. Perubahan yang Anda minta tetapi belum ada disebutkan di bawahnya. Ini berfungsi jika chat memuat sedikitnya dua versi teks itu, ruang kerja tidak memiliki dokumen, dan Anda tidak meminta hal lain. Jika tidak, AI yang menjawab, dan kata-katanya bisa berbeda: bandingkan dengan versi sebelumnya.

## Sematkan hal yang harus tetap ada {#pins}

Beberapa hal harus sampai ke AI kata demi kata, seperti pasal kontrak atau alamat yang persis. Pilih pin di bawah sebuah pesan: pesan itu lalu tetap utuh dalam apa yang dibaca AI, juga dalam chat yang sangat panjang. Di jendela ringkasan, Anda dapat melihat pesan yang disematkan, melepas sematannya, dan menyematkan dokumen dari ruang kerja: AI diberi tahu tentang dokumen itu pada setiap pertanyaan, dan kutipannya diutamakan saat StarkLLM mencari. Hingga 10 pesan dan 5 dokumen dapat disematkan dalam satu chat.

## Pengaturan untuk chat {#settings}

Buka **Pengaturan** > **Jawaban dan model AI**. Di sana Anda memilih apakah akan **Ringkas chat panjang secara otomatis**. Pilihan lainnya ada di bagian **Untuk ahli**:

- **Kapan chat panjang diringkas**: seberapa penuh memori harus terisi (bawaan 75 %).
- **Pertanyaan terbaru yang disimpan kata demi kata**: sebanyak itu pertanyaan beserta jawabannya tidak pernah diringkas (bawaan 3).
- **Seberapa banyak AI membaca sekaligus**: ukuran konteks model saat ini. StarkLLM tidak pernah melebihi batas yang diizinkan komputer ini. Lebih besar berarti AI membaca lebih banyak sekaligus, tetapi memerlukan lebih banyak memori dan menjawab lebih lambat.
