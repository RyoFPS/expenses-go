# Cocokkan saldo manual — desain singkat

## Kenapa
DANA tidak mengirim notifikasi saat membayar (hanya terlihat di app-nya), jadi uang keluar DANA tidak pernah tercatat
otomatis dan saldo terhitung makin jauh dari saldo asli. DANA juga tidak pernah mengirim saldo, sehingga alur
"Saldo tidak cocok → Buat transaksi penyesuaian" (butuh snapshot dari notifikasi) tidak pernah muncul untuk DANA.
Pengguna memilih: cukup saldo & total pengeluaran benar, tanpa rincian per pembayaran.

## Pendekatan (dipilih: A)
- **A. Cocokkan saldo manual** — pengguna mengetik saldo yang terlihat di app; selisih jadi satu transaksi
  "Penyesuaian saldo". Dipilih: murah, memakai alur penyesuaian yang sudah ada.
- B. Catat manual per pembayaran (Catat tunai) — sudah bisa sekarang; rinci tapi repot.
- C. Membaca riwayat dari layar app DANA — rapuh dan berat; ditolak.

## Desain
- Tombol **"Cocokkan saldo"** di setiap kartu akun (/akun), semua jenis akun.
- Dialog: "Saldo menurut aplikasi ini: Rp X" + input "Saldo di app <akun> sekarang (Rp)" + tombol "Cocokkan".
- Backend `POST /api/v1/accounts/{id}/balance-check` body `{balance: int >= 0}` (StrictInt):
  simpan `BalanceSnapshot(balance, observed_at=now, raw_notification_id=NULL)`, lalu `create_adjustment` yang sudah
  ada (transaksi manual kategori "Penyesuaian saldo", occurred_at = waktu snapshot). Respons 200
  `{adjustment: TransactionOut | null}` — null bila saldo sudah cocok (snapshot tetap disimpan).
- Toast: "Saldo sudah cocok" atau "Penyesuaian −Rp 85.000 dicatat" (tanda: pengeluaran negatif).
- Saldo 0 boleh; negatif/pecahan/kosong ditolak (422).
- Teks kartu dibuat netral sumber: "Cocok dengan saldo tercatat …" dan "Saldo <waktu> tercatat Rp X, hitungan …".

## Non-goals
Rincian/kategori pembayaran DANA; pengingat berkala; membatalkan penyesuaian selain menghapus transaksinya.

## Konsekuensi
Pengeluaran DANA yang tak tercatat masuk laporan sebagai kategori "Penyesuaian saldo". Snapshot manual juga membuat
akun DANA terverifikasi di Tutup bulan.
