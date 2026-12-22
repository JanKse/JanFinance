import { useEffect, useRef, useState } from 'react'

export const HEIGHT = 260
export const PAD = { top: 16, right: 28, bottom: 28, left: 84 }

/** Round axis values covering the data range and zero. */
export function ticks(min: number, max: number, count = 4): number[] {
  const low = Math.min(0, min)
  const high = Math.max(0, max)
  // Amounts are whole cents.
  const raw = Math.max((high - low || 100) / count, 1)
  const power = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= raw)!
  const first = Math.floor(low / step)
  const last = Math.max(Math.ceil(high / step), first + 1)
  return Array.from({ length: last - first + 1 }, (_, i) => (first + i) * step)
}

/** Vertical scale for the given values. */
export function scaleY(values: number[]) {
  const marks = ticks(Math.min(...values), Math.max(...values))
  const [low, high] = [marks[0], marks[marks.length - 1]]
  const y = (v: number) => PAD.top + ((high - v) / (high - low)) * (HEIGHT - PAD.top - PAD.bottom)
  return { marks, y }
}

/** Show every n-th month label so they never overlap. */
export const labelEvery = (count: number, inner: number) => Math.ceil(count / Math.max(Math.floor(inner / 70), 1))

export function useWidth() {
  const box = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(640)
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(entry.contentRect.width, 280)))
    if (box.current) observer.observe(box.current)
    return () => observer.disconnect()
  }, [])
  return { box, width }
}

/** Selected index moved by pointer or arrow keys. */
export function useActive(count: number) {
  const [active, setActive] = useState<number | null>(null)
  const select = (i: number) => setActive(Math.min(Math.max(i, 0), count - 1))
  const shown = active !== null && active < count ? active : null
  return {
    shown,
    select,
    handlers: {
      onPointerLeave: () => setActive(null),
      onBlur: () => setActive(null),
      onKeyDown: (e: React.KeyboardEvent) => {
        const move = { ArrowLeft: -1, ArrowRight: 1 }[e.key]
        if (!move) return
        e.preventDefault()
        select((shown ?? (move > 0 ? -1 : count)) + move)
      },
    },
  }
}
