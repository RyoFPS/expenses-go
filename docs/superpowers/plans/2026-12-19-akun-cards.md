# Kartu Akun Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Di `/akun`, tiap akun tampil sebagai kartu berwarna (tanpa `<Card>` pembungkus) yang bila di-tap membuka dialog "Ubah akun".

**Architecture:** Fungsi murni `cardGradient(id)` memilih gradasi dari palet tetap. `AccountCard` di `web/app/akun/page.tsx` diganti: `<button>` kartu + detail di bawahnya. `HoloCard` dan CSS `.hc-*` dihapus.

**Tech Stack:** Next.js (App Router), React, Tailwind, vitest (unit), Playwright (e2e).

**Spec:** `docs/superpowers/specs/2026-12-19-akun-cards-design.md`

## Global Constraints

- Semua tipe akun jadi kartu; grid `gap-3 md:grid-cols-2` tetap.
- Tidak ada ikon edit; seluruh kartu = `<button type="button">` yang memanggil `onEdit` (dialog `AccountDialog` yang sudah ada, judul "Ubah akun").
- Teks kartu putih; tiap warna palet kontras ≥ 4.5:1 terhadap putih.
- Subjudul kartu: `${ACCOUNT_TYPE_LABEL[account.type]} • IDR`; label `SALDO`.
- Tautan "Lihat transaksi" ke `/transaksi?akun=<id>` di bawah kartu.
- Tidak ada dependensi baru.

## Review Focus

- Saldo negatif: di kartu tetap putih (pakai `formatRupiah`, bukan `Money` yang memberi warna merah) → dicek di Task 2 Step 1.
- Nama akun sangat panjang di layar 375px: nama terpotong (`truncate`), saldo tetap utuh, tanpa scroll horizontal → Task 2 Step 1.
- Navigasi keyboard: kartu bisa di-fokus dan Enter membuka dialog, dengan focus ring terlihat → Task 2 Step 1.
- Akun nonaktif: kartu pudar (`opacity-70`) + badge "Nonaktif", tetap bisa di-tap untuk diaktifkan lagi → Task 2 Step 1.
- Warna di mode gelap: gradasi sama, teks tetap terbaca → kontras dijamin palet (Task 1), tampilan dicek di test "semua halaman".

---

### Task 1: Palet gradasi kartu

**Files:**
- Create: `web/lib/card-gradient.ts`
- Test: `web/lib/card-gradient.test.ts`

**Interfaces:**
- Produces: `export const CARD_PALETTE: readonly (readonly [string, string])[]` (pasangan hex warna terang→gelap) dan `export function cardGradient(id: string): string` → `"linear-gradient(135deg, <a>, <b>)"`.

- [ ] **Step 1: Write the failing test** (`web/lib/card-gradient.test.ts`)

```ts
import { describe, expect, it } from "vitest"
import { CARD_PALETTE, cardGradient } from "./card-gradient"

// rasio kontras WCAG terhadap putih
const contrastWithWhite = (hex: string) => {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 1.05 / (0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05)
}

describe("cardGradient", () => {
  it("stabil untuk id yang sama", () => expect(cardGradient("abc")).toBe(cardGradient("abc")))
  it("selalu memakai warna dari palet", () => {
    const g = cardGradient("0b9f0e1a-1111-4c2d-9e3f-123456789abc")
    expect(CARD_PALETTE.some(([a, b]) => g === `linear-gradient(135deg, ${a}, ${b})`)).toBe(true)
  })
  it("id berbeda menyebar ke lebih dari satu warna", () => {
    const ids = ["a1", "b2", "c3", "d4", "e5", "f6", "g7", "h8"]
    expect(new Set(ids.map(cardGradient)).size).toBeGreaterThan(1)
  })
  it("teks putih kontras >= 4.5 di semua warna", () => {
    for (const pair of CARD_PALETTE) for (const hex of pair) expect(contrastWithWhite(hex)).toBeGreaterThanOrEqual(4.5)
  })
})
```

