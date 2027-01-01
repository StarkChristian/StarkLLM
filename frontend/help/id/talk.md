---
title: Bicara
summary: Berbicara dengan StarkLLM dan dengarkan jawabannya. Suaranya adalah suara komputer, dan berjalan di komputer Anda.
keywords: bicara, suara, berbicara, berkata, mikrofon, bacakan, jawab dengan suara, suara komputer, sela, ketuk, tombol spasi, kirim saat saya berhenti berbicara, tanpa tangan, bacakan sisanya
---

Dengan **Bicara**, Anda berbicara kepada StarkLLM dan mendengarkan jawabannya. Anda mengatakan apa yang Anda inginkan, StarkLLM menuliskannya, menjawab di chat, dan membacakan jawaban selagi ditulis. Percakapan itu disimpan seperti chat yang diketik.

## Berbincang {#start}

1. Buka sebuah chat dan klik **Bicara** (ikon gelombang suara di bawah kotak pesan). Panel Bicara terbuka di atas kotak pesan.
2. Tahan **Tahan untuk bicara**, atau tombol spasi saat tombol itu terpilih, lalu bicaralah. Panel menyatakan bahwa ia sedang mendengarkan. Lepaskan setelah selesai; tekanan yang terlalu singkat diabaikan. Menekan `Enter` pada tombol itu, atau mengekliknya dengan pembaca layar, bekerja seperti ketukan: tekanan pertama memulai dan yang kedua mengirim. Selama mikrofon terbuka, pembaca layar tetap diam, agar mikrofon tidak menangkapnya.
3. StarkLLM menuliskan apa yang Anda katakan, mengirimnya, dan menjawab. Jawabannya ditulis di chat dan dibacakan.

