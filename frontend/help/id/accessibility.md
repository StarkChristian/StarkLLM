---
title: Keyboard, pembaca layar, dan warna
summary: Gunakan StarkLLM hanya dengan keyboard, dengan pembaca layar, dan dalam kontras tinggi: apa yang dilakukan aplikasi untuk Anda.
keywords: aksesibilitas, keyboard, pembaca layar, NVDA, Narrator, VoiceOver, tab, fokus, kontras tinggi, kontras, ukuran teks
---

StarkLLM dapat digunakan tanpa mouse dan dengan pembaca layar. Halaman ini menjelaskan apa yang bisa diharapkan. Tombol-tombolnya tercantum di [Pencarian dan pintasan keyboard](help:search#shortcuts). Belum semua pembaca layar dan semua susunan perangkat dicoba: jika ada yang sulit bagi Anda, mohon beri tahu kami ([Mengirim pertanyaan atau saran](help:support#support)).

## Hanya dengan keyboard {#keyboard}

- `Tab` dan `Shift+Tab` berpindah di antara tombol dan kolom isian. Yang sedang mendapat fokus diberi garis tepi.
- Sebuah jendela tetap di depan selama terbuka: `Tab` tidak keluar darinya. `Esc` hanya menutup jendela paling atas, dan fokus kembali ke tombol yang Anda pakai.
- Selama rapat direkam, `Esc` tidak melakukan apa pun: perekaman terus berjalan, dan perekam serta jendela Dokumen di bawahnya tetap terbuka. Jeda atau hentikan dengan tombol pada perekam.
- Di **Cari semuanya** (`Ctrl+K`), `Enter` pada hasil yang Anda capai dengan `Tab` membuka hasil itu.
- Setelah Anda mengganti nama, memindahkan, menandai selesai, atau membuang chat atau surat, fokus pindah ke baris itu atau baris di sebelahnya, sehingga Anda dapat melanjutkan dari sana.
- Saat tugas web mengajukan pertanyaan, pertanyaan itu mengambil fokus (bukan salah satu tombolnya, sehingga `Enter` yang dimaksudkan untuk kotak pesan tidak menjawabnya tanpa sengaja). Setelah Anda menjawab, fokus pindah ke kotak pesan. `Esc` membatalkan penyuntingan pesan yang sudah Anda kirim.
- Di jendela sempit, menu samping terbuka dari tombol menu; saat Anda memilih halaman atau chat, fokus kembali ke tombol itu.
- Untuk berbicara dengan keyboard, tekan `Ctrl+Shift+Space` untuk membuka **Bicara** (lihat [Bicara](help:talk#start)); tahan tombol spasi pada **Tahan untuk bicara**, tekan `Enter` padanya sekali untuk mulai dan sekali lagi untuk mengirim, atau aktifkan **Ketuk untuk mulai dan berhenti**. `Esc` menghentikan, dan `Esc` kedua menutup panel. Dengan **Selalu konfirmasi sebelum mengirim**, fokus pindah ke **Kirim**: `Enter` mengirim, `Esc` membatalkan.

## Dengan pembaca layar {#screen-reader}

- Jawaban baru dibacakan sekali, setelah selesai, bukan kata demi kata selagi ditulis. Awal yang lambat (model sedang dimuat, pesan lama sedang diringkas) diumumkan sekali.
- Sebuah jawaban membawa bahasa dan arahnya sendiri: jawaban bahasa Persia di jendela berbahasa Inggris dibacakan dalam bahasa Persia. Nama-nama di daftar bahasa dibacakan dalam bahasanya masing-masing.
- Saat Anda merekam suara, pembaca layar diberi tahu sekali bahwa StarkLLM sedang mendengarkan; jam yang menghitung detik hanya ditampilkan, tidak dibacakan.
- Tombol-tombol di daftar chat, surat, dan tenggat dijelaskan dengan judul barisnya, sehingga Anda mendengar tombol itu milik baris yang mana.
- Setiap kolom isian memiliki label, juga kolom kata sandi saat Anda menambahkan akun email. Di **Tanya Lucy**, kotak jawaban tetap diam selagi jawaban ditulis, dan jawaban yang sudah selesai dibacakan sekali.

## Warna, kontras, dan ukuran {#contrast}

- Kolom teks, daftar, dan kotak pencarian memiliki tepi yang menonjol dari halaman di setiap tema, dan kata-kata peringatan berwarna kuning kecokelatan cukup gelap untuk dibaca di setiap permukaan.
- Di jendela sempit, panel menyesuaikan dengan lebarnya. Tabel lebar dalam sebuah jawaban digulir di dalam kotaknya sendiri, bukan halamannya.
- Ukuran teks dan tema dijelaskan di [Tema dan ukuran teks](help:appearance#themes). Baris dalam bahasa Persia atau Arab tetap pada urutannya, juga dengan tanggal.
- Dalam mode kontras tinggi Windows, sakelar mempertahankan warnanya sendiri, sehingga kenop dan keadaan “aktif” tetap terlihat.
