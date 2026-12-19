# Halaman Akun: kartu sebagai item (desain singkat)

## Tujuan
Di `/akun`, setiap akun tampil sebagai kartu berwarna seperti kartu dompet (referensi: tampilan wallet bergaya kartu bank),
bukan kartu putih yang membungkus kartu lain. Semua tipe akun (bank, e-wallet, tunai) jadi kartu.

Bukan tujuan: kartu bertumpuk/expand (pilihan A ditolak), logo bank asli, sembunyikan saldo.

## Pendekatan
- A. Tumpuk seperti dompet, klik untuk buka detail: ditolak pemilik.
- **B. Grid kartu terpisah (dipilih):** 1 kolom mobile, 2 kolom `md`, detail langsung terlihat di bawah tiap kartu.

## Desain
- `<Card>` pembungkus di `AccountCard` dihapus. Tiap `<li>` = kartu visual + detail di bawahnya.
- Kartu visual (rasio kartu ~1.586, sudut bulat, gradasi, teks putih):
  - kiri atas: monogram (huruf awal) + nama akun; di bawahnya `Bank • IDR` / `E-wallet • IDR` / `Tunai • IDR`, badge "Nonaktif" bila nonaktif.
  - kanan atas: label `SALDO` + nominal (`Money`).
  - tanpa ikon edit: seluruh kartu adalah `<button>` (aria-label `Ubah <nama>`) yang membuka dialog ubah akun yang sudah ada.
  - karena saldo tak lagi bisa jadi tautan, di bawah kartu ada tautan teks kecil "Lihat transaksi" ke `/transaksi?akun=<id>`. *Keputusan Claude.*
  - dekorasi: chip + ikon contactless di bawah, gelombang/lingkaran halus — CSS saja.
- Warna: dipilih dari palet gradasi tetap berdasarkan hash `account.id` (stabil per akun). *Keputusan Claude.*
- Di bawah kartu (tanpa pembungkus): tombol target tabungan, `SavingGoalContribution`, catatan "Cocok dengan saldo…", blok "Saldo tidak cocok" + tombol penyesuaian — perilaku tidak berubah.
- Akun nonaktif: kartu `opacity-70`.
- `HoloCard` (komponen, CSS `.hc-*`, tombol "Balik kartu", efek tilt/flip) dihapus karena tak dipakai lagi; e2e HoloCard diganti satu test kartu akun (terlihat, nama & saldo, tap kartu membuka dialog ubah, tidak overflow di mobile). *Keputusan Claude.*

## Diserahkan ke pembuat
Palet persis, ukuran font, bentuk dekorasi — asal teks putih kontras cukup (≥ 4.5:1) di tema terang & gelap.
