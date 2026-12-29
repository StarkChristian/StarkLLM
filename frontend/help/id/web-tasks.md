---
title: Tugas web dan terminal
summary: Biarkan StarkLLM mengerjakan tugas di situs web dengan browsernya sendiri, mengulanginya sesuai jadwal, atau bekerja di folder proyek, dan selalu bertanya sebelum langkah yang berisiko.
keywords: tugas web, browser, Lucy by StarkLLM, situs web, penerbangan, tiket pesawat, harga, ambil alih, hentikan, jadwal, ulangi, terminal, folder proyek, perintah, file, pemberitahuan cookie
---

Dengan tugas web, StarkLLM bekerja di situs web untuk Anda, misalnya untuk membandingkan harga. StarkLLM menggunakan jendela browsernya sendiri, **Lucy by StarkLLM**, tidak pernah browser Anda sendiri. Tugas web dan terminal hanya berfungsi di aplikasi desktop di Windows, belum di Mac. Tugas web memerlukan mode privasi pada **Online**.

## Memulai tugas web {#start}

1. Di chat, buka menu **+** dan pilih **Tugas web** di bawah **Mode**. Sebuah label biru **Tugas web** muncul di kotak pesan.
2. Ketik tugasnya, misalnya “Cari kereta termurah dari Berlin ke Hamburg Jumat depan”, lalu kirim.
3. StarkLLM membuka jendela browsernya. Sebuah kartu di chat mencantumkan langkah-langkahnya.

Selama AI bekerja, bingkai ungu mengelilingi halaman dan klik Anda tidak sampai ke halaman itu. Untuk melakukan sesuatu sendiri, pilih **Ambil alih**; setelah selesai, pilih **Kembalikan ke StarkLLM**. **Hentikan** di jendela browser mengakhiri tugas, begitu juga menutup jendelanya.

StarkLLM bertanya sebelum bertindak:

- Sebelum klik yang dapat memesan, mengirim, atau menghapus, kartu meminta Anda memilih **Izinkan klik ini** atau **Jangan izinkan**.
- Membayar, membeli, transfer uang, dan masuk ke akun selalu menjadi langkah Anda sendiri. StarkLLM tidak menekan tombol yang dikenalinya sebagai tombol untuk membayar, membeli, atau memindahkan uang, bahkan setelah Anda menjawab ya: tugas berhenti sebelumnya dan memberi tahu langkah mana yang tersisa untuk Anda. Jika tidak yakin, StarkLLM bertanya kepada Anda terlebih dahulu.
- StarkLLM juga melihat halamannya sendiri, dan jika ragu, ia bertanya alih-alih berhenti. Jika beberapa tanda pembayaran muncul bersamaan (misalnya halaman checkout dengan kolom untuk kartu, atau formulir untuk nomor rekening dan jumlah uang), ia tidak menekan tombol apa pun yang menjalankan sesuatu dan tidak mengirim apa pun dari formulir itu, apa pun tulisan di tombolnya; tugas berhenti di sana dan memberi tahu langkah mana yang tersisa untuk Anda. Jika hanya ada satu tanda (misalnya kartu yang tersimpan, atau total dengan cara membayar), ia bertanya kepada Anda lebih dulu. Pilih **Izinkan klik ini** hanya jika klik itu tidak membayar, tidak membeli, dan tidak masuk ke akun; jika tidak, pilih **Jangan izinkan** dan lakukan sendiri. Tombol yang seluruh namanya adalah kata pembayaran, seperti “Beli sekarang”, tetap menghentikan tugas.
- StarkLLM tidak pernah mengetik kata sandi, data pembayaran atau kode, tidak pernah menjawab pemeriksaan bahwa Anda manusia, dan tidak pernah mencentang kotak yang menyetujui syarat dan ketentuan. Lakukan langkah-langkah ini sendiri di jendelanya, lalu tekan **Lanjutkan** (atau **Lewati**).
- Sebelum bekerja di situs bank, pembayaran, kesehatan atau pemerintah, StarkLLM bertanya: **Izinkan untuk tugas ini**, **Selalu izinkan situs ini**, **Nanti saja** atau **Jangan pernah di situs ini**. Situs dewasa diblokir.
- Pada pemberitahuan cookie pertama, StarkLLM bertanya satu kali apakah Anda memilih **Terima** cookie atau **Hanya yang diperlukan**, dan mengingat jawaban Anda untuk semua situs web.

