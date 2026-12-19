import { CircleCheckIcon, TriangleAlertIcon } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardAction, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import { useData, type Goal, type Plan } from '@/lib/api'
import { fmtDate } from '@/lib/date'
import { money, num } from '@/lib/format'

function Status({ goal: g }: { goal: Goal }) {
  const done = g.remaining === 0
  const Icon = done || g.on_track ? CircleCheckIcon : g.on_track === false ? TriangleAlertIcon : null
  const estimate = g.reached_on ? `Odhad splnenia ${fmtDate(g.reached_on)}` : 'Pri terajšom vklade sa nesplní'
  return (
    <div className={g.on_track === false ? 'text-destructive' : 'text-muted-foreground'}>
      {Icon && <Icon className="mr-1 inline size-4 align-text-bottom" aria-hidden />}
      {done ? 'Splnené' : g.deadline ? `${g.on_track ? 'Stíhaš' : 'Nestíhaš'} termín ${fmtDate(g.deadline)}. ${estimate}.` : `${estimate}.`}
    </div>
  )
}

/** Estimate with the minimum income, shown only when the plan has one. */
function Pessimistic({ goal: g }: { goal: Goal }) {
  const plan = useData<Plan | null>('/plan').data
  if (!plan || plan.minimum_income === null) return null
  return (
    <div className="text-muted-foreground">
      Pri minimálnom príjme {g.pessimistic_reached_on ? `${fmtDate(g.pessimistic_reached_on)}.` : 'sa nesplní.'}
    </div>
  )
}

export function GoalProgress({ goal: g, onEdit }: { goal: Goal; onEdit?: () => void }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="wrap-anywhere">{g.name}</CardTitle>
        {onEdit && (
          <CardAction>
            <Button variant="outline" size="sm" onClick={onEdit} aria-label={`Upraviť cieľ ${g.name}`}>Upraviť</Button>
          </CardAction>
        )}
      </CardHeader>
      <CardContent className="grid gap-2">
        <Progress className="h-2" value={g.percent} aria-valuenow={g.percent} aria-label={g.name} />
        <div><b className="font-semibold">{money(g.saved, g.currency)}</b> z {money(g.target, g.currency)} ({num(g.percent, 1)} %)</div>
        <Status goal={g} />
        {g.remaining > 0 && <Pessimistic goal={g} />}
      </CardContent>
    </Card>
  )
}

export const GoalGrid = ({ children }: { children: React.ReactNode }) => (
  <div className="grid gap-3 sm:grid-cols-2">{children}</div>
)
