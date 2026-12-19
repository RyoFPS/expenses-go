# Pocket Jago sebagai akun sendiri — desain singkat

## Kenapa
Target tabungan ("Macbook M1 8/512") menempel ke akun Jago dan progresnya = seluruh saldo Jago.
Top up dana darurat ke Jago akan ikut terhitung sebagai progres target. Di aplikasi Jago uang itu
dipisah per pocket; aplikasi ini perlu bisa memisahkannya juga.

## Pendekatan (dipilih: A)
- **A. Tiap pocket = akun sendiri** (dipilih). Akun, transfer, saldo, dan target per akun sudah ada;
  yang baru hanya parser notifikasi pindah pocket dan cara menentukan akun sumbernya.
- B. Pocket sebagai bagian dalam akun: tabel + kolom baru, semua perhitungan saldo/laporan/target
  harus diubah. Kira-kira 3–4× kerja A.
- C. Target dihitung dari setoran yang ditandai: perubahan kecil, tapi angka bisa beda dengan isi
  pocket sebenarnya dan setiap setoran harus ditandai manual.

## Desain
- **Akun pocket dibuat manual** lewat /akun → "Tambah akun", nama `Jago <nama pocket>`
  persis seperti di aplikasi Jago, misalnya `Jago GoPay Simpanan`, `Jago Dana Darurat`, tanpa
  package. Akun `Jago` yang sudah ada (dengan package Jago) = Main Pocket. *(Keputusanku:
  konvensi nama dipakai untuk mencocokkan, tanpa kolom/UI baru.)*
- **Notifikasi pindah pocket** (judul `Jago`, isi
  `Rp3.000.000 has been moved from your Main Pocket Pocket to your GoPay Simpanan Pocket.`)
  diparse jadi transfer: dari pocket asal ke pocket tujuan.
  - `Main Pocket` → akun `Jago` (akun dengan package Jago).
  - Pocket lain → akun bernama `Jago <nama pocket>` (huruf besar/kecil diabaikan).
  - **Pocket yang belum punya akun dianggap bagian dari akun `Jago`.** Jika asal dan tujuan
    jatuh ke akun yang sama, notifikasi ditandai *ignored*, tidak ada transaksi.
    *(Keputusanku: pindah pocket tidak pernah boleh jadi pengeluaran/pemasukan, karena uangnya
    tidak keluar dari Jago.)*
- Notifikasi bayar ("You have paid …") dan uang masuk ("… has sent … to you") tetap ke akun `Jago`.
- **Setelah rilis (langkah kamu):** buat akun `Jago GoPay Simpanan`, pindahkan target Macbook ke
  pocket yang memang dipakai menabung, lalu "Parse ulang semua" di Review supaya notifikasi pindah
  pocket 3 jt tanggal 20-12 jadi transfer.

## Bukan tujuan
- Mengelompokkan kartu Jago di /akun (urutan & nama sudah membuatnya terlihat satu keluarga).
- Pocket di bank lain, pocket USD/Deposito (bunga, kurs).
- Pembayaran GoPay yang menarik langsung dari pocket GoPay Simpanan (belum ada contoh notifikasi).

## Untuk builder
- Parser perlu bisa menyebut akun **asal** (bukan hanya tujuan): tambah petunjuk akun asal di
  `ParsedTransaction`, diresolusi di `processing.py` dengan aturan nama di atas.
- Fixture dari notifikasi asli di atas; test: Main→pocket terdaftar, pocket→Main, pocket→pocket,
  pocket tak terdaftar (→ ignored), dan reparse membuat transfer setelah akun dibuat.
