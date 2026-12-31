---
title: Kotak masuk dan tenggat
summary: Lihat apa yang dibaca StarkLLM dalam surat Anda, tandai sebagai selesai, pantau tenggat dengan pengingat dan file kalender, dan tulis surat balasan.
keywords: kotak masuk, surat, surat masuk, tenggat, jatuh tempo, pembayaran, tagihan, pengingat, kalender, ics, kasus, penipuan, surat balasan, konsultan pajak, ekspor, zip
---

**Kotak masuk** menunjukkan apa yang dibaca StarkLLM dalam setiap surat atau dokumen baru: pengirim, jenis, tanggal, nomor referensi, jumlah, dan tanggal-tanggalnya. Semuanya dibaca di komputer ini dengan aturan tetap, kata demi kata dari dokumen Anda. Periksa suratnya sebelum Anda bertindak berdasarkan isinya.

## Kerjakan kotak masuk Anda {#inbox}

Buka **Kotak masuk** di bilah sisi. Ada empat tab: **Baru**, **Kasus**, **Tenggat**, dan **Semua dokumen**.

1. Di **Baru**, setiap surat menunjukkan apa yang ditemukan StarkLLM di dalamnya. Klik sebuah nilai untuk melihatnya disorot di halaman surat.
2. Setelah Anda mengurus sebuah surat, klik **Selesai**. Untuk mengembalikannya, klik **Baru** pada surat itu. Dengan lebih dari satu surat baru, Anda dapat memakai **Tandai semua sebagai selesai**.
3. Untuk memberi surat judul Anda sendiri, klik pensil (**Ganti nama**), ketik judulnya, lalu simpan.

**Kasus** mengelompokkan surat dari pengirim yang sama, beserta nomor referensinya dan tanggal berikutnya. Klik sebuah kasus untuk membuka surat-suratnya.

Beberapa surat membawa label peringatan, misalnya **Kemungkinan penipuan: jangan membayar sebelum Anda memastikannya kepada pengirim**. Hubungi pengirim seperti itu hanya melalui alamat atau nomor telepon yang sudah Anda kenal.

### Tulis surat balasan

Untuk banyak surat, tombol **Surat balasan** muncul. Pilih tujuan suratnya, misalnya **Mengakhiri kontrak atau langganan** atau **Meminta perpanjangan waktu pembayaran atau cicilan**. Model AI lokal menulis draf dari fakta dalam surat dan data Anda dari **Data Anda untuk surat**. Isi bagian dalam kurung siku, periksa tenggat yang ditampilkan di sampingnya, lalu pakai **Salin**, **Word**, atau **PDF**. StarkLLM tidak pernah mengirim surat: cetak atau simpan, tanda tangani, dan kirim sendiri. Draf ini bukan nasihat hukum.

### Ekspor untuk konsultan pajak Anda

**Ekspor untuk konsultan pajak saya** memasukkan surat keuangan dan tanda terima satu tahun ke dalam file ZIP, diberi nama baru dan disortir ke dalam folder, dengan tabel ikhtisar. Pilih tahun dan ruang kerja, periksa daftarnya, lalu **Simpan ZIP…**. Anda dapat menetapkan kata sandi opsional untuk ZIP itu. Tidak ada yang dikirim ke mana pun.

## Tenggat dan pengingat {#deadlines}

Tab **Tenggat** mencantumkan setiap tenggat, tanggal pembayaran, tanggal pemberitahuan pengakhiran, dan janji temu yang ditemukan dalam surat Anda, beserta kalimat, file, halaman, dan baris asalnya. Tab ini mengikuti ruang kerja yang terbuka. Tugas dari rapat juga tercantum di sini.

- **Ingatkan saya**: pilih **7 hari sebelumnya**, **3 hari sebelumnya**, **1 hari sebelumnya**, atau **Pada harinya**. Pengingat yang sudah waktunya, dan tenggat yang sudah lewat, muncul di bawah **Tenggat yang perlu dilihat** di **Dasbor**, tempat Anda dapat mengeklik **Selesai** atau **Mengerti**.
- **Selesai** menandai tenggat sebagai sudah diurus; suratnya tetap di kotak masuk. **Belum selesai** mengurungkannya. Centang **Tampilkan yang selesai** untuk melihatnya lagi.
- **Tambahkan ke kalender** (ikon kalender) menyimpan satu tenggat sebagai file kalender. Centang beberapa lalu pakai **Tambahkan yang dipilih ke kalender**, atau pakai **Tambahkan semua ke kalender** untuk setiap tenggat mulai hari ini. Buka file itu dengan Outlook, Google Calendar, atau ponsel Anda.

Anda juga dapat bertanya di chat sampai kapan Anda bisa mengakhiri sebuah kontrak. Jika kontrak menyebutkan satu tanggal akhir yang jelas dan satu masa pemberitahuan yang jelas, jawaban menampilkan tanggal akhir, masa itu, dan hari terakhir, sehingga Anda dapat memeriksanya. Jika kontrak menyisakan keraguan, StarkLLM tidak menyebutkan hari dan menunjuk ke pasal dalam kontrak. Daftar tenggat tidak menampilkan akhir kontrak sebagai hari terakhir untuk memberi tahu pengakhiran. Jawaban bisa salah, jadi cocokkan tenggat yang penting dengan kontraknya.

