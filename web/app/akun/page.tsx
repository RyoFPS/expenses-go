"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { ContactlessPaymentIcon, PlusIcon, WalletIcon, WarningIcon } from "@phosphor-icons/react"
import Link from "next/link"
import * as React from "react"
import { Controller, useForm } from "react-hook-form"
import { toast } from "@/lib/toast"
import { z } from "zod"

import { EmptyState, ErrorNote, ListSkeleton, PageHeader } from "@/components/common"
import { SavingGoalContribution } from "@/components/SavingGoalContribution"
import { OptionSelect } from "@/components/option-select"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Field, FieldDescription, FieldError, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { ACCOUNT_TYPE_LABEL, formatDateTime, formatRupiah, formatRupiahInput, parseRupiahInput } from "@/lib/format"
import { cardGradient } from "@/lib/card-gradient"
import { cn } from "@/lib/utils"
import { useAccountBalance, useAccounts, useBalanceCheck, useDeleteSavingGoal, useReconcile, useSaveAccount, useSaveSavingGoal, useSavingGoals } from "@/lib/queries"
import type { Account, AccountType, SavingGoal } from "@/lib/types"

export default function AccountsPage() {
  const { data, isLoading, isError, error } = useAccounts()
  const goals = useSavingGoals()
  const [editing, setEditing] = React.useState<Account | "new" | null>(null)
  const [editingGoal, setEditingGoal] = React.useState<Account | null>(null)
  const [checking, setChecking] = React.useState<Account | null>(null)
  const editingGoalData = goals.data?.find((goal) => goal.account_id === editingGoal?.id)

  return (
    <>
      <PageHeader
        title="Akun"
        description="Saldo dihitung dari transaksi dan dicocokkan dengan saldo dari notifikasi bank atau yang kamu cocokkan sendiri."
        actions={
          <Button onClick={() => setEditing("new")}>
            <PlusIcon data-icon="inline-start" /> Tambah akun
          </Button>
        }
      />
      {goals.isLoading && <p role="status" className="text-sm text-muted-foreground">Memuat target tabungan…</p>}
      {goals.isError && <ErrorNote error={goals.error} />}
      {isLoading ? (
        <ListSkeleton />
      ) : isError ? (
        <ErrorNote error={error} />
      ) : !data?.length ? (
        <EmptyState
          icon={WalletIcon}
          title="Belum ada akun"
          description="Buat akun untuk setiap rekening bank, e-wallet, dan dompet tunai. Isi package Android agar notifikasinya tercatat otomatis."
          action={<Button onClick={() => setEditing("new")}>Tambah akun</Button>}
        />
      ) : (
        <ul className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          {data.map((a) => (
            <li key={a.id}>
              <AccountCard
                account={a}
                goal={goals.data?.find((goal) => goal.account_id === a.id)}
                goalsReady={!goals.isLoading && !goals.isError}
                onEdit={() => setEditing(a)}
                onEditGoal={() => setEditingGoal(a)}
                onCheckBalance={() => setChecking(a)}
              />
            </li>
          ))}
        </ul>
      )}
      <AccountDialog account={editing} onClose={() => setEditing(null)} />
      <BalanceCheckDialog key={checking?.id ?? "closed"} account={checking} onClose={() => setChecking(null)} />
      <SavingGoalDialog
        key={`${editingGoal?.id ?? "closed"}:${editingGoalData?.id ?? "new"}`}
        account={editingGoal}
        goal={editingGoalData}
        onClose={() => setEditingGoal(null)}
      />
    </>
  )
}

