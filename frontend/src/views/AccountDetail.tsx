import { useState } from 'react'
import { Amount, Empty, Header, Load, Section, Stats, ViewLink } from '@/components/app'
import { BalanceChart } from '@/components/BalanceChart'
import { BarChart } from '@/components/BarChart'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { KIND_LABEL, useData, type Account, type HistoryPoint, type InterestMonth, type Transaction } from '@/lib/api'
import { fmtDate, fmtMonth } from '@/lib/date'
import { money, num } from '@/lib/format'
import { AccountForm } from './Accounts'
import { TransactionForm, TransactionRows } from './Transactions'

const PAGE = 50

function InterestProjection({ account }: { account: Account }) {
  const projection = useData<InterestMonth[]>(`/accounts/${account.id}/interest/projection?months=12`)
  return (
    <Section title="Projekcia úrokov na 12 mesiacov">
      <Load from={projection}>
        {(months) => {
          if (months.length === 0) return <Empty>Účet nemá nastavený úrok ani mesačný vklad. Doplníš ich cez Upraviť účet.</Empty>
          const total = (key: 'gross' | 'tax' | 'net') => months.reduce((sum, m) => sum + m[key], 0)
          return (
            <>
              <Card>
                <CardHeader>
                  <CardTitle>Úrok po zdanení: približne {money(total('net'), account.currency)}</CardTitle>
                  <CardDescription>
                    Hrubý úrok {money(total('gross'), account.currency)}, daň {money(total('tax'), account.currency)}. Zostatok na konci{' '}
                    {fmtMonth(months[months.length - 1].month)} približne {money(months[months.length - 1].balance, account.currency)}.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <BarChart
                    label="Očakávaný mesačný úrok po zdanení"
                    months={months.map((m) => m.month)}
                    series={[{ name: 'Úrok po zdanení', values: months.map((m) => m.net) }]}
                    currency={account.currency}
                  />
                </CardContent>
              </Card>
              <Card className="py-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="pl-4">Mesiac</TableHead>
                      {['Vklad', 'Hrubý úrok', 'Daň', 'Čistý úrok', 'Zostatok'].map((h) => (
                        <TableHead key={h} className="text-right last:pr-4">{h}</TableHead>
                      ))}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {months.map((m) => (
                      <TableRow key={m.month}>
                        <TableHead scope="row" className="pl-4">{fmtMonth(m.month)}</TableHead>
                        {[m.deposit, m.gross, m.tax, m.net, m.balance].map((cents, i) => (
                          <TableCell key={i} className="text-right last:pr-4"><Amount cents={cents} currency={account.currency} /></TableCell>
                        ))}
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Card>
              <p className="text-muted-foreground">
                Odhad počíta s úrokom {num(account.rate, 2)} % ročne, daňou {num(account.tax_rate, 2)} % a vkladom{' '}
                {money(account.monthly_deposit, account.currency)} mesačne.
                {account.monthly_deposit > 0 && ' Vklad za tento mesiac ráta ako budúci, takže ak už prišiel, odhad je o jeden vklad vyšší.'}
              </p>
            </>
          )
        }}
      </Load>
    </Section>
  )
}

function Detail({ account, accounts }: { account: Account; accounts: Account[] }) {
  const history = useData<HistoryPoint[]>('/history?months=12')
  const [limit, setLimit] = useState(PAGE)
  const transactions = useData<Transaction[]>(`/transactions?limit=${limit}&account_id=${account.id}`)
  const [editing, setEditing] = useState<Transaction | 'new' | null>(null)
  const [settings, setSettings] = useState(false)
  const savings = account.kind === 'sporiaci'
  return (
    <>
      <Header title={account.name}>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => setSettings(true)}>Upraviť účet</Button>
          <Button onClick={() => setEditing('new')}>Pridať transakciu</Button>
        </div>
      </Header>
      <Card>
        <CardContent>
          <div className="text-muted-foreground">{KIND_LABEL[account.kind]}, zostatok</div>
          <div className="text-4xl font-semibold tracking-tight wrap-anywhere">{money(account.balance, account.currency)}</div>
          <div className="mt-1 text-muted-foreground">
            Počiatočný zostatok {money(account.opening, account.currency)} k {fmtDate(account.opened_on)}
          </div>
        </CardContent>
      </Card>
      {savings && (
        <Stats
          items={[
            ['Ročný úrok', `${num(account.rate, 2)} %`],
            ['Daň z úroku', `${num(account.tax_rate, 2)} %`],
            ['Mesačný vklad', money(account.monthly_deposit, account.currency)],
          ]}
        />
      )}
      <Card>
        <CardHeader><CardTitle>Zostatok za posledný rok</CardTitle></CardHeader>
        <CardContent><Load from={history}>{(points) => <BalanceChart account={account} points={points} />}</Load></CardContent>
      </Card>
      {savings && <InterestProjection account={account} />}
      <Section title="Pohyby na účte">
        <Load from={transactions}>
          {(rows) =>
            rows.length === 0 ? <Empty>Zatiaľ žiadne transakcie.</Empty> : (
              <>
                <TransactionRows rows={rows} accounts={accounts} shown={account.id} onEdit={setEditing} />
                {rows.length === limit && limit < 1000 && (
                  <Button variant="outline" size="sm" onClick={() => setLimit(limit + PAGE)}>Načítať staršie</Button>
                )}
              </>
            )
          }
        </Load>
      </Section>
      {editing && (
        <TransactionForm
          transaction={editing === 'new' ? undefined : editing}
          accounts={accounts}
          accountId={account.id}
          onClose={() => setEditing(null)}
        />
      )}
      {settings && <AccountForm account={account} onClose={() => setSettings(false)} />}
    </>
  )
}

export function AccountDetail({ id }: { id: number }) {
  const accounts = useData<Account[]>('/accounts')
  return (
    <>
      <div><ViewLink to="ucty">← Všetky účty</ViewLink></div>
      <Load from={accounts}>
        {(all) => {
          const account = all.find((a) => a.id === id)
          return account ? <Detail account={account} accounts={all} /> : <Empty>Tento účet neexistuje.</Empty>
        }}
      </Load>
    </>
  )
}
