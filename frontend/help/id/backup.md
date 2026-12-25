---
title: Cadangan dan pemulihan
summary: Buat cadangan terenkripsi dari semua dokumen, chat, dan pengaturan Anda, cadangkan otomatis setiap minggu, dan pulihkan cadangan.
keywords: cadangan, mencadangkan, memulihkan, pemulihan, cadangan terenkripsi, cadangan otomatis, frasa sandi, flashdisk, drive USB, NAS, folder cloud, starkbackup, zip, salinan, pulihkan data, backup
---

Cadangan adalah satu file berisi semua dokumen, chat, dan pengaturan Anda. Simpan di drive USB, NAS, atau folder cloud, jauh dari komputer ini. Cadangan dibuat di **Pengaturan** > **Perlindungan dan cadangan** > **Cadangan & Pemulihan**. Hanya administrator StarkLLM ini yang dapat membuat atau memulihkan cadangan.

## Buat dan pulihkan cadangan {#backup}

### Buat cadangan terenkripsi

1. Di bawah **Cadangan terenkripsi**, masukkan frasa sandi sedikitnya 12 karakter dua kali.
2. Klik **Buat cadangan**. StarkLLM membuat cadangan dan langsung mengujinya dengan memulihkannya ke folder sementara dan membandingkannya dengan data Anda.
3. Setelah pengujian berhasil, klik **Simpan file cadangan…** dan pilih tempat menyimpannya.

Catat frasa sandinya. Jika hilang, tidak ada yang dapat membuka cadangan itu, termasuk kami.

Anda dapat membuat cadangan selagi StarkLLM masih membaca dokumen. Jika indeks pencarian sedang dipakai saat itu, halaman ini memberitahukan bahwa cadangan tidak dibuat: coba lagi sebentar kemudian. Jika halaman ini memberitahukan bahwa indeks pencarian tampaknya rusak, tutup StarkLLM sepenuhnya lalu buka lagi: StarkLLM kemudian memeriksa indeks pencarian dan mencoba memperbaikinya. Jika itu gagal, cadangan terenkripsi dibuat tanpa indeks pencarian, dan halaman ini memberitahukannya: dokumen, chat, dan pengaturan ada di dalamnya, memori yang disimpan tidak. Untuk mendapatkan kembali indeks pencarian yang berfungsi, pulihkan cadangan ini: StarkLLM kemudian membaca semua dokumen lagi, dan ini bisa memakan waktu. Salinan tanpa indeks pencarian memiliki “-no-index” dalam nama filenya, dan cadangan otomatis selalu menyimpan salinan lengkap yang terbaru.

### Cadangkan otomatis

Di aplikasi desktop, **Cadangan otomatis** membuat cadangan terenkripsi seminggu sekali ke folder yang Anda pilih, lalu mengujinya.

1. Di bawah **Aktifkan cadangan otomatis**, klik **Pilih folder…** dan pilih foldernya, misalnya di drive USB atau folder jaringan.
2. Tentukan **Jumlah salinan yang disimpan**. Jika jumlahnya lebih, file cadangan StarkLLM yang paling lama diganti. Isi lain di folder itu tidak disentuh.
3. Masukkan frasa sandi dua kali lalu klik **Aktifkan cadangan otomatis**.

Frasa sandi disimpan terkunci di penyimpanan kunci Windows akun Anda, sehingga StarkLLM dapat membuat cadangan tanpa bertanya. Catat juga frasa sandi itu: setelah menginstal ulang Windows atau di komputer lain, Anda memerlukannya untuk membuka cadangan. Folder cloud tidak menjadi masalah, karena file cadangan terenkripsi.

Halaman ini menampilkan cadangan terakhir dan berikutnya. **Cadangkan sekarang** langsung membuat satu cadangan, **Nonaktifkan** menghentikan cadangan mingguan. Jika cadangan gagal, misalnya karena drive USB tidak terhubung, halaman ini memberitahukan sebabnya dan StarkLLM mencoba lagi nanti.

### Uji file cadangan

Di bawah **Uji file cadangan**, pilih file cadangan, masukkan frasa sandinya, lalu klik **Uji cadangan**. StarkLLM membukanya ke folder sementara dan memeriksanya. Data Anda tidak diubah.

### Pulihkan dari cadangan

> **Catatan:** Pemulihan mengganti semua dokumen, chat, dan pengaturan Anda saat ini dengan isi cadangan.

1. Di bawah **Pulihkan dari cadangan**, pilih file cadangan dan masukkan frasa sandinya.
2. Centang **Saya mengerti bahwa ini mengganti data saya saat ini** lalu klik **Pulihkan**.
3. StarkLLM menguji file itu lebih dulu. File yang rusak, file yang diubah, atau frasa sandi yang salah ditolak, dan tidak ada yang berubah.
4. Jika StarkLLM memintanya, tutup StarkLLM sepenuhnya lalu buka lagi untuk menyelesaikan pemulihan.

Data Anda dari sebelum pemulihan disimpan terpisah di komputer ini. Setelah Anda memeriksa data yang dipulihkan, klik **Hapus data lama**. Jika perlindungan aktif, StarkLLM mungkin menampilkan **Kunci pemulihan baru untuk komputer ini**: catat kunci itu, karena hanya ditampilkan satu kali.

### Cadangan lama (.zip)

**Cadangan lama (.zip)** membuat dan memulihkan jenis cadangan yang lama, tanpa frasa sandi, dengan **Unduh Cadangan** dan **Pilih File .zip Cadangan**. Memulihkan file seperti itu menimpa semua data Anda saat ini dan tidak dapat diurungkan. Sebaiknya pakai cadangan terenkripsi. Jaga file seperti itu serahasia dokumen Anda.
