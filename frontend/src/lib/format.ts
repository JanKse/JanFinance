import type { Currency } from './api'

const formats = new Map<string, Intl.NumberFormat>()
function format(currency: Currency, digits: number) {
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
export const money = (cents: number, currency: Currency = 'EUR') =>
  format(currency, 2).format(noNegativeZero(Math.round(cents)) / 100)
export const moneyRound = (cents: number, currency: Currency = 'EUR') =>
  format(currency, 0).format(noNegativeZero(Math.round(cents / 100)))
export const num = (n: number, digits = 0) => n.toLocaleString('sk-SK', { maximumFractionDigits: digits })

export function parseNumber(input: string): number | null {
  let s = input.replace(/\s|€|Kč/g, '').replace('−', '-')
  // "1.234" could mean either 1234 or 1,234, so ask instead of guessing.
  if (/^-?[1-9]\d{0,2}(\.\d{3})+$/.test(s)) return null
  if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.')
  return /^-?\d+(\.\d+)?$/.test(s) ? Number(s) : null
}

/** "1 234,50", "1.234,50", "12.5" → cents. Invalid input → null. */
export function parseMoney(input: string): number | null {
  const n = parseNumber(input)
  return n === null ? null : Math.round(n * 100)
}

export const moneyInput = (cents: number) => (cents / 100).toFixed(2).replace('.', ',')
export const numberInput = (n: number) => String(n).replace('.', ',')
