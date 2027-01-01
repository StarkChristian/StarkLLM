---
title: Chat
summary: Ajukan pertanyaan tentang surat dan dokumen Anda, pakai opsi di kotak pesan, dan ajukan pertanyaan sampingan.
keywords: chat, tanya, bertanya, pertanyaan, jawaban, pesan, kirim, suara, mikrofon, dikte, gambar, sumber, ekspor, ringkas, bandingkan model, pencarian web, pertanyaan sampingan, ingat
---

Tanyakan kepada StarkLLM tentang dokumen Anda dengan kata-kata Anda sendiri. Setiap chat termasuk dalam satu ruang kerja dan memakai dokumen ruang kerja itu.

## Ajukan pertanyaan {#ask}

1. Klik **Chat** di bilah sisi. Chat baru menampilkan saran seperti **Apa yang diminta surat ini dari saya?**. Klik salah satu, atau ketik pertanyaan Anda sendiri.
2. Ketik di kotak **Kirim pesan ke StarkLLM atau letakkan file di sini...** lalu tekan `Enter` untuk mengirim. `Shift+Enter` atau `Ctrl+Enter` memulai baris baru.
3. Untuk berbicara, tekan mikrofon (**Rekam pesan suara**), bicaralah, lalu tekan **Hentikan**. Kata-kata Anda ditulis ke dalam kotak di komputer ini.
4. Selama jawaban sedang ditulis, tekan **Hentikan jawaban** untuk mengakhirinya.

Jika sebuah jawaban terlalu lama di komputer ini, jawaban itu tidak hilang: apa yang sudah tertulis tetap ada, dan StarkLLM memberi tahu dalam bahasa Anda bahwa komputer terlalu lambat. Setelah itu ajukan pertanyaan yang lebih singkat atau sederhana, atau tekan **Buka Pusat Model StarkLLM** dan pilih model yang lebih cepat.

Di bawah sebuah jawaban, **Dokumen** atau **Basis pengetahuan** menyebutkan file yang dipakainya. Klik untuk melihat kutipannya dan membuka halamannya. Pakai tombol di bawah pesan untuk **Salin ke papan klip**, **Edit pesan**, **Buat ulang jawaban**, **Ingat ini**, **Putar audio**, atau **Simpan jawaban ini sebagai Word atau PDF**.

**Putar audio** membacakan jawaban dalam bahasa penulisannya. Jika komputer ini tidak memiliki suara untuk bahasa itu, StarkLLM memberitahukannya di bawah jawaban dan, jika ada, menawarkan suara itu beserta ukurannya. Semua suara ada di **Pengaturan** > **Tampilan dan bahasa** > **Bahasa**; di sana Anda juga dapat menghapusnya.

Tanggal dan hari dalam jawaban diperiksa: jika model AI menyebutkan tanggal tenggat atau hari yang salah, StarkLLM menambahkan satu baris dengan yang benar. Jika Anda bertanya apakah Anda harus membayar sebuah surat atau pesan teks tempelan yang menunjukkan tanda-tanda penipuan, jawaban dimulai dengan peringatan, dan nomor rekening serta penerima pembayaran dari pesan itu tidak diulang. Jika Anda bertanya tentang dokumen dengan tanda-tanda penipuan, misalnya apakah Anda perlu memasukkan data kartu di halamannya, jawabannya tidak menyarankan Anda melakukan apa yang diminta dokumen itu: StarkLLM menaruh peringatan sebagai ganti saran seperti itu.

Apakah ada kontrak di antara dokumen Anda? Maka Anda dapat bertanya “Sampai kapan saya bisa mengakhiri kontrak?”. Jika kontrak meminta pemberitahuan pengakhiran dalam waktu tertentu sebelum berakhir, StarkLLM menghitung mundur dari tanggal akhir dalam kontrak, bukan dari hari ini. Jika kontrak tidak memberikan tanggal akhir yang jelas, StarkLLM tidak menghitung harinya: mohon lihat sendiri kontraknya.

Jika sebuah jawaban menulis satu hari dalam kalender Persia dan kalender Masehi, keduanya adalah hari yang sama. Bila hari Masehi itu berasal dari dokumen Anda, dari pesan Anda, atau dari tanggal yang dihitung StarkLLM untuk pertanyaan ini, hari Persia di sampingnya adalah hari yang sesuai dengannya, dan tanggal Masehi tetap seperti adanya. Bila hari Persia itu berasal dari pesan atau dokumen Anda dan hari Masehi di sampingnya adalah hari lain, StarkLLM menghilangkan tanggal Masehi.