Anda juga dapat membuka Bicara dengan `Ctrl+Shift+Space`. Di Mac, gunakan `Cmd` sebagai pengganti `Ctrl`. Jika Bicara sudah terbuka, tombol itu mengembalikan fokus ke **Tahan untuk bicara**. Tombol itu tercantum di [Pencarian dan pintasan keyboard](help:search#shortcuts) sebagai “Bicara dengan StarkLLM”.

Sebelum dikirim, StarkLLM menunjukkan apa yang ditulisnya: “Sebentar lagi dikirim: …” dengan **Batal**. Setelah sekitar satu setengah detik, teks itu dikirim. Tekan **Batal** atau `Esc` untuk menghentikannya: tidak ada yang dikirim dan panel menyatakan “Tidak dikirim.” Menekan tombol untuk berbicara lagi juga membuang teks itu. Jika sebuah jawaban masih ditulis, juga tidak ada yang dikirim: tanyakan lagi setelah jawaban itu selesai.

Satu giliran bisa berlangsung sampai dua menit. Dengan **Tampilkan kata-kata saat saya berbicara**, Anda melihat kata-kata Anda saat berbicara; saat Anda berhenti, seluruh rekaman dituliskan sekali lagi, dan teks itulah yang dikirim. Setelah 120 detik, giliran berakhir sendiri, seolah-olah Anda melepaskan (atau mengetuk), dan apa yang Anda katakan dikirim. Jika penulisan lebih lambat daripada ucapan Anda, panel menyatakan “Penulisan lebih lambat daripada ucapan Anda…”.

## Pilih cara kerjanya {#options}

Pilihan ada di balik ikon roda gigi **Pengaturan Bicara** pada bilah Bicara, dan juga di **Pengaturan** > **Tampilan dan bahasa** > **Bahasa**:

- **Ketuk untuk mulai dan berhenti**: ketuk sekali untuk mulai dan sekali untuk mengirim, sebagai ganti menahan. Ini membantu jika Anda tidak dapat menahan sebuah tombol.
- **Kirim saat saya berhenti bicara**: secara bawaan nonaktif, dan hanya berfungsi bersama **Ketuk untuk mulai dan berhenti**. Saat aktif, StarkLLM mengirim pesan Anda ketika mendengar bahwa Anda sudah selesai, sehingga Anda tidak perlu ketukan kedua. StarkLLM menunggu sekitar 1,2 detik hening sebelum mengirim, sehingga tarikan napas singkat tidak mengakhiri giliran Anda. Biarkan nonaktif jika Anda suka berhenti sejenak untuk berpikir: dengan begitu, Anda yang menentukan kapan pesan dikirim. Jika Anda menahan tombol, melepaskannya selalu mengakhiri giliran Anda.
- **Bacakan jawaban**: secara bawaan aktif. Nonaktifkan untuk mendapat jawaban hanya sebagai teks.
- **Sela dengan berbicara**: memungkinkan Anda menghentikan suara dengan berbicara. Gunakan headphone: tanpa headphone, suara itu sendiri bisa menyela. Secara bawaan hanya aktif bila komputer dapat mencegah suara mendengar dirinya sendiri. Selama suara berbicara, StarkLLM membiarkan mikrofon terbuka agar dapat mendengar Anda mulai berbicara, dan panel menampilkan “Mikrofon menyala”. Saat Anda berbicara ketika suara sedang berbicara, giliran Anda berakhir sendiri setelah sekitar 1,2 detik hening, karena tidak ada tombol yang perlu dilepas. Hanya kerasnya suara yang diukur, dan 3 detik suara terakhir disimpan di memori agar kata-kata pertama Anda tidak hilang saat Anda menyela. Suara itu hanya disimpan selama Bicara mendengarkan, tidak pernah disimpan ke file, dan dibuang setelah setiap giliran. Tidak ada yang ditulis sampai Anda berbicara.
- **Selalu konfirmasi sebelum mengirim**: secara bawaan nonaktif. Saat aktif, teks tidak dikirim setelah jeda sejenak. Panel bertanya “Apakah ini benar? …” dan menunggu sampai Anda menekan **Kirim**; fokus sudah berada di **Kirim**, jadi `Enter` mengirimnya. **Batal** atau `Esc` membuangnya.
- **Tampilkan kata-kata saat saya berbicara**: pengaturan yang sama seperti saat Anda [mendikte](help:chat#dictation).

## Anda selalu tahu bahwa itu komputer {#computer-voice}

Suara StarkLLM adalah suara komputer, dan Bicara menyatakannya:

- Saat sesi Bicara dimulai, suara itu mengatakan: “Halo, ini StarkLLM. Saya suara AI, bukan manusia. Saya berjalan di komputer Anda.”
- Panel menulis “Anda sedang berbicara dengan program komputer (AI), bukan manusia. Suara Anda tetap di komputer ini.” selama seluruh sesi. Jika layanan AI di internet mungkin membuat jawabannya (yang Anda pilih di Pengaturan, model cloud, atau model yang tidak dapat dipastikan StarkLLM di mana berjalannya), suara itu mengatakan saat dimulai bahwa jawaban berasal dari layanan AI online. Setiap kali kata-kata Anda bisa sampai ke suatu tempat di internet, panel menambahkan “Kata-kata Anda dikirim ke … dan jawabannya berasal dari sana.” dan mencantumkan setiap tempat itu: layanan online, “layanan pencarian web” saat **Pencarian web** aktif, “situs web dari tugas web”, “alat yang Anda hubungkan”, atau “layanan AI yang mungkin online” bila StarkLLM tidak dapat memastikannya.
- **Suara komputer** ditampilkan setiap kali suara StarkLLM berbicara.
- Setelah jeda sekitar sepuluh menit, atau setelah jendela berada di latar belakang, StarkLLM mengatakan dan menulis “Ini tetap StarkLLM, sebuah program komputer.” sebelum berbicara lagi.
- Jika Anda bertanya apakah Anda sedang berbicara dengan manusia, StarkLLM diatur untuk menjawab dengan jujur: ini program komputer.

Pemberitahuan ini tidak dapat dinonaktifkan.

## Berhenti {#stop}

- Tekan `Esc` untuk menghentikan apa yang sedang berlangsung: mendengarkan, berpikir, atau berbicara. Tekan `Esc` lagi, atau klik **x**, untuk menutup panel.
- Selama suara berbicara, tekan tombol (**Sela dan bicara**) untuk menghentikannya dan langsung berbicara. Dengan **Sela dengan berbicara**, Anda juga cukup berbicara saja.
- Dalam mode ketuk, **Berhenti dan kirim** mengakhiri giliran Anda.
- Beralih ke chat lain juga menghentikan Bicara.

## Apa yang tetap di komputer Anda {#privacy}

- Suara Anda dituliskan di komputer ini dan tidak disimpan. Model pengenalan suara dan suara komputernya berjalan di komputer ini.
- Kata-kata yang Anda ucapkan menjadi teks di chat, seperti pesan yang diketik. Kata-kata itu dikirim ke tempat yang sama seperti pesan yang diketik: ke model yang Anda pilih, dan, jika Anda memilih penyedia cloud di Pengaturan, ke layanan itu. Sebuah pemberitahuan menyebutkan yang mana. Saat **Pencarian web** aktif, pertanyaan dikirim ke layanan pencarian; dengan tugas web atau alat yang terhubung, pertanyaan juga bisa sampai ke situs web dan alatnya. Panel menyebutkan setiap tempat ini.
- Jika model pengenalan suara membuat banyak kesalahan dalam bahasa Anda, panel menyatakannya sebelum Anda berbicara pertama kali dan menawarkan model yang lebih baik: tekan **Unduh**. Model hanya diunduh jika Anda setuju, dan panel menunjukkan sejauh mana unduhannya. [Mendikte](help:chat#dictation) menjelaskan lebih lanjut. Jika belum ada suara untuk bahasa Anda, jawaban hanya ditulis.
- Model pengenalan suara dan suara komputer hanya diunduh jika Anda setuju, dan setiap file diperiksa sebelum dipakai.

## Cara jawaban dibacakan {#reading}

StarkLLM membacakan jawaban yang sama dengan yang tertulis di chat. StarkLLM tidak memendekkannya dan tidak meminta model AI mengatakannya lagi dengan kata-kata lain. Jadi jawaban yang Anda dengar berisi fakta yang sama dengan jawaban yang Anda lihat.

- Jumlah uang, tanggal, nomor referensi, dan nomor telepon dibacakan persis seperti tertulis dalam jawaban.
- Nomor rekening (IBAN) dibacakan dalam kelompok empat, agar Anda dapat mencatatnya.
- Tabel dibacakan baris demi baris: kolom pertama, lalu setiap nilai dengan nama kolomnya.
- Daftar dibacakan sebagai kalimat, dan tanda format dilewati.
- Tautan dan kode program tidak dibacakan. Keduanya tetap ada di chat.

Jawaban yang panjang dibacakan sampai titik yang pas untuk berhenti. Lalu StarkLLM bertanya **Perlu saya bacakan sisanya?**, dan panel menampilkan **Bacakan sisanya**. Tekan untuk mendengar sisa jawabannya. Untuk menanyakan hal lain, tahan tombol bicara saja. Seluruh jawaban selalu tertulis di chat.

StarkLLM memakai suaranya sendiri untuk bahasa jawaban jika suara itu ada di komputer ini, jika tidak, suara bawaan komputer. Jika tidak ada suara untuk bahasa itu, jawabannya tetap hanya tertulis dan panel memberitahukannya. Anda dapat menambahkan suara di **Pengaturan** > **Tampilan dan bahasa** > **Bahasa**.

## Jika ada yang tidak berfungsi {#problems}

- Panel mengatakan StarkLLM tidak boleh memakai mikrofon: izinkan mikrofon untuk StarkLLM di pengaturan Windows (Privasi > Mikrofon) atau Mac (Privasi & Keamanan > Mikrofon).
- Mikrofon tidak ditemukan: sambungkan mikrofon, lalu coba lagi.
- Tidak ada yang terdengar: bicaralah sedikit lebih dekat ke mikrofon.
- Mikrofon tidak dapat dimulai: mungkin sedang dipakai program lain. Tutup program itu, lalu coba lagi. Jika Anda melepas tombol terlalu cepat, panel memberitahukannya: tahan tombol selama Anda berbicara.
- Model ucapan belum ada di komputer ini: model itu diunduh sekali, saat pertama kali Anda berbicara ketika StarkLLM boleh online.
- Jawaban masih ditulis: tunggu sampai selesai, lalu tanyakan lagi.
- Tidak ada jawaban: silakan coba lagi.
