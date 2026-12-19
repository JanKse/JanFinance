const eur = new Intl.NumberFormat('sk-SK', { style: 'currency', currency: 'EUR' })
const eur0 = new Intl.NumberFormat('sk-SK', { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 })

const noNegativeZero = (n: number) => (n === 0 ? 0 : n)
export const money = (cents: number) => eur.format(noNegativeZero(Math.round(cents)) / 100)
export const moneyRound = (cents: number) => eur0.format(noNegativeZero(Math.round(cents / 100)))
export const num = (n: number, digits = 0) => n.toLocaleString('sk-SK', { maximumFractionDigits: digits })
export const percent = (ratio: number) => `${Math.floor(ratio * 100)} %`

export function parseNumber(input: string): number | null {
  let s = input.replace(/[\s€]/g, '').replace('−', '-')
  if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.')
  return /^-?\d+(\.\d+)?$/.test(s) ? Number(s) : null
}

/** "1 234,50", "1.234,50", "12.5" → centy. Neplatný vstup → null. */
export function parseMoney(input: string): number | null {
  const n = parseNumber(input)
  return n === null ? null : Math.round(n * 100)
}

export const moneyInput = (cents: number) => (cents / 100).toFixed(2).replace('.', ',')
