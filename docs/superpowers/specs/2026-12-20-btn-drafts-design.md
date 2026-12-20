# Draf BTN "Isi nominal" + pemasangan otomatis ke rekening sendiri — desain

## Kenapa
Notifikasi BTN (bale by BTN, `id.co.btn.mobilebanking.android`) hanya punya judul, tanpa nominal.
Sejak APK 0.2.0 notifikasi itu sudah sampai ke server tetapi berakhir `ignored`, sehingga pengeluaran
BTN harus dicatat manual dari nol. Pengguna ingin hanya mengetik nominal; akun, toko, dan jam sudah
terisi. Untuk pindah uang ke rekening sendiri (BTN → Jago, BTN → DANA Bisnis lewat QRIS "Ryo Games")
nominal tersedia di notifikasi sisi penerima, jadi bisa otomatis menjadi transfer tanpa mengetik.

## Tujuan
- Notifikasi BTN transaksi → draf yang menunggu nominal, tampil di tab Review baru "Isi nominal".
- Draf BTN yang punya pasangan uang masuk (nama cocok, ≤ 2 menit) di akun lain → transfer otomatis
  dengan nominal dari sisi penerima, tanpa melewati "Isi nominal". Urutan kedatangan bebas.
- Uang masuk DANA Bisnis ke toko QRIS yang tidak berpasangan tetap pemasukan, ditandai Perlu dicek.

## Bukan tujuan
- Uang masuk ke BTN (gaji, dsb.) — belum ada contoh.
- Mengubah laporan, saldo, grafik: draf bukan transaksi.
- Memproses ulang data lama selain 3 pembayaran 20-12 (lihat Rollout).

## Anti-tujuan
- Draf/pasangan tidak boleh menggandakan transaksi yang sudah ada (manual atau dari notifikasi).
- Pindah uang ke rekening sendiri tidak boleh tercatat sebagai pengeluaran + pemasukan.

## Pendekatan
- **Draf sebagai notifikasi berstatus baru `needs_amount`** (dipilih — keputusanku, pengguna
  menyerahkan cara). Transaksi tetap wajib `amount > 0`; draf baru menjadi transaksi saat nominal
  diisi atau pasangan ditemukan. Laporan/saldo tidak tersentuh.
- Transaksi dengan nominal kosong/flag "perlu nominal": ditolak — semua agregasi, constraint, dan
  matcher harus diubah.
- Pemasangan: memperluas pola `transfer_matcher` yang ada (pasangan dari notifikasi, jendela 2
  menit, kandidat terdekat) dengan kunci **nama** alih-alih nominal, karena sisi BTN tak punya nominal.
- Pemasangan dikerjakan sekarang juga (keputusan pengguna: "sekalian").

## Perilaku

### Parser BTN (baru)
Judul (setelah trim) yang dikenali; isi teks diabaikan:
- `Payment <nama> Successful` → draf pengeluaran, nama = `<nama>`.
- `Transfer Antar Bank Ke <nama>[ - BANK <bank>][ ...]` → draf pengeluaran, nama = `<nama>`.
  Judul asli bisa terpotong Android dengan akhiran `  ...` (contoh nyata:
  `Transfer Antar Bank Ke RAMADHONI GIBRAN MAULANA  ...`); buang akhiran itu dan bagian ` - BANK …`.
- Judul lain yang mengandung kata `Successful` (tanpa beda huruf) → `failed` (ParseError), agar
  jenis transaksi baru terlihat di "Gagal dibaca".
- Judul lain (promo, "Jaga keamanan rekening…", `... Failed`) → `ignored`.
Contoh nyata untuk fixture: `Payment GEN MOTOR Successful`, `Payment SOTO MIE BOGOR 99 BNK OJI Successful`,
`Payment TEH BOERKAH AL FALAH Successful`, judul transfer di atas, dan contoh dari pengguna
`Transfer Antar Bank Ke ALEK NURYADIN - BANK BRI ...` (nama orang boleh disamarkan di fixture).

### Parser DANA (ubah)
`RpX diterima di <toko>.` → pemasukan dengan merchant `<toko>` (mis. `Ryo Games, Service`).
`RpX diterima DANA Bisnis.` tetap tanpa merchant. Ini juga memperbaiki dedup: dua penerimaan senilai
dalam menit yang sama dari toko berbeda tidak lagi bertabrakan.

### Pencocokan nama
Normalisasi: huruf kecil, setiap karakter non-alfanumerik → spasi, spasi dirapatkan, trim.
Cocok bila sama, atau salah satunya awalan yang lain **pada batas kata**
(`ryo games` cocok `ryo games service`; `ryo` tidak cocok `ryogames`). Nama kosong tidak pernah cocok.

### Draf BTN diproses (notifikasi BTN masuk atau diparse ulang)
1. Cari transaksi `income`, `source=notification`, akun ≠ akun BTN, `occurred_at` dalam ±2 menit dari
   `posted_at` draf, merchant cocok nama draf. Beberapa kandidat → yang waktunya terdekat.
2. Ketemu → kandidat diubah menjadi transfer: `account_id` = akun BTN, `to_account_id` = akun kandidat,
   `raw_notification_id` = raw BTN, `counter_raw_notification_id` = raw kandidat, `category_id` None,
   `needs_review` False, nominal & waktu kandidat dipertahankan, merchant = merchant kandidat,
   `dedup_hash` dikosongkan (hash ulang bisa bertabrakan bila ada dua pindahan identik dalam satu menit). Raw BTN → `parsed`.
3. Tidak ketemu → raw BTN → `needs_amount`. Tidak ada transaksi.

