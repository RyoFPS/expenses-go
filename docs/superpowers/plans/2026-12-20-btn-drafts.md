# Draf BTN "Isi nominal" Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Notifikasi BTN tanpa nominal menjadi draf "Isi nominal" di Review, atau otomatis menjadi transfer bila ada uang masuk bernama sama (≤ 2 menit) di akun lain.

**Architecture:** Parser BTN mengembalikan `AmountMissing(merchant)`; `processing` mencoba memasangkannya dengan income notifikasi (modul baru `services/draft_matcher.py`), selain itu raw diberi status baru `needs_amount`. Income yang dibuat belakangan juga mencari draf. Endpoint baru mengisi nominal (lewat `_create_transaction` yang ada) atau membuang draf. Web: tab "Isi nominal", badge, tutup bulan.

**Tech Stack:** FastAPI, SQLAlchemy async, Alembic, pytest (docker via WSL); Next.js (baca `web/AGENTS.md`), TanStack Query, vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-20-btn-drafts-design.md`

## Global Constraints

- Package BTN: `id.co.btn.mobilebanking.android`.
- Jendela pemasangan: 2 menit (pakai `transfer_matcher.WINDOW`).
- Pencocokan nama: huruf kecil, non-alfanumerik → spasi, spasi dirapatkan; cocok bila sama atau salah satunya awalan yang lain pada batas kata; nama kosong tidak cocok.
- Transaksi tetap wajib `amount > 0`; draf bukan transaksi.
- Transfer hasil pemasangan draf: `account_id` = akun BTN, `to_account_id` = akun income, `raw_notification_id` = raw BTN, `counter_raw_notification_id` = raw income, `category_id` None, `needs_review` False, nominal/waktu/merchant dari income, `dedup_hash` dihitung ulang.
- `match_transfer`: `needs_review` transfer = milik sisi keluar saja.
- Teks UI: tab "Isi nominal", tombol "Simpan" dan "Bukan transaksi", empty state "Tidak ada yang perlu diisi", `?tab=amount`.
- Biaya admin tidak dicatat; tanpa cek duplikat terhadap transaksi manual.

## Review Focus

1. Dua draf BTN bernama sama dalam jendela, satu income: hanya draf terdekat yang dipasangkan, yang lain tetap `needs_amount`. → Task 2 `test_two_drafts_one_income_pairs_closest`.
2. Nama BTN terpotong di tengah kata (tidak cocok nama) lalu nominal diisi sama dengan income tak berpasangan: `match_transfer` memasangkannya, tidak ada expense+income ganda. → Task 3 `test_complete_draft_pairs_by_amount_when_name_truncated`.
3. Isi nominal / buang pada raw yang bukan `needs_amount` → 409; nominal ≤ 0 → 422. → Task 3 `test_complete_and_dismiss_require_needs_amount`.
4. Reparse raw `needs_amount` tanpa pasangan: tetap `needs_amount`, tidak membuat transaksi. → Task 2 `test_reparse_draft_without_partner_stays_needs_amount`.
5. Penerimaan DANA tak berpasangan (needs_review) lalu dipasangkan `match_transfer` dengan pengeluaran senilai: transfer tidak needs_review. → Task 2 `test_paired_dana_receipt_does_not_need_review`.

---

### Task 1: Parser BTN dan DANA

**Files:**
- Modify: `backend/app/parsers/base.py`, `backend/app/parsers/__init__.py` (ekspor `AmountMissing`)
- Create: `backend/app/parsers/btn.py`
- Modify: `backend/app/parsers/registry.py` (daftarkan `BtnParser`)
- Modify: `backend/app/parsers/wallets.py` (DANA merchant + `review_if_unpaired`)
- Create: `backend/tests/fixtures/btn/notifications.json`
- Create: `backend/tests/test_parser_btn.py`; Modify: `backend/tests/test_parser_wallets.py`

**Interfaces:**
- Produces: `class AmountMissing(BaseModel): merchant: str` (min_length 1); `Parser.parse(...) -> ParsedTransaction | AmountMissing | None`; `ParsedTransaction.review_if_unpaired: bool = False`; `BtnParser.package_names == {"id.co.btn.mobilebanking.android"}`.

- [ ] **Step 1: Fixture & test gagal**

Fixture (judul asli, nama orang disamarkan; isi `text` = `""`, plus `provenance`): `payment_gen_motor` = `Payment GEN MOTOR Successful`, `payment_soto` = `Payment SOTO MIE BOGOR 99 BNK OJI Successful`, `transfer_truncated` = `Transfer Antar Bank Ke BUDI CONTOH  ...`, `transfer_bank` = `Transfer Antar Bank Ke ALEK CONTOH - BANK BRI ...`.

```python
@pytest.mark.parametrize(("key", "name"), [
    ("payment_gen_motor", "GEN MOTOR"),
    ("payment_soto", "SOTO MIE BOGOR 99 BNK OJI"),
    ("transfer_truncated", "BUDI CONTOH"),
    ("transfer_bank", "ALEK CONTOH"),
])
def test_btn_transaction_titles_need_amount(key, name):
    s = SAMPLES[key]
    assert get_parser(s["package_name"]).parse(s["title"], s["text"]) == AmountMissing(merchant=name)

