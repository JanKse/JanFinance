import { expect, test } from 'vitest'
import { ticks } from './chart'

test('os je okrúhla, obsahuje nulu a pokryje údaje', () => {
  expect(ticks(110000, 208000)).toEqual([0, 100000, 200000, 300000])
  expect(ticks(0, 0).length).toBeGreaterThan(1)
  expect(ticks(0, 2)).toEqual([0, 1, 2])
  const negative = ticks(-4500, 12000)
  expect(negative).toContain(0)
  expect(negative[0]).toBeLessThanOrEqual(-4500)
  expect(negative[negative.length - 1]).toBeGreaterThanOrEqual(12000)
})
