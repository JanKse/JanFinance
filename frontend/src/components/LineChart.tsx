import { Grid, MonthLabel, svgClass, Tooltip } from '@/components/ChartFrame'
import { HEIGHT, labelEvery, PAD, scaleY, useActive, useWidth } from '@/lib/chart'
import { fmtDate, fmtMonth } from '@/lib/date'
import { money } from '@/lib/format'

export interface Point {
  date: string
  value: number
}

interface LineChartProps {
  points: Point[]
  label: string
  currency?: string
  /** Axis label of a date, months by default. */
  formatLabel?: (date: string) => string
}

/** A single series over time. Pointer or arrow keys show exact values, as does the table below the chart. */
export function LineChart({ points, label, currency, formatLabel = fmtMonth }: LineChartProps) {
  const { box, width } = useWidth()
  const { shown, select, handlers } = useActive(points.length)
  const { marks, y } = scaleY(points.map((p) => p.value))
  const inner = width - PAD.left - PAD.right
  const last = points.length - 1
  const x = (i: number) => PAD.left + (inner * i) / Math.max(last, 1)
  const line = points.map((p, i) => `${i ? 'L' : 'M'}${x(i)},${y(p.value)}`).join('')
  const every = labelEvery(points.length, inner)

  return (
    <div className="grid min-w-0 gap-3">
      <div className="relative min-w-0" ref={box}>
        <svg
          className={svgClass}
          width={width}
          height={HEIGHT}
          role="img"
          aria-label={`${label}: od ${money(points[0].value, currency)} do ${money(points[last].value, currency)}`}
          tabIndex={0}
          onPointerMove={(e) => select(Math.round(((e.clientX - e.currentTarget.getBoundingClientRect().left - PAD.left) / inner) * last))}
          {...handlers}
        >
          <Grid marks={marks} y={y} width={width} currency={currency} />
          {points.map((p, i) => i % every === 0 && <MonthLabel key={p.date} x={x(i)}>{formatLabel(p.date)}</MonthLabel>)}
          <path className="fill-chart-1/10" d={`${line}L${x(last)},${y(0)}L${x(0)},${y(0)}Z`} />
          <path className="fill-none stroke-chart-1 stroke-2" strokeLinejoin="round" d={line} />
          {shown !== null && <line className="stroke-muted-foreground" x1={x(shown)} x2={x(shown)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />}
          <circle className="fill-chart-1 stroke-card stroke-2" r={5} cx={x(shown ?? last)} cy={y(points[shown ?? last].value)} />
        </svg>
        {shown !== null && (
          <Tooltip x={x(shown)} width={width}>
            <span className="text-muted-foreground">{fmtDate(points[shown].date)}</span>
            <strong>{money(points[shown].value, currency)}</strong>
          </Tooltip>
        )}
      </div>
    </div>
  )
}
