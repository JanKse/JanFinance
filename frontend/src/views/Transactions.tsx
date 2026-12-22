import { useState } from 'react'
import { AccountOptions, Amount, Choice, DateInput, Empty, FormDialog, FormField, Header, Load, Pair, Row, Rows, ViewLink } from '@/components/app'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { NativeSelect } from '@/components/ui/native-select'
import { CATEGORIES, mutate, TYPE_LABEL, useData, useTransactions, type Account, type Rate, type Transaction, type TransactionType } from '@/lib/api'
import { fmtDate, today } from '@/lib/date'
import { money, moneyInput, parseMoney } from '@/lib/format'

const PAGE = 200

function RateHint({ amount, from }: { amount: string; from: Account }) {
  const rate = useData<Rate>('/rates/eur-czk').data
  const cents = parseMoney(amount)
  if (!rate || !cents) return <>Suma, ktorá naozaj prišla na cieľový účet.</>
  const czk = from.currency === 'EUR'
  const converted = czk ? cents * rate.czk_per_eur : cents / rate.czk_per_eur
  return <>Podľa kurzu ECB približne {money(converted, czk ? 'CZK' : 'EUR')}.</>
}

interface TransactionFormProps {
  transaction?: Transaction
  accounts: Account[]
  /** Account preselected for a new transaction. */
  accountId?: number
  onClose: () => void
}

export function TransactionForm({ transaction: t, accounts, accountId, onClose }: TransactionFormProps) {
  const [type, setType] = useState<TransactionType>(t?.type ?? 'vydavok')
  const [from, setFrom] = useState(t?.account_id ?? accountId ?? accounts[0].id)
  const [to, setTo] = useState(t?.to_account_id ?? accounts.find((a) => a.id !== from)?.id)
  const [amount, setAmount] = useState(t ? moneyInput(t.amount) : '')
  const [category, setCategory] = useState(t?.category ?? '')
  const source = accounts.find((a) => a.id === from)!
  const target = accounts.find((a) => a.id === to)
  const exchange = type === 'prevod' && target !== undefined && target.currency !== source.currency
  const types = (Object.entries(TYPE_LABEL) as [TransactionType, string][]).filter(([x]) => x !== 'prevod' || accounts.length > 1)
  return (
    <FormDialog
      title={t ? 'Upraviť transakciu' : 'Nová transakcia'}
      onClose={onClose}
      onSave={(v) =>
        mutate(t ? 'PUT' : 'POST', t ? `/transactions/${t.id}` : '/transactions', {
          date: v.date('date'),
          type,
          amount: v.money('amount', 'Suma'),
          account_id: from,
          to_account_id: type === 'prevod' ? to : null,
          to_amount: exchange ? v.money('to_amount', 'Pripísaná suma') : null,
          category: type === 'prevod' ? '' : v.text('category'),
          note: v.text('note'),
        })
      }
      remove={t && { path: `/transactions/${t.id}`, warning: 'Transakcia sa zmaže a zostatok účtu sa prepočíta.' }}
    >
      <Choice label="Typ" options={types} value={type} onChange={setType} disabled={!!t} />
      <Pair>
        <FormField label={`Suma (${source.currency})`}>
          <Input name="amount" inputMode="decimal" required value={amount} onChange={(e) => setAmount(e.target.value)} autoFocus />
        </FormField>
        <FormField label="Dátum"><DateInput name="date" required defaultValue={t?.date ?? today()} /></FormField>
      </Pair>
      <FormField label={type === 'prevod' ? 'Z účtu' : 'Účet'}>
        <NativeSelect className="w-full" value={from} onChange={(e) => setFrom(Number(e.target.value))}><AccountOptions accounts={accounts} /></NativeSelect>
      </FormField>
      {type === 'prevod' ? (
        <>
          <FormField label="Na účet">
            <NativeSelect className="w-full" value={to} onChange={(e) => setTo(Number(e.target.value))}><AccountOptions accounts={accounts} /></NativeSelect>
          </FormField>
          {exchange && (
            <FormField label={`Pripísaná suma (${target.currency})`} hint={<RateHint amount={amount} from={source} />}>
              <Input name="to_amount" inputMode="decimal" required defaultValue={t?.to_amount ? moneyInput(t.to_amount) : ''} />
            </FormField>
          )}
        </>
      ) : (
        <FormField label="Kategória">
          <Input name="category" list="categories" value={category} onChange={(e) => setCategory(e.target.value)} />
        </FormField>
      )}
      <datalist id="categories">{CATEGORIES.map((c) => <option key={c} value={c} />)}</datalist>
      <FormField label="Poznámka"><Input name="note" defaultValue={t?.note} /></FormField>
    </FormDialog>
  )
}