function AccountCard({ account, goal, goalsReady, onEdit, onEditGoal, onCheckBalance }: { account: Account; goal?: SavingGoal; goalsReady: boolean; onEdit: () => void; onEditGoal: () => void; onCheckBalance: () => void }) {
  const status = useAccountBalance(account.id)
  const reconcile = useReconcile()
  const diff = status.data?.diff ?? 0
  const snap = status.data?.last_snapshot

  return (
    <div className="flex flex-col gap-3">
      <button
        type="button"
        onClick={onEdit}
        style={{ backgroundImage: cardGradient(account.id) }}
        className={cn(
          "relative flex aspect-[1.586] w-full flex-col justify-between overflow-hidden rounded-3xl p-5 text-left text-white shadow-lg transition-transform active:scale-[.99] focus-visible:ring-3 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background focus-visible:outline-none",
          !account.is_active && "opacity-70"
        )}
      >
        <span aria-hidden className="pointer-events-none absolute -right-16 -bottom-24 size-64 rounded-full bg-white/10" />
        <span className="relative flex items-start justify-between gap-3">
          <span className="flex min-w-0 flex-col gap-1">
            <span className="flex min-w-0 items-center gap-2.5">
              <span aria-hidden className="grid size-9 shrink-0 place-items-center rounded-full bg-white/20 text-sm font-bold">
                {account.name.trim().slice(0, 1).toUpperCase()}
              </span>
              <span className="truncate text-lg font-semibold">
                <span className="sr-only">Ubah akun </span>
                {account.name}
              </span>
            </span>
            <span className="flex items-center gap-2 text-sm text-white">
              {ACCOUNT_TYPE_LABEL[account.type]} • IDR
              {!account.is_active && <Badge variant="outline" className="border-white/40 text-white">Nonaktif</Badge>}
            </span>
          </span>
          <span className="flex shrink-0 flex-col items-end gap-1">
            <span className="text-[11px] tracking-[.18em] text-white">SALDO</span>
            <span className="money text-xl font-semibold whitespace-nowrap">{formatRupiah(account.balance)}</span>
          </span>
        </span>
        <span aria-hidden className="relative flex items-center gap-3">
          <span className="h-7 w-10 rounded-md bg-white/30" />
          <ContactlessPaymentIcon className="size-6 text-white/80" />
        </span>
      </button>

      <span className="flex items-center justify-between gap-3">
        <Link href={`/transaksi?akun=${account.id}`} className="text-sm text-muted-foreground underline-offset-4 hover:underline">
          Lihat transaksi
        </Link>
        <Button type="button" size="sm" variant="outline" onClick={onCheckBalance}>
          Cocokkan saldo
        </Button>
      </span>

        <Button
          type="button"
          size="sm"
          variant="outline"
          className="self-start"
          disabled={!goalsReady}
          onClick={onEditGoal}
        >
          {goal ? "Ubah target tabungan" : "Atur target tabungan"}
        </Button>

        {goal && (
          <SavingGoalContribution
            amount={goal.monthly_contribution}
            overdue={goal.target_date !== null && goal.monthly_contribution === null}
          />
        )}

        {snap && diff === 0 && (
          <p className="text-xs text-muted-foreground">
            Cocok dengan saldo tercatat {formatDateTime(snap.observed_at)}
          </p>
        )}

        {snap && diff !== 0 && (
          <div role="status" className="flex flex-col gap-2 rounded-2xl bg-expense/8 p-3 text-sm">
            <p className="flex items-center gap-2 font-medium text-expense">
              <WarningIcon weight="fill" className="size-4" aria-hidden /> Saldo tidak cocok
            </p>
            <p className="text-muted-foreground">
              Saldo {formatDateTime(snap.observed_at)} tercatat {formatRupiah(snap.balance)}, hitungan{" "}
              {formatRupiah(status.data?.calculated_at_snapshot ?? 0)} (selisih {formatRupiah(diff, { sign: true })}).
            </p>
            <Button
              size="sm"
              variant="outline"
              className="self-start"
              disabled={reconcile.isPending}
              onClick={() =>
                reconcile.mutate(account.id, {
                  onSuccess: () => toast.success("Transaksi penyesuaian dibuat"),
                })
              }
            >
              Buat transaksi penyesuaian
            </Button>
          </div>
        )}
    </div>
  )
}