- [ ] **Step 2: Run test to verify it fails** — `cd web && npx vitest run lib/card-gradient.test.ts` → FAIL (module not found).

- [ ] **Step 3: Implement `web/lib/card-gradient.ts`**

Palet (8 pasang): `#1d4ed8→#1e3a8a`, `#c2410c→#7c2d12`, `#047857→#064e3b`, `#6d28d9→#4c1d95`, `#be123c→#881337`, `#0f766e→#134e4a`, `#b45309→#78350f`, `#4338ca→#312e81`. Indeks = hash string sederhana (mis. `h = (h * 31 + charCode) >>> 0`) modulo panjang palet.

- [ ] **Step 4: Run test to verify it passes** — perintah yang sama → 4 passed.

- [ ] **Step 5: Commit** — `git add web/lib/card-gradient.ts web/lib/card-gradient.test.ts && git commit -m "feat(akun): palet gradasi kartu akun"`

---

### Task 2: Kartu akun tanpa pembungkus, tap = ubah akun; hapus HoloCard

**Files:**
- Modify: `web/app/akun/page.tsx:11-165` (import + `AccountCard`)
- Modify: `web/app/globals.css` (hapus seluruh blok `@layer components { .hc-… }` yang ditambah commit d710ac3)
- Delete: `web/components/ui/holo-card.tsx`
- Modify: `web/e2e/app.spec.ts:218-352` (3 test HoloCard diganti 2 test di bawah)

**Interfaces:**
- Consumes: `cardGradient(id: string): string` dari Task 1; `formatRupiah`, `ACCOUNT_TYPE_LABEL` dari `@/lib/format`; prop `onEdit` yang sudah ada.
- Produces: tiap `<li>` berisi `<button type="button">` kartu, nama aksesibel diawali `Ubah akun` (`<span className="sr-only">Ubah akun </span>` di awal isi tombol).

- [ ] **Step 1: Write the failing e2e tests** (ganti 3 test HoloCard di `web/e2e/app.spec.ts`)

```ts
test("akun: kartu tanpa pembungkus, tap membuka dialog ubah", async ({ page }) => {
  await page.goto("/akun")
  const item = page.locator("main").getByRole("listitem").filter({ hasText: "BCA" }).first()
  const card = item.getByRole("button", { name: /^Ubah akun/ })
  await expect(card).toContainText("SALDO")
  await expect(card).toContainText("Bank • IDR")
  await expect(item.getByRole("button", { name: /^Ubah BCA$/ })).toHaveCount(0) // ikon edit lama hilang
  await expect(item.getByRole("link", { name: "Lihat transaksi" })).toHaveAttribute("href", /\/transaksi\?akun=/)
  await expect(page.getByRole("group", { name: /^Kartu bank/ })).toHaveCount(0) // HoloCard hilang

  await card.focus()
  await page.keyboard.press("Enter")
  const dialog = page.getByRole("dialog")
  await expect(dialog.getByRole("heading", { name: "Ubah akun" })).toBeVisible()
  await expect(dialog.getByLabel("Nama")).toHaveValue("BCA")
  await page.keyboard.press("Escape")

  for (const name of ["GoPay", "Tunai"]) {
    await expect(page.locator("main").getByRole("listitem").filter({ hasText: name }).getByRole("button", { name: /^Ubah akun/ })).toBeVisible()
  }
  await page.getByRole("button", { name: /Mode (gelap|terang)/ }).filter({ visible: true }).click()
  await expect(card).toBeVisible()
  await expectNoHorizontalScroll(page)
})

test("akun: kartu nama panjang, saldo negatif, nonaktif", async ({ page }, info) => {
  test.skip(info.project.name !== "mobile-375", "uji lebar pada viewport mobile")
  const name = `Bank ${"Tabungan".repeat(10)}`
  const acc = await api.post<{ id: string }>("/accounts", { name, type: "bank", opening_balance: -1_250_000 })
  try {
    await api.patch(`/accounts/${acc.id}`, { is_active: false })
    await page.goto("/akun")
    const card = page.locator("main").getByRole("listitem").filter({ hasText: name }).getByRole("button", { name: /^Ubah akun/ })
    await expect(card).toContainText("1.250.000")
    await expect(card).toContainText("Nonaktif")
    await expect(card).toHaveCSS("color", "rgb(255, 255, 255)")
    await expectNoHorizontalScroll(page)
    await card.click()
    await expect(page.getByRole("dialog").getByRole("heading", { name: "Ubah akun" })).toBeVisible()
  } finally {
    await api.patch(`/accounts/${acc.id}`, { is_active: false })
  }
})
```