Setelah tugas selesai, jawabannya tetap ada di chat. Anda dapat memilih **Simpan halaman ini ke ruang kerja** dan bertanya tentangnya nanti. **Buka Lucy by StarkLLM** membuka browser untuk Anda gunakan sendiri. Tugas web berjalan jauh lebih baik dengan model lokal yang lebih besar (14B atau lebih).

## Browser untuk Anda sendiri {#browser}

Tombol besar **Buka browser** di atas menu membuka jendela browser kapan saja. Tombol ini juga memberi tahu saat Lucy memerlukan Anda; pertanyaannya ada di chat.

- Ketik alamat web atau pencarian di bagian atas. Pencarian dikirim ke DuckDuckGo, dan hanya saat Anda menekan `Enter`.
- Anda dapat membuka beberapa tab, menyimpan halaman di **Favorit** dan menemukan halaman yang pernah dikunjungi di **Riwayat**. Keduanya disimpan terenkripsi hanya di komputer ini.
- Halaman awal menampilkan **Sering digunakan** dan **Lanjutkan dari yang terakhir**. **Hapus riwayat** mengosongkan keduanya.

Browser nonaktif dalam mode **Offline** dan **Rahasia**.

## Tugas web terjadwal {#scheduled}

Setelah sebuah tugas web selesai, pilih **Ulangi tugas ini**, pilih **setiap hari** atau **setiap minggu**, hari dan waktunya, lalu klik **Jadwalkan**. Tugas terjadwal berjalan dengan sendirinya selama StarkLLM sedang berjalan dan online. Tugas ini hanya melihat: setiap pertanyaan dijawab dengan “tidak”, jadi tidak pernah membeli, memesan atau mengirim apa pun. Tugas ini hanya menggunakan data masuk Anda jika Anda mencentang **Boleh menggunakan sesi masuk Anda di Lucy by StarkLLM**. Sebuah notifikasi muncul saat jawabannya berubah. Jika suatu jalannya tugas berhenti sebelum langkah yang menjadi milik Anda, tugas itu tidak dihitung selesai: jawaban terakhir tetap seperti sebelumnya.

Kelola tugas-tugas ini di **Pengaturan** > **Privasi dan izin**, di bawah **Tugas web terjadwal**: **Jalankan sekarang**, **Jeda**, **Hapus**, dan **Jawaban terakhir**.

## Bekerja di folder proyek {#project-folder}

Pertama, aktifkan **Tampilkan terminal di menu +** di **Pengaturan** > **Privasi dan izin**. Lalu buka menu **+** di chat, pilih **Terminal** di bawah **Mode** dan pilih sebuah folder proyek (bukan seluruh drive, folder pengguna Anda atau folder sistem). StarkLLM lalu dapat membaca dan mengubah file di dalamnya serta menjalankan perintah di sana. Ini juga berfungsi dalam mode Offline, tetapi tidak dalam mode Rahasia.

- Setiap perubahan file menampilkan perubahannya lebih dulu: **Terapkan perubahan ini**, **Terapkan semua perubahan dalam tugas ini** atau **Jangan ubah**.
- Setiap perintah bertanya: **Jalankan sekali** atau **Jangan jalankan**. Hanya untuk `git status`, `git diff`, `git log`, `git show`, dan `git branch` ada juga **Izinkan perintah ini untuk tugas ini**. Tes, skrip, perintah yang memakai internet, dan perintah berantai (beberapa perintah dalam satu baris) bertanya setiap kali. Pertanyaan menampilkan perintah persis seperti yang dijalankan: karakter yang tidak terlihat ditulis sebagai `⟨U+200B⟩`, dan setiap bagian perintah berantai ditampilkan di barisnya sendiri. Beberapa perintah yang hanya melihat dijalankan tanpa bertanya.
- StarkLLM mungkin bertanya sekali lagi di jendela tersendiri. Jika Anda tidak melihatnya, klik StarkLLM di bilah tugas.
- Setelah tugas selesai, **Urungkan perubahan file** mengembalikan file seperti semula. Perubahan yang dibuat oleh perintah, seperti paket yang diinstal, tidak diurungkan.

Untuk berhenti menggunakan folder itu, klik **x** (**Berhenti menggunakan folder ini**) pada label **Terminal** di kotak pesan.