StarkLLM menghitung tanggal sendiri dan tidak menyerahkannya kepada model AI: jumlah hari di antara dua tanggal, jumlah hari sampai suatu tanggal, jangka waktu seperti “dalam 14 hari sejak diterima”, hari kerja, dan tanggal dalam kalender Persia. StarkLLM tidak mengenal hari libur nasional, jadi hari itu dihitung sebagai hari kerja. Periksalah tanggal yang penting dengan surat aslinya.

Di atas chat terdapat **Pertanyaan sampingan**, **Ringkas chat ini**, dan **Ekspor chat**. Arahkan kursor ke salah satu tombol ini, atau capai dengan `Tab`, untuk membaca fungsinya. Untuk mengganti nama, menyematkan, memindahkan, atau menghapus chat, arahkan kursor ke chat itu di bilah sisi.

Tombol-tombol di kotak pesan juga menjelaskan dirinya sendiri: arahkan kursor ke salah satunya, capai dengan `Tab`, atau tekan lama di layar sentuh, dan sebuah teks singkat menjelaskan fungsinya.

Di bawah kotak pesan, satu baris selalu mengingatkan Anda bahwa jawaban berasal dari AI dan bisa mengandung kesalahan.

Mulai dari tiga pertanyaan, titik-titik kecil muncul di sisi chat, satu untuk setiap pertanyaan. Arahkan kursor ke sebuah titik untuk melihat pertanyaan dan awal jawabannya, lalu klik untuk menuju ke sana. Tombol di atas titik-titik itu, **Pertanyaan dalam chat ini**, membuka daftar semua pertanyaan dengan pencarian. Di jendela yang sempit hanya tombol ini yang ditampilkan.

## Dikte {#dictation}

Pertama kali, StarkLLM mengunduh model pengenalan suara satu kali (sekitar 150 MB) dan menampilkan kemajuannya. Setelah itu kata-kata Anda tetap di komputer ini dan internet tidak diperlukan. Model mulai bekerja selagi Anda masih berbicara.

- Sebelum dikte pertama Anda, StarkLLM bertanya satu kali bahasa apa saja yang Anda pakai. Bahasa aplikasi, bahasa komputer ini beserta keyboardnya, dan bahasa chat terbaru Anda sudah dicentang; satu klik sudah cukup. Anda dapat mengubahnya di **Pengaturan** > **Tampilan dan bahasa** > **Bahasa** di bawah **Bahasa yang saya kuasai**. Dengan beberapa bahasa, tombol setelah setiap dikte menawarkan rekaman yang sama dalam bahasa lainnya.
- Nama ruang kerja yang terbuka dan dokumennya membantu menulis nama dengan benar. Nama itu tetap di komputer ini.
- Di komputer yang cukup cepat, StarkLLM mungkin menawarkan model pengenalan suara yang lebih besar dengan lebih sedikit kesalahan. Model itu diunduh hanya jika Anda setuju; ukurannya ditampilkan. Anda juga dapat memilih model di pengaturan yang sama.
- Bahasa Persia, Arab, dan Hindi: model pengenalan suara standar membuat banyak kesalahan dalam bahasa-bahasa ini. StarkLLM memberitahukannya sebelum dikte pertama Anda dan menawarkan model yang lebih baik. Di komputer yang kuat, itu adalah model besar: kesalahannya paling sedikit, tetapi penulisan memakan waktu lebih lama. Dengan model sedang, bahasa Persia masih memiliki banyak kesalahan.

## Cari sesuatu dalam chat {#find}

Tekan `Ctrl+F` dan ketik sebuah kata di **Cari dalam chat ini**. Pencarian ini mencari di pertanyaan Anda dan jawabannya; panah membawa Anda ke **Hasil berikutnya** dan **Hasil sebelumnya**, dan `Esc` menutup pencarian.

Jika Anda sudah menggulir ke atas, **Ke yang terbaru** membawa Anda kembali ke akhir.

Anda tidak perlu menunggu jawaban yang panjang: di aplikasi desktop, pemberitahuan singkat dari komputer Anda memberi tahu saat jawaban yang memakan waktu lebih dari 10 detik sudah siap dan StarkLLM tidak sedang di depan. Pemberitahuan itu tidak menampilkan pertanyaan Anda maupun jawabannya. Anda dapat mematikannya dengan **Beri tahu saya saat jawaban siap** di **Pengaturan** > **Jawaban dan model AI**.

## Opsi untuk pertanyaan Anda {#options}

