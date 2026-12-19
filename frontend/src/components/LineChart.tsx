import { useEffect, useRef, useState } from 'react'
import { fmtDate, fmtMonth } from '@/lib/date'
import { money, moneyRound } from '@/lib/format'

export interface Point {
  date: string
  value: number
}

const HEIGHT = 260
const PAD = { top: 16, right: 28, bottom: 28, left: 84 }

/** Round axis values covering the data range and zero. */
export function ticks(min: number, max: number, count = 4): number[] {
  const low = Math.min(0, min)
  const high = Math.max(0, max)
  const raw = (high - low || 100) / count
  const power = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= raw)!
  const first = Math.floor(low / step)
  const last = Math.max(Math.ceil(high / step), first + 1)
  return Array.from({ length: last - first + 1 }, (_, i) => (first + i) * step)
}

/** A single series over time. Pointer or arrow keys show exact values, as does the table below the chart. */
export function LineChart({ points, label }: { points: Point[]; label: string }) {
  const box = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(640)
  const [active, setActive] = useState<number | null>(null)
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(entry.contentRect.width, 280)))
    if (box.current) observer.observe(box.current)
    return () => observer.disconnect()
  }, [])

  const values = points.map((p) => p.value)
  const marks = ticks(Math.min(...values), Math.max(...values))
  const [low, high] = [marks[0], marks[marks.length - 1]]
  const inner = width - PAD.left - PAD.right
  const x = (i: number) => PAD.left + (inner * i) / Math.max(points.length - 1, 1)
  const y = (v: number) => PAD.top + ((high - v) / (high - low)) * (HEIGHT - PAD.top - PAD.bottom)
  const line = points.map((p, i) => `${i ? 'L' : 'M'}${x(i)},${y(p.value)}`).join('')
  const every = Math.ceil(points.length / Math.max(Math.floor(inner / 70), 1))
  const shown = active !== null && active < points.length ? active : null
  const last = points.length - 1

  return (
    <div className="relative min-w-0" ref={box}>
      <svg
        className="block max-w-full touch-pan-y rounded-md outline-none focus-visible:ring-3 focus-visible:ring-ring/50 [&_text]:fill-muted-foreground [&_text]:text-xs"
        width={width}
        height={HEIGHT}
        role="img"
        aria-label={`${label}: od ${money(values[0])} do ${money(values[last])}`}
        tabIndex={0}
        onPointerMove={(e) => {
          const left = e.currentTarget.getBoundingClientRect().left
          const i = Math.round(((e.clientX - left - PAD.left) / inner) * last)
          setActive(Math.min(Math.max(i, 0), last))
        }}
        onPointerLeave={() => setActive(null)}
        onBlur={() => setActive(null)}
        onKeyDown={(e) => {
          const move = { ArrowLeft: -1, ArrowRight: 1 }[e.key]
          if (!move) return
          e.preventDefault()
          setActive(Math.min(Math.max((shown ?? (move > 0 ? -1 : last + 1)) + move, 0), last))
        }}
      >
        {marks.map((v) => (
          <g key={v}>
            <line className={v === 0 ? 'stroke-muted-foreground/60' : 'stroke-border'} x1={PAD.left} x2={width - PAD.right} y1={y(v)} y2={y(v)} />
            <text x={PAD.left - 8} y={y(v)} dy="0.32em" textAnchor="end">{moneyRound(v)}</text>
          </g>
        ))}
        {points.map((p, i) =>
          i % every === 0 ? (
            <text key={p.date} x={x(i)} y={HEIGHT - 8} textAnchor="middle">{fmtMonth(p.date)}</text>
          ) : null,
        )}
        <path className="fill-chart-1/10" d={`${line}L${x(last)},${y(0)}L${x(0)},${y(0)}Z`} />
        <path className="fill-none stroke-chart-1 stroke-2" strokeLinejoin="round" d={line} />
        {shown !== null && <line className="stroke-muted-foreground" x1={x(shown)} x2={x(shown)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />}
        <circle className="fill-chart-1 stroke-card stroke-2" r={5} cx={x(shown ?? last)} cy={y(points[shown ?? last].value)} />
      </svg>
      {shown !== null && (
        <div
          className="pointer-events-none absolute grid rounded-lg border bg-popover px-2.5 py-1.5 text-popover-foreground shadow-md"
          role="status"
          style={{ top: PAD.top, ...(x(shown) > width / 2 ? { right: width - x(shown) + 10 } : { left: x(shown) + 10 }) }}
        >
          <strong>{money(points[shown].value)}</strong>
          <span className="text-muted-foreground">{fmtDate(points[shown].date)}</span>
        </div>
      )}
    </div>
  )
}