def test_btn_unknown_successful_title_fails():
    with pytest.raises(ParseError):
        BtnParser().parse("Top Up Something Successful", "")

@pytest.mark.parametrize("title", ["Jaga keamanan rekening dimulai dari kebiasaan  ...", "Payment GEN MOTOR Failed", "Pindah KPR-nya, ringankan cicilannya!"])
def test_btn_other_titles_ignored(title):
    assert BtnParser().parse(title, "promo") is None
```

Di `test_parser_wallets.py`: `test_dana_store_receipt_is_income` diperluas → merchant `"Toko Contoh, Service"` dan `review_if_unpaired is True`; tambah assert bahwa `Rp2.460 diterima DANA Bisnis.` → merchant None, `review_if_unpaired is False`.

- [ ] **Step 2: Jalankan, pastikan gagal**

Run: `docker compose build -q api && docker compose run --rm api pytest -q tests/test_parser_btn.py tests/test_parser_wallets.py`
Expected: FAIL (ImportError `AmountMissing` / assertion merchant).

- [ ] **Step 3: Implementasi**

`_DANA_RECEIPT` mendapat grup bernama untuk toko (`di\s+(?P<store>\S.*?)`). BTN: dua regex judul (`fullmatch` pada `title.strip()`, case-insensitive); akhiran `\s*\.\.\.` dan ` - BANK …` dibuang dari nama.

- [ ] **Step 4: Jalankan, pastikan lolos** — perintah sama. Expected: PASS.

- [ ] **Step 5: Commit** `feat(parser): BTN tanpa nominal jadi AmountMissing; DANA simpan nama toko`

### Task 2: Status `needs_amount` dan pemasangan draf

**Files:**
- Create: `backend/alembic/versions/20261220_parse_status_needs_amount.py` (revision `20261220_needs_amount`, down_revision `20261122_recurring_bills`; `ALTER TYPE parse_status ADD VALUE IF NOT EXISTS 'needs_amount'` di `autocommit_block`; downgrade: `RuntimeError` bila ada raw `needs_amount`, selain itu no-op dengan komentar bahwa Postgres tak bisa menghapus nilai enum)
- Modify: `backend/app/models/enums.py` (`ParseStatus.needs_amount`)
- Create: `backend/app/services/draft_matcher.py`
- Modify: `backend/app/services/processing.py`, `backend/app/services/transfer_matcher.py`
- Modify: `docs/DECISIONS.md` (D-046)
- Create: `backend/tests/test_btn_drafts.py`

**Interfaces:**
- Consumes: `AmountMissing`, `ParsedTransaction.review_if_unpaired`, `BtnParser` (Task 1).
- Produces:
  - `draft_matcher.names_match(a: str | None, b: str | None) -> bool`
  - `async draft_matcher.pair_draft(session, raw: RawNotification, name: str, account: Account) -> Transaction | None`
  - `async draft_matcher.pair_income(session, tx: Transaction) -> Transaction | None` (mencari raw `needs_amount` package lain; nama draf diambil dengan memparse ulang judul via `get_parser`; set raw draf `parsed`)
  - `process_raw`: `AmountMissing` → `parsed` bila `pair_draft` berhasil, selain itu `needs_amount`. Akun BTN lewat `_account_for` (tak ada akun → `failed` seperti biasa).
  - `_create_transaction`: setelah `match_transfer`, bila hasil masih `income` dari notifikasi → `pair_income`; bila masih `income` dan `parsed.review_if_unpaired` → `needs_review = True`.

- [ ] **Step 1: Test gagal**

`names_match` unit (parametrize): `("Ryo Games", "Ryo Games, Service") True`, `("RAMADHONI GIBRAN MAULANA", "ramadhoni gibran maulana") True`, `("ryo", "ryogames") False`, `("", "x") False`, `(None, "x") False`.

DB test (akun: `BTN` package BTN, `Jago` package Jago, `DANA` package `id.dana`, `BCA` package BCA; ingest lewat `RawNotification` + `reparse`, pola `test_parser_wallets.py::_reparse_jago`):
- `test_btn_then_jago_becomes_transfer`: raw BTN `Transfer Antar Bank Ke BUDI CONTOH  ...` T0, lalu Jago `BUDI CONTOH has sent Rp3.000.000 to you. …` T0+1s → satu transaksi transfer 3_000_000 BTN→Jago, `raw_notification_id` = raw BTN, `counter_raw_notification_id` = raw Jago, `needs_review` False; raw BTN `parsed`.
- `test_jago_then_btn_becomes_transfer`: urutan dibalik, hasil sama.
- `test_dana_store_then_btn_payment_becomes_transfer`: DANA `Rp50.000 diterima di Ryo Games, Service.` lalu BTN `Payment Ryo Games Successful` → transfer 50_000 BTN→DANA, tidak needs_review.
- `test_btn_without_partner_is_needs_amount`: BTN `Payment GEN MOTOR Successful` → raw `needs_amount`, 0 transaksi.
- `test_partner_outside_window_not_paired`: Jago income T0+3 menit → draf tetap `needs_amount`, income tetap income.
- `test_two_drafts_one_income_pairs_closest` (Review Focus 1).
- `test_reparse_draft_without_partner_stays_needs_amount` (Review Focus 4).
- `test_unpaired_dana_store_receipt_needs_review`: hanya DANA toko → income `needs_review` True.
- `test_paired_dana_receipt_does_not_need_review` (Review Focus 5): DANA toko lalu pengeluaran BCA senilai dalam 2 menit → transfer `needs_review` False.
- `test_btn_without_account_fails`: tanpa akun BTN → `failed`, error "belum ada akun".

- [ ] **Step 2: Jalankan, pastikan gagal**

Run: `docker compose build -q api && docker compose run --rm api pytest -q tests/test_btn_drafts.py`
Expected: FAIL (ImportError `draft_matcher` / `ParseStatus.needs_amount`).

- [ ] **Step 3: Implementasi** sesuai Interfaces dan Global Constraints; tulis D-046 (draf BTN, `needs_amount`, aturan pasangan nama, needs_review sisi keluar).

- [ ] **Step 4: Jalankan seluruh suite**

Run: `docker compose run --rm api pytest -q`
Expected: semua PASS, termasuk `test_migrations.py` (model ↔ migrasi cocok, downgrade→upgrade bersih).

- [ ] **Step 5: Commit** `feat(processing): draf BTN needs_amount dan pemasangan nama ke uang masuk`

### Task 3: API isi nominal / buang, tutup bulan

**Files:**
- Modify: `backend/app/services/processing.py` (`complete_draft`, `dismiss_draft`)
- Modify: `backend/app/api/raw_notifications.py`, `backend/app/schemas/raw.py`
- Modify: `backend/app/api/reports.py` (month-close `needs_amount`), skema month-close
- Test: `backend/tests/test_api_raw_reports.py`, `backend/tests/test_month_close.py`

**Interfaces:**
- Consumes: `ParseStatus.needs_amount`, `AmountMissing` (Task 1–2).
- Produces:
  - `POST /api/v1/raw-notifications/{id}/amount` body `DraftAmountIn{amount: int > 0}` → 200 `RawNotificationOut` (status `parsed`); 404 raw tak ada; 409 (`conflict`) bila bukan `needs_amount`.
  - `POST /api/v1/raw-notifications/{id}/dismiss` → 200 `RawNotificationOut` (status `ignored`); 404; 409 bila bukan `needs_amount`.
  - `complete_draft` memanggil `_create_transaction(session, raw, ParsedTransaction(type="expense", amount=amount, merchant=<nama draf>, confidence=1.0))` lalu raw `parsed`, commit.
  - Month-close response mendapat `needs_amount: int` (raw `needs_amount` dengan `posted_at` di bulan itu, batas WIB yang sama dengan `failed_notifications`).

- [ ] **Step 1: Test gagal**
- `test_complete_draft_creates_btn_expense`: ingest BTN `Payment GEN MOTOR Successful` (akun BTN ada) → POST amount 25_000 → 200 `parsed`; `/transactions` berisi expense 25_000 akun BTN merchant `GEN MOTOR`, `occurred_at` = posted_at, `needs_review` False.
- `test_dismiss_draft_ignores_it`: → 200 `ignored`, 0 transaksi.
- `test_complete_and_dismiss_require_needs_amount` (Review Focus 3): raw `parsed`/`ignored` → 409 untuk keduanya; amount 0 → 422; id acak → 404.
- `test_complete_draft_pairs_by_amount_when_name_truncated` (Review Focus 2): BTN `Transfer Antar Bank Ke BUDI CON  ...` + Jago `BUDI CONTOH has sent Rp100.000 to you. …` +1s → draf tetap `needs_amount`; POST amount 100_000 → satu transaksi transfer BTN→Jago, tidak ada income tersisa.
- `test_month_close_counts_needs_amount`: satu draf bulan ini, satu bulan lalu → `needs_amount == 1`.

- [ ] **Step 2: Jalankan, pastikan gagal** — `docker compose build -q api && docker compose run --rm api pytest -q tests/test_api_raw_reports.py tests/test_month_close.py`. Expected: FAIL (404 route / KeyError `needs_amount`).

- [ ] **Step 3: Implementasi** sesuai Interfaces.

- [ ] **Step 4: Seluruh suite** — `docker compose run --rm api pytest -q`. Expected: PASS.

- [ ] **Step 5: Commit** `feat(api): isi nominal dan buang draf; tutup bulan menghitung draf`

### Task 4: Web — tab "Isi nominal", badge, tutup bulan

**Files:**
- Modify: `web/lib/types.ts` (`ParseStatus` + `"needs_amount"`, `MonthClose.needs_amount`), `web/lib/queries.ts`, `web/lib/month-close.ts`, `web/lib/month-close.test.ts`
- Modify: `web/app/review/page.tsx`, `web/components/app-shell.tsx` (`ReviewBadge`), `web/components/dashboard.tsx` (link `/review` → `/review?tab=review`), `web/app/tutup-bulan/page.tsx`
- Modify: `web/e2e/global-setup.ts` (akun `BTN`, type bank, package BTN, opening 0), `web/e2e/app.spec.ts`

**Interfaces:**
- Consumes: endpoint Task 3, `parse_status=needs_amount` di `GET /raw-notifications`.
- Produces: `useNeedsAmountCount()` (total raw `needs_amount`, query key berbeda dari daftar), `useCompleteDraft()` (`{id, amount}`), `useDismissDraft()` (`id`) — keduanya `onSuccess: invalidate` (`useInvalidateMoney`) dan `onError`.

- [ ] **Step 1: Test gagal**

vitest `month-close.test.ts`: `empty` mendapat `needs_amount: 0`; `monthCloseStatus({ ...empty, needs_amount: 1 })` → `"pending"`.

Playwright `review: isi nominal draf BTN` (nama unik per project, mis. `WARUNG E2E ${info.project.name.toUpperCase()}`): ingest `{package_name: BTN_PKG, title: "Payment <nama> Successful", text: "", posted_at: now-5m}` dan satu lagi `Payment <nama> DUA Successful`; `goto("/review")` → tab "Isi nominal" aktif; kartu pertama: isi nominal `12345`, klik "Simpan" → toast tersimpan, kartu hilang, `GET /transactions?q=<nama>` total 1 dengan amount 12_345; kartu kedua: "Bukan transaksi" → kartu hilang. Test review yang ada: `goto("/review?tab=review")`.

- [ ] **Step 2: Jalankan, pastikan gagal** — `npx vitest run lib/month-close.test.ts` (Expected FAIL) dan e2e test baru (Expected FAIL: tab tidak ada). Setup e2e lihat ingatan proyek (backend `finance-e2e` port 8100, `API_INTERNAL_URL` saat build & run, shim docker).

- [ ] **Step 3: Implementasi**
- Review: tab urutan "Isi nominal" (badge jumlah), "Perlu dicek", "Gagal dibaca"; default tab `amount` kecuali `?tab=review|failed`. Kartu draf: judul notifikasi, `formatDateTime(posted_at)`, input nominal memakai `formatRupiahInput`/`parseRupiahInput` dan gaya input "Catat tunai" (label tersembunyi "Nominal"), "Simpan" (nonaktif bila nominal kosong), "Bukan transaksi". Filter bulan berlaku. Empty state "Tidak ada yang perlu diisi".
- `ReviewBadge`: `needsReview + needsAmount`.
- Tutup bulan: `ChecklistCard` "Notifikasi menunggu nominal" → `reviewLink("amount")`; `monthCloseStatus` memperlakukan `needs_amount` seperti `failed_notifications`.

- [ ] **Step 4: Jalankan** — `npx vitest run`, `npx tsc --noEmit`, `npm run lint`, dan seluruh e2e. Expected: semua PASS (kecuali kegagalan lama yang sudah diketahui: "tanggal dan jam WIB" desktop).

- [ ] **Step 5: Commit** `feat(web): tab Isi nominal untuk draf BTN, badge, dan tutup bulan`
