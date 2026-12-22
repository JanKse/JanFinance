import { expect, test } from 'vitest'
import { axisMoney, money, moneyInput, parseMoney, parseNumber, percentSplit, share } from './format'

test('parseMoney rozumie slovenskému aj bodkovému zápisu', () => {
  expect(parseMoney('1 234,50')).toBe(123450)
  expect(parseMoney('1.234,50 €')).toBe(123450)
  expect(parseMoney('12.5')).toBe(1250)
  expect(parseMoney('250 Kč')).toBe(25000)
  expect(parseMoney('-3')).toBe(-300)
  expect(parseMoney('abc')).toBeNull()
  expect(parseMoney('')).toBeNull()
  expect(parseMoney('1.234')).toBeNull()
  expect(parseMoney('1.234.567,5')).toBe(123456750)
})

test('nejasný alebo príliš presný zápis sa odmietne, nie uloží inak', () => {
  for (const input of ['1,234.50', '12,500.00', '1,234,567', '12.34,5', '1.23.4', '4,999', '1234.567', '1.234,567 €', '1,234 Kč'])
    expect(parseMoney(input), input).toBeNull()
  expect(parseMoney('0,5')).toBe(50)
  expect(parseMoney('1 234.50')).toBe(123450)
  // Litres may have more decimal places than money.
  expect(parseNumber('45,123')).toBe(45.123)
  expect(parseNumber('1,234.50')).toBeNull()
})

test('suma sa po úprave vo formulári nezmení', () => {
  for (const cents of [0, 1, 999, 123450, -50]) expect(parseMoney(moneyInput(cents))).toBe(cents)
})

test('money ukáže menu', () => {
  expect(money(123450)).toMatch(/1\s234,50\s€/)
  expect(money(2500, 'CZK')).toMatch(/25,00\sKč/)
})

test('popisky osi sa neopakujú a veľké sumy sú skrátené', () => {
  expect([0, 50, 100].map(axisMoney([0, 50, 100])).map((s) => s.replace(/\s/g, ' '))).toEqual(['0,00 €', '0,50 €', '1,00 €'])
  expect(axisMoney([0, 10000])(10000)).toMatch(/^100\s€$/)
  expect(axisMoney([0, 2_000_000_000])(2_000_000_000)).toMatch(/^20\smil\.\s€$/)
})

test('rozdelenie dá spolu vždy 100 %', () => {
  expect(percentSplit(1000_00, 100_00)).toEqual([90.9, 9.1])
  expect(percentSplit(1, 2)).toEqual([33.3, 66.7])
  expect(percentSplit(0, 500)).toEqual([0, 100])
  expect(percentSplit(500, 0)).toEqual([100, 0])
  expect(share(90.9)).toBe('90,9\u00a0%')
})

test('pri zápornej alebo nulovej sume sa podiel neukáže', () => {
  expect(percentSplit(100, -20)).toBeNull()
  expect(percentSplit(-20, 100)).toBeNull()
  expect(percentSplit(0, 0)).toBeNull()
})
