import { useState } from 'react'
import { Amount, Empty, FormDialog, FormField, Header, Load, Pair, Row, Rows, ViewLink } from '@/components/app'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { NativeSelect } from '@/components/ui/native-select'
import { KIND_LABEL, mutate, useData, type Account, type AccountKind, type Currency } from '@/lib/api'
import { today } from '@/lib/date'
import { money, moneyInput, num, numberInput } from '@/lib/format'

const TAX: Record<Currency, string> = { EUR: '19', CZK: '15' }

export function AccountForm({ account, onClose }: { account?: Account; onClose: () => void }) {
  const [kind, setKind] = useState<AccountKind>(account?.kind ?? 'bezny')
  const [currency, setCurrency] = useState<Currency>(account?.currency ?? 'EUR')
  const savings = kind === 'sporiaci'
  return (
    <FormDialog
      title={account ? 'Upraviť účet' : 'Nový účet'}
      onClose={onClose}
      onSave={(v) =>
        mutate(account ? 'PUT' : 'POST', account ? `/accounts/${account.id}` : '/accounts', {
          name: v.text('name'),
          kind,
          currency,
          opening: v.money('opening', 'Počiatočný zostatok', { min: -Infinity }),
          opened_on: v.date('opened_on'),
          ...(savings && {
            rate: v.number('rate', 'Úrok') ?? 0,
            tax_rate: v.number('tax_rate', 'Daň z úroku'),
            monthly_deposit: v.money('monthly_deposit', 'Mesačný vklad', { min: 0 }),
          }),
        })
      }
      remove={account && { path: `/accounts/${account.id}`, warning: `Účet ${account.name} sa zmaže natrvalo.` }}
    >
      <FormField label="Názov"><Input name="name" required defaultValue={account?.name} autoFocus /></FormField>
      <Pair>
        <FormField label="Typ">
          <NativeSelect className="w-full" value={kind} onChange={(e) => setKind(e.target.value as AccountKind)}>
            {Object.entries(KIND_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </NativeSelect>
        </FormField>
        <FormField label="Mena" hint={account && 'Mena sa po vytvorení nedá zmeniť.'}>
          <NativeSelect className="w-full" value={currency} disabled={!!account} onChange={(e) => setCurrency(e.target.value as Currency)}>
            <option>EUR</option>
            <option>CZK</option>
          </NativeSelect>
        </FormField>
      </Pair>
      <Pair>
        <FormField label={`Počiatočný zostatok (${currency})`}>
          <Input name="opening" inputMode="decimal" required defaultValue={moneyInput(account?.opening ?? 0)} />
        </FormField>
        <FormField label="Ku dňu"><Input name="opened_on" type="date" required defaultValue={account?.opened_on ?? today()} /></FormField>
      </Pair>
      {savings && (
        <>
          <Pair>
            <FormField label="Ročný úrok (%)">
              <Input name="rate" inputMode="decimal" required defaultValue={account ? numberInput(account.rate) : ''} />
            </FormField>
            <FormField label="Daň z úroku (%)">
              <Input key={currency} name="tax_rate" inputMode="decimal" required defaultValue={account ? numberInput(account.tax_rate) : TAX[currency]} />
            </FormField>
          </Pair>
          <FormField label={`Plánovaný mesačný vklad (${currency})`} hint="Použije sa v projekcii a pri odhade splnenia cieľa.">
            <Input name="monthly_deposit" inputMode="decimal" required defaultValue={moneyInput(account?.monthly_deposit ?? 0)} />
          </FormField>
        </>
      )}
    </FormDialog>
  )
}

export function Accounts() {
  const accounts = useData<Account[]>('/accounts')
  const [editing, setEditing] = useState<Account | 'new' | null>(null)
  return (
    <>
      <Header title="Účty"><Button onClick={() => setEditing('new')}>Pridať účet</Button></Header>
      <Load from={accounts}>
        {(rows) =>
          rows.length === 0 ? (
            <Empty>Pridaj bežný účet, hotovosť alebo sporiaci účet s úrokom.</Empty>
          ) : (
            <Rows>
              {rows.map((a) => (
                <Row
                  key={a.id}
                  title={<ViewLink to={`ucty/${a.id}`}>{a.name}</ViewLink>}
                  detail={
                    <>
                      {KIND_LABEL[a.kind]}, {a.currency}
                      {a.kind === 'sporiaci' && `, úrok ${num(a.rate, 2)} % ročne`}
                      {a.monthly_deposit > 0 && `, vklad ${money(a.monthly_deposit, a.currency)} mesačne`}
                    </>
                  }
                >
                  <Amount cents={a.balance} currency={a.currency} />
                  <Button variant="outline" size="sm" onClick={() => setEditing(a)} aria-label={`Upraviť účet ${a.name}`}>Upraviť</Button>
                </Row>
              ))}
            </Rows>
          )
        }
      </Load>
      {editing && <AccountForm account={editing === 'new' ? undefined : editing} onClose={() => setEditing(null)} />}
    </>
  )
}
