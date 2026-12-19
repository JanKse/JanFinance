import { Grid, Legend, MonthLabel, svgClass, Tooltip, TooltipValue } from '@/components/ChartFrame'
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
  /** Second line drawn over the same dates, both get a name in the legend. */
  compare?: { name: string; values: number[]; mainName: string }
  currency?: string
  /** Axis label of a date, months by default. */
  formatLabel?: (date: string) => string
}

/** One or two series over time. Pointer or arrow keys show exact values, as does the table below the chart. */
export function LineChart({ points, label, compare, currency, formatLabel = fmtMonth }: LineChartProps) {
  const { box, width } = useWidth()
  const { shown, select, handlers } = useActive(points.length)
  const { marks, y } = scaleY([...points.map((p) => p.value), ...(compare?.values ?? [])])
  const inner = width - PAD.left - PAD.right
  const last = points.length - 1
  const x = (i: number) => PAD.left + (inner * i) / Math.max(last, 1)
  const path = (values: number[]) => values.map((v, i) => `${i ? 'L' : 'M'}${x(i)},${y(v)}`).join('')
  const line = path(points.map((p) => p.value))
  const every = labelEvery(points.length, inner)

  return (
    <div className="grid min-w-0 gap-3">
      {compare && <Legend names={[compare.mainName, compare.name]} />}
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
          {compare && <path className="fill-none stroke-chart-2 stroke-2" strokeLinejoin="round" d={path(compare.values)} />}
          {shown !== null && <line className="stroke-muted-foreground" x1={x(shown)} x2={x(shown)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />}
          <circle className="fill-chart-1 stroke-card stroke-2" r={5} cx={x(shown ?? last)} cy={y(points[shown ?? last].value)} />
          {compare && <circle className="fill-chart-2 stroke-card stroke-2" r={5} cx={x(shown ?? last)} cy={y(compare.values[shown ?? last])} />}
        </svg>
        {shown !== null && (
          <Tooltip x={x(shown)} width={width}>
            <span className="text-muted-foreground">{fmtDate(points[shown].date)}</span>
            {compare ? (
              <>
                <TooltipValue index={0} name={compare.mainName} value={money(points[shown].value, currency)} />
                <TooltipValue index={1} name={compare.name} value={money(compare.values[shown], currency)} />
              </>
            ) : (
              <strong>{money(points[shown].value, currency)}</strong>
            )}
          </Tooltip>
        )}
      </div>
    </div>
  )
}
