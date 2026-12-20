# Nama toko QRIS BCA Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** "Pembayaran QRIS Berhasil" myBCA mengisi merchant pengeluaran BCA yang cocok.
**Architecture:** Parser BCA → `MerchantHint`; modul `services/merchant_hint.py` memasang hint ke expense
(dipanggil dari `process_raw`) dan mencari hint tertunda saat expense BCA dibuat (dari `_create_transaction`).
**Tech Stack:** Python, SQLAlchemy async, pytest (docker via WSL).
**Spec:** `docs/superpowers/specs/2026-12-20-bca-qris-merchant-design.md`

## Global Constraints
- Jendela ±2 menit (`transfer_matcher.WINDOW`), nominal sama persis, hanya `source=notification`, `type=expense`,
  `merchant IS NULL`, `counter_raw_notification_id IS NULL`, akun = akun package BCA.
- QRIS tidak pernah membuat transaksi; kategori/nominal/jam tidak diubah.

## Review Focus
1. Dua pengeluaran BCA senilai dalam jendela: hanya yang terdekat ke jam QRIS yang diperkaya. → `test_qris_enriches_closest_expense`
2. QRIS datang sebelum Catatan Finansial → diperkaya saat expense dibuat. → `test_qris_before_expense_enriches_later`
3. Reparse raw QRIS yang sudah dipakai → tetap `parsed`, tidak memperkaya expense lain. → `test_qris_reparse_is_idempotent`
4. Format `IDR IDR` dan `IDR` tunggal sama-sama terbaca. → parametrize di test parser.
5. QRIS tanpa pengeluaran cocok → `ignored`, tanpa transaksi. → `test_qris_without_expense_is_ignored`

### Task 1: Parser + pemasangan hint
**Files:** `backend/app/parsers/base.py` (`MerchantHint`), `backend/app/parsers/__init__.py`, `backend/app/parsers/bca.py`,
`backend/app/services/merchant_hint.py` (baru), `backend/app/services/processing.py`,
`backend/tests/fixtures/bca/qris.json` (baru), `backend/tests/test_bca_qris.py` (baru), `docs/DECISIONS.md` (D-047).

**Interfaces:**
- `class MerchantHint(BaseModel): merchant: str; amount: int (>0); occurred_at: datetime (aware)`
- `async apply_hint(session, raw, hint, account) -> Transaction | None`
- `async apply_pending_hint(session, tx) -> Transaction | None`
- `process_raw`: `MerchantHint` → `parsed` bila `apply_hint` berhasil, selain itu `ignored`.
- `_create_transaction`: expense tanpa merchant → `apply_pending_hint`.

- [ ] Step 1: test gagal (parser: fixture asli → `MerchantHint("SPBU 34.169.34 CIKARETQ", 27000, 2026-12-16 20:20:10 WIB)`; varian `IDR 27,000.00`; isi rusak → ParseError; plus 5 test Review Focus dan `test_expense_then_qris_sets_merchant`).
- [ ] Step 2: `docker compose run --rm api pytest -q tests/test_bca_qris.py` → FAIL (ImportError).
- [ ] Step 3: implementasi sesuai Interfaces.
- [ ] Step 4: `docker compose run --rm api pytest -q` → semua PASS.
- [ ] Step 5: commit `feat(parser): nama toko dari notifikasi QRIS BCA`.
