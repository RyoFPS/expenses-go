import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { describe, expect, it } from "vitest"

import { SavingGoalContribution } from "@/components/SavingGoalContribution"

describe("SavingGoalContribution", () => {
  it("shows the estimated monthly amount", () => {
    const html = renderToStaticMarkup(createElement(SavingGoalContribution, { amount: 3_000, overdue: false }))
    expect(html).toContain("Perlu sisihkan")
    expect(html).toContain("Rp 3.000")
    expect(html).toContain("per bulan")
  })

  it("shows completed and overdue states, and omits an estimate without a date", () => {
    expect(renderToStaticMarkup(createElement(SavingGoalContribution, { amount: 0, overdue: false }))).toContain("Target tercapai")
    expect(renderToStaticMarkup(createElement(SavingGoalContribution, { amount: null, overdue: true }))).toContain("Tanggal target terlewat")
    expect(renderToStaticMarkup(createElement(SavingGoalContribution, { amount: null, overdue: false }))).toBe("")
  })
})
