import { useLoading } from '@/lib/api'

/** Thin bar at the top of the window while any request runs. Quick requests end before it appears. */
export function LoadingBar() {
  if (!useLoading()) return null
  return (
    <div role="progressbar" aria-label="Načítavam údaje" className="loading-bar fixed inset-x-0 top-0 z-50 h-1 overflow-hidden bg-primary/20">
      <div className="h-full w-1/3 bg-primary" />
    </div>
  )
}