Tombol **+** di kotak pesan menawarkan **Tambah file**, **Tambah gambar**, dan **Tambah templat prompt**. Anda juga dapat meletakkan file di jendela atau menempelkan tangkapan layar ke dalam kotak. Gambar dikirim ke model penglihatan di komputer ini.

Dua tombol kecil di kotak pesan menentukan dari mana jawaban berasal:

- **Basis Pengetahuan**: cari juga di folder basis pengetahuan Anda. Saat aktif, roda gigi kecil di sampingnya menunjukkan folder mana yang dicari dan memungkinkan Anda memilihnya. Lihat [Ruang kerja](help:workspaces#folders).
- **Pencarian Web**: pertanyaan Anda dikirim ke DuckDuckGo (atau, jika tidak menjawab, ke Startpage, Mojeek, atau Wikipedia). Pencarian web dan tugas web nonaktif selama mode privasi diatur ke **Offline** atau **Rahasia**. Lihat [Mode privasi](help:privacy#levels). Pengguna berpengalaman dapat memakai [kunci layanan pencarian milik sendiri](help:models#web-search-key).

Di bawah **Mode**, menu **+** juga menawarkan cara kerja. Mode yang aktif tampil sebagai chip berwarna di kotak pesan; tanda **x** mematikannya:

- **Tugas web** dan **Terminal**: di aplikasi desktop di Windows, StarkLLM bekerja di situs web dalam browsernya sendiri, atau di folder proyek yang Anda pilih. StarkLLM bertanya kepada Anda sebelum memesan atau mengirim apa pun, dan sebelum setiap perintah atau perubahan file. Membayar, membeli, transfer uang, dan masuk ke akun selalu menjadi langkah Anda sendiri. **Terminal** ada di menu hanya setelah Anda mengaktifkan **Tampilkan terminal di menu +** di **Pengaturan** > **Privasi dan izin**. Lihat [Tugas web](help:web-tasks#start).
- **Bandingkan model**: ajukan pertanyaan yang sama kepada model kedua di komputer ini. Anda lalu memilih **Pertahankan jawaban pertama** atau **Pertahankan jawaban kedua**.

Jika penyedia cloud dipilih di Pengaturan, sebuah pemberitahuan menyebutkan layanan mana yang menerima pertanyaan Anda.

## Buka atau baca halaman web {#open-page}

Tulis misalnya “Buka starkllm.com” atau “Apa isi starkllm.com?”, juga dengan suara (“stark l l m titik com”).

1. Chat menampilkan alamat dan tombol **Buka starkllm.com**. Untuk pertanyaan tentang halaman itu ada juga **Baca starkllm.com dan jawab**.
2. Tidak ada yang dibuka, dibaca, atau dikirim sebelum Anda mengeklik. Di Windows halaman dibuka di jendela browser StarkLLM sendiri, di Mac di browser yang biasa Anda pakai.
3. Saat halaman terbuka di jendela StarkLLM sendiri, **Gunakan halaman ini untuk jawaban** menjawab pertanyaan Anda dari apa yang ditampilkan jendela itu.

Jika pencarian web tidak menemukan apa pun, **Cari di browser** membuka pencarian dengan pertanyaan Anda. Jika layanan pencarian bertanya apakah Anda manusia, Anda menjawabnya di sana.

StarkLLM tidak menawarkan alamat yang ada dalam surat yang tampak seperti penipuan. Dalam mode **Offline** dan **Rahasia** tidak ada halaman yang dibuka.

## Pertanyaan sampingan {#side-question}

Dengan pertanyaan sampingan, Anda dapat bertanya tentang satu kutipan tanpa mengubah chat.

1. Pilih sebagian teks dalam sebuah jawaban atau dalam dokumen yang terbuka.
2. Tekan **Tanyakan tentang ini**, yang muncul di bawah teks yang dipilih. Anda juga dapat menekan tombol **Pertanyaan sampingan** di atas chat.
3. Ketik pertanyaan singkat lalu tekan `Enter`.

Pertanyaan itu dijawab di komputer ini dari teks yang dipilih dan chat di layar; dokumen Anda tidak dicari lagi. Pertanyaan sampingan disimpan bersama chat, dan StarkLLM mengetahuinya bersama pesan Anda berikutnya. Tekan `Esc` untuk menutup panel.

## Chat sementara {#temporary}

Untuk pertanyaan yang sebaiknya tidak disimpan oleh apa pun, misalnya tentang utang atau kesehatan, gunakan chat sementara.

1. Buka chat baru yang masih kosong. Halaman awal kosong sebuah ruang kerja juga bisa: halaman itu membuat chat sementara baru.
2. Aktifkan **Chat sementara**. Petunjuknya berbunyi: “Aktifkan untuk chat yang tidak disimpan dan hilang saat Anda menutupnya.”
3. Ajukan pertanyaan Anda. Catatan di atas chat berbunyi: “Chat sementara: tidak disimpan, tidak diingat. Chat ini hilang saat Anda menutupnya.”

Pilih sebelum pertanyaan pertama: setelah Anda bertanya, chat tetap seperti semula. Chat sementara tidak ada di daftar chat, di pencarian, di dasbor, maupun di **Lihat chat sebelumnya**. Chat ini tidak membaca dan tidak menulis memori, dan **Ingat ini** tidak ditawarkan.

Saat Anda menutupnya (membuka chat lain, menekan **+**, mengganti ruang kerja, atau menutup atau memuat ulang jendela), chat itu, pesan-pesannya, dan pertanyaan sampingannya dihapus permanen, begitu juga teks yang sudah Anda ketik tetapi belum dikirim. Chat itu tidak masuk ke **Sampah**. Jika jendela ditutup paksa, chat itu dihapus saat StarkLLM dimulai berikutnya.

Selama chat terbuka, pesan-pesannya disimpan di komputer ini hanya agar StarkLLM dapat menjawab; cadangan tidak pernah berisi chat sementara. Tugas web yang Anda mulai dari chat sementara tidak meninggalkan halaman di riwayat jendela browser, dan menutup chat mengakhiri tugas itu.

## Kembali ke titik sebelumnya dalam chat {#rewind}

Di bawah setiap pertanyaan dan setiap jawaban utuh ada menu, “Kembali atau mulai chat baru dari sini”, dengan dua pilihan.

- **Kembali ke titik ini**: pesan-pesan sesudahnya keluar dari chat. Pada sebuah pertanyaan, pertanyaan itu juga keluar dan teksnya kembali ke kotak pesan, sehingga Anda dapat mengubahnya. Tidak ada yang hilang: pesan yang dihapus dipindahkan, sebagai chat tersendiri, ke **Sampah**.
- **Chat baru dari sini**: chat baru di ruang kerja dan folder yang sama, dengan salinan pesan sampai titik ini, beserta sumbernya, serta pertanyaan sampingan dan sematan di antaranya. Judulnya “… (salinan)”. Chat lama tetap seperti semula.

Setelah kembali ke titik sebelumnya, chat menampilkan catatan “Beberapa pesan dihapus di sini. Pesan itu ada di sampah.” dengan tombol **Kembalikan**. Setelah Anda bertanya hal baru, catatan itu berbunyi “Chat sudah berlanjut sejak itu. Pesan yang dihapus ada di sampah.” Kemudian Anda dapat memulihkannya dari **Sampah** sebagai chat tersendiri, atau menghapusnya permanen.

Apa yang menjadi bagian dari pesan yang dihapus (pertanyaan sampingan, sematan, saran untuk memori) ikut pergi bersamanya dan ikut kembali bersamanya. **Lihat chat sebelumnya** tidak pernah menemukan bagian yang dihapus.

## Kata sandi dan nomor kartu {#secrets}

Sebelum pesan dikirim, StarkLLM melihat apa yang Anda ketik. Jika terlihat seperti kata sandi, PIN, kode, atau nomor kartu, sebuah jendela menampilkan “Ini terlihat seperti kata sandi, PIN, atau kode”. StarkLLM tidak memerlukannya di chat: apa yang Anda kirim di sini masuk ke model AI dan disimpan bersama chat. Jika sebuah situs web memintanya, ketik hanya di jendela situs web itu. Tekan **Ubah pesan** untuk kembali ke kotak, atau **Tetap kirim** untuk mengirimnya.

Nomor rekening bank (IBAN) tidak menahan pesan, karena orang sering bertanya tentang nomor yang tercetak di tagihan, tetapi StarkLLM tidak pernah menyimpannya di memori. Pemeriksaan ini tidak dapat menemukan setiap rahasia, jadi periksa pesan Anda sebelum mengirimnya.

Di bawah kotak pesan ada satu baris: “Anda sedang berbicara dengan AI, bukan dengan manusia. Jawaban bisa mengandung kesalahan.”

> **Catatan:** Jawaban dibuat oleh AI dan bisa mengandung kesalahan. Periksa detail penting di dokumen asli.
