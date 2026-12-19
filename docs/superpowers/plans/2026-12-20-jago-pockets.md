# Pocket Jago Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Notifikasi Jago "RpX has been moved from your A Pocket to your B Pocket." menjadi transfer antar akun pocket.

**Architecture:** Parser Jago mengeluarkan `ParsedTransaction(type="transfer", counterpart_account_type="pocket")` dengan nama akun asal (`account_hint`, field baru) dan tujuan (`counterpart_hint`). `processing._create_transaction` meresolusi keduanya berdasarkan nama akun aktif; yang tidak ketemu (dan "Main Pocket") jatuh ke akun package Jago. Asal = tujuan → raw `ignored`, tanpa transaksi.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy async, pytest (di docker: `docker compose build -q api && docker compose run --rm api pytest -q ...` lewat WSL).

**Spec:** `docs/superpowers/specs/2026-12-20-jago-pockets-design.md`

## Global Constraints

- Nama akun pocket: `Jago <nama pocket>`; pencocokan nama case-insensitive (`func.lower(Account.name) == hint.casefold()`), hanya akun aktif.
- `Main Pocket` = akun dengan package `com.jago.digitalBanking` (apa pun namanya).
- Pindah pocket tidak pernah boleh tercatat sebagai expense/income.
- Fixture dari notifikasi asli: `Rp3.000.000 has been moved from your Main Pocket Pocket to your GoPay Simpanan Pocket.` (judul `Jago`).
- Perilaku transfer non-pocket (BCA, cash) tidak berubah.

## Review Focus

1. Nama pocket yang sendiri mengandung kata "Pocket" (mis. `Holiday Pocket`): notifikasi `... from your Holiday Pocket Pocket to your Main Pocket Pocket.` harus memberi asal `Jago Holiday Pocket`. → test parser `test_jago_pocket_move_name_with_pocket_word`.
2. Akun pocket nonaktif: diperlakukan seperti belum terdaftar (jatuh ke akun Jago). → kasus di test resolusi.
3. Akun Jago utama diganti nama: Main Pocket tetap ke akun ber-package. → kasus di test resolusi (akun utama bernama `Jago Utama`).
4. Reparse setelah akun pocket dibuat: raw yang tadinya `failed` jadi transfer. → test reparse.
5. Transfer BCA ke pihak luar tetap jadi expense: suite yang ada (`test_processing*`) harus tetap hijau.

---

### Task 1: Parser pindah pocket Jago

**Files:**
- Modify: `backend/app/parsers/base.py` (field baru di `ParsedTransaction`)
- Modify: `backend/app/parsers/wallets.py` (`_JAGO_POCKET_MOVE`, `JagoParser.parse`)
- Modify: `backend/tests/fixtures/wallets/jago_qris_self_transfer.json` (key `jago_pocket_move`)
- Test: `backend/tests/test_parser_wallets.py`

**Interfaces:**
- Produces: `ParsedTransaction.account_hint: str | None = None` (nama akun asal; hanya dipakai bila `counterpart_account_type == "pocket"`), dan `counterpart_account_type: Literal["cash", "pocket"] | None`.
- Parser: `Main Pocket` → hint `None`; pocket lain `X` → hint `f"Jago {X}"`.

- [ ] **Step 1: Tambah fixture & test yang gagal**

Fixture `jago_pocket_move`: package `com.jago.digitalBanking`, title `Jago`, text persis dari Global Constraints, plus `provenance`.

```python
@pytest.mark.parametrize(
    ("text", "src", "dst"),
    [
        (JAGO_SAMPLES["jago_pocket_move"]["text"], None, "Jago GoPay Simpanan"),
        ("Rp50.000 has been moved from your Dana Darurat Pocket to your Main Pocket Pocket.", "Jago Dana Darurat", None),
        ("Rp50.000 has been moved from your Dana Darurat Pocket to your GoPay Simpanan Pocket.", "Jago Dana Darurat", "Jago GoPay Simpanan"),
    ],
)
def test_jago_pocket_move_is_pocket_transfer(text, src, dst) -> None:
    result = JagoParser().parse("Jago", text)
    assert (result.type, result.counterpart_account_type) == ("transfer", "pocket")
    assert (result.account_hint, result.counterpart_hint) == (src, dst)
    assert result.amount in (3_000_000, 50_000) and result.confidence == 0.95


def test_jago_pocket_move_name_with_pocket_word() -> None:
    result = JagoParser().parse(
        "Jago", "Rp10.000 has been moved from your Holiday Pocket Pocket to your Main Pocket Pocket."
    )
    assert (result.account_hint, result.counterpart_hint) == ("Jago Holiday Pocket", None)
```

- [ ] **Step 2: Jalankan, pastikan gagal**

Run: `docker compose build -q api && docker compose run --rm api pytest -q tests/test_parser_wallets.py`
Expected: 4 FAIL (ParseError "format pembayaran Jago belum dikenali").

- [ ] **Step 3: Implementasi**

