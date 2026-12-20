# Nama toko dari notifikasi QRIS BCA — desain singkat

## Kenapa
Notifikasi myBCA "Catatan Finansial" untuk pengeluaran tidak memuat nama toko. Untuk sebagian merchant
QRIS (yang bekerja sama; tidak bisa diatur pengguna) myBCA juga mengirim "Pembayaran QRIS Berhasil"
yang memuat nama toko. Pengguna ingin nama toko terisi otomatis bila tersedia.

## Pendekatan
- **Dipilih:** notifikasi QRIS hanya *memperkaya* pengeluaran BCA yang sudah ada (nominal sama, ≤ 2 menit,
  belum ber-merchant). Tidak pernah membuat transaksi sendiri, jadi tidak ada risiko ganda.
- Ditolak: QRIS membuat transaksi + dedup lintas format (lebih besar; "Catatan Finansial" selalu datang).
- Ditolak (terpisah, lebih besar): membaca email transaksi BCA.

## Perilaku
- Parser BCA, judul `Pembayaran QRIS Berhasil`, isi
  `Transaksi pembayaran QRIS di <toko> sebesar IDR IDR 27,000.00 pada 16 Desember 2026 20:20:10 telah berhasil diproses.`
  (prefix `IDR` bisa ganda) → hasil baru `MerchantHint(merchant, amount, occurred_at)`; jam = WIB.
  Isi tak cocok → ParseError (failed).
- Diproses: cari pengeluaran notifikasi di akun BCA, nominal sama, `merchant` kosong,
  `counter_raw_notification_id` kosong, `occurred_at` dalam ±2 menit dari jam QRIS; terdekat dulu.
  Ketemu → `merchant` = toko, `counter_raw_notification_id` = raw QRIS, raw `parsed`.
  Tidak ketemu → raw `ignored`.
- Pengeluaran BCA tanpa merchant baru dibuat → cari raw QRIS BCA `ignored` (posted_at ±3 menit), yang
  hint-nya cocok (nominal sama, jam ±2 menit) → perkaya seperti di atas.
- Kategori, nominal, jam transaksi tidak diubah.

## Rollout
Reparse raw QRIS 16-12 (`1cd20e38…`) → pengeluaran Rp27.000 BCA 16-12 20:20 mendapat merchant SPBU.
