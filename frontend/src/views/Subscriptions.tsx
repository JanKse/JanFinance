import { useState } from 'react'
import { AccountOptions, Amount, Empty, FormDialog, FormField, Header, Load, Pair, Row, Rows, ViewLink } from '@/components/app'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { NativeSelect } from '@/components/ui/native-select'
import { CATEGORIES, mutate, useData, type Account, type Subscription } from '@/lib/api'
import { fmtDate, today } from '@/lib/date'
import { moneyInput } from '@/lib/format'
import { ConfirmDialog } from '@/components/ConfirmDialog'

function SubscriptionForm({ subscription: s, accounts, onClose }: { subscription?: Subscription; accounts: Account[]; onClose: () => void }) {
  return (
    <FormDialog
      title={s ? 'Upraviť opakovanú platbu' : 'Nová opakovaná platba'}
      onClose={onClose}
      onSave={(v) => {
        const next_due = v.date('next_due')
        return mutate(s ? 'PUT' : 'POST', s ? `/subscriptions/${s.id}` : '/subscriptions', {
          name: v.text('name'),
          amount: v.money('amount', 'Suma'),
          next_due,
          // A payment due on the 31st keeps its day through February unless the date is edited.
          due_day: s && s.next_due === next_due ? s.due_day : null,
          account_id: v.id('account_id'),
          category: v.text('category'),
          active: s ? v.checked('active') : true,
        })
      }}
      remove={s && { path: `/subscriptions/${s.id}`, warning: 'Opakovaná platba sa zmaže, už zapísané platby ostanú medzi transakciami.' }}
    >
      <FormField label="Názov"><Input name="name" required defaultValue={s?.name} autoFocus /></FormField>
      <Pair>
        <FormField label="Mesačná suma" hint="V mene vybraného účtu.">
          <Input name="amount" inputMode="decimal" required defaultValue={s ? moneyInput(s.amount) : ''} />
        </FormField>
        <FormField label="Najbližšia platba"><Input name="next_due" type="date" required defaultValue={s?.next_due ?? today()} /></FormField>
      </Pair>
      <FormField label="Platí sa z účtu">
        <NativeSelect className="w-full" name="account_id" defaultValue={s?.account_id}><AccountOptions accounts={accounts} /></NativeSelect>
      </FormField>
      <FormField label="Kategória">
        <Input name="category" list="payment-categories" required defaultValue={s?.category} placeholder="napríklad Bývanie" />
      </FormField>
      <datalist id="payment-categories">{CATEGORIES.map((c) => <option key={c} value={c} />)}</datalist>
      {s && (
        <Label><Checkbox name="active" defaultChecked={s.active} /> Aktívne</Label>
      )}
    </FormDialog>
  )
}

export function Subscriptions() {
  const accounts = useData<Account[]>('/accounts')
  const subscriptions = useData<Subscription[]>('/subscriptions')
  const [editing, setEditing] = useState<Subscription | 'new' | null>(null)
  const [paying, setPaying] = useState<Subscription | null>(null)
  return (
    <>
      <Header title="Opakované platby">
        <Button disabled={!accounts.data?.length} onClick={() => setEditing('new')}>Pridať platbu</Button>
      </Header>
      <Load from={accounts}>
        {(all) =>
          all.length === 0 ? <Empty>Najprv si <ViewLink to="ucty">pridaj účet</ViewLink>, z ktorého sa platí.</Empty> : (
            <>
              <Load from={subscriptions}>
                {(rows) =>
                  rows.length === 0 ? <Empty>Pridaj nájom, internet, predplatné a ďalšie platby, ktoré sa opakujú každý mesiac.</Empty> : (
                    <Rows>
                      {rows.map((s) => {
                        const account = all.find((a) => a.id === s.account_id)
                        return (
                          <Row
                            key={s.id}
                            title={s.name}
                            detail={`${s.active ? `najbližšie ${fmtDate(s.next_due)}` : 'pozastavené'}, ${account?.name}, ${s.category}`}
                            faded={!s.active}
                          >
                            <Amount cents={s.amount} currency={account?.currency} />
                            {s.active && <Button variant="outline" size="sm" onClick={() => setPaying(s)} aria-label={`Zapísať platbu ${s.name}`}>Zapísať platbu</Button>}
                            <Button variant="outline" size="sm" onClick={() => setEditing(s)} aria-label={`Upraviť ${s.name}`}>Upraviť</Button>
                          </Row>
                        )
                      })}
                    </Rows>
                  )
                }
              </Load>
              {editing && <SubscriptionForm subscription={editing === 'new' ? undefined : editing} accounts={all} onClose={() => setEditing(null)} />}
              {paying && <ConfirmDialog item={{ subscription: paying }} account={all.find((a) => a.id === paying.account_id)!} onClose={() => setPaying(null)} />}
            </>
          )
        }
      </Load>
    </>
  )
}
