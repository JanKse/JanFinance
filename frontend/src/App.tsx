import { useSyncExternalStore } from 'react'
import { ErrorBoundary } from '@/components/app'
import { LoadingBar } from '@/components/LoadingBar'
import { cn } from '@/lib/utils'
import { AccountDetail } from '@/views/AccountDetail'
import { Accounts } from '@/views/Accounts'
import { Cars } from '@/views/Cars'
import { History } from '@/views/History'
import { Investments } from '@/views/Investments'
import { Goals } from '@/views/Goals'
import { Overview } from '@/views/Overview'
import { Projection } from '@/views/Projection'
import { Subscriptions } from '@/views/Subscriptions'
import { Transactions } from '@/views/Transactions'

const VIEWS = [
  ['prehlad', 'Prehľad', Overview],
  ['vyvoj', 'Vývoj', History],
  ['ucty', 'Účty', Accounts],
  ['transakcie', 'Transakcie', Transactions],
  ['investicie', 'Investície', Investments],
  ['platby', 'Opakované platby', Subscriptions],
  ['auto', 'Auto', Cars],
  ['ciele', 'Ciele', Goals],
  ['projekcia', 'Projekcia', Projection],
] as const

const onHash = (listener: () => void) => {
  window.addEventListener('hashchange', listener)
  return () => window.removeEventListener('hashchange', listener)
}

export function App() {
  const hash = useSyncExternalStore(onHash, () => location.hash.slice(1))
  // "ucty/3" opens the detail of account 3 inside the accounts section.
  const [view, detail] = hash.split('/')
  const [active, , View] = VIEWS.find(([id]) => id === view) ?? VIEWS[0]
  return (
    <div className="mx-auto max-w-5xl text-sm md:grid md:grid-cols-[11rem_minmax(0,1fr)]">
      <LoadingBar />
      <nav
        aria-label="Hlavná navigácia"
        className="sticky top-0 z-10 flex gap-1 self-start overflow-x-auto border-b bg-background p-2 md:grid md:border-0 md:px-3 md:py-8"
      >
        {VIEWS.map(([id, label]) => (
          <a
            key={id}
            href={`#${id}`}
            aria-current={id === active ? 'page' : undefined}
            className={cn(
              'rounded-lg px-3 py-2 whitespace-nowrap text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50',
              id === active && 'bg-accent font-medium text-accent-foreground',
            )}
          >
            {label}
          </a>
        ))}
      </nav>
      <main key={hash} className="grid min-w-0 content-start gap-6 px-4 pt-5 pb-12 md:px-6 md:pt-8">
        <ErrorBoundary>{active === 'ucty' && detail ? <AccountDetail id={Number(detail)} /> : <View />}</ErrorBoundary>
      </main>
    </div>
  )
}
