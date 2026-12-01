import { Money } from "@/components/money"

export function SavingGoalContribution({
  amount,
  overdue,
}: {
  amount: number | null
  overdue: boolean
}) {
  if (overdue) return <p className="text-xs text-muted-foreground">Tanggal target terlewat</p>
  if (amount === null) return null
  if (amount === 0) return <p className="text-xs text-muted-foreground">Target tercapai</p>
  return <p className="text-xs text-muted-foreground">Perlu sisihkan <Money value={amount} /> per bulan</p>
}
