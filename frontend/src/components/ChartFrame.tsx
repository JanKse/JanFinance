import type { ReactNode } from 'react'
import { HEIGHT, PAD } from '@/lib/chart'
import { axisMoney } from '@/lib/format'
import { cn } from '@/lib/utils'

export const svgClass =
  'block max-w-full touch-pan-y rounded-md outline-none focus-visible:ring-3 focus-visible:ring-ring/50 [&_text]:fill-muted-foreground [&_text]:text-xs'

export const Grid = ({ marks, y, width, currency }: { marks: number[]; y: (v: number) => number; width: number; currency?: string }) => {
  const label = axisMoney(marks, currency)
  return marks.map((v) => (
    <g key={v}>
      <line className={v === 0 ? 'stroke-muted-foreground/60' : 'stroke-border'} x1={PAD.left} x2={width - PAD.right} y1={y(v)} y2={y(v)} />
      <text x={PAD.left - 8} y={y(v)} dy="0.32em" textAnchor="end">{label(v)}</text>
    </g>
  ))
}

export const MonthLabel = ({ x, children }: { x: number; children: ReactNode }) => (
  <text x={x} y={HEIGHT - 8} textAnchor="middle">{children}</text>
)

const SWATCH = ['bg-chart-1', 'bg-chart-2']

export const Swatch = ({ index }: { index: number }) => <span className={cn('size-3 shrink-0 rounded-sm', SWATCH[index])} aria-hidden />

export const Legend = ({ names }: { names: string[] }) => (
  <ul className="flex flex-wrap gap-4">
    {names.map((name, i) => (
      <li key={name} className="flex items-center gap-1.5"><Swatch index={i} />{name}</li>
    ))}
  </ul>
)

/** Name and value of one series inside a tooltip. */
export const TooltipValue = ({ index, name, value }: { index: number; name: string; value: string }) => (
  <span className="flex items-center gap-1.5">
    <Swatch index={index} />
    {name} <strong className="ml-auto">{value}</strong>
  </span>
)

/** Sits beside the active point and flips sides past the middle. */
export const Tooltip = ({ x, width, children }: { x: number; width: number; children: ReactNode }) => (
  <div
    className="pointer-events-none absolute grid rounded-lg border bg-popover px-2.5 py-1.5 text-popover-foreground shadow-md"
    role="status"
    style={{ top: PAD.top, ...(x > width / 2 ? { right: width - x + 10 } : { left: x + 10 }) }}
  >
    {children}
  </div>
)
