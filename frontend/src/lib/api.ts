// Types mirror the backend. Amounts are integers in cents, dates are 'YYYY-MM-DD'.
import { useEffect, useState, useSyncExternalStore } from 'react'

export type Currency = 'EUR' | 'CZK'
export type AccountKind = 'bezny' | 'hotovost' | 'sporiaci'
export type TransactionType = 'prijem' | 'vydavok' | 'prevod'
export type CarCostKind = 'tankovanie' | 'servis' | 'stk' | 'pzp'

export interface Account {
  id: number
  name: string
  kind: AccountKind
  currency: Currency
  opening: number
  opened_on: string
  rate: number
  tax_rate: number
  monthly_deposit: number
  balance: number
}

export interface Transaction {
  id: number
  date: string
  type: TransactionType
  amount: number
  account_id: number
  to_account_id: number | null
  to_amount: number | null
  category: string
  note: string
}

/** A monthly recurring payment or income. */
export interface Subscription {
  id: number
  type: 'vydavok' | 'prijem'
  name: string
  amount: number
  next_due: string
  due_day: number
  account_id: number
  category: string
  active: boolean
}

export interface Car {
  id: number
  name: string
}

export interface CarCost {
  transaction_id: number
  date: string
  amount: number
  account_id: number
  kind: CarCostKind
  litres: number | null
  odometer: number | null
  note: string
}

export interface Goal {
  id: number
  name: string
  target: number
  deadline: string | null
  account_id: number
  currency: Currency
  saved: number
  remaining: number
  percent: number
  reached_on: string | null
  on_track: boolean | null
  /** Null without a minimum income in the plan, or when it takes over 50 years. */
  pessimistic_reached_on: string | null
}

export interface Rate {
  date: string
  czk_per_eur: number
}

export interface PendingInterest {
  account_id: number
  month: string
  gross: number
  tax: number
  net: number
}

export interface Overview {
  /** Accounts and investments. */
  total_eur: number
  /** Null until IBKR data is downloaded. */
  investments_eur: number | null
  rate: Rate | null
  accounts: (Account & { balance_eur: number })[]
  month_income_eur: number
  month_expenses_eur: number
  month_car_eur: number
  subscriptions_eur: number
  due_subscriptions: Subscription[]
  pending_interest: PendingInterest[]
  goals: Goal[]
}

export type IncomeMethod = 'priemer' | 'median'

export interface Plan {
  main_account_id: number
  /** Only a fallback until a finished month has recorded income. */
  monthly_income: number
  monthly_expenses: number
  income_method: IncomeMethod
  income_months: number
  /** Turns on the pessimistic scenario. */
  minimum_income: number | null
  income: {
    /** Monthly income the projection uses. */
    amount: number
    average: number | null
    median: number | null
    months: { month: string; amount: number }[]
  }
}

export interface ProjectionPoint {
  date: string
  total_eur: number
  /** Null without a minimum income in the plan. */
  pessimistic_total_eur: number | null
  /** Today's value in every month, included in both totals. Null without IBKR data. */
  investments_eur: number | null
  /** Average scenario only. */
  balances: Record<string, number>
}

export interface HistoryPoint {
  month: string
  /** Month end, or today for the current month. */
  date: string
  total_eur: number
  /** Account currency, accounts opened later are left out. */
  balances: Record<string, number>
  investments_eur: number | null
  income_eur: number
  expenses_eur: number
  car_eur: number
}

/** One purchase inside a position. */
export interface Lot {
  acquired_on: string | null
  quantity: number
  /** In whole currency units. */
  open_price: number | null
  value_eur: number
  unrealized_pnl_eur: number | null
  /** First day a sale passes the one year time test, null when the test does not apply. */
  tax_free_on: string | null
  /** 0 when the test has passed. */
  days_left: number | null
}

export interface Position {
  symbol: string
  description: string
  /** IBKR asset class, e.g. STK or OPT. */
  category: string
  isin: string | null
  currency: string
  quantity: number
  /** In whole currency units, unlike the other amounts. */
  price: number
  value_eur: number
  unrealized_pnl_eur: number | null
  /** Quantity past the time test, null for options and without lots. Missing in older backends. */
  tax_free_quantity?: number | null
  /** Oldest first, empty when the IBKR report has no Lot level. Missing in older backends. */
  lots?: Lot[]
}

/** Result without the effect of deposits. Totals are in the base currency. */
export interface Performance {
  /** Start of the period, at most a year ago. */
  since: string
  deposited: number
  withdrawn: number
  gain: number
  /** Return of the user's money, deposits count from their day. For the whole period, not annual. */
  return_percent: number | null
  /** Ignores deposits, comparable with an index. For the whole period. Missing in older backends. */
  time_weighted_percent?: number | null
  /** Oldest first, withdrawals are negative. */
  deposits: { date: string; currency: string; amount: number; amount_base: number }[]
}

export interface Portfolio {
  date: string
  /** Base currency of the IBKR account. */
  currency: string
  total: number
  total_eur: number
  cash_eur: number
  rate: { date: string; currency: string; per_eur: number } | null
  positions: Position[]
  /** Daily totals in the base currency, oldest first. */
  history: { date: string; total: number }[]
  /** Null when the IBKR report has no Cash Transactions section. */
  performance: Performance | null
}

