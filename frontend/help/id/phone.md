---
title: Menggunakan StarkLLM dari ponsel Anda
summary: Sandingkan aplikasi StarkLLM untuk Android dengan komputer ini untuk bertanya tentang dokumen Anda dan mengirim foto surat, di rumah maupun di luar rumah.
keywords: ponsel, HP, android, seluler, aplikasi, sandingkan, hubungkan, kode QR, jaringan rumah, wifi, di luar rumah, relay, foto, kamera, pendamping
---

Dengan aplikasi StarkLLM untuk Android, Anda dapat bertanya tentang dokumen Anda dan mengirim foto surat dari ponsel. Dokumen Anda dan model AI tetap berada di komputer ini: ponsel terhubung ke komputer ini, terenkripsi, dan hanya setelah Anda menyandingkannya. Koneksi ponsel diatur di aplikasi desktop, di **Pengaturan** > **Ponsel**.

## Menyandingkan ponsel Anda {#phone}

1. Instal aplikasi StarkLLM di ponsel Android Anda. Untuk saat ini aplikasinya masih dalam pengujian tertutup di Google Play; halaman **Ponsel** menjelaskan cara ikut serta.
2. Hubungkan ponsel ke Wi-Fi yang sama dengan komputer ini.
3. Di komputer, buka **Pengaturan** > **Ponsel**. Di samping **Izinkan ponsel di jaringan rumah**, klik **Aktifkan**. Jika Windows bertanya apakah StarkLLM boleh dijangkau di jaringan, izinkan hanya untuk jaringan pribadi (rumah Anda).
4. Di bawah **Sandingkan ponsel**, klik **Tampilkan kode QR** dan pindai dengan aplikasi StarkLLM. Kode ini berlaku satu kali dan hanya untuk waktu singkat; jika sudah kedaluwarsa, tampilkan kode baru.
5. Ponsel dan komputer sekarang menampilkan enam angka yang sama. Jika cocok, klik **Izinkan** di komputer. Ponsel baru disandingkan setelah Anda mengizinkannya, dan **Jangan izinkan** menolaknya. Jika Anda tidak melakukan apa pun selama dua menit, penyandingan berhenti.

Tampilkan kode QR hanya kepada ponsel Anda sendiri: siapa pun yang memindainya dapat menggunakan StarkLLM dari jaringan rumah Anda. Hingga sepuluh ponsel dapat disandingkan.

### Jika ponsel tidak membaca kodenya {#qr-tips}

- Pegang ponsel dengan stabil, dengan seluruh kode di dalam gambar, tidak terlalu dekat dan tidak terlalu jauh.
- Layar yang sangat terang bisa membuat kode tidak terbaca. Buat layar komputer sedikit lebih gelap.
- Kode di komputer berukuran besar dan memiliki tepi putih. Biarkan tepinya kosong: jangan menutupinya, dan jangan membuat jendela begitu sempit sehingga kodenya menjadi kecil.
- Setelah sekitar sepuluh detik tanpa hasil, aplikasi juga menyarankan ini. Anda juga dapat menutup kamera dan menekan **Tempel tautan**. Di komputer, **Salin tautan** di bawah kode memberikan tautan yang sama dengan kodenya. Tautan ini hanya berlaku sekali, seperti kodenya, jadi gunakan hanya untuk ponsel Anda sendiri.
- Jika komputer tidak menerima ponsel, aplikasi memberi tahu Anda. Tekan **Pindai lagi** untuk membuka kamera sekali lagi. Jika kodenya sudah kedaluwarsa, tampilkan kode baru di komputer.
- Kamera hanya terbuka saat Anda menekan tombol untuk memindai, tidak dengan sendirinya.

### Apa yang boleh dilakukan ponsel

Setiap ponsel yang disandingkan tercantum di bawah **Ponsel yang disandingkan**. Di bawah **Ponsel ini boleh:** pilih:

- **Hanya bertanya**: membaca ruang kerja, chat, kotak masuk dan tenggat, serta mengajukan pertanyaan. Tidak mengubah apa pun.
- **Bertanya dan mengirim dokumen**: juga mengirim foto dan dokumen, menghapus chat dan menandai tenggat sebagai selesai.
- **Bertanya, mengirim, dan mengelola komputer ini**: juga memulai pencadangan dan dapat mengalihkan StarkLLM ke offline sepenuhnya. Ponsel meminta sidik jari Anda lebih dulu.

