import { useState } from 'react'
import { AccountOptions, Amount, Choice, DateInput, Empty, FormDialog, FormField, Header, Load, Pair, Row, Rows, Section, Stats, ViewLink } from '@/components/app'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { NativeSelect } from '@/components/ui/native-select'
import { CAR_COST_LABEL, mutate, useData, type Account, type Car, type CarCost, type CarCostKind, type Currency } from '@/lib/api'
import { fmtDate, today } from '@/lib/date'
import { money, moneyInput, num, numberInput } from '@/lib/format'

const KINDS = Object.entries(CAR_COST_LABEL) as [CarCostKind, string][]

function CarForm({ car, onClose }: { car?: Car; onClose: () => void }) {
  return (
    <FormDialog
      title={car ? 'Upraviť auto' : 'Nové auto'}
      onClose={onClose}
      onSave={(v) => mutate(car ? 'PUT' : 'POST', car ? `/cars/${car.id}` : '/cars', { name: v.text('name') })}
      remove={car && { path: `/cars/${car.id}`, warning: 'Auto sa zmaže, jeho výdavky ostanú medzi transakciami.' }}
    >
      <FormField label="Názov"><Input name="name" required defaultValue={car?.name} autoFocus /></FormField>
    </FormDialog>
  )
}

function CostForm({ car, cost: c, accounts, onClose }: { car: Car; cost?: CarCost; accounts: Account[]; onClose: () => void }) {
  const [kind, setKind] = useState<CarCostKind>(c?.kind ?? 'tankovanie')
  return (
    <FormDialog
      title={`Náklad: ${car.name}`}
      onClose={onClose}
      onSave={(v) => {
        const odometer = v.number('odometer', 'Stav tachometra')
        return mutate(c ? 'PUT' : 'POST', `/cars/${car.id}/costs${c ? `/${c.transaction_id}` : ''}`, {
          kind,
          date: v.date('date'),
          amount: v.money('amount', 'Suma'),
          account_id: v.id('account_id'),
          litres: kind === 'tankovanie' ? v.number('litres', 'Litre') : null,
          odometer: odometer === null ? null : Math.round(odometer),
          note: v.text('note'),
        })
      }}
      remove={c && { path: `/transactions/${c.transaction_id}`, warning: 'Náklad sa zmaže aj medzi transakciami.' }}
    >
      <Choice label="Druh" options={KINDS} value={kind} onChange={setKind} />
      <Pair>
        <FormField label="Suma" hint="V mene vybraného účtu."><Input name="amount" inputMode="decimal" required defaultValue={c ? moneyInput(c.amount) : ''} autoFocus /></FormField>
        <FormField label="Dátum"><DateInput name="date" required defaultValue={c?.date ?? today()} /></FormField>
      </Pair>
      <FormField label="Zaplatené z účtu"><NativeSelect className="w-full" name="account_id" defaultValue={c?.account_id}><AccountOptions accounts={accounts} /></NativeSelect></FormField>
      <Pair>
        {kind === 'tankovanie' && <FormField label="Litre (nepovinné)"><Input name="litres" inputMode="decimal" defaultValue={c?.litres ? numberInput(c.litres) : ''} /></FormField>}
        <FormField label="Tachometer v km (nepovinné)"><Input name="odometer" inputMode="numeric" defaultValue={c?.odometer ?? ''} /></FormField>
      </Pair>
      <FormField label="Poznámka"><Input name="note" defaultValue={c?.note} /></FormField>
    </FormDialog>
  )
}

function CarSection({ car, accounts }: { car: Car; accounts: Account[] }) {
  const costs = useData<CarCost[]>(`/cars/${car.id}/costs`)
  const [open, setOpen] = useState<'cost' | 'car' | CarCost | null>(null)
  const currency = (c: CarCost) => accounts.find((a) => a.id === c.account_id)?.currency ?? 'EUR'
  return (
    <Section
      title={car.name}
      actions={
        <>
          <Button variant="outline" onClick={() => setOpen('car')} aria-label={`Upraviť auto ${car.name}`}>Upraviť</Button>
          <Button disabled={!accounts.length} onClick={() => setOpen('cost')}>Pridať náklad</Button>
        </>
      }
    >
      {accounts.length === 0 && <p className="text-muted-foreground">Na zápis nákladov si najprv <ViewLink to="ucty">pridaj účet</ViewLink>.</p>}
      <Load from={costs}>
        {(rows) => {
          if (rows.length === 0) return <Empty>Zatiaľ žiadne náklady.</Empty>
          const year = today().slice(0, 4)
          const total = (kind: CarCostKind, c: Currency) =>
            rows.filter((r) => r.kind === kind && currency(r) === c && r.date.startsWith(year)).reduce((sum, r) => sum + r.amount, 0)
          return (
            <>
              <Stats
                items={KINDS.map(([k, label]) => {
                  const sums = (['EUR', 'CZK'] as const).filter((c) => total(k, c) > 0).map((c) => money(total(k, c), c))
                  return [`${label} ${year}`, sums.join(' + ') || money(0)] as const
                })}
              />
              <Rows>
                {rows.map((c) => (
                  <Row
                    key={c.transaction_id}
                    title={CAR_COST_LABEL[c.kind]}
                    detail={[fmtDate(c.date), c.litres && `${num(c.litres, 2)} l`, c.odometer && `${num(c.odometer)} km`, c.note].filter(Boolean).join(', ')}
                  >
                    <Amount cents={-c.amount} currency={currency(c)} />
                    <Button variant="outline" size="sm" onClick={() => setOpen(c)} aria-label={`Upraviť náklad z ${fmtDate(c.date)}`}>Upraviť</Button>
                  </Row>
                ))}
              </Rows>
            </>
          )
        }}
      </Load>
      {open !== null && open !== 'car' && <CostForm car={car} cost={open === 'cost' ? undefined : open} accounts={accounts} onClose={() => setOpen(null)} />}
      {open === 'car' && <CarForm car={car} onClose={() => setOpen(null)} />}
    </Section>
  )
}

export function Cars() {
  const accounts = useData<Account[]>('/accounts')
  const cars = useData<Car[]>('/cars')
  const [adding, setAdding] = useState(false)
  return (
    <>
      <Header title="Auto"><Button variant="outline" onClick={() => setAdding(true)}>Pridať auto</Button></Header>
      <Load from={accounts}>
        {(all) => (
          <Load from={cars}>
            {(rows) =>
              rows.length === 0 ? (
                <Empty>Pridaj auto a zapisuj tankovanie, servis, STK a PZP.</Empty>
              ) : (
                rows.map((car) => <CarSection key={car.id} car={car} accounts={all} />)
              )
            }
          </Load>
        )}
      </Load>
      {adding && <CarForm onClose={() => setAdding(false)} />}
    </>
  )
}
