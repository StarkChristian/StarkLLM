---
title: Akun dan perlindungan
summary: Ubah kata sandi Anda, dan kunci dokumen serta chat Anda di komputer ini dengan Perlindungan, kunci pemulihan, dan frasa sandi opsional.
keywords: akun, kata sandi, ubah kata sandi, ganti kata sandi, nama pengguna, perlindungan, enkripsi, kunci, buka kunci, kunci pemulihan, frasa sandi, BitLocker, keamanan, laptop hilang
---

Dengan akun Anda, Anda masuk ke StarkLLM. **Perlindungan** mengunci dokumen Anda dan teks yang disimpan StarkLLM tentang dokumen itu, sehingga orang yang menyalin file dari komputer ini hanya melihat data yang diacak.

## Akun Anda {#account}

Buka **Pengaturan** > **Akun**.

- **Nama pengguna** menampilkan nama yang Anda pakai untuk masuk. Nama ini tidak dapat diubah setelah pendaftaran.
- Untuk mengubah kata sandi, masukkan **Kata Sandi Saat Ini**, lalu **Kata Sandi Baru** dua kali, dan klik **Ubah Kata Sandi**. Kata sandi baru memerlukan sedikitnya 6 karakter.

## Lindungi data Anda {#protection}

Buka **Pengaturan** > **Perlindungan dan cadangan** > **Perlindungan**. Perlindungan memerlukan aplikasi desktop, dan hanya administrator StarkLLM ini yang dapat mengubahnya. Kuncinya disimpan di penyimpanan kunci Windows akun Anda, sehingga Anda tidak perlu mengetik kata sandi setiap hari.

### Aktifkan perlindungan

1. Klik **Aktifkan perlindungan**.
2. StarkLLM menampilkan **Kunci pemulihan Anda** satu kali. Catat atau salin kunci itu, dan simpan jauh dari komputer ini. Kunci itu satu-satunya jalan masuk kembali jika Anda menginstal ulang Windows atau pindah ke komputer baru.
3. Centang **Saya sudah mencatat kunci pemulihan dan menyimpannya di tempat yang aman** lalu klik **Lanjutkan**.
4. Di bawah **Periksa sebelum mengaktifkan**, StarkLLM memberitahukan berapa banyak dokumen dan teks yang akan dikunci. Klik **Kunci semuanya sekarang**.
5. Biarkan StarkLLM tetap terbuka selama bekerja. Jika berhenti, buka lagi: tidak ada yang hilang, dan Anda dapat melanjutkan.

Sebelum mengunci, StarkLLM menyimpan **Salinan pengaman** datanya. Setelah Anda memeriksa bahwa chat dan dokumen Anda dapat dibuka, klik **Hapus salinan pengaman**.

Bagian **Apa artinya bagi Anda** mencantumkan apa yang dilindungi dan apa yang tidak. File di folder basis pengetahuan Anda, misalnya, adalah file Anda sendiri dan tetap seperti adanya.

### Opsi lainnya

- **Frasa sandi saat mulai**: StarkLLM dapat meminta frasa sandi (sedikitnya 12 karakter) setiap kali dibuka. Dengan begitu, orang yang memakai akun Windows Anda yang sedang terbuka juga memerlukan frasa sandi itu. Frasa sandi tidak pernah disimpan; jika Anda lupa, kunci pemulihan Anda membuka StarkLLM.
- **Indeks pencarian terkunci**: **Kunci indeks pencarian** juga menyembunyikan data pencarian dan nama file yang disimpan bersamanya. Ini memerlukan lebih banyak memori selama StarkLLM berjalan.
- **Enkripsi drive Windows (juga disarankan)**: aktifkan BitLocker atau Enkripsi perangkat di Pengaturan Windows. Ini melindungi hal yang tidak dapat dilindungi StarkLLM, seperti nama file dan program itu sendiri.

### Buka kunci StarkLLM

Jika **Perlindungan** menampilkan **Terkunci**, klik **Buka kunci dengan penyimpanan kunci Windows**. Jika Anda menetapkan frasa sandi saat mulai, masukkan frasa itu lalu klik **Buka kunci dengan frasa sandi**. Di komputer baru atau akun Windows baru, masukkan kunci pemulihan Anda lalu klik **Buka kunci dengan kunci pemulihan**.

> **Catatan:** Tanpa kunci pemulihan dan tanpa akun Windows Anda, dokumen yang dilindungi tidak dapat dibuka oleh siapa pun.

**Nonaktifkan perlindungan** menulis kembali dokumen dan chat Anda sebagai file dan teks biasa.

## Kunci StarkLLM dengan Windows Hello {#app-lock}

Di aplikasi desktop, Anda dapat mengunci StarkLLM itu sendiri, sehingga chat dan dokumen Anda tetap tersembunyi saat orang lain duduk di depan komputer Anda. Secara bawaan, fitur ini nonaktif.

1. Buka **Pengaturan** > **Perlindungan dan cadangan** > **Perlindungan**.
2. Aktifkan **Kunci StarkLLM dengan Windows Hello**. Windows Hello terbuka dan meminta Anda mengonfirmasi. Menonaktifkannya juga meminta konfirmasi.
3. Di bawah **Kunci lagi setelah**, pilih **1 menit**, **5 menit**, **15 menit**, atau **1 jam**.

StarkLLM meminta Windows Hello saat dimulai dan setelah Anda pergi: saat Anda tidak menggunakan komputer, atau jendelanya diminimalkan atau ditutup, selama waktu yang Anda pilih. Saat komputer dikunci atau masuk mode tidur, StarkLLM langsung terkunci. Sampai Anda mengonfirmasi, StarkLLM tetap terkunci; tombol di halaman kunci akan bertanya lagi.

Selama StarkLLM terkunci, halaman berjudul “StarkLLM terkunci” menutupi seluruh jendela: “Chat dan dokumen Anda tetap tersembunyi sampai Anda membuka kuncinya.” Tekan **Buka kunci dengan Windows Hello** untuk melanjutkan. Aplikasi tetap berjalan di bawah halaman itu, dan tidak ada ketikan Anda yang hilang. Ponsel yang Anda sandingkan tidak dapat menggunakan StarkLLM selama waktu ini: ponsel menyatakan bahwa StarkLLM di komputer terkunci dan Anda perlu membuka kuncinya di sana, dan ponsel menyimpan pertanyaan yang sedang menunggu.

StarkLLM tidak pernah menyimpan PIN, kata sandi, atau sidik jari Anda; Windows Hello yang memintanya. Jika Windows Hello belum disiapkan di komputer ini, pengaturan itu menjelaskan cara menyiapkannya dan tetap nonaktif. Kunci ini menyembunyikan StarkLLM dan menutup akses ponsel Anda; kunci ini tidak mengenkripsi apa pun. Mengenkripsi data Anda adalah **Perlindungan** terpisah yang dijelaskan di atas. Jika Windows Hello berhenti berfungsi saat StarkLLM terkunci, kunci komputer (tombol Windows + L) lalu masuk lagi ke Windows: StarkLLM terbuka.