**Hapus** memutuskan koneksi sebuah ponsel saat itu juga. Ponsel itu tidak dapat lagi menjangkau StarkLLM sampai Anda menyandingkannya lagi.

### Mengirim foto atau dokumen

Ponsel mengirim dokumen atau foto ke komputer ini, dan komputer membacanya. Aplikasi memberi tahu Anda hasilnya:

- Saat komputer sudah membacanya: “komputer sudah membacanya. Sekarang Anda dapat bertanya tentangnya.”
- Saat komputer tidak dapat membacanya: “komputer tidak dapat membaca file ini.” Pesan ini tetap di layar sampai Anda menutupnya, karena tidak ada pertanyaan yang akan menemukan dokumen itu.
- File yang lebih besar dari 100 MB tidak dikirim. Aplikasi langsung memberi tahu: “File ini lebih besar dari 100 MB, jadi komputer tidak menerimanya.”
- Di chat, dokumen yang Anda lampirkan tampil sebagai label kecil berisi namanya di atas kotak pesan sampai jawaban atas pertanyaan Anda berikutnya datang. Dokumen itu ikut bersama pertanyaan tersebut, jadi komputer melihatnya lebih dulu.

Foto dibaca di komputer, dalam bahasa yang diatur di [Membaca foto dan hasil pindai](help:letters-in#ocr). Jika angka dalam sebuah jawaban mungkin berasal dari foto atau hasil pindai, aplikasi menampilkan sebuah baris di bawah jawaban pertama tentangnya dan di halaman sumbernya: “Dibaca dari gambar: mohon periksa jumlah, tanggal dan angka dengan dokumen aslinya.”

### Tenggat dan pengingat di ponsel

Ponsel menampilkan tenggat yang ditemukan komputer. Ponsel juga menyimpan tenggat 30 hari ke depan, agar pengingat tetap datang saat komputer mati. **Selesai** di ponsel juga menandai tenggat sebagai selesai di komputer, untuk ponsel yang boleh mengirim dokumen. Di aplikasi, di bawah **Pengingat tenggat**, Anda dapat mengaktifkan pengingat. Saat ponsel berada di rumah, ponsel bertanya ke komputer setiap beberapa jam. Saat komputer mati, pengingat tetap datang, dari daftar yang terakhir dibaca ponsel. Tidak ada akun cloud yang digunakan.

### Di luar rumah

Saat koneksi ponsel aktif, Anda juga dapat mengaktifkan **Ponsel di luar rumah**. Lalu centang **Juga di luar rumah (langsung atau melalui relay)** untuk setiap ponsel yang boleh menggunakannya. Ponsel itu lalu menjangkau komputer ini dari jaringan lain: secara langsung jika jaringannya mengizinkan, jika tidak melalui relay StarkLLM. Koneksinya tetap terenkripsi dari ponsel sampai ke komputer ini; relay hanya meneruskan data terenkripsi dan tidak pernah melihat pertanyaan, jawaban atau dokumen.

Dua pilihan lagi muncul: **Coba koneksi langsung lebih dulu (lebih cepat; relay tetap menjadi cadangan)**, dan **Buka port di router untuk koneksi langsung (UPnP / NAT-PMP)**, yang nonaktif kecuali Anda mengaktifkannya.

### Jika ponsel tidak dapat terhubung

- Ponsel hanya menjangkau StarkLLM selama komputer ini menyala dan StarkLLM sedang berjalan.
- Dalam mode privasi Offline dan Rahasia, koneksi ponsel ditutup. Beralihlah kembali ke **Online** untuk menggunakannya lagi. Lihat [Mode privasi](help:privacy).
- Klik **Nonaktifkan** di samping **Izinkan ponsel di jaringan rumah** untuk menutup koneksi bagi semua ponsel.
- Aplikasi yang terbuka menyadari dalam sekitar 15 detik jika komputer tidak ada, sudah kembali, atau telah menghapus ponsel. Jika komputer menghapus ponsel, aplikasi memberi tahu bahwa ponsel tidak lagi disandingkan, dan Anda menyandingkannya lagi.
