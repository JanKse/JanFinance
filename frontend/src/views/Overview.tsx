import { useState } from 'react'
import { Amount, Empty, Header, Load, Row, Rows, Section, Stats, ViewLink } from '@/components/app'
import { ConfirmDialog, recordLabel, type Confirming } from '@/components/ConfirmDialog'
import { GoalGrid, GoalProgress } from '@/components/GoalProgress'
import { CashFlowChart, WealthChart } from '@/components/HistoryCharts'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { KIND_LABEL, useData, type HistoryPoint, type Overview as Data } from '@/lib/api'
import { fmtDate, fmtMonth } from '@/lib/date'
import { money, num } from '@/lib/format'

export function Overview() {
  const overview = useData<Data>('/overview')
  const history = useData<HistoryPoint[]>('/history?months=12')
  const [confirming, setConfirming] = useState<Confirming | null>(null)
  return (
    <>
      <Header title="Prehľad" />
      <Load from={overview}>
        {(d) => {
          if (d.accounts.length === 0)
            return <Empty>Zatiaľ tu nie je žiadny účet. Začni tým, že si <ViewLink to="ucty">pridáš prvý účet</ViewLink>.</Empty>
          const account = (id: number) => d.accounts.find((a) => a.id === id)!
          const waiting = d.due_subscriptions.length + d.pending_interest.length
          return (
            <>
              <Card>
                <CardContent>
                  <div className="text-muted-foreground">{d.investments_eur === null ? 'Spolu na účtoch' : 'Účty a investície spolu'}</div>
                  <div className="text-4xl font-semibold tracking-tight wrap-anywhere sm:text-5xl">{money(d.total_eur)}</div>
                  {d.investments_eur !== null && (
                    <div className="mt-1 text-muted-foreground">
                      Z toho <ViewLink to="investicie">investície</ViewLink> {money(d.investments_eur)}
                    </div>
                  )}
                  {d.rate && (
                    <div className="mt-1 text-muted-foreground">
                      Koruny sú prepočítané kurzom ECB z {fmtDate(d.rate.date)}: 1 € = {num(d.rate.czk_per_eur, 3)} Kč
                    </div>
                  )}
                </CardContent>
              </Card>
              <Stats
                items={[
                  ['Príjmy tento mesiac', money(d.month_income_eur)],
                  ['Výdavky tento mesiac', money(d.month_expenses_eur)],
                  ['Z toho auto', money(d.month_car_eur)],
                  ['Opakované výdavky mesačne', money(d.subscriptions_eur)],
                ]}
              />

              {waiting > 0 && (
                <Section title={`Čaká na potvrdenie (${waiting})`}>
                  <Rows>
                    {d.due_subscriptions.map((s) => (
                      <Row key={`s${s.id}`} title={s.name} detail={`${s.type === 'prijem' ? 'očakávané' : 'splatné'} ${fmtDate(s.next_due)}, ${account(s.account_id).name}`}>
                        <Amount cents={s.type === 'prijem' ? s.amount : -s.amount} currency={account(s.account_id).currency} />
                        <Button size="sm" onClick={() => setConfirming({ subscription: s })} aria-label={`${recordLabel(s)} ${s.name}`}>Zapísať</Button>
                      </Row>
                    ))}
                    {d.pending_interest.map((i) => (
                      <Row
                        key={`i${i.account_id}-${i.month}`}
                        title={`Úrok za ${fmtMonth(i.month)}`}
                        detail={`${account(i.account_id).name}, po zdanení`}
                      >
                        <Amount cents={i.net} currency={account(i.account_id).currency} />
                        <Button
                          size="sm"
                          onClick={() => setConfirming({ interest: i })}
                          aria-label={`Pripísať úrok za ${fmtMonth(i.month)}, ${account(i.account_id).name}`}
                        >
                          Pripísať
                        </Button>
                      </Row>
                    ))}
                  </Rows>
                </Section>
              )}

              <Section title="Vývoj za posledný rok">
                <Load from={history}>
                  {(points) =>
                    points.length > 0 && (
                      <>
                        <CashFlowChart points={points} />
                        <WealthChart points={points} />
                        <p><ViewLink to="vyvoj">Podrobný vývoj</ViewLink></p>
                      </>
                    )
                  }
                </Load>
              </Section>

              <Section title="Účty">
                <Rows>
                  {d.accounts.map((a) => (
                    <Row key={a.id} title={<ViewLink to={`ucty/${a.id}`}>{a.name}</ViewLink>} detail={KIND_LABEL[a.kind]}>
                      {a.currency !== 'EUR' && (
                        <span className="whitespace-nowrap text-muted-foreground tabular-nums">{money(a.balance, a.currency)}</span>
                      )}
                      <Amount cents={a.balance_eur} />
                    </Row>
                  ))}
                </Rows>
              </Section>

              {d.goals.length > 0 && (
                <Section title="Ciele">
                  <GoalGrid>{d.goals.map((g) => <GoalProgress key={g.id} goal={g} />)}</GoalGrid>
                </Section>
              )}
              {confirming && (
                <ConfirmDialog
                  item={confirming}
                  account={account('subscription' in confirming ? confirming.subscription.account_id : confirming.interest.account_id)}
                  onClose={() => setConfirming(null)}
                />
              )}
            </>
          )
        }}
      </Load>
    </>
  )
}