Regex: `(?P<amount>Rp\s*[\d.,]+)\s+has\s+been\s+moved\s+from\s+your\s+(?P<src>.+)\s+Pocket\s+to\s+your\s+(?P<dst>.+)\s+Pocket\.` dengan `fullmatch`. Grup `src`/`dst` greedy agar `Holiday Pocket Pocket` → `Holiday Pocket` (greedy berhenti di " Pocket to your" terakhir; satu-satunya). Tambah `"pocket"` ke Literal `counterpart_account_type` dan field `account_hint` di `base.py` dengan komentar satu baris merujuk D-045.

- [ ] **Step 4: Jalankan, pastikan lolos**

Run: sama dengan Step 2. Expected: semua PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/parsers backend/tests/test_parser_wallets.py backend/tests/fixtures/wallets/jago_qris_self_transfer.json
git commit -m "feat(parser): Jago pindah pocket jadi transfer pocket"
```

### Task 2: Resolusi akun pocket di processing

**Files:**
- Modify: `backend/app/services/processing.py` (`_create_transaction`, `process_raw`)
- Modify: `docs/DECISIONS.md` (D-045: pocket = akun bernama `Jago <pocket>`; tak terdaftar → akun package; asal = tujuan → ignored)
- Test: `backend/tests/test_parser_wallets.py`

**Interfaces:**
- Consumes: `account_hint`, `counterpart_hint`, `counterpart_account_type == "pocket"` dari Task 1.
- Produces: transaksi `transfer` dengan `account_id`/`to_account_id` = akun pocket; raw `ignored` bila keduanya jatuh ke akun yang sama.

- [ ] **Step 1: Test yang gagal**

Setup per kasus: akun `Jago Utama` (package Jago, bank), `Jago GoPay Simpanan`, `Jago Dana Darurat` (tanpa package), `Jago Lama` (tanpa package, `is_active=False`). Satu raw Jago per kasus, lalu `reparse`.

```python
@pytest.mark.parametrize(
    ("text", "src", "dst"),
    [
        ("Rp3.000.000 has been moved from your Main Pocket Pocket to your GoPay Simpanan Pocket.", "Jago Utama", "Jago GoPay Simpanan"),
        ("Rp1.000 has been moved from your gopay simpanan Pocket to your Main Pocket Pocket.", "Jago GoPay Simpanan", "Jago Utama"),
        ("Rp1.000 has been moved from your Dana Darurat Pocket to your GoPay Simpanan Pocket.", "Jago Dana Darurat", "Jago GoPay Simpanan"),
        ("Rp1.000 has been moved from your Liburan Pocket to your Dana Darurat Pocket.", "Jago Utama", "Jago Dana Darurat"),
        ("Rp1.000 has been moved from your Lama Pocket to your Dana Darurat Pocket.", "Jago Utama", "Jago Dana Darurat"),
    ],
)
async def test_jago_pocket_move_resolves_accounts(db_sessionmaker, text, src, dst) -> None:
    # reparse -> ParseStatus.parsed; satu Transaction type transfer,
    # account.name == src, to_account.name == dst, source notification


@pytest.mark.parametrize("text", [
    "Rp1.000 has been moved from your Main Pocket Pocket to your Liburan Pocket.",
    "Rp1.000 has been moved from your Liburan Pocket to your Main Pocket Pocket.",
])
async def test_jago_pocket_move_within_main_is_ignored(db_sessionmaker, text) -> None:
    # reparse -> ParseStatus.ignored; tidak ada Transaction


async def test_jago_pocket_move_reparse_after_pocket_account_created(db_sessionmaker) -> None:
    # hanya akun Jago (package): raw fixture jago_pocket_move -> ignored
    # tambah akun "Jago GoPay Simpanan", reparse lagi -> parsed, transfer 3_000_000 Jago -> Jago GoPay Simpanan
```

- [ ] **Step 2: Jalankan, pastikan gagal**

Run: `docker compose build -q api && docker compose run --rm api pytest -q tests/test_parser_wallets.py -k pocket`
Expected: test resolusi FAIL (transaksi jadi expense / akun salah); test ignored FAIL (status parsed).

- [ ] **Step 3: Implementasi**

Di `_create_transaction`, bila `parsed.counterpart_account_type == "pocket"`: akun asal = akun aktif bernama `account_hint` (case-insensitive) atau akun package; tujuan = sama dengan `counterpart_hint`. Bila id sama, beri tahu `process_raw` agar raw `ignored` tanpa insert (mis. exception privat `_SamePocketAccount` yang ditangkap di `process_raw` → `ParseStatus.ignored, None`; dilempar di dalam `begin_nested` sehingga tidak ada efek samping). Jalur transfer lain tidak berubah. Tulis D-045 di `docs/DECISIONS.md`.

- [ ] **Step 4: Jalankan seluruh suite backend**

Run: `docker compose build -q api && docker compose run --rm api pytest -q`
Expected: semua PASS (298+ test).

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/processing.py backend/tests/test_parser_wallets.py docs/DECISIONS.md
git commit -m "feat(processing): pindah pocket Jago jadi transfer antar akun pocket"
```
