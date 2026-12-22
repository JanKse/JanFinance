import { cloneElement, Component, useId, useState, type ComponentProps, type ReactElement, type ReactNode } from 'react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Field, FieldDescription, FieldLabel, FieldLegend, FieldSet } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { mutate, reload, type Account, type Loaded } from '@/lib/api'
import { money, parseMoney, parseNumber } from '@/lib/format'
import { cn } from '@/lib/utils'

export const ErrorAlert = ({ children }: { children: ReactNode }) => (
  <Alert variant="destructive">
    <AlertDescription>{children}</AlertDescription>
  </Alert>
)

/** Handles loading and errors in one place, children get the loaded data. */
export function Load<T>({ from, children }: { from: Loaded<T>; children: (data: T) => ReactNode }) {
  if (from.data === undefined && !from.error) return <p className="text-muted-foreground">Načítavam…</p>
  // A failed reload keeps the old data, otherwise an open form would disappear.
  return (
    <>
      {from.error && (
        <ErrorAlert>
          {from.error} <button type="button" className="underline underline-offset-4" onClick={reload}>Skúsiť znova</button>
        </ErrorAlert>
      )}
      {from.data !== undefined && children(from.data as T)}
    </>
  )
}

/** An error in one screen must not leave the whole page blank. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError = () => ({ failed: true })
  render() {
    if (!this.state.failed) return this.props.children
    return <ErrorAlert>Obrazovku sa nepodarilo zobraziť. Obnov stránku.</ErrorAlert>
  }
}

/** The limits are the same as in the backend. They catch a year typed as 26. */
export const DateInput = (props: ComponentProps<typeof Input>) => <Input type="date" min="1990-01-01" max="2100-12-31" {...props} />

export const Header = ({ title, children }: { title: string; children?: ReactNode }) => (
  <header className="flex flex-wrap items-center justify-between gap-3">
    <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
    {children}
  </header>
)

export const Section = ({ title, actions, children }: { title: string; actions?: ReactNode; children: ReactNode }) => (
  <section className="grid min-w-0 gap-3">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="text-lg font-medium">{title}</h2>
      {actions && <div className="flex gap-2">{actions}</div>}
    </div>
    {children}
  </section>
)

export const Empty = ({ children }: { children: ReactNode }) => (
  <Card className="items-start px-4 text-muted-foreground [&_p]:leading-relaxed">
    <div>{children}</div>
  </Card>
)

/** Inline link to another screen. */
export const ViewLink = ({ to, children }: { to: string; children: ReactNode }) => (
  <a href={`#${to}`} className="text-primary underline underline-offset-4">{children}</a>
)

export const Amount = ({ cents, currency }: { cents: number; currency?: string }) => (
  <span className={cn('whitespace-nowrap tabular-nums', cents < 0 && 'text-destructive')}>{money(cents, currency)}</span>
)

/** Profit in green with a plus sign, loss in red. */
export const Profit = ({ cents, currency }: { cents: number; currency?: string }) => (
  <span className={cn('whitespace-nowrap', cents > 0 && 'text-green-700 dark:text-green-400')}>{cents > 0 && '+'}<Amount cents={cents} currency={currency} /></span>
)

export const Rows = ({ children }: { children: ReactNode }) => (
  <Card className="py-0">
    <ul className="divide-y">{children}</ul>
  </Card>
)

interface RowProps {
  title: ReactNode
  detail?: ReactNode
  faded?: boolean
  /** Amount and buttons on the right. */
  children?: ReactNode
}

export const Row = ({ title, detail, faded, children }: RowProps) => (
  <li className="flex flex-wrap items-center justify-end gap-x-4 gap-y-2 px-4 py-3">
    <div className={cn('min-w-0 flex-1 basis-44 wrap-anywhere', faded && 'opacity-60')}>
      <div className="font-medium">{title}</div>
      {detail && <div className="text-muted-foreground">{detail}</div>}
    </div>
    {children}
  </li>
)

export const Stats = ({ items }: { items: (readonly [label: string, value: ReactNode])[] }) => (
  <dl className="grid grid-cols-2 gap-3 lg:auto-cols-fr lg:grid-flow-col lg:grid-cols-none">
    {items.map(([label, value]) => (
      <Card key={label} size="sm" className="gap-1 px-3">
        <dt className="text-muted-foreground">{label}</dt>
        <dd className="text-lg font-semibold">{value}</dd>
      </Card>
    ))}
  </dl>
)

interface FormFieldProps {
  label: string
  hint?: ReactNode
  children: ReactElement<{ id?: string; 'aria-describedby'?: string }>
}

