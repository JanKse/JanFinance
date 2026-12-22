import { Swatch } from '@/components/ChartFrame'
import { ViewLink } from '@/components/app'
import { money, percentSplit, share } from '@/lib/format'

/** Investments against cash. Cash is everything that is not in the IBKR portfolio. */
export function AssetSplit({ investments, total }: { investments: number; total: number }) {
  const cash = total - investments
  const percents = percentSplit(investments, cash)
  const parts = [
    { name: 'Investície', label: <ViewLink to="investicie">Investície</ViewLink>, cents: investments, color: 'bg-chart-1' },
    { name: 'Hotovosť', label: 'Hotovosť', cents: cash, color: 'bg-chart-2' },
  ]
  return (
    <div className="mt-4 grid gap-3">
      {percents && (
        // The numbers below say the same, so screen readers skip the bar.
        <div className="flex h-3 gap-0.5 overflow-hidden rounded-sm" aria-hidden>
          {parts.map((part, i) => percents[i] > 0 && <div key={part.name} className={part.color} style={{ flexGrow: percents[i], flexBasis: 0 }} />)}
        </div>
      )}
      <ul className="flex flex-wrap gap-x-8 gap-y-2">
        {parts.map((part, i) => (
          <li key={part.name} className="flex flex-wrap items-center gap-x-1.5">
            <Swatch index={i} />
            {part.label}
            {percents && <b className="font-semibold tabular-nums">{share(percents[i])}</b>}
            <span className="text-muted-foreground tabular-nums">{money(part.cents)}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}
