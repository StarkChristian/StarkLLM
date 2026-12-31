---
title: Model AI
summary: Pilih, unduh dan hapus model AI di Pusat Model, lihat model mana yang cocok untuk komputer ini, dan atur cara jawaban dibuat.
keywords: model, model AI, pusat model, unduh model, instal, hapus model, ganti model, ollama, cloud, kunci API, temperatur, kartu grafis, GPU, memori, RAM, direkomendasikan
---

StarkLLM menjawab dengan model AI yang berjalan di komputer ini. Pada saat pertama dibuka, aplikasi desktop memilih model yang sesuai dengan perangkat keras Anda, dan dasbor menjelaskan pilihan itu satu kali. Anda dapat mengganti model kapan saja.

## Pusat Model {#hub}

Buka Pusat Model dengan tombol **Model AI** di dekat bagian bawah bilah sisi (tombol ini menampilkan model yang sedang digunakan), atau tekan `Ctrl+K` dan pilih **Pusat Model & Pengalih Model**.

Di bagian atas, Pusat Model menampilkan **Komputer ini** (memori, kartu grafis, ruang disk kosong) dan model mana yang direkomendasikan StarkLLM untuknya, beserta alasannya. Pusat Model juga dapat menyebutkan sebuah model **Untuk pertanyaan tentang gambar**.

Di komputer dengan memori sedikit, model yang direkomendasikan juga bergantung pada bahasa Anda, karena sebagian model kecil menulis beberapa bahasa lebih baik daripada yang lain.

Pusat Model punya dua tab:

- **Model yang Direkomendasikan**: model yang dapat Anda unduh. Saring menurut kategori (misalnya **Pemrograman**, **Gambar** atau **Ringkas**). Setiap kartu menampilkan ukuran unduhannya dan apakah model itu cocok untuk komputer ini: **Berjalan lancar**, **Pas-pasan (lebih lambat)** atau **Tidak akan berjalan**, dengan alasannya dalam satu baris. Yang terbaik diberi tanda **Direkomendasikan untuk komputer ini**.
- **Model Lokal Terinstal**: model yang sudah ada di komputer ini. Model yang sedang digunakan ditandai **Aktif**.

Untuk mengunduh sebuah model, pilih **Instal Model** pada kartunya. Sebuah bilah menunjukkan kemajuannya dan, setelah beberapa detik, sisa waktunya. Anda juga dapat mengetik nama model Ollama apa pun di kotak di bagian atas dan memilih **Unduh Model**.

Untuk berganti model, pilih **Pilih sebagai Aktif** (tab pertama) atau **Gunakan Model Ini** (tab kedua). Untuk mengosongkan ruang disk, pilih **Hapus** pada model yang terinstal dan konfirmasikan.

Di aplikasi desktop, model terinstal juga menunjukkan seberapa cocok model itu untuk tugas web.

> **Catatan:** Mengunduh memerlukan mode privasi pada **Online**. Model yang sudah ada di komputer ini berfungsi di setiap mode. Hanya administrator StarkLLM ini yang dapat menginstal atau menghapus model; akun lain memilih di antara model yang terinstal.

## Model yang berjalan di cloud {#cloud}