interface TransactionRowsProps {
  rows: Transaction[]
  accounts: Account[]
  /** Account whose point of view decides the sign of transfers, null for all accounts. */
  shown: number | null
  onEdit: (transaction: Transaction) => void
}

export function TransactionRows({ rows, accounts, shown, onEdit }: TransactionRowsProps) {
  const account = (id: number) => accounts.find((a) => a.id === id)
  return (
    <Rows>
      {rows.map((t) => {
        const source = account(t.account_id)
        const target = t.to_account_id === null ? undefined : account(t.to_account_id)
        const incoming = t.type === 'prijem' || (shown !== null && shown === t.to_account_id)
        const cents = incoming && t.to_amount !== null ? t.to_amount : t.amount
        const currency = incoming && target ? target.currency : source?.currency
        return (
          <Row
            key={t.id}
            title={t.note || t.category || TYPE_LABEL[t.type]}
            detail={
              <>
                {fmtDate(t.date)}, {target ? `${source?.name} → ${target.name}` : source?.name}
                {t.note && t.category && `, ${t.category}`}
              </>
            }
          >
            {t.type === 'prevod' && shown === null ? (
              <span className="whitespace-nowrap tabular-nums text-muted-foreground">{money(t.amount, source?.currency)}</span>
            ) : (
              <Amount cents={incoming ? cents : -cents} currency={currency} />
            )}
            <Button variant="outline" size="sm" onClick={() => onEdit(t)} aria-label={`Upraviť transakciu z ${fmtDate(t.date)}`}>Upraviť</Button>
          </Row>
        )
      })}
    </Rows>
  )
}

export function Transactions() {
  const accounts = useData<Account[]>('/accounts')
  const [filter, setFilter] = useState('')
  const { transactions, hasMore, loadMore } = useTransactions(PAGE, filter ? Number(filter) : undefined)
  const [editing, setEditing] = useState<Transaction | 'new' | null>(null)
  return (
    <>
      <Header title="Transakcie">
        <Button disabled={!accounts.data?.length} onClick={() => setEditing('new')}>Pridať transakciu</Button>
      </Header>
      <Load from={accounts}>
        {(all) => {
          if (all.length === 0) return <Empty>Najprv si <ViewLink to="ucty">pridaj účet</ViewLink>.</Empty>
          const shown = filter ? Number(filter) : null
          return (
            <>
              <FormField label="Zobraziť účet">
                <NativeSelect value={filter} onChange={(e) => setFilter(e.target.value)}>
                  <option value="">Všetky účty</option>
                  <AccountOptions accounts={all} />
                </NativeSelect>
              </FormField>
              <Load from={transactions}>
                {(rows) =>
                  rows.length === 0 ? <Empty>Zatiaľ žiadne transakcie.</Empty> : (
                    <>
                      <TransactionRows rows={rows} accounts={all} shown={shown} onEdit={setEditing} />
                      {hasMore && <Button variant="outline" size="sm" onClick={loadMore}>Načítať staršie</Button>}
                    </>
                  )
                }
              </Load>
              {editing && <TransactionForm transaction={editing === 'new' ? undefined : editing} accounts={all} accountId={shown ?? undefined} onClose={() => setEditing(null)} />}
            </>
          )
        }}
      </Load>
    </>
  )
}
