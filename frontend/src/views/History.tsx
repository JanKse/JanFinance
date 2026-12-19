import { useState } from 'react'
import { Amount, Choice, Empty, Header, Load, Section, ViewLink } from '@/components/app'
import { AccountChart } from '@/components/BalanceChart'
import { BarChart } from '@/components/BarChart'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useData, type Account, type HistoryPoint } from '@/lib/api'
import { fmtMonth } from '@/lib/date'
import { money } from '@/lib/format'

const RANGES = [['6', '6 mesiacov'], ['12', '1 rok'], ['24', '2 roky']] as const

/** Change over the shown period, spelled out so it does not rely on the chart alone. */
function change(from: number, to: number) {
  const diff = to - from
  return `${diff > 0 ? '+' : ''}${money(diff)} za zobrazené obdobie`
}

function Charts({ points, accounts }: { points: HistoryPoint[]; accounts: Account[] }) {
  const last = points[points.length - 1]
  const invested = points.flatMap((p) => (p.investments_eur === null ? [] : [{ month: p.month, value: p.investments_eur }]))
  const months = points.map((p) => p.month)
  return (
    <>
      <Card>
        <CardHeader>
          <CardTitle>Majetok spolu v eurách</CardTitle>
          <CardDescription>
            <b className="font-semibold text-foreground">{money(last.total_eur)}</b>
            {points.length > 1 && `, ${change(points[0].total_eur, last.total_eur)}`}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <BarChart label="Majetok spolu" months={months} series={[{ name: 'Majetok', values: points.map((p) => p.total_eur) }]} />
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Príjmy a výdavky po mesiacoch</CardTitle></CardHeader>
        <CardContent>
          <BarChart
            label="Príjmy a výdavky"
            months={months}
            series={[
              { name: 'Príjmy', values: points.map((p) => p.income_eur) },
              { name: 'Výdavky', values: points.map((p) => p.expenses_eur) },
            ]}
          />
        </CardContent>
      </Card>
      {invested.length > 0 && (
        <Card>
          <CardHeader><CardTitle>Investície v eurách</CardTitle></CardHeader>
          <CardContent>
            <BarChart label="Investície" months={invested.map((p) => p.month)} series={[{ name: 'Investície', values: invested.map((p) => p.value) }]} />
          </CardContent>
        </Card>
      )}
      <AccountChart points={points} accounts={accounts} />
      {points.some((p) => p.car_eur > 0) && (
        <Card>
          <CardHeader><CardTitle>Náklady na auto po mesiacoch</CardTitle></CardHeader>
          <CardContent>
            <BarChart label="Náklady na auto" months={months} series={[{ name: 'Auto', values: points.map((p) => p.car_eur) }]} />
          </CardContent>
        </Card>
      )}
      <Section title="Po mesiacoch">
        <Card className="py-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="pl-4">Mesiac</TableHead>
                {['Príjmy', 'Výdavky', 'Auto', 'Majetok'].map((h) => <TableHead key={h} className="text-right last:pr-4">{h}</TableHead>)}
              </TableRow>
            </TableHeader>
            <TableBody>
              {points.toReversed().map((p) => (
                <TableRow key={p.month}>
                  <TableHead scope="row" className="pl-4">{fmtMonth(p.month)}</TableHead>
                  {[p.income_eur, p.expenses_eur, p.car_eur, p.total_eur].map((cents, i) => (
                    <TableCell key={i} className="text-right last:pr-4"><Amount cents={cents} /></TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Card>
      </Section>
    </>
  )
}

export function History() {
  const [months, setMonths] = useState<(typeof RANGES)[number][0]>('12')
  const accounts = useData<Account[]>('/accounts')
  const history = useData<HistoryPoint[]>(`/history?months=${months}`)
  return (
    <>
      <Header title="Vývoj" />
      <Load from={accounts}>
        {(all) =>
          all.length === 0 ? <Empty>Najprv si <ViewLink to="ucty">pridaj účet</ViewLink>.</Empty> : (
            <>
              <Choice label="Obdobie" options={RANGES} value={months} onChange={setMonths} />
              <Load from={history}>
                {(points) => points.length === 0 ? <Empty>Zatiaľ nie je čo zobraziť.</Empty> : <Charts points={points} accounts={all} />}
              </Load>
            </>
          )
        }
      </Load>
    </>
  )
}
