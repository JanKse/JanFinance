import { expect, test } from 'vitest'
import { timeTestPercent } from './date'

test('priebeh časového testu je 100 % až po jeho splnení', () => {
  expect(timeTestPercent('2026-12-19', '2027-12-20', 366)).toBe(0)
  expect(timeTestPercent('2026-06-19', '2027-06-20', 183)).toBe(50)
  expect(timeTestPercent('2025-12-19', '2026-12-20', 1)).toBe(99)
  expect(timeTestPercent('2025-12-18', '2026-12-19', 0)).toBe(100)
})