Catatan: nilai seed "BCA", "GoPay", "Tunai" sama seperti test HoloCard lama (dari `e2e/global-setup.ts`). Jika `opening_balance` negatif ditolak API, buat dengan 0 lalu `POST /transactions` pengeluaran 1.250.000 — cek skema `AccountCreate` dulu.

- [ ] **Step 2: Run to verify they fail** — dari `web/`: `npx playwright test -g "akun: kartu"` (butuh backend e2e & build sesuai komentar di `playwright.config.ts`) → FAIL (button `Ubah akun` tidak ada).

- [ ] **Step 3: Implement `AccountCard` baru di `web/app/akun/page.tsx`**

- Hapus `<Card>/<CardContent>`, ikon `PencilSimpleIcon`, `HoloCard`, tautan saldo; root jadi `<div className="flex flex-col gap-3">`.
- Tombol kartu: `type="button" onClick={onEdit}`, `style={{ backgroundImage: cardGradient(account.id) }}`, kelas kira-kira `relative flex aspect-[1.586] w-full flex-col justify-between overflow-hidden rounded-3xl p-5 text-left text-white shadow-lg transition active:scale-[.99] focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring focus-visible:ring-offset-2`, plus `opacity-70` bila nonaktif.
- Baris atas: kiri `min-w-0` — monogram (`aria-hidden`, lingkaran putih/20 berisi huruf awal) + nama (`truncate font-semibold text-lg`), di bawahnya subjudul `text-white/80` dan badge "Nonaktif" bila nonaktif; kanan `shrink-0 text-right` — `SALDO` (`text-[11px] tracking-[.18em] text-white/80`) + `formatRupiah(account.balance)` (`text-xl font-semibold whitespace-nowrap`).
- Baris bawah dekoratif `aria-hidden`: chip (kotak kecil `rounded-md bg-white/30`) + ikon `WifiHighIcon` phosphor diputar 90°; lingkaran dekor besar `bg-white/10` absolut di kanan.
- Di bawah tombol, urutan: tautan `Lihat transaksi` (`text-sm text-muted-foreground underline-offset-4 hover:underline`, `self-start`), lalu tombol target tabungan, `SavingGoalContribution`, catatan cocok, blok saldo tidak cocok — kode lama tanpa perubahan perilaku.
- Hapus import yang tak terpakai (`Card`, `CardContent`, `Money` bila tak dipakai lagi, `PencilSimpleIcon`, `HoloCard`).

- [ ] **Step 4: Delete `web/components/ui/holo-card.tsx` dan blok CSS `.hc-*` di `web/app/globals.css`.** Cek: `grep -rn "hc-\|HoloCard\|holo-card" web --include=*.ts --include=*.tsx --include=*.css | grep -v node_modules` → kosong. Jika `package.json` d710ac3 menambah dependensi khusus HoloCard, hapus juga (cek `git show d710ac3 -- web/package.json`).

- [ ] **Step 5: Verify** — dari `web/`: `npm run typecheck && npm run lint && npm test` → lulus; `npx playwright test -g "akun"` dan `-g "semua halaman"` → lulus di `mobile-375` dan `desktop`.

- [ ] **Step 6: Commit** — `git add -A web docs/superpowers && git commit -m "feat(akun): kartu akun berwarna tanpa pembungkus, tap untuk ubah"`
