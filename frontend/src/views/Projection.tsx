import { useState } from 'react'
import { LineChart } from '@/components/LineChart'
import { AccountOptions, Amount, Choice, Empty, FormDialog, FormField, Header, Load, Section, ViewLink } from '@/components/app'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { NativeSelect } from '@/components/ui/native-select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { mutate, useData, type Account, type Plan, type ProjectionPoint } from '@/lib/api'
import { fmtDate } from '@/lib/date'
import { money, moneyInput } from '@/lib/format'

const RANGES = [['12', '1 rok'], ['36', '3 roky'], ['60', '5 rokov'], ['120', '10 rokov']] as const

function PlanForm({ plan, accounts, onClose }: { plan: Plan | null; accounts: Account[]; onClose: () => void }) {
  return (
    <FormDialog
      title="Mesačný plán"
      onClose={onClose}
      onSave={(v) =>
        mutate('PUT', '/plan', {
          main_account_id: v.id('main_account_id'),
          monthly_income: v.money('monthly_income', 'Príjem', { min: 0 }),
          monthly_expenses: v.money('monthly_expenses', 'Výdavky', { min: 0 }),
        })
      }
    >
      <FormField label="Hlavný účet" hint="Chodí naň príjem a odchádzajú z neho výdavky a vklady na sporenie.">
        <NativeSelect className="w-full" name="main_account_id" defaultValue={plan?.main_account_id}><AccountOptions accounts={accounts} /></NativeSelect>
      </FormField>
      <FormField label="Mesačný príjem" hint="V mene hlavného účtu.">
        <Input name="monthly_income" inputMode="decimal" required defaultValue={plan ? moneyInput(plan.monthly_income) : ''} />
      </FormField>
      <FormField label="Bežné mesačné výdavky" hint="Bez opakovaných platieb a vkladov na sporenie, tie sa odpočítajú samy.">
        <Input name="monthly_expenses" inputMode="decimal" required defaultValue={plan ? moneyInput(plan.monthly_expenses) : ''} />
      </FormField>
    </FormDialog>
  )
}

function Chart({ months, accounts }: { months: number; accounts: Account[] }) {
  const projection = useData<ProjectionPoint[]>(`/projection?months=${months}`)
  const step = months > 12 ? 12 : 1
  return (
    <Load from={projection}>
      {(points) => {
        const last = points[points.length - 1]
        return (
          <>
            <Card>
              <CardHeader>
                <CardTitle>Spolu na účtoch v eurách</CardTitle>
                <CardDescription>{fmtDate(last.date)} približne <b className="font-semibold text-foreground">{money(last.total_eur)}</b></CardDescription>
              </CardHeader>
              <CardContent>
              <LineChart label="Projekcia celkového zostatku" points={points.map((p) => ({ date: p.date, value: p.total_eur }))} />
              </CardContent>
            </Card>
            <Section title={step === 1 ? 'Po mesiacoch' : 'Po rokoch'}>
              <Card className="py-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="pl-4">Dátum</TableHead>
                      {accounts.map((a) => <TableHead key={a.id} className="text-right">{a.name}</TableHead>)}
                      <TableHead className="pr-4 text-right">Spolu</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {points.filter((_, i) => i % step === 0).map((p) => (
                      <TableRow key={p.date}>
                        <TableHead scope="row" className="pl-4">{fmtDate(p.date)}</TableHead>
                        {accounts.map((a) => (
                          <TableCell key={a.id} className="text-right"><Amount cents={p.balances[a.id] ?? 0} currency={a.currency} /></TableCell>
                        ))}
                        <TableCell className="pr-4 text-right"><Amount cents={p.total_eur} /></TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Card>
            </Section>
            <p className="text-muted-foreground">Odhad počíta s dnešným kurzom, úrokmi a opakovanými platbami a s tým, že sa plán nezmení.</p>
          </>
        )
      }}
    </Load>
  )
}

export function Projection() {
  const accounts = useData<Account[]>('/accounts')
  const plan = useData<Plan | null>('/plan')
  const [months, setMonths] = useState<(typeof RANGES)[number][0]>('12')
  const [editing, setEditing] = useState(false)
  const main = accounts.data?.filter((a) => a.kind !== 'sporiaci') ?? []
  return (
    <>
      <Header title="Projekcia">
        <Button variant={plan.data ? 'outline' : 'default'} disabled={main.length === 0} onClick={() => setEditing(true)}>
          {plan.data ? 'Upraviť plán' : 'Nastaviť plán'}
        </Button>
      </Header>
      <Load from={accounts}>
        {(all) => (
          <Load from={plan}>
            {(p) => {
              if (main.length === 0) return <Empty>Najprv si <ViewLink to="ucty">pridaj bežný účet</ViewLink>.</Empty>
              if (!p) return <Empty>Nastav mesačný príjem a výdavky a uvidíš, ako sa budú vyvíjať tvoje účty.</Empty>
              return (
                <>
                  <Choice label="Obdobie" options={RANGES} value={months} onChange={setMonths} />
                  <Chart months={Number(months)} accounts={all} />
                </>
              )
            }}
          </Load>
        )}
      </Load>
      {editing && <PlanForm plan={plan.data ?? null} accounts={main} onClose={() => setEditing(false)} />}
    </>
  )
}