### Uang masuk dari notifikasi dibuat (semua parser)
Setelah transaksi income dibuat dan `match_transfer` tidak memasangkannya: cari raw `needs_amount`
dari package lain, `posted_at` ±2 menit dari `occurred_at` income, nama draf (diparse ulang dari judul)
cocok merchant income; terdekat dulu. Ketemu → ubah income persis seperti langkah 2 di atas, raw draf
→ `parsed`.

### Uang masuk DANA tak berpasangan
Penerimaan DANA ke toko (yang punya merchant) yang setelah semua pemasangan tetap `income` →
`needs_review = True`. Saat penerimaan itu kemudian dipasangkan (oleh draf BTN atau oleh
`match_transfer` dengan pengeluaran senilai), transfer hasilnya **tidak** mewarisi flag review dari
sisi masuk. Aturan umum baru untuk `match_transfer`: `needs_review` transfer = milik sisi keluar saja
(nominal sisi masuk sudah dikonfirmasi oleh sisi keluar). Penerimaan `diterima DANA Bisnis.` (format
lama, tanpa toko) tidak berubah.

### Mengisi nominal
`POST /raw-notifications/{id}/amount` body `{"amount": <int > 0>}`:
raw harus `needs_amount` (selain itu 409). Membuat transaksi `expense` di akun BTN: merchant = nama
draf, `occurred_at` = `posted_at`, `source=notification`, `raw_notification_id` = raw, kategori lewat
`pick_category` seperti biasa, `needs_review` False, lalu `match_transfer` seperti transaksi notifikasi
lain. Raw → `parsed`. Jalur ini memakai `_create_transaction` yang ada tanpa `dedup_hash` (dua draf identik di menit yang
sama adalah dua pembayaran sungguhan), bukan jalur insert baru.

`POST /raw-notifications/{id}/dismiss`: raw harus `needs_amount` (selain itu 409) → `ignored`.

### Review: tab "Isi nominal"
Tab pertama di Review (sebelum "Perlu dicek"), badge jumlah draf. Daftar raw `needs_amount` (filter
bulan berlaku seperti tab lain), tiap kartu: judul notifikasi, jam (WIB), input nominal rupiah, tombol
**Simpan** dan **Bukan transaksi**. Setelah simpan: toast, draf hilang dari daftar, data transaksi
dan saldo di-refresh. Kosong → empty state "Tidak ada yang perlu diisi". `?tab=amount` membuka tab ini.

### Status `needs_amount`
Nilai enum baru di `parse_status` (migrasi Alembic `ALTER TYPE ... ADD VALUE`). "Parse ulang semua"
tetap hanya `failed`. Reparse satu raw `needs_amount` menjalankan ulang langkah draf (bisa menemukan
pasangan). `_has_transaction` tetap mencegah pemrosesan ganda.

### Draf terlihat di luar Review
- Badge Review di sidebar/nav bawah (`ReviewBadge`, kini dari `useNeedsReviewCount`) = transaksi
  `needs_review` + draf `needs_amount`.
- Tutup bulan: endpoint month-close mendapat field baru `needs_amount` (jumlah raw `needs_amount`
  dengan `posted_at` di bulan itu); `monthCloseStatus` menganggapnya `pending` seperti
  `failed_notifications`; halaman /tutup-bulan menampilkannya sebagai baris tersendiri yang menaut ke
  `/review?tab=amount`.

### Duplikat dengan transaksi manual
Tidak ada pengecekan otomatis terhadap transaksi manual: transaksi manual tak punya `dedup_hash` dan
jamnya jarang presisi. Perlindungannya tombol **Bukan transaksi**. Anti-tujuan "tidak menggandakan"
berlaku untuk transaksi dari notifikasi. (Sudah dicek di produksi: 3 pembayaran 20-12 belum dicatat
manual; transaksi BTN manual terakhir 19-12 22:31 WIB.)

### Biaya admin
Tidak dicatat (fee 0), sama seperti transfer otomatis yang ada. Untuk pindah ke rekening sendiri,
nominal = yang diterima. Biaya bisa ditambahkan lewat edit transfer yang sudah ada. Draf "Isi
nominal": pengguna mengetik nominal yang ingin dicatat.

## Rollout (dikerjakan saat deploy)
- Isi `package_name` akun BTN = `id.co.btn.mobilebanking.android` (akun saat ini tanpa package).
- Reparse hanya 3 raw pembayaran 20-12 (GEN MOTOR, SOTO MIE BOGOR 99, TEH BOERKAH) → masuk "Isi nominal".
- **Jangan** reparse raw `Transfer Antar Bank Ke RAMADHONI…` 20-12 00:55: pengguna sudah mengubah
  pasangannya menjadi transfer BTN→Jago (raw Jago terpasang di transaksi itu); raw BTN tetap `ignored`.
- Raw BTN lama (promo) tidak diubah.

## Diserahkan ke builder
- Bentuk hasil parser untuk "tanpa nominal" (tipe hasil baru vs perluasan `ParsedTransaction`), asal
  `amount > 0` tetap berlaku untuk transaksi.
- Letak kode pemasangan nama (modul baru di `services/` atau perluasan `transfer_matcher`).
- Komponen input nominal: pakai yang dipakai form "Catat tunai".

## Keputusanku (koreksi bila keliru)
- Jendela pemasangan 2 menit (sama dengan `match_transfer`; contoh nyata BTN→Jago selisih 1 detik).
- Pencocokan nama awalan pada batas kata.
- `needs_review` transfer hasil pasangan hanya dari sisi keluar.
- Tab "Isi nominal" diletakkan pertama karena paling sering butuh tindakan.
- Draf ikut dihitung di badge Review dan menahan status "siap" di Tutup bulan.
- Tanpa cek duplikat terhadap transaksi manual; tombol "Bukan transaksi" sebagai pengaman.
- Biaya admin BTN tidak dicatat otomatis.
