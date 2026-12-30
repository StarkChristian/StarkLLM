---
title: Memindai surat
summary: Pindai surat dengan pemindai di jaringan rumah Anda, biarkan pemindai menyimpan ke folder, atau foto surat dengan ponsel, dan dapatkan halaman yang mudah dibaca.
keywords: pindai, pemindai, memindai surat, pemindai jaringan, printer, printer multifungsi, pengumpan, kaca, kedua sisi, dua sisi, halaman, PDF, foto, ponsel, kamera, dpi, alamat, alamat IP
---

Ada tiga cara untuk membawa surat kertas ke StarkLLM. Setiap cara berakhir di **Kotak masuk**, tempat surat dibaca seperti dokumen lainnya.

1. **Pindai surat** di **Kotak masuk**: pemindai di jaringan rumah Anda memindai langsung ke StarkLLM, tanpa driver yang perlu dipasang.
2. **Surat dari folder**: pemindai Anda, atau aplikasinya sendiri, menyimpan ke sebuah folder, dan StarkLLM mengambil surat dari sana.
3. **Foto dengan ponsel Anda**: aplikasi StarkLLM untuk Android mengirim foto ke komputer ini.

## Memindai dengan tombol pindai {#scan}

Banyak pemindai jaringan dan printer multifungsi dari sepuluh tahun terakhir dapat memindai langsung ke StarkLLM. Pemindai dan komputer ini harus berada di jaringan rumah yang sama, dan sakelar privasi harus pada **Online**.

1. Buka **Kotak masuk** dan pilih **Pindai surat**.
2. StarkLLM mencari pemindai di jaringan rumah Anda selama beberapa detik. Pilih pemindai Anda dari daftar. Pada kali pertama, pemindai yang ditemukan di jaringan ditambahkan ke daftar untuk lain kali.
3. Di bawah **Di mana suratnya?** pilih **Di atas kaca** atau **Di pengumpan**. Dengan pengumpan Anda dapat mencentang **Kedua sisi** jika pemindai Anda bisa memindai kedua sisi. Pilih **Abu-abu (terbaik untuk dibaca)** atau **Berwarna** dan **Ruang kerja** yang menerima surat.
4. Letakkan surat seperti yang ditunjukkan jendela dan pilih **Pindai**. Halaman muncul sebagai gambar kecil.
5. Periksa halamannya. **Putar** memutar halaman, **Pindahkan ke depan** dan **Pindahkan ke belakang** mengubah urutan, **Hapus** mengeluarkan halaman. **Pindai halaman lain** menambahkan halaman berikutnya ke surat yang sama.
6. Pilih **Tambahkan ke kotak masuk**. Semua halaman menjadi satu PDF, dan StarkLLM mulai membacanya.

Menutup jendela sebelum **Tambahkan ke kotak masuk** membuang halamannya. Tidak ada yang disimpan dari pemindaian yang belum selesai.

### Jika tidak ada pemindai yang ditemukan {#find}

Beberapa pemindai tidak menjawab pencarian, atau jaringan rumah tidak meneruskannya. Kalau begitu, ketik alamat pemindai di **Alamat pemindai, misalnya 192.168.1.40** dan pilih **Tambah pemindai**. Alamatnya tertera di layar pemindai atau di halaman jaringannya, atau di daftar perangkat router rumah Anda. Jika pemindai Anda memakai port lain, tambahkan setelah titik dua, misalnya `192.168.1.40:8080`.

Periksa juga bahwa pemindai menyala dan terhubung ke jaringan yang sama dengan komputer ini, dan bahwa itu bukan jaringan tamu. Jika pemindai Anda tidak bisa memindai lewat jaringan, gunakan [Surat dari folder](help:letters-in#folder).

Hanya administrator StarkLLM ini (akun pertamanya) yang dapat menambahkan pemindai atau menghapusnya dari daftar dengan **Hapus pemindai** (tempat sampah di samping namanya). Semua orang dapat memindai dengan pemindai yang ada di daftar.

### Pesan dari pemindai {#messages}

- **Pengumpan kosong**: masukkan halaman ke pengumpan dan pilih **Pindai** lagi.
- **Kertas macet di pemindai** atau **Tutup atau pengumpan pemindai terbuka**: atasi kertas macet atau tutup penutupnya di pemindai itu sendiri, lalu pindai lagi.
- **Pemindai sedang sibuk**: orang lain sedang memindai atau mencetak. Tunggu sebentar.
- **Pemindai tidak menjawab**: mungkin pemindai mati, sedang tidur, atau di jaringan lain. Bangunkan lalu coba lagi.
- **Pemindai mengenali dirinya secara berbeda dari sebelumnya**: jika Anda mengganti atau mengatur ulang pemindai, hapus dari daftar lalu tambahkan lagi. Jika tidak, tanyakan kepada orang yang mengurus jaringan Anda sebelum melanjutkan.

> **Catatan:** Tombol pindai hanya berbicara dengan pemindai di jaringan rumah Anda. Halaman Anda berpindah dari pemindai ke komputer ini dan tidak ke tempat lain. StarkLLM menolak alamat di internet. Dalam mode **Offline** dan **Rahasia** tombol pindai mati; beralihlah ke **Online** untuk memakainya.

## Memindai ke folder {#folder}

Hampir setiap pemindai dapat menyimpan ke folder, baik lewat tombolnya sendiri ("scan to folder" atau "scan to PC") maupun dengan program atau aplikasi bawaannya. Atur agar menyimpan file PDF ke satu folder di komputer ini, lalu buka **Pengaturan** > **Dokumen dan surat** > **Surat dari folder** dan tambahkan folder itu. Setiap hasil pindai baru di dalamnya muncul sendiri di **Kotak masuk**. Lihat [Surat dari folder](help:letters-in#folder).

## Memotret surat dengan ponsel Anda {#phone}

Dengan aplikasi StarkLLM untuk Android yang tersandingkan dengan komputer ini, Anda dapat memotret surat dan mengirimkannya. Komputer membaca fotonya; lihat [Menyandingkan ponsel Anda](help:phone#phone).

## Halaman yang mudah dibaca {#tips}

StarkLLM membaca setiap kata di komputer ini. Semakin baik halamannya, semakin sedikit kesalahan pada nama, jumlah uang, dan tanggal.

- Pindai dalam abu-abu pada 300 dpi. Warna hanya diperlukan untuk formulir berwarna; file menjadi lebih besar tanpa terbaca lebih baik.
- Pindai seluruh halaman dengan sedikit tepi putih, rata, tanpa lipatan di atas teks.
- Satu surat per pemindaian. Surat dengan beberapa halaman tidak masalah: pindai semua halamannya bersama-sama.
- Untuk foto: cahaya siang dari samping, tanpa lampu kilat, ponsel dipegang lurus di atas halaman, dan halaman di atas meja gelap agar tepinya jelas.

Surat berbahasa Arab dan Persia terbaca kurang andal dibanding surat berbahasa Inggris dan Jerman. Harap bandingkan nama, jumlah uang, dan tanggal dengan surat kertasnya, seperti dijelaskan di [Membaca foto dan hasil pindai](help:letters-in#ocr).