Di samping nama beberapa model, Anda melihat tanda **Cloud**. Arahkan penunjuk ke tanda itu untuk membaca: “Berjalan di server Ollama, bukan di komputer ini”. Model seperti itu tidak menjawab di komputer Anda: apa yang Anda tanyakan, beserta teks yang menyertainya, dikirim ke server Ollama. Model tanpa tanda itu berjalan di komputer ini. Tanda itu ditampilkan di Pusat Model, di Pengaturan, di bilah samping, dan di status sistem. Lihat juga [tiga mode privasi](help:privacy#levels).

## Model tanpa sensor {#uncensored}

Di akhir Pusat Model ada satu entri tertutup, **Model tanpa sensor**: “Model tanpa penolakan. Catatan dan modelnya ada di halaman tersendiri.” Tidak ada yang terbuka dengan sendirinya. Tekan entri itu untuk membuka halaman **Tanpa sensor** (“Tanpa filter. Tanggung jawab Anda.”). Halaman itu memuat catatan berikut:

- **Apa ini**: Ini adalah model yang penolakannya dihapus oleh orang lain. Model ini menjawab hampir semua hal, juga hal yang salah, berbahaya, atau melanggar hukum.
- **Siapa yang membuatnya**: Bukan StarkLLM. StarkLLM hanyalah program tempat model itu berjalan. Pembuatnya disebutkan di setiap kartu. Baik kami maupun pembuat model aslinya tidak memeriksa model ini.
- **Hukum**: Model ini dipublikasikan secara terbuka, misalnya di Ollama dan Hugging Face, dengan lisensi terbuka. Itu tidak membuat setiap penggunaan menjadi legal. Hukum negara Anda menentukan apa yang boleh Anda lakukan dengan jawabannya.
- **Tanggung jawab Anda**: Anda yang memutuskan apa yang Anda tanyakan dan apa yang Anda lakukan dengan jawabannya.
- **Khusus dewasa**: Model ini untuk orang dewasa. Model ini bukan untuk rumah tempat anak-anak memakai komputer ini.
- **Yang tetap aktif**: Pertanyaan konfirmasi dari StarkLLM sendiri sebelum mengirim, membayar, dan menghapus tetap aktif. Model berjalan di komputer Anda.

Di bawah catatan, **Model-modelnya** mencantumkan model yang cocok untuk komputer ini, masing-masing dengan pembuatnya dan hasil uji kami. Di komputer tanpa kartu grafis, atau dengan memori grafis kurang dari 8 GB, halaman itu menyatakan: “Di sini tidak ada model seperti ini untuk komputer tanpa kartu grafis atau dengan memori grafis kurang dari 8 GB: model kecil yang kami uji memberi jawaban yang dapat membahayakan nyawa.”

StarkLLM tidak pernah memilih atau menyarankan model seperti ini dengan sendirinya. Model jenis ini membawa tanda **tanpa sensor**. Untuk menginstalnya, tekan **Instal Model**. StarkLLM lalu bertanya sekali lagi (“Instal model tanpa sensor?”), menampilkan peringatan “Bukan untuk pertanyaan tentang kesehatan, obat-obatan, atau mengemudi: dalam pengujian kami, model seperti ini memberi saran yang berbahaya.” dan baru menginstal model setelah Anda mencentang “Saya sudah dewasa, sudah membaca ini, dan bertanggung jawab atas apa yang saya lakukan dengannya.” Sesudahnya, Anda sendiri yang memilih model itu.

## Pengaturan model {#settings}

Buka **Pengaturan** > **Jawaban dan model AI**.

Pilih model di bawah **Model AI**; daftarnya menunjukkan seberapa cocok setiap model untuk komputer ini.

Sakelar **Pilih model sesuai bahasa pesan saya** aktif secara bawaan. Dengan begitu StarkLLM menjawab dengan model AI di komputer ini yang paling baik menulis dalam bahasa pesan Anda. StarkLLM hanya memilih di antara model yang sudah ada di sini, tidak mengunduh apa pun, dan model yang Anda pilih sendiri tetap dipakai. Jika model Anda membuat banyak kesalahan dalam bahasa chat, sebuah baris samar di atas chat memberitahukannya dan menyebutkan model yang lebih baik.

Semua yang lain ada di bagian **Untuk ahli**, yang awalnya tertutup. Di bawah **Penyedia AI** pilih:

- **Di komputer ini**: model berjalan di komputer ini.
- **Online atau lainnya**: layanan online atau program lain yang berbicara dengan bahasa yang sama. Masukkan **Alamat**, **Kunci** dan **Model**, atau mulai dari salah satu **Preset Cepat**. Jika alamatnya tidak berada di komputer ini, StarkLLM memperingatkan bahwa pertanyaan Anda dan kutipan dokumen yang ditemukan untuknya dikirim ke layanan tersebut, dan chat menampilkan hal ini selama layanan itu aktif. Layanan online tidak berfungsi selama [mode privasi](help:privacy#levels) berada pada Offline atau Rahasia. Aplikasi desktop menyimpan kunci di penyimpanan kunci terlindung komputer ini dan tidak pernah menampilkannya lagi; kunci itu bukan bagian dari cadangan. Tidak ada yang berubah sebelum Anda memilih **Simpan dan gunakan AI ini**.

Di bawahnya Anda dapat menyetel jawaban dengan lebih halus:

- **Kreativitas**: nilai yang lebih tinggi membuat jawaban lebih kreatif, nilai yang lebih rendah membuatnya lebih mudah ditebak.
- **Variasi kata**: mengatur seberapa bervariasi pilihan katanya.
- **Jawaban terpanjang**: jawaban terpanjang yang diizinkan. Biarkan kosong untuk menggunakan batas dari model itu sendiri.

Perubahan nilai-nilai ini langsung disimpan. **Atur ulang** mengembalikan nilai yang biasa.

## Pencarian web dengan kunci Anda sendiri {#web-search-key}

Untuk pengguna berpengalaman, juga di bagian **Untuk ahli** dan hanya di aplikasi desktop. Anda dapat membiarkan layanan pencarian resmi menjawab [pencarian web](help:chat#options) Anda: **Brave Search** atau **Mojeek**. Anda memerlukan kunci dari layanan itu; tautan ke halamannya ada di pengaturan.

- Saat **Pencarian Web** aktif, StarkLLM bertanya ke layanan ini lebih dulu. Jika kuncinya salah atau sudah habis, atau layanan itu tidak menjawab, chat memberi tahu Anda dan StarkLLM mencari di web tanpa kunci Anda, seperti sebelumnya.
- Layanan itu menerima pertanyaan Anda dan kunci Anda, tetapi tidak menerima dokumen dan tidak menerima bagian lain dari chat. Layanan itu mungkin mengenakan biaya kepada Anda. StarkLLM tidak mendapat penghasilan apa pun darinya.
- Halaman yang ditemukan tercantum di bawah jawaban. Layanan-layanan itu tidak mengizinkan halaman tersebut disimpan: saat Anda membuka chat lagi nanti, hanya jawabannya yang ada. Ekspor chat juga tidak memuatnya.
- Kunci disimpan di penyimpanan kunci terlindung komputer ini. Kunci tidak pernah ditampilkan lagi dan bukan bagian dari cadangan. **Hapus kunci** menghapusnya.
- **Uji kunci** melakukan satu pencarian untuk kata “test”. Tidak ada yang dikirim selama [mode privasi](help:privacy#levels) berada pada Offline atau Rahasia.
