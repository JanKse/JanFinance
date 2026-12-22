import { DateInput, FormDialog, FormField } from '@/components/app'
import { Input } from '@/components/ui/input'
import { mutate, type Account, type PendingInterest, type Subscription } from '@/lib/api'
import { fmtDate, fmtMonth } from '@/lib/date'
import { money, moneyInput } from '@/lib/format'

export type Confirming = { subscription: Subscription } | { interest: PendingInterest }

export const recordLabel = (s: Subscription) => (s.type === 'prijem' ? 'Zapísať príjem' : 'Zapísať platbu')

/** Confirms a recurring payment, recurring income or interest. The amount can be corrected to match the bank. */
export function ConfirmDialog({ item, account, onClose }: { item: Confirming; account: Account; onClose: () => void }) {
  if ('subscription' in item) {
    const s = item.subscription
    const income = s.type === 'prijem'
    return (
      <FormDialog
        title={`${recordLabel(s)}: ${s.name}`}
        submit={recordLabel(s)}
        onClose={onClose}
        onSave={(v) => mutate('POST', `/subscriptions/${s.id}/pay`, { due: s.next_due, amount: v.money('amount', 'Suma'), date: v.date('date') })}
      >
        <p className="text-muted-foreground">{income ? 'Na účet' : 'Z účtu'} {account.name}, {income ? 'očakávané' : 'splatné'} {fmtDate(s.next_due)}.</p>
        <FormField label={`Suma (${account.currency})`} hint={income ? 'Ak prišla iná suma, oprav ju.' : 'Ak banka strhla inú sumu, oprav ju.'}>
          <Input name="amount" inputMode="decimal" required defaultValue={moneyInput(s.amount)} />
        </FormField>
        <FormField label={income ? 'Dátum príjmu' : 'Dátum platby'}>
          <DateInput name="date" required defaultValue={s.next_due} />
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
