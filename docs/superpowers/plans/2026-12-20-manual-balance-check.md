# Cocokkan Saldo Manual Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pengguna bisa mengetik saldo asli suatu akun; selisihnya otomatis jadi transaksi "Penyesuaian saldo".

**Architecture:** Endpoint baru menyimpan BalanceSnapshot manual lalu memanggil `create_adjustment` yang sudah ada.
Web menambah tombol + dialog di kartu akun.

**Tech Stack:** FastAPI/SQLAlchemy async/pytest; Next.js + TanStack Query + Playwright.

**Spec:** docs/superpowers/specs/2026-12-20-manual-balance-check-design.md

## Global Constraints
- Endpoint: `POST /api/v1/accounts/{id}/balance-check`, body `{"balance": StrictInt >= 0}`, 200 `{"adjustment": TransactionOut | null}`, 404 akun tak ada, 422 input salah.
- Copy UI persis: tombol "Cocokkan saldo", tombol submit "Cocokkan", toast "Saldo sudah cocok" / "Penyesuaian <formatRupiah(signed,{sign:true})> dicatat", "Cocok dengan saldo tercatat <waktu>".

## Review Focus
1. Saldo 0 (DANA kosong) → penyesuaian pengeluaran sebesar seluruh saldo terhitung.
2. Kirim dua kali (klik ganda/ulang) → penyesuaian kedua tidak dibuat.
3. Saldo sama → tidak ada transaksi, tapi snapshot tersimpan (kartu menampilkan "Cocok").
4. Input negatif / string / pecahan → 422, tidak ada snapshot.
5. Snapshot notifikasi lama yang tidak cocok tergantikan oleh snapshot manual yang lebih baru.

---

### Task 1: Endpoint balance-check

**Files:** Modify `backend/app/api/accounts.py`, `backend/app/schemas/account.py`; Test `backend/tests/test_api_accounts.py`

**Interfaces:** Produces `BalanceCheckIn{balance: StrictInt ge=0}`, `BalanceCheckOut{adjustment: TransactionOut | None}`.

- [ ] Step 1: tests — `test_balance_check_creates_adjustment[85_000-expense, 95_000-income]` (opening 100k, expense 10k @T0 → adjustment amount |diff|, source manual, kategori "Penyesuaian saldo"; balance calculated == input, diff 0, last_snapshot.balance == input); `test_balance_check_matching_creates_nothing` (90k → adjustment null, jumlah transaksi tetap, last_snapshot ada, diff 0); `test_balance_check_zero_then_repeat` (0 → expense 90k; ulangi 0 → null); `test_balance_check_replaces_stale_notification_snapshot` (snapshot lama 50k @T0+5m tak cocok → check 90k → null, diff 0); `test_balance_check_rejects_invalid_input` (-1, "1000", 1.5, {} → 422, tanpa snapshot; akun acak → 404).
- [ ] Step 2: run → FAIL (404/405 route belum ada).
- [ ] Step 3: implement endpoint: get_or_404, add snapshot (observed_at=now_utc()), flush, create_adjustment, commit, refresh.
- [ ] Step 4: run full backend suite → PASS.
- [ ] Step 5: commit.

### Task 2: UI Cocokkan saldo

**Files:** Modify `web/lib/queries.ts`, `web/app/akun/page.tsx`, `web/e2e/app.spec.ts`

**Interfaces:** Consumes Task 1 endpoint. Produces `useBalanceCheck()` mutation `({id, balance}) → {adjustment: Transaction | null}` (invalidate money).

- [ ] Step 1: e2e `akun: cocokkan saldo manual` — akun ewallet opening 100.000 → "Cocokkan saldo" → isi 85.000 → "Cocokkan" → toast `Penyesuaian −Rp 15.000 dicatat`, kartu memuat "85.000" & "Cocok dengan saldo tercatat"; ulangi dengan 85.000 → toast "Saldo sudah cocok". Update test lama ke teks "Cocok dengan saldo tercatat".
- [ ] Step 2: run → FAIL.
- [ ] Step 3: implement hook + `BalanceCheckDialog` (state di level halaman, key per akun) + tombol di kartu + teks netral.
- [ ] Step 4: typecheck, lint, vitest, e2e akun → PASS.
- [ ] Step 5: commit (dengan D-048 di docs/DECISIONS.md).
