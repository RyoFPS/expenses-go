# Title-only Capture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Notifikasi yang hanya punya judul tersimpan di server; DANA Bisnis format "diterima di <toko>" terparse.

**Architecture:** Longgarkan validasi `text` di `backend/app/schemas/ingest.py` dan `NotificationExtractor.kt`; tambah alternatif regex `_DANA_RECEIPT`.

**Tech Stack:** FastAPI/Pydantic v2 + pytest (docker compose), Kotlin + JUnit (Gradle).

**Spec:** `docs/superpowers/specs/2026-12-19-title-only-capture-design.md`

## Global Constraints
- Tolak payload bila `title` dan `text` sama-sama kosong/blank (422). Batas panjang tetap.
- Parser hanya dari notifikasi asli; nama toko disamarkan di fixture tanpa mengubah struktur kalimat.

## Review Focus
- Judul hanya spasi + text kosong → harus 422 (Task 1).
- Notifikasi judul-saja dari app yang sudah punya parser → tidak boleh error 500; judul tak dikenal → `ignored`, judul transaksi dikenal (mis. BCA "Catatan Finansial") → `failed` agar terlihat di Review (Task 1).
- Idempotensi: notifikasi judul-saja yang sama dikirim dua kali → satu baris (hash sudah mencakup title) (Task 1).
- Android: judul ada, text & bigText null → `text == ""` (Task 3).

---

### Task 1: Server menerima notifikasi judul-saja
**Files:** Modify `backend/app/schemas/ingest.py`; Test `backend/tests/test_ingest.py`
- [ ] Tests: `test_title_only_is_accepted` (title="Payment Sate Madura Successful", text="" → 202, raw.text == ""); `test_title_only_is_idempotent` (kirim 2× → 1 baris); ganti kasus 422 `empty-text` menjadi `empty-title-and-text` (`title="  ", text=""`); `test_title_only_from_parsed_package_is_ignored` (package BCA, text "" → raw `ignored`, bukan error).
- [ ] Run `docker compose run --rm api pytest -q tests/test_ingest.py` → FAIL.
- [ ] `text` `min_length=0`; `model_validator(mode="after")`: `if not self.title.strip() and not self.text.strip(): raise ValueError("title atau text harus diisi")`.
- [ ] Run → PASS; full `pytest -q` → PASS. Commit.

### Task 2: DANA Bisnis "diterima di <toko>"
**Files:** Modify `backend/app/parsers/wallets.py:18`, `backend/tests/fixtures/wallets/qris_self_transfer.json` (key `dana_store`), Test `backend/tests/test_parser_wallets.py`
- [ ] Test: `test_dana_store_receipt_is_income` → `parse("Pembayaran Masuk", "Rp50.000 diterima di Toko Contoh, Service.")` == income 50000, confidence 0.95.
- [ ] Run → FAIL (ParseError). Regex: `(?P<amount>Rp\s*[\d.,]+)\s+diterima\s+(?:DANA\s+Bisnis|di\s+\S.*?)\.`. Run → PASS. Commit.

### Task 3: Android tangkap notifikasi judul-saja
**Files:** Modify `android/.../capture/NotificationExtractor.kt`; Test `android/app/src/test/.../NotificationExtractorTest.kt`
- [ ] Test ganti `ignores empty or blank body` → `keeps title-only notification with empty text` + `ignores notification without title and body`.
- [ ] Run `./gradlew testDebugUnitTest` → FAIL; implement; → PASS; `./gradlew assembleDebug`. Commit.
