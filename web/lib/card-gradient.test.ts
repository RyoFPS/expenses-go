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
