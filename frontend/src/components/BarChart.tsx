import { Grid, MonthLabel, svgClass, Tooltip } from '@/components/ChartFrame'
import { HEIGHT, labelEvery, PAD, scaleY, useActive, useWidth } from '@/lib/chart'
import { fmtMonth } from '@/lib/date'
import { money } from '@/lib/format'
import { cn } from '@/lib/utils'

export interface Series {
  name: string
  /** Amounts in cents, one per month, never negative. */
  values: number[]
}

const FILL = ['fill-chart-1', 'fill-chart-2']
const SWATCH = ['bg-chart-1', 'bg-chart-2']
const GAP = 2

/** Monthly amounts side by side, at most two series. */
export function BarChart({ months, series, label, currency }: { months: string[]; series: Series[]; label: string; currency?: string }) {
  const { box, width } = useWidth()
  const { shown, select, handlers } = useActive(months.length)
  const { marks, y } = scaleY(series.flatMap((s) => s.values))
  const slot = (width - PAD.left - PAD.right) / months.length
  const bar = Math.min(24, Math.max(2, (slot * 0.7 - GAP * (series.length - 1)) / series.length))
  const group = bar * series.length + GAP * (series.length - 1)
  const center = (i: number) => PAD.left + slot * (i + 0.5)
  const every = labelEvery(months.length, width - PAD.left - PAD.right)

  return (
    <div className="grid min-w-0 gap-3">
      {series.length > 1 && (
        <ul className="flex flex-wrap gap-4">
          {series.map((s, i) => (
            <li key={s.name} className="flex items-center gap-1.5">
              <span className={cn('size-3 rounded-sm', SWATCH[i])} aria-hidden />
              {s.name}
            </li>
          ))}
        </ul>
      )}
      <div className="relative min-w-0" ref={box}>
        <svg
          className={svgClass}
          width={width}
          height={HEIGHT}
          role="img"
          aria-label={`${label}, ${fmtMonth(months[0])} až ${fmtMonth(months[months.length - 1])}`}
          tabIndex={0}
          onPointerMove={(e) => select(Math.floor((e.clientX - e.currentTarget.getBoundingClientRect().left - PAD.left) / slot))}
          {...handlers}
        >
          {shown !== null && (
            <rect className="fill-muted" x={center(shown) - slot / 2} y={PAD.top} width={slot} height={HEIGHT - PAD.top - PAD.bottom} />
          )}
          <Grid marks={marks} y={y} width={width} currency={currency} />
          {months.map((month, i) => (
            <g key={month}>
              {series.map((s, j) => {
                const top = y(s.values[i])
                const height = y(0) - top
                const r = Math.min(4, bar / 2, height)
                const left = center(i) - group / 2 + j * (bar + GAP)
                return (
                  height > 0 && (
                    <path
                      key={s.name}
                      className={FILL[j]}
                      d={`M${left},${y(0)}V${top + r}Q${left},${top} ${left + r},${top}H${left + bar - r}Q${left + bar},${top} ${left + bar},${top + r}V${y(0)}Z`}
                    />
                  )
                )
              })}
              {i % every === 0 && <MonthLabel x={center(i)}>{fmtMonth(month)}</MonthLabel>}
            </g>
          ))}
        </svg>
        {shown !== null && (
          <Tooltip x={center(shown)} width={width}>
            <span className="text-muted-foreground">{fmtMonth(months[shown])}</span>
            {series.map((s, i) => (
              <span key={s.name} className="flex items-center gap-1.5">
                <span className={cn('size-2 rounded-xs', SWATCH[i])} aria-hidden />
                {s.name} <strong className="ml-auto">{money(s.values[shown], currency)}</strong>
              </span>
            ))}
          </Tooltip>
        )}
      </div>
    </div>
  )
}