export function FormField({ label, hint, children }: FormFieldProps) {
  const id = useId()
  return (
    <Field className="content-start">
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      {cloneElement(children, { id, 'aria-describedby': hint ? `${id}-hint` : undefined })}
      {hint && <FieldDescription id={`${id}-hint`}>{hint}</FieldDescription>}
    </Field>
  )
}

export const Pair = ({ children }: { children: ReactNode }) => (
  <div className="grid items-start gap-4 sm:grid-cols-2">{children}</div>
)

interface ChoiceProps<T extends string> {
  label: string
  options: readonly (readonly [value: T, label: string])[]
  value: T
  onChange: (value: T) => void
  disabled?: boolean
}

export function Choice<T extends string>({ label, options, value, onChange, disabled }: ChoiceProps<T>) {
  return (
    <FieldSet className="gap-0" disabled={disabled}>
      <FieldLegend variant="label">{label}</FieldLegend>
      <ToggleGroup
        type="single"
        variant="outline"
        className="flex-wrap"
        aria-label={label}
        disabled={disabled}
        value={value}
        // Clicking the selected option must not clear it.
        onValueChange={(next) => next && onChange(next as T)}
      >
        {options.map(([option, text]) => (
          <ToggleGroupItem
            key={option}
            value={option}
            className="data-[state=on]:border-primary data-[state=on]:bg-primary data-[state=on]:text-primary-foreground"
          >
            {text}
          </ToggleGroupItem>
        ))}
      </ToggleGroup>
    </FieldSet>
  )
}

export const AccountOptions = ({ accounts }: { accounts: Account[] }) =>
  accounts.map((a) => (
    <option key={a.id} value={a.id}>
      {a.name} ({a.currency})
    </option>
  ))

/** Reads form values and throws user-facing errors. */
export class Values {
  constructor(private form: FormData) {}
  text = (name: string) => String(this.form.get(name) ?? '').trim()
  id = (name: string) => Number(this.form.get(name))
  date = (name: string) => this.text(name) || null
  checked = (name: string) => this.form.has(name)
  money(name: string, label: string, { min = 1 }: { min?: number } = {}) {
    const value = parseMoney(this.text(name))
    if (value === null || value < min) throw new Error(`${label}: zadaj platnú sumu, napríklad 1 234,50.`)
    return value
  }
  number(name: string, label: string): number | null {
    if (!this.text(name)) return null
    const value = parseNumber(this.text(name))
    if (value === null || value < 0) throw new Error(`${label}: zadaj platné číslo, desatinné miesta oddeľ čiarkou.`)
    return value
  }
}

interface FormDialogProps {
  title: string
  submit?: string
  onClose: () => void
  onSave: (values: Values) => Promise<void>
  /** Path that deletes the edited record. */
  remove?: { path: string; warning: string }
  children: ReactNode
}

export function FormDialog({ title, submit = 'Uložiť', onClose, onSave, remove, children }: FormDialogProps) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirming, setConfirming] = useState(false)

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    try {
      await action()
      onClose()
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }

  return (
    <Dialog open onOpenChange={(open) => open || busy || onClose()}>
      {/* A click outside would throw the filled form away. */}
      <DialogContent onInteractOutside={(e) => e.preventDefault()} className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-lg" showCloseButton={false} aria-describedby={undefined}>
        <form
          className="grid gap-5"
          onSubmit={(e) => {
            e.preventDefault()
            const values = new Values(new FormData(e.currentTarget))
            void run(async () => onSave(values))
          }}
        >
          <DialogHeader><DialogTitle>{title}</DialogTitle></DialogHeader>
          {children}
          {error && <ErrorAlert>{error}</ErrorAlert>}
          {confirming && remove ? (
            <>
              <p>{remove.warning}</p>
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setConfirming(false)}>Nechať</Button>
                <Button type="button" variant="destructive" disabled={busy} onClick={() => run(() => mutate('DELETE', remove.path))}>
                  Naozaj zmazať
                </Button>
              </DialogFooter>
            </>
          ) : (
            <DialogFooter>
              {remove && (
                <Button type="button" variant="destructive" className="sm:mr-auto" onClick={() => setConfirming(true)}>Zmazať</Button>
              )}
              <Button type="button" variant="outline" disabled={busy} onClick={onClose}>Zrušiť</Button>
              <Button type="submit" disabled={busy}>{submit}</Button>
            </DialogFooter>
          )}
        </form>
      </DialogContent>
    </Dialog>
  )
}
