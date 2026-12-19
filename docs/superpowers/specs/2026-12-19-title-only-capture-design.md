# Tangkap notifikasi tanpa isi + format DANA Bisnis baru (Tahap 1)

## Tujuan
Notifikasi transaksi BTN (bale by BTN) hanya punya judul, mis. "Payment Sate Madura pole-pole Successful",
"Transfer Antar Bank Ke <NAMA> - BANK BRI ...", tanpa isi dan tanpa nominal. Android membuangnya (body kosong) dan
server menolaknya (`text` min 1), jadi tidak pernah tersimpan. ShopeePay/SeaBank mungkin sama (belum diketahui).
Tahap 1 hanya memastikan notifikasi itu tersimpan mentah agar contoh asli terkumpul, dan memperbaiki parser DANA
Bisnis untuk format baru yang sudah terlihat.

Bukan tujuan (Tahap 2, setelah contoh BTN asli terkumpul): parser BTN, draf "isi nominal" di Review, pemasangan
BTN "Payment Ryo Games" + DANA "diterima di Ryo Games" menjadi transfer.

## Pendekatan
Satu cara masuk akal: longgarkan validasi di kedua sisi secukupnya; tidak ada perubahan skema DB.

## Desain
- Server `NotificationIn`: `text` boleh kosong; tolak (422) bila `title` dan `text` sama-sama kosong/blank.
- Android `NotificationExtractor`: body kosong tetapi judul ada → simpan dengan `text = ""`; judul dan body kosong → abaikan.
- Parser yang ada menerima `text = ""` tanpa error (tidak cocok pola → `None`/ignored seperti biasa).
- `DanaParser`: judul "Pembayaran Masuk" + "Rp50.000 diterima di <Nama Toko>, Service." → pemasukan (sama seperti
  format lama "diterima DANA Bisnis."). Contoh asli dari raw 2026-12-17/18, nama toko disamarkan di fixture.
- Dua raw DANA yang gagal (10.000 dan 50.000) **tidak** di-reparse: pengguna sudah mencatatnya manual; reparse akan
  menggandakan saldo DANA. *Keputusan Claude.*
- APK baru perlu dipasang ulang di HP pengguna.
