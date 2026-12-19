import { expect, test } from 'vitest'
import { money, moneyInput, parseMoney } from './format'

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

test('suma sa po úprave vo formulári nezmení', () => {
  for (const cents of [0, 1, 999, 123450, -50]) expect(parseMoney(moneyInput(cents))).toBe(cents)
})

test('money ukáže menu', () => {
  expect(money(123450)).toMatch(/1\s234,50\s€/)
  expect(money(2500, 'CZK')).toMatch(/25,00\sKč/)
})
