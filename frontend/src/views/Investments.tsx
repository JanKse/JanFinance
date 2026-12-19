import { useState } from 'react'
import { Amount, Empty, ErrorAlert, Header, Load, Profit, Row, Rows, Section, Stats } from '@/components/app'
import { LineChart } from '@/components/LineChart'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { mutate, useData, type Investments as Data, type Portfolio } from '@/lib/api'
import { fmtDate, fmtDay } from '@/lib/date'
import { money, num } from '@/lib/format'

function PortfolioView({ portfolio: p }: { portfolio: Portfolio }) {
  // Positions without a known cost have no profit, so the sum covers only the rest.
  const profits = p.positions.flatMap((x) => (x.unrealized_pnl_eur === null ? [] : [x.unrealized_pnl_eur]))
  const foreign = p.currency !== 'EUR'
  return (
    <>
      <Card>
        <CardContent>
          <div className="text-muted-foreground">Hodnota portfólia k {fmtDate(p.date)}</div>
          <div className="text-4xl font-semibold tracking-tight wrap-anywhere">{money(p.total_eur)}</div>
          {foreign && (
            <div className="mt-1 text-muted-foreground">
              {money(p.total, p.currency)}
              {p.rate && `, kurz ECB z ${fmtDate(p.rate.date)}: 1 € = ${num(p.rate.per_eur, 4)} ${p.rate.currency}`}
            </div>
          )}
        </CardContent>
      </Card>
      <Stats
        items={[
          ['Hotovosť', money(p.cash_eur)],
          ['Nerealizovaný zisk', profits.length > 0 ? <Profit cents={profits.reduce((sum, x) => sum + x, 0)} /> : 'neznámy'],
        ]}
      />
      {p.history.length > 0 && (
        <Card>
          <CardHeader><CardTitle>Vývoj hodnoty ({p.currency})</CardTitle></CardHeader>
          <CardContent>
            <LineChart
              label="Hodnota portfólia"
              points={p.history.map((x) => ({ date: x.date, value: x.total }))}
              currency={p.currency}
              formatLabel={fmtDay}
            />
          </CardContent>
        </Card>
      )}
      <Section title="Pozície">
        {p.positions.length === 0 ? <Empty>V portfóliu nie sú žiadne pozície.</Empty> : (
          <Rows>
            {p.positions.map((x) => (
              <Row
                key={`${x.symbol}-${x.isin}-${x.currency}`}
                title={x.symbol}
                detail={`${x.description}, množstvo ${num(x.quantity, 4)}, cena ${num(x.price, 4)} ${x.currency}`}
              >
                <div className="text-right">
                  <Amount cents={x.value_eur} />
                  {x.unrealized_pnl_eur !== null && (
                    <div className="text-muted-foreground">
                      {x.unrealized_pnl_eur < 0 ? 'strata' : 'zisk'} <Profit cents={x.unrealized_pnl_eur} />
                    </div>
                  )}
                </div>
              </Row>
            ))}
          </Rows>
        )}
      </Section>
    </>
  )
}

export function Investments() {
  const investments = useData<Data>('/investments')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function refresh() {
    setBusy(true)
    setError('')
    try {
      await mutate('POST', '/investments/refresh')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const problem = error || investments.data?.error
  return (
    <>
      <Header title="Investície">
        {investments.data?.configured && (
          <Button variant="outline" disabled={busy} onClick={refresh}>{busy ? 'Sťahujem z IBKR…' : 'Aktualizovať'}</Button>
        )}
      </Header>
      {busy && <p role="status" className="text-muted-foreground">IBKR pripravuje výpis, môže to trvať aj vyše minúty.</p>}
      {!busy && problem && <ErrorAlert>{problem}</ErrorAlert>}
      <Load from={investments}>
        {(d) => (
          <>
            {!d.configured && (
              <Empty>
                Prístup do IBKR ešte nie je nastavený. Token a číslo Flex Query sa zapisujú do súboru backend/.env, postup je v README.
              </Empty>
            )}
            {d.configured && !d.portfolio && <Empty>Portfólio sa ešte nestiahlo.</Empty>}
            {d.portfolio && <PortfolioView portfolio={d.portfolio} />}
            {d.updated_at && <p className="text-muted-foreground">Stiahnuté {new Date(d.updated_at).toLocaleString('sk-SK')}.</p>}
          </>
        )}
      </Load>
    </>
  )
}
