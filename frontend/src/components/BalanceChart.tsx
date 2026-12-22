import { BarChart } from '@/components/BarChart'
import { AccountOptions } from '@/components/app'
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { NativeSelect } from '@/components/ui/native-select'
import type { Account, HistoryPoint } from '@/lib/api'

type BalancePoint = Pick<HistoryPoint, 'month' | 'balances'>

/** Monthly balances of one account in its own currency. */
export function BalanceChart({ account, points }: { account: Account; points: BalancePoint[] }) {
  // Months before the account was opened have no balance.
  const known = points.filter((p) => account.id in p.balances)
  if (known.length === 0) return <p className="text-muted-foreground">V tomto období účet ešte neexistoval.</p>
  return (
    <BarChart
      label={`Zostatok účtu ${account.name}`}
      months={known.map((p) => p.month)}
      series={[{ name: 'Zostatok', values: known.map((p) => p.balances[account.id]) }]}
      currency={account.currency}
    />
  )
}

interface AccountChartProps {
  points: BalancePoint[]
  accounts: Account[]
  /** Kept by the screen, so that another period does not reset it. The first account by default. */
  selected: number | null
  onSelect: (id: number) => void
}

/** Balances of the account picked in the card. */
export function AccountChart({ points, accounts, selected, onSelect }: AccountChartProps) {
  const account = accounts.find((a) => a.id === selected) ?? accounts[0]
  return (
    <Card>
      <CardHeader>
        <CardTitle>Zostatok účtu</CardTitle>
        <CardDescription>V mene účtu ({account.currency})</CardDescription>
        <CardAction>
          <NativeSelect aria-label="Účet v grafe" value={account.id} onChange={(e) => onSelect(Number(e.target.value))}>
            <AccountOptions accounts={accounts} />
          </NativeSelect>
        </CardAction>
      </CardHeader>
      <CardContent>
        <BalanceChart account={account} points={points} />
      </CardContent>
    </Card>
  )
}
