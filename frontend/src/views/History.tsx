import { useState } from 'react'
import { Amount, Choice, Empty, Header, Load, Section, ViewLink } from '@/components/app'
import { AccountChart } from '@/components/BalanceChart'
import { BarChart } from '@/components/BarChart'
import { CashFlowChart, WealthChart } from '@/components/HistoryCharts'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useData, type Account, type HistoryPoint } from '@/lib/api'
import { fmtMonth } from '@/lib/date'

const RANGES = [['6', '6 mesiacov'], ['12', '1 rok'], ['24', '2 roky']] as const

function Charts({ points, accounts, selected, onSelect }: { points: HistoryPoint[]; accounts: Account[]; selected: number | null; onSelect: (id: number) => void }) {
  const invested = points.flatMap((p) => (p.investments_eur === null ? [] : [{ month: p.month, value: p.investments_eur }]))
  const months = points.map((p) => p.month)
  return (
    <>
      <WealthChart points={points} />
      <CashFlowChart points={points} />
      {invested.length > 0 && (
        <Card>
          <CardHeader><CardTitle>Investície v eurách</CardTitle></CardHeader>
          <CardContent>
            <BarChart label="Investície" months={invested.map((p) => p.month)} series={[{ name: 'Investície', values: invested.map((p) => p.value) }]} />
          </CardContent>
        </Card>
      )}
      <AccountChart points={points} accounts={accounts} selected={selected} onSelect={onSelect} />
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
  const [selected, setSelected] = useState<number | null>(null)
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
                {(points) => points.length === 0 ? <Empty>Zatiaľ nie je čo zobraziť.</Empty> : <Charts points={points} accounts={all} selected={selected} onSelect={setSelected} />}
              </Load>
            </>
          )
        }
      </Load>
    </>
  )
}
