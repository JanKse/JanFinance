import { BarChart } from '@/components/BarChart'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import type { HistoryPoint } from '@/lib/api'
import { money } from '@/lib/format'

/** Change over the shown period, spelled out so it does not rely on the chart alone. */
function change(from: number, to: number) {
  const diff = to - from
  return `${diff > 0 ? '+' : ''}${money(diff)} za zobrazené obdobie`
}

export function WealthChart({ points }: { points: HistoryPoint[] }) {
  const last = points[points.length - 1]
  return (
    <Card>
      <CardHeader>
        <CardTitle>Majetok spolu v eurách</CardTitle>
        <CardDescription>
          <b className="font-semibold text-foreground">{money(last.total_eur)}</b>
          {points.length > 1 && `, ${change(points[0].total_eur, last.total_eur)}`}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <BarChart label="Majetok spolu" months={points.map((p) => p.month)} series={[{ name: 'Majetok', values: points.map((p) => p.total_eur) }]} />
      </CardContent>
    </Card>
  )
}

export function CashFlowChart({ points }: { points: HistoryPoint[] }) {
  return (
    <Card>
      <CardHeader><CardTitle>Príjmy a výdavky po mesiacoch</CardTitle></CardHeader>
      <CardContent>
        {points.some((p) => p.income_eur || p.expenses_eur) ? (
          <BarChart
            label="Príjmy a výdavky"
            months={points.map((p) => p.month)}
            series={[
              { name: 'Príjmy', values: points.map((p) => p.income_eur) },
              { name: 'Výdavky', values: points.map((p) => p.expenses_eur) },
            ]}
          />
        ) : (
          <p className="text-muted-foreground">Graf sa ukáže po zapísaní prvého príjmu alebo výdavku v Transakciách.</p>
        )}
      </CardContent>
    </Card>
  )
}