export interface Investments {
  configured: boolean
  updated_at: string | null
  error: string | null
  portfolio: Portfolio | null
}

export interface InterestMonth {
  month: string
  /** The planned deposit, or the part the income can cover. */
  deposit: number
  gross: number
  tax: number
  net: number
  /** Expected balance at the end of the month. */
  balance: number
}

export const KIND_LABEL: Record<AccountKind, string> = {
  bezny: 'Bežný účet',
  hotovost: 'Hotovosť',
  sporiaci: 'Sporiaci účet',
}
export const TYPE_LABEL: Record<TransactionType, string> = {
  vydavok: 'Výdavok',
  prijem: 'Príjem',
  prevod: 'Prevod',
}
export const CAR_COST_LABEL: Record<CarCostKind, string> = {
  tankovanie: 'Tankovanie',
  servis: 'Servis',
  stk: 'STK',
  pzp: 'PZP',
}
export const CATEGORIES = [
  'Bývanie', 'Internet a telefón', 'Energie', 'Predplatné', 'Poistenie', 'Potraviny', 'Doprava', 'Zdravie', 'Zábava', 'Oblečenie', 'Reštaurácie',
  'Výplata', 'Dar', 'Ostatné',
]

function message(status: number, detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    // Our own Slovak errors carry a Pydantic prefix, the built-in ones are in English.
    const own = detail.map((d) => String(d.msg)).filter((m) => m.startsWith('Value error, '))
    return own.length ? own.map((m) => m.slice(13)).join(' ') : 'Skontroluj vyplnené údaje.'
  }
  return status >= 500 ? 'Server zlyhal alebo nebeží. Podrobnosti sú v logoch backendu.' : 'Požiadavka zlyhala.'
}

// Running requests, shown by the loading bar.
let running = 0
const loadingListeners = new Set<() => void>()
const subscribeLoading = (listener: () => void) => {
  loadingListeners.add(listener)
  return () => void loadingListeners.delete(listener)
}
function addRunning(change: 1 | -1) {
  running += change
  loadingListeners.forEach((listener) => listener())
}

export const useLoading = () => useSyncExternalStore(subscribeLoading, () => running > 0)

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  addRunning(1)
  try {
    return await send<T>(method, path, body)
  } finally {
    addRunning(-1)
  }
}

async function send<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? undefined : { 'content-type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new Error('Server neodpovedá. Beží backend?')
  }
  const data = response.status === 204 ? null : await response.json().catch(() => null)
  if (!response.ok) throw new Error(message(response.status, data?.detail))
  return data as T
}

// Every change reloads all data currently on screen.
let version = 0
const listeners = new Set<() => void>()
const subscribe = (listener: () => void) => {
  listeners.add(listener)
  return () => void listeners.delete(listener)
}

export async function mutate(method: 'POST' | 'PUT' | 'DELETE', path: string, body?: unknown) {
  await request(method, path, body)
  reload()
}

export function reload() {
  version++
  listeners.forEach((listener) => listener())
}

export interface Loaded<T> {
  data?: T
  /** With data when only the reload has failed. */
  error?: string
}

/** While reloading, the previous data for the same path stays on screen. */
export function useData<T>(path: string): Loaded<T> {
  const current = useSyncExternalStore(subscribe, () => version)
  const [state, setState] = useState<Loaded<T> & { path: string }>({ path })
  useEffect(() => {
    let live = true
    request<T>('GET', path).then(
      (data) => live && setState({ path, data }),
      (error: Error) => live && setState((old) => ({ path, data: old.path === path ? old.data : undefined, error: error.message })),
    )
    return () => void (live = false)
  }, [path, current])
  return state.path === path ? state : {}
}

/** Most rows the backend returns at once. */
const MAX_PAGE = 1000

/** The newest transactions, more on request. Loaded rows stay on screen meanwhile. */
export function useTransactions(size: number, accountId?: number) {
  const current = useSyncExternalStore(subscribe, () => version)
  const filter = accountId === undefined ? '' : `&account_id=${accountId}`
  const [wanted, setWanted] = useState({ filter, count: size })
  const count = wanted.filter === filter ? wanted.count : size
  const [state, setState] = useState<Loaded<Transaction[]> & { filter: string }>({ filter })
  useEffect(() => {
    let live = true
    async function load() {
      const rows: Transaction[] = []
      while (rows.length < count) {
        const limit = Math.min(count - rows.length, MAX_PAGE)
        const page = await request<Transaction[]>('GET', `/transactions?limit=${limit}&offset=${rows.length}${filter}`)
        rows.push(...page)
        if (page.length < limit) break
      }
      return rows
    }
    load().then(
      (data) => live && setState({ filter, data }),
      (error: Error) => live && setState((old) => ({ filter, data: old.filter === filter ? old.data : undefined, error: error.message })),
    )
    return () => void (live = false)
  }, [filter, count, current])
  const transactions: Loaded<Transaction[]> = state.filter === filter ? state : {}
  return {
    transactions,
    hasMore: transactions.data !== undefined && transactions.data.length >= count,
    loadMore: () => setWanted({ filter, count: count + size }),
  }
}
