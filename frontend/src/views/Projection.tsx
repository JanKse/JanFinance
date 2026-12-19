import { useState } from 'react'
import { LineChart } from '@/components/LineChart'
import { AccountOptions, Amount, Choice, Empty, FormDialog, FormField, Header, Load, Pair, Section, Stats, ViewLink } from '@/components/app'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { NativeSelect } from '@/components/ui/native-select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { mutate, useData, type Account, type IncomeMethod, type Investments, type Plan, type ProjectionPoint } from '@/lib/api'
import { fmtDate, fmtMonth } from '@/lib/date'
import { money, moneyInput } from '@/lib/format'

const RANGES = [['12', '1 rok'], ['36', '3 roky'], ['60', '5 rokov'], ['120', '10 rokov']] as const

const METHOD_LABEL: Record<IncomeMethod, string> = { priemer: 'Priemer', median: 'Medián' }

function IncomeStats({ plan, currency }: { plan: Plan; currency: string }) {
  const { amount, average, median, months } = plan.income
  const amountOr = (cents: number | null) => (cents === null ? 'bez záznamov' : money(cents, currency))
  return (
    <>
      <Stats
        items={[
          ['Príjem v projekcii', money(amount, currency)],
          ['Priemer', amountOr(average)],
          ['Medián', amountOr(median)],
          ['Minimálny príjem', plan.minimum_income === null ? 'nezadaný' : money(plan.minimum_income, currency)],
        ]}
      />
      <p className="text-muted-foreground">
        {months.length > 0
          ? `Počíta sa ${METHOD_LABEL[plan.income_method].toLowerCase()} zo zapísaných príjmov za ${fmtMonth(months[0].month)} až ${fmtMonth(months[months.length - 1].month)}, bez prevodov a úrokov.`
          : 'Zatiaľ nie je zapísaný príjem za žiadny skončený mesiac, preto sa používa odhad z plánu.'}
      </p>
    </>
  )
}

function PlanForm({ plan, accounts, onClose }: { plan: Plan | null; accounts: Account[]; onClose: () => void }) {
  return (
    <FormDialog
      title="Mesačný plán"
      onClose={onClose}
      onSave={(v) =>
        mutate('PUT', '/plan', {
          main_account_id: v.id('main_account_id'),
          income_method: v.text('income_method'),
          income_months: v.id('income_months'),
          monthly_income: v.money('monthly_income', 'Odhad príjmu', { min: 0 }),
          minimum_income: v.text('minimum_income') ? v.money('minimum_income', 'Minimálny príjem', { min: 0 }) : null,
          monthly_expenses: v.money('monthly_expenses', 'Výdavky', { min: 0 }),
        })
      }
    >
      <FormField label="Hlavný účet" hint="Chodí naň príjem a odchádzajú z neho výdavky a vklady na sporenie. Sumy v pláne sú v jeho mene.">
        <NativeSelect className="w-full" name="main_account_id" defaultValue={plan?.main_account_id}><AccountOptions accounts={accounts} /></NativeSelect>
      </FormField>
      <Pair>
        <FormField label="Príjem počítať ako">
          <NativeSelect className="w-full" name="income_method" defaultValue={plan?.income_method}>
            {Object.entries(METHOD_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </NativeSelect>
        </FormField>
        <FormField label="Z posledných">
          <NativeSelect className="w-full" name="income_months" defaultValue={plan?.income_months ?? 6}>
            {[3, 4, 5, 6].map((n) => <option key={n} value={n}>{n} {n < 5 ? 'mesiace' : 'mesiacov'}</option>)}
          </NativeSelect>
        </FormField>
      </Pair>
      <FormField label="Odhad príjmu, kým nie sú záznamy" hint="Použije sa len dovtedy, kým nemáš zapísaný príjem za celý skončený mesiac.">
        <Input name="monthly_income" inputMode="decimal" required defaultValue={moneyInput(plan?.monthly_income ?? 0)} />
      </FormField>
      <FormField label="Minimálny mesačný príjem (nepovinné)" hint="Pridá pesimistický scenár do projekcie a k cieľom.">
        <Input
          name="minimum_income"
          inputMode="decimal"
          defaultValue={plan && plan.minimum_income !== null ? moneyInput(plan.minimum_income) : ''}
        />
      </FormField>
      <FormField label="Bežné mesačné výdavky" hint="Bez opakovaných platieb a vkladov na sporenie, tie sa odpočítajú samy.">
        <Input name="monthly_expenses" inputMode="decimal" required defaultValue={plan ? moneyInput(plan.monthly_expenses) : ''} />
      </FormField>
    </FormDialog>
  )
}

function Chart({ months, accounts }: { months: number; accounts: Account[] }) {
  const projection = useData<ProjectionPoint[]>(`/projection?months=${months}`)
  const invested = useData<Investments>('/investments').data?.portfolio
  const step = months > 12 ? 12 : 1
  return (
    <Load from={projection}>
      {(points) => {
        const last = points[points.length - 1]
        const pessimistic = points.flatMap((p) => (p.pessimistic_total_eur === null ? [] : [p.pessimistic_total_eur]))
        const hasPessimistic = pessimistic.length === points.length
        return (
          <>
            <Card>
              <CardHeader>
                <CardTitle>Spolu na účtoch v eurách</CardTitle>
                <CardDescription>
                  {fmtDate(last.date)} približne <b className="font-semibold text-foreground">{money(last.total_eur)}</b>
                  {last.pessimistic_total_eur !== null && <>, pri minimálnom príjme {money(last.pessimistic_total_eur)}</>}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <LineChart
                  label="Projekcia celkového zostatku"
                  points={points.map((p) => ({ date: p.date, value: p.total_eur }))}
                  compare={hasPessimistic ? { mainName: 'Bežný príjem', name: 'Minimálny príjem', values: pessimistic } : undefined}
                />
              </CardContent>
            </Card>
            <Section title={step === 1 ? 'Po mesiacoch' : 'Po rokoch'}>
              <Card className="py-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="pl-4">Dátum</TableHead>
                      {accounts.map((a) => <TableHead key={a.id} className="text-right">{a.name}</TableHead>)}
                      <TableHead className="text-right last:pr-4">Spolu</TableHead>
                      {hasPessimistic && <TableHead className="pr-4 text-right">Pri minime</TableHead>}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {points.filter((_, i) => i % step === 0).map((p) => (
                      <TableRow key={p.date}>
                        <TableHead scope="row" className="pl-4">{fmtDate(p.date)}</TableHead>
                        {accounts.map((a) => (
                          <TableCell key={a.id} className="text-right"><Amount cents={p.balances[a.id] ?? 0} currency={a.currency} /></TableCell>
                        ))}
                        <TableCell className="text-right last:pr-4"><Amount cents={p.total_eur} /></TableCell>
                        {p.pessimistic_total_eur !== null && (
                          <TableCell className="pr-4 text-right"><Amount cents={p.pessimistic_total_eur} /></TableCell>
                        )}
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Card>
            </Section>
            <p className="text-muted-foreground">
              Odhad počíta s dnešným kurzom, úrokmi a opakovanými platbami a s tým, že sa plán nezmení.
              {hasPessimistic && ' Zostatky jednotlivých účtov sú pri bežnom príjme.'}
              {invested && ' Investície v projekcii nie sú.'}
            </p>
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
              if (!p) return <Empty>Nastav hlavný účet a mesačné výdavky a uvidíš, ako sa budú vyvíjať tvoje účty.</Empty>
              return (
                <>
                  <IncomeStats plan={p} currency={all.find((a) => a.id === p.main_account_id)?.currency ?? 'EUR'} />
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
