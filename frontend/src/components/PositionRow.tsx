import { ChevronRightIcon, CircleCheckIcon, ClockIcon } from 'lucide-react'
import { Amount, Profit } from '@/components/app'
import type { Lot, Position } from '@/lib/api'
import { fmtDate } from '@/lib/date'
import { num } from '@/lib/format'

const days = (n: number) => `${num(n)} ${n === 1 ? 'deň' : n < 5 ? 'dni' : 'dní'}`

/** Passed or pending one year time test, never told apart by color alone. */
function TimeTest({ passed, children }: { passed: boolean; children: string }) {
  const Icon = passed ? CircleCheckIcon : ClockIcon
  return (
    <div className={passed ? 'text-green-700 dark:text-green-400' : 'text-muted-foreground'}>
      <Icon className="mr-1 inline size-4 align-text-bottom" aria-hidden />
      {children}
    </div>
  )
}

/** Summary over all lots, nothing for options and other positions without the test. */
function PositionTimeTest({ position: x }: { position: Position }) {
  const passed = x.tax_free_quantity
  if (passed === null || passed === undefined) return null
  if (passed >= x.quantity) return <TimeTest passed>Časový test splnený</TimeTest>
  if (passed > 0) return <TimeTest passed>{`Časový test splnený pre ${num(passed, 4)} z ${num(x.quantity, 4)}`}</TimeTest>
  const next = (x.lots ?? []).flatMap((lot) => lot.tax_free_on ?? []).sort()[0]
  return next ? <TimeTest passed={false}>{`Časový test najskôr ${fmtDate(next)}`}</TimeTest> : null
}

function Values({ value, profit }: { value: number; profit: number | null }) {
  return (
    <div className="ml-auto text-right">
      <Amount cents={value} />
      {profit !== null && (
        <div className="text-muted-foreground">
          {profit < 0 ? 'strata' : 'zisk'} <Profit cents={profit} />
        </div>
      )}
    </div>
  )
}

function LotRow({ lot, currency }: { lot: Lot; currency: string }) {
  const action = lot.quantity < 0 ? 'Predané' : 'Kúpené'
  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-1 py-2.5 pr-4 pl-10">
      <div className="min-w-0 flex-1 basis-44">
        <div>{lot.acquired_on ? `${action} ${fmtDate(lot.acquired_on)}` : 'Dátum obchodu neznámy'}</div>
        <div className="text-muted-foreground">
          množstvo {num(lot.quantity, 4)}
          {lot.open_price !== null && `, cena pri obchode ${num(lot.open_price, 4)} ${currency}`}
        </div>
        {lot.tax_free_on !== null && lot.days_left !== null && (
          <TimeTest passed={lot.days_left === 0}>
            {lot.days_left === 0 ? `Časový test splnený od ${fmtDate(lot.tax_free_on)}` : `Časový test o ${days(lot.days_left)}, ${fmtDate(lot.tax_free_on)}`}
          </TimeTest>
        )}
      </div>
      <Values value={lot.value_eur} profit={lot.unrealized_pnl_eur} />
    </li>
  )
}

/** Position that opens to its lots, if the IBKR report has them. */
export function PositionRow({ position: x }: { position: Position }) {
  const lots = x.lots ?? []
  const summary = (
    <>
      <div className="min-w-0 flex-1 basis-44 wrap-anywhere">
        <div className="font-medium">{x.symbol}</div>
        <div className="text-muted-foreground">{x.description}, množstvo {num(x.quantity, 4)}, cena {num(x.price, 4)} {x.currency}</div>
        <PositionTimeTest position={x} />
      </div>
      <Values value={x.value_eur} profit={x.unrealized_pnl_eur} />
    </>
  )
  if (lots.length === 0) return <li className="flex flex-wrap items-center gap-x-4 gap-y-1 py-3 pr-4 pl-10">{summary}</li>
  return (
    <li>
      <details className="group">
        <summary className="flex cursor-pointer list-none items-center gap-2 px-4 py-3 outline-none hover:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset [&::-webkit-details-marker]:hidden">
          <ChevronRightIcon className="size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-90" aria-hidden />
          <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-4 gap-y-1">{summary}</div>
        </summary>
        <ul className="divide-y border-t bg-muted/30">
          {lots.map((lot, i) => <LotRow key={i} lot={lot} currency={x.currency} />)}
        </ul>
      </details>
    </li>
  )
}
