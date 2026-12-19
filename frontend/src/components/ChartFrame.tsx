import type { ReactNode } from 'react'
import { HEIGHT, PAD } from '@/lib/chart'
import { moneyRound } from '@/lib/format'

export const svgClass =
  'block max-w-full touch-pan-y rounded-md outline-none focus-visible:ring-3 focus-visible:ring-ring/50 [&_text]:fill-muted-foreground [&_text]:text-xs'

export const Grid = ({ marks, y, width, currency }: { marks: number[]; y: (v: number) => number; width: number; currency?: string }) =>
  marks.map((v) => (
    <g key={v}>
      <line className={v === 0 ? 'stroke-muted-foreground/60' : 'stroke-border'} x1={PAD.left} x2={width - PAD.right} y1={y(v)} y2={y(v)} />
      <text x={PAD.left - 8} y={y(v)} dy="0.32em" textAnchor="end">{moneyRound(v, currency)}</text>
    </g>
  ))

export const MonthLabel = ({ x, children }: { x: number; children: ReactNode }) => (
  <text x={x} y={HEIGHT - 8} textAnchor="middle">{children}</text>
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
