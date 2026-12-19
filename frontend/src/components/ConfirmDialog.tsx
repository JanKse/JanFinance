import { FormDialog, FormField } from '@/components/app'
import { Input } from '@/components/ui/input'
import { mutate, type Account, type PendingInterest, type Subscription } from '@/lib/api'
import { fmtDate, fmtMonth } from '@/lib/date'
import { money, moneyInput } from '@/lib/format'

export type Confirming = { subscription: Subscription } | { interest: PendingInterest }

/** Confirms a payment or interest. The amount can be corrected to match the bank. */
export function ConfirmDialog({ item, account, onClose }: { item: Confirming; account: Account; onClose: () => void }) {
  if ('subscription' in item) {
    const s = item.subscription
    return (
      <FormDialog
        title={`Zapísať platbu: ${s.name}`}
        submit="Zapísať platbu"
        onClose={onClose}
        onSave={(v) => mutate('POST', `/subscriptions/${s.id}/pay`, { amount: v.money('amount', 'Suma'), date: v.date('date') })}
      >
        <p className="text-muted-foreground">Z účtu {account.name}, splatné {fmtDate(s.next_due)}.</p>
        <FormField label={`Suma (${account.currency})`} hint="Ak banka strhla inú sumu, oprav ju.">
          <Input name="amount" inputMode="decimal" required defaultValue={moneyInput(s.amount)} />
        </FormField>
        <FormField label="Dátum platby">
          <Input name="date" type="date" required defaultValue={s.next_due} />
        </FormField>
      </FormDialog>
    )
  }
  const i = item.interest
  return (
    <FormDialog
      title={`Pripísať úrok za ${fmtMonth(i.month)}`}
      submit="Pripísať úrok"
      onClose={onClose}
      onSave={(v) => mutate('POST', `/accounts/${account.id}/interest`, { month: i.month, net: v.money('net', 'Suma') })}
    >
      <p className="text-muted-foreground">
        {account.name}: hrubý úrok {money(i.gross, account.currency)}, daň {money(i.tax, account.currency)}.
      </p>
      <FormField label={`Pripísaná suma po zdanení (${account.currency})`} hint="Ak banka pripísala inú sumu, oprav ju.">
        <Input name="net" inputMode="decimal" required defaultValue={moneyInput(i.net)} />
      </FormField>
    </FormDialog>
  )
}