Pengingat dan file kalender tetap di komputer ini sampai Anda sendiri membukanya atau membagikannya.

Di atas daftar tenggat, pilih **Daftar** atau **Kalender**. Kalender menampilkan satu bulan: pakai **Bulan sebelumnya**, **Bulan berikutnya**, dan **Hari ini**, lalu klik sebuah hari untuk melihat tenggatnya. Kalender dapat melihat ke belakang hingga dua bulan. Tanda menunjukkan **Tenggat**, **Hari terakhir untuk mengakhiri kontrak**, dan tenggat yang sudah **Selesai**. Di kalender, **Selesai**, **Belum selesai**, dan **Tambahkan ke kalender** bekerja seperti di daftar. Kalender mengikuti kalender yang Anda pilih di **Tampilan dan bahasa**; untuk bahasa Persia, ini adalah kalender Hijriah Syamsiah.

## Pengingat sebelum tenggat {#hints}

Saat sebuah tenggat sudah dekat, StarkLLM menampilkan pengingat beserta file, halaman, dan baris asalnya, misalnya “Hari terakhir untuk mengakhiri kontrak dengan … adalah … (12 hari lagi).”, “Pembayaran kepada … jatuh tempo pada … (…).”, “Anda memiliki janji temu dengan … pada … (…).” atau “Tenggat dari … sudah lewat: … (…).”. Pengingat ini berasal dari tanggal yang ditemukan dengan aturan tetap dalam surat Anda, bukan dari model AI, jadi periksa suratnya sebelum Anda bertindak. Tahap terakhir sebelum tenggat menghitung hari kerja.

- Di **Dasbor**, di bawah **Pengingat sebelum tenggat**, setiap tenggat memiliki kartunya sendiri. Paling banyak tiga kartu ditampilkan sekaligus, dan sebuah baris menyebutkan berapa banyak lagi yang ada.
- **Buka surat** menampilkan surat itu. **Selesai** menandai tenggat sebagai selesai; suratnya tetap di kotak masuk.
- **Nanti saja** menyembunyikan pengingat sampai tanggalnya lebih dekat. **Bukan untuk surat ini** menghentikan pengingat untuk tenggat ini.
- Jika sebuah surat memungkinkan pengakhiran kontrak atau keberatan, kartu itu juga menawarkan **Siapkan surat pengakhiran kontrak** atau **Siapkan surat keberatan**. Drafnya untuk Anda periksa dan ubah.
- Di tab **Tenggat**, **Tampilkan pengingat sebelum tenggat** mematikan dan menyalakan semua pengingat. Tenggat yang pengingatnya nonaktif menampilkan “Pengingat untuk surat ini nonaktif.” dengan **Aktifkan lagi**.

## Periksa surat saya {#check-letter}

**Periksa surat saya** menelaah surat yang Anda tulis atau tempel sendiri, sebelum Anda mengirimnya. Fitur ini hanya menunjukkan bagian yang perlu dilihat lagi: surat Anda tidak pernah diubah, dan tidak pernah dinyatakan bahwa sebuah surat sudah benar.

1. Di kotak masuk, klik **Periksa surat saya**.
2. Tempel atau tulis surat Anda di kotak.
3. Jika surat Anda membalas surat di kotak masuk Anda, pilih surat itu di bawah **Surat yang Anda balas**. Dengan **Tidak ada: hanya nama hari yang diperiksa**, StarkLLM hanya melihat apakah setiap nama hari cocok dengan tanggalnya.
4. Klik **Periksa surat**. Tidak ada yang diperiksa sebelum Anda mengeklik.

Panel **Pemeriksaan kedua** mencantumkan bagian yang perlu dilihat: tanggal, jumlah uang, IBAN, atau nomor yang tidak ada di surat yang Anda balas, atau nama hari yang tidak cocok dengan tanggalnya. Setiap bagian memiliki dua tombol. **Tampilkan** memilih kata-katanya di surat Anda. **Sudah saya periksa** hanya menyembunyikan petunjuk itu; StarkLLM tidak pernah menegaskan bahwa sebuah teks benar. Jika tidak ada yang ditemukan, panel menyatakan bahwa ini tidak berarti semuanya benar.

**Baca sekali lagi** menambahkan pembacaan kedua oleh model AI di komputer ini. Apa yang diperhatikannya ditandai “Pembacaan kedua menemukan ini; mohon periksa.” Jika surat terlalu panjang, komputer terlalu lambat, atau tidak ada model yang mampu, panel menyatakannya dan tetap menyimpan hasil pemeriksaan cepat.

Petunjuk yang sama juga muncul di bawah draf [surat balasan](help:inbox-deadlines#inbox).