function BalanceCheckDialog({ account, onClose }: { account: Account | null; onClose: () => void }) {
  const check = useBalanceCheck()
  const [value, setValue] = React.useState("")

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!account) return
    if (value === "") {
      toast.error("Isi saldo yang terlihat di app")
      return
    }
    check.mutate(
      { id: account.id, balance: Number(value.replace(/\D/g, "")) }, // 0 boleh: parseRupiahInput menolaknya
      {
        onSuccess: ({ adjustment }) => {
          if (!adjustment) toast.success("Saldo sudah cocok")
          else {
            const signed = adjustment.type === "expense" ? -adjustment.amount : adjustment.amount
            toast.success(`Penyesuaian ${formatRupiah(signed, { sign: true })} dicatat`)
          }
          onClose()
        },
      }
    )
  }

  return (
    <Dialog open={account !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Cocokkan saldo {account?.name}</DialogTitle>
          <DialogDescription>
            Saldo menurut aplikasi ini: <span className="money font-medium text-foreground">{formatRupiah(account?.balance ?? 0)}</span>.
            Selisihnya dicatat sebagai transaksi &quot;Penyesuaian saldo&quot;.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="flex flex-col gap-4">
          <Field>
            <FieldLabel htmlFor="check-balance">Saldo di app {account?.name} sekarang (Rp)</FieldLabel>
            <Input id="check-balance" inputMode="numeric" className="money h-10" value={value} onChange={(event) => setValue(formatRupiahInput(event.target.value))} required autoFocus />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" onClick={onClose}>
              Batal
            </Button>
            <Button type="submit" disabled={check.isPending}>
              {check.isPending ? "Mencocokkan…" : "Cocokkan"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function SavingGoalDialog({ account, goal, onClose }: { account: Account | null; goal?: SavingGoal; onClose: () => void }) {
  const save = useSaveSavingGoal()
  const remove = useDeleteSavingGoal()
  const [name, setName] = React.useState(goal?.name ?? "")
  const [amount, setAmount] = React.useState(goal ? formatRupiahInput(String(goal.target_amount)) : "")
  const [targetDate, setTargetDate] = React.useState(goal?.target_date ?? "")

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const targetAmount = parseRupiahInput(amount)
    if (!account) return
    if (!name.trim() || name.trim().length > 100 || targetAmount === null) {
      toast.error("Isi nama dan nominal target yang valid")
      return
    }
    save.mutate(
      { accountId: account.id, name: name.trim(), target_amount: targetAmount, target_date: targetDate || null },
      { onSuccess: () => { toast.success("Target tabungan disimpan"); onClose() } }
    )
  }

  return (
    <Dialog open={account !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{goal ? "Ubah target tabungan" : "Atur target tabungan"}</DialogTitle>
          <DialogDescription>Progres dihitung dari saldo terhitung akun {account?.name}. Tidak ada transaksi yang dibuat otomatis.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="flex flex-col gap-4">
          <Field>
            <FieldLabel htmlFor="goal-name">Nama target</FieldLabel>
            <Input id="goal-name" className="h-10" maxLength={100} value={name} onChange={(event) => setName(event.target.value)} required />
          </Field>
          <Field>
            <FieldLabel htmlFor="goal-amount">Nominal target (Rp)</FieldLabel>
            <Input id="goal-amount" inputMode="numeric" className="money h-10" value={amount} onChange={(event) => setAmount(formatRupiahInput(event.target.value))} required />
          </Field>
          <Field>
            <FieldLabel htmlFor="goal-date">Tanggal target (opsional)</FieldLabel>
            <Input id="goal-date" type="date" className="h-10" value={targetDate} onChange={(event) => setTargetDate(event.target.value)} />
          </Field>
          <div className="flex justify-between gap-2">
            {goal && (
              <Button type="button" variant="ghost" disabled={remove.isPending} onClick={() => remove.mutate(account!.id, { onSuccess: () => { toast.success("Target tabungan dihapus"); onClose() } })}>
                Hapus target
              </Button>
            )}
            <Button type="submit" className="ml-auto" disabled={save.isPending}>
              {save.isPending ? "Menyimpan…" : "Simpan target"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}

const schema = z.object({
  name: z.string().trim().min(1, "Isi nama akun").max(100),
  type: z.enum(["bank", "ewallet", "cash"]),
  packageName: z
    .string()
    .trim()
    .regex(/^[A-Za-z0-9_.]*$/, "Hanya huruf, angka, titik, dan garis bawah"),
  openingBalance: z.string().regex(/^-?[\d.]*$/, "Angka saja"),
  isActive: z.boolean(),
})
type FormValues = z.infer<typeof schema>

function AccountDialog({ account, onClose }: { account: Account | "new" | null; onClose: () => void }) {
  const save = useSaveAccount()
  const isNew = account === "new"
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", type: "cash", packageName: "", openingBalance: "0", isActive: true },
  })

  React.useEffect(() => {
    if (account && account !== "new") {
      form.reset({
        name: account.name,
        type: account.type,
        packageName: account.package_name ?? "",
        openingBalance: account.opening_balance.toLocaleString("id-ID"),
        isActive: account.is_active,
      })
    } else if (account === "new") {
      form.reset({ name: "", type: "cash", packageName: "", openingBalance: "0", isActive: true })
    }
  }, [account, form])

  const onSubmit = form.handleSubmit(async (v) => {
    const raw = v.openingBalance.replace(/\./g, "")
    await save.mutateAsync({
      id: isNew ? undefined : (account as Account).id,
      name: v.name,
      type: v.type,
      package_name: v.packageName || null,
      opening_balance: raw === "" || raw === "-" ? 0 : Number(raw),
      is_active: v.isActive,
    })
    toast.success(isNew ? "Akun dibuat" : "Akun diperbarui")
    onClose()
  })

  return (
    <Dialog open={account !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{isNew ? "Tambah akun" : "Ubah akun"}</DialogTitle>
          <DialogDescription>Saldo awal adalah saldo sebelum transaksi pertama yang tercatat.</DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
          <Field data-invalid={!!form.formState.errors.name || undefined}>
            <FieldLabel htmlFor="a-name">Nama</FieldLabel>
            <Input id="a-name" className="h-10" placeholder="mis. BCA, GoPay, Tunai" {...form.register("name")} />
            <FieldError errors={[form.formState.errors.name]} />
          </Field>
          <Controller
            control={form.control}
            name="type"
            render={({ field }) => (
              <Field>
                <FieldLabel htmlFor="a-type">Jenis</FieldLabel>
                <OptionSelect
                  id="a-type"
                  value={field.value}
                  onChange={(v) => field.onChange(v as AccountType)}
                  options={(Object.keys(ACCOUNT_TYPE_LABEL) as AccountType[]).map((t) => ({ value: t, label: ACCOUNT_TYPE_LABEL[t] }))}
                />
              </Field>
            )}
          />
          <Field data-invalid={!!form.formState.errors.packageName || undefined}>
            <FieldLabel htmlFor="a-pkg">Package Android (opsional)</FieldLabel>
            <Input id="a-pkg" className="h-10 font-mono text-sm" placeholder="com.bca.mybca.omni.android" {...form.register("packageName")} />
            <FieldDescription>Notifikasi dari app ini dicatat ke akun ini.</FieldDescription>
            <FieldError errors={[form.formState.errors.packageName]} />
          </Field>
          <Field data-invalid={!!form.formState.errors.openingBalance || undefined}>
            <FieldLabel htmlFor="a-open">Saldo awal (Rp)</FieldLabel>
            <Input id="a-open" inputMode="numeric" className="money h-10" {...form.register("openingBalance")} />
            <FieldError errors={[form.formState.errors.openingBalance]} />
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="size-4 accent-primary" {...form.register("isActive")} />
            Akun aktif
          </label>
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? "Menyimpan…" : "Simpan"}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  )
}
