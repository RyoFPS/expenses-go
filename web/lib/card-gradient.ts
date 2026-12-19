/** Gradasi kartu akun; tiap warna kontras >= 4.5:1 dengan teks putih (dicek di test). */
export const CARD_PALETTE = [
  ["#1d4ed8", "#1e3a8a"],
  ["#c2410c", "#7c2d12"],
  ["#047857", "#064e3b"],
  ["#6d28d9", "#4c1d95"],
  ["#be123c", "#881337"],
  ["#0f766e", "#134e4a"],
  ["#b45309", "#78350f"],
  ["#4338ca", "#312e81"],
] as const

/** Gradasi stabil per akun: hash id -> satu warna palet. */
export function cardGradient(id: string): string {
  // FNV-1a: h*31 tidak menyebar bila dimodulo 8 (palet berukuran pangkat 2)
  let h = 2166136261
  for (const ch of id) h = Math.imul(h ^ ch.charCodeAt(0), 16777619)
  const [a, b] = CARD_PALETTE[(h >>> 0) % CARD_PALETTE.length]
  return `linear-gradient(135deg, ${a}, ${b})`
}
