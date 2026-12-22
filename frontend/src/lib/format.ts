const formats = new Map<string, Intl.NumberFormat>()
function format(currency: string, digits: number) {
  const key = currency + digits
  let f = formats.get(key)
  if (!f) {
    f = new Intl.NumberFormat('sk-SK', {
      style: 'currency',
      currency,
      currencyDisplay: 'narrowSymbol',
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    })
    formats.set(key, f)
  }
  return f
}

const noNegativeZero = (n: number) => (n === 0 ? 0 : n)
export const money = (cents: number, currency: string = 'EUR') =>
  format(currency, 2).format(noNegativeZero(Math.round(cents)) / 100)

/** Labels of a chart axis: cents only when needed, millions shortened to fit beside the chart. */
export function axisMoney(marks: number[], currency: string = 'EUR') {
  const compact = new Intl.NumberFormat('sk-SK', { style: 'currency', currency, currencyDisplay: 'narrowSymbol', notation: 'compact', minimumFractionDigits: 0, maximumFractionDigits: 2 })
  const digits = marks.some((v) => v % 100 !== 0) ? 2 : 0
  const large = marks.some((v) => Math.abs(v) >= 1_000_000_00)
  return (v: number) => (large ? compact : format(currency, digits)).format(noNegativeZero(v) / 100)
}
export const num = (n: number, digits = 0) => n.toLocaleString('sk-SK', { maximumFractionDigits: digits })

/** Shares of two amounts in percent with one decimal place, always 100 together. Null if a share would make no sense. */
export function percentSplit(a: number, b: number): [number, number] | null {
  if (a < 0 || b < 0 || a + b === 0) return null
  const first = Math.round((a / (a + b)) * 1000) / 10
  return [first, Math.round((100 - first) * 10) / 10]
}
export const share = (percent: number) => `${num(percent, 1)}\u00a0%`

export function parseNumber(input: string): number | null {
  const s = input.replace(/\s|€|Kč/g, '').replace('−', '-')
  // "1.234" could mean either 1234 or 1,234, so ask instead of guessing.
  if (/^-?[1-9]\d{0,2}(\.\d{3})+$/.test(s)) return null
  // Dots may group thousands only before a decimal comma, "1,234.50" is not a Slovak number.
  if (/^-?\d{1,3}(\.\d{3})+,\d+$/.test(s)) return Number(s.replace(/\./g, '').replace(',', '.'))
  return /^-?\d+([.,]\d+)?$/.test(s) ? Number(s.replace(',', '.')) : null
}

/** "1 234,50", "1.234,50", "12.5" → cents. Invalid input or a fraction of a cent → null. */
export function parseMoney(input: string): number | null {
  const n = parseNumber(input)
  return n === null || /[.,]\d{3,}\D*$/.test(input) ? null : Math.round(n * 100)
}

export const moneyInput = (cents: number) => (cents / 100).toFixed(2).replace('.', ',')
export const numberInput = (n: number) => String(n).replace('.', ',')
