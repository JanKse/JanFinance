const pad = (n: number) => String(n).padStart(2, '0')

/** Today in local time. */
export const today = () => {
  const d = new Date()
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

const parts = (iso: string) => iso.split('-').map(Number) as [number, number, number]
const utc = (iso: string) => {
  const [y, m, d] = parts(iso)
  return Date.UTC(y, m - 1, d)
}

export const daysBetween = (from: string, to: string) => Math.round((utc(to) - utc(from)) / 86_400_000)

/** Share of the time test already held. Whole percent rounded down, so 100 means it has passed. */
export function timeTestPercent(acquired: string, taxFree: string, daysLeft: number) {
  const total = daysBetween(acquired, taxFree)
  if (daysLeft <= 0 || total <= 0) return 100
  return Math.min(Math.max(Math.floor((1 - daysLeft / total) * 100), 0), 99)
}

export const addDays = (iso: string, n: number) => new Date(utc(iso) + n * 86_400_000).toISOString().slice(0, 10)

/** Shifts by months. The day is clamped to the end of a shorter month. */
export function addMonths(iso: string, n: number, day = parts(iso)[2]) {
  const [y, m] = parts(iso)
  const idx = y * 12 + (m - 1) + n
  const year = Math.floor(idx / 12)
  const month = (idx % 12) + 1
  const last = new Date(Date.UTC(year, month, 0)).getUTCDate()
  return `${year}-${pad(month)}-${pad(Math.min(day, last))}`
}

export const monthOf = (iso: string) => iso.slice(0, 7)
export const endOfMonth = (iso: string) => addMonths(iso, 0, 31)

export const fmtDate = (iso: string) => {
  const [y, m, d] = parts(iso)
  // Non-breaking spaces keep the date on one line.
  return `${d}.\u00a0${m}.\u00a0${y}`
}
/** Day and month for dense daily axes. */
export const fmtDay = (iso: string) => {
  const [, m, d] = parts(iso)
  return `${d}.\u00a0${m}.`
}
export const fmtMonth = (iso: string) => {
  const [y, m] = parts(iso)
  return `${m}/${y}`
}
