import { LineChart } from '@/components/LineChart'
import type { Account, HistoryPoint } from '@/lib/api'

/** Month-end balances of one account in its own currency. */
export function BalanceChart({ account, points }: { account: Account; points: HistoryPoint[] }) {
  // Months before the account was opened have no balance.
  const values = points.flatMap((p) => (account.id in p.balances ? [{ date: p.date, value: p.balances[account.id] }] : []))
  if (values.length === 0) return <p className="text-muted-foreground">V tomto období účet ešte neexistoval.</p>
  return <LineChart label={`Zostatok účtu ${account.name}`} points={values} currency={account.currency} />
}
