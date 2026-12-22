import { useState } from 'react'
import { AccountOptions, DateInput, Empty, FormDialog, FormField, Header, Load, Pair, ViewLink } from '@/components/app'
import { GoalGrid, GoalProgress } from '@/components/GoalProgress'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { NativeSelect } from '@/components/ui/native-select'
import { mutate, useData, type Account, type Goal } from '@/lib/api'
import { moneyInput } from '@/lib/format'

function GoalForm({ goal, accounts, onClose }: { goal?: Goal; accounts: Account[]; onClose: () => void }) {
  return (
    <FormDialog
      title={goal ? 'Upraviť cieľ' : 'Nový cieľ'}
      onClose={onClose}
      onSave={(v) =>
        mutate(goal ? 'PUT' : 'POST', goal ? `/goals/${goal.id}` : '/goals', {
          name: v.text('name'),
          target: v.money('target', 'Cieľová suma'),
          deadline: v.date('deadline'),
          account_id: v.id('account_id'),
        })
      }
      remove={goal && { path: `/goals/${goal.id}`, warning: 'Cieľ sa zmaže, sporiaci účet ostane.' }}
    >
      <FormField label="Názov"><Input name="name" required defaultValue={goal?.name} autoFocus /></FormField>
      <FormField label="Sporiaci účet" hint="Každý cieľ má vlastný účet, zostatok na ňom je nasporená suma.">
        <NativeSelect className="w-full" name="account_id" defaultValue={goal?.account_id}><AccountOptions accounts={accounts} /></NativeSelect>
      </FormField>
      <Pair>
        <FormField label="Cieľová suma" hint="V mene sporiaceho účtu.">
          <Input name="target" inputMode="decimal" required defaultValue={goal ? moneyInput(goal.target) : ''} />
        </FormField>
        <FormField label="Termín (nepovinné)"><DateInput name="deadline" defaultValue={goal?.deadline ?? ''} /></FormField>
      </Pair>
    </FormDialog>
  )
}

export function Goals() {
  const accounts = useData<Account[]>('/accounts')
  const goals = useData<Goal[]>('/goals')
  const [editing, setEditing] = useState<Goal | 'new' | null>(null)
  const taken = new Set(goals.data?.map((g) => g.account_id))
  const free = accounts.data?.filter((a) => a.kind === 'sporiaci' && !taken.has(a.id)) ?? []
  const current = editing !== null && editing !== 'new' ? editing : undefined
  const choices = current ? (accounts.data ?? []).filter((a) => a.id === current.account_id || free.includes(a)) : free
  return (
    <>
      <Header title="Ciele"><Button disabled={free.length === 0} onClick={() => setEditing('new')}>Pridať cieľ</Button></Header>
      <Load from={accounts}>
        {() => (
          <Load from={goals}>
            {(rows) => (
              <>
                {free.length === 0 && (
                  <p className="text-muted-foreground">Na nový cieľ potrebuješ voľný sporiaci účet. <ViewLink to="ucty">Pridaj ho v účtoch.</ViewLink></p>
                )}
                {rows.length === 0 && free.length > 0 && <Empty>Zatiaľ žiadny cieľ.</Empty>}
                <GoalGrid>{rows.map((g) => <GoalProgress key={g.id} goal={g} onEdit={() => setEditing(g)} />)}</GoalGrid>
              </>
            )}
          </Load>
        )}
      </Load>
      {editing && <GoalForm goal={current} accounts={choices} onClose={() => setEditing(null)} />}
    </>
  )
}
