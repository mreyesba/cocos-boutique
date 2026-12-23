import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Check, CheckCircle2, Copy, PackageCheck, Pencil, RotateCcw, Trash2, XCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { NativeSelect } from '@/components/ui/native-select'
import { api } from '../api.ts'
import { backTarget, useBackState } from '../backLink.ts'
import { cn } from '@/lib/utils'
import { STATUS_LABEL } from '../components/orderStatus.ts'
import { OrderForm } from './OrderFormPage.tsx'
import Field from '../components/Field.tsx'
import StatusBadge from '../components/StatusBadge.tsx'
import { ErrorMessage, LoadingRows } from '../components/states.tsx'
import { dueLabel, formatDateTime, formatDay, formatFolio, formatMoney, formatWholeMoney } from '../format.ts'
import { PAYMENT_METHOD_LABEL, type Order, type OrderStatus, type PaymentMethod } from '../types.ts'
import { useResource } from '../useResource.ts'

function Money({ label, value, strong }: { label: string; value: number; strong?: boolean }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">{label}</span>
      <span className={strong ? 'font-heading text-2xl font-semibold tabular-nums' : 'text-lg tabular-nums'}>{formatMoney(value)}</span>
    </div>
  )
}

/** The next step(s) from each status. */
const NEXT: Record<OrderStatus, { to: OrderStatus; label: string; icon: typeof CheckCircle2; primary?: boolean }[]> = {
  pending: [{ to: 'ready', label: 'Marcar como listo', icon: CheckCircle2, primary: true }],
  ready: [
    { to: 'delivered', label: 'Marcar como entregado', icon: PackageCheck, primary: true },
    { to: 'pending', label: 'Volver a en proceso', icon: RotateCcw },
  ],
  delivered: [{ to: 'ready', label: 'Deshacer entrega', icon: RotateCcw }],
  cancelled: [{ to: 'pending', label: 'Reactivar', icon: RotateCcw }],
}

/** The folio, with a button to copy it (to paste into a message to the customer). */
function Folio({ folio }: { folio: string }) {
  const [copied, setCopied] = useState(false)
  const text = formatFolio(folio)
  const copy = () => navigator.clipboard?.writeText(text).then(() => {
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  })
  return (
    <span className="inline-flex items-center gap-1">
      Folio <span className="font-mono font-medium text-foreground select-all">{text}</span>
      <button type="button" onClick={copy} aria-label={copied ? 'Folio copiado' : `Copiar folio ${text}`}
        className="inline-flex size-8 items-center justify-center rounded-md hover:bg-muted">
        {copied ? <Check aria-hidden="true" className="size-3.5" /> : <Copy aria-hidden="true" className="size-3.5" />}
      </button>
    </span>
  )
}

const STEPS: OrderStatus[] = ['pending', 'ready', 'delivered']

/** En proceso → Listo → Entregado, with the current step marked. */
function Progress({ status }: { status: OrderStatus }) {
  const current = STEPS.indexOf(status)
  return (
    <ol aria-label="Avance del pedido" className="grid grid-cols-3 gap-2">
      {STEPS.map((step, i) => (
        <li key={step} aria-current={i === current ? 'step' : undefined} className="flex flex-col gap-1.5">
          <span aria-hidden="true" className={cn('h-1.5 rounded-full', i <= current ? 'bg-series-a' : 'bg-muted')} />
          <span className={cn('text-sm', i === current ? 'font-semibold' : i < current ? '' : 'text-muted-foreground')}>
            {STATUS_LABEL[step]}
          </span>
        </li>
      ))}
    </ol>
  )
}

export default function OrderDetailPage() {
  const { orderId } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const back = backTarget(location, { to: '/', label: 'Volver a pedidos' })
  const linkState = useBackState()
  const { resource, replace } = useResource<Order>(`/api/orders/${orderId}`)
  const customerId = resource.status === 'ready' ? resource.data.customer_id : null
  const { resource: customerOpen } = useResource<Order[]>(
    customerId === null ? null : `/api/orders?customer_id=${customerId}&status=pending&status=ready`,
  )
  const [editing, setEditing] = useState(false)
  const [amount, setAmount] = useState('')
  const [note, setNote] = useState('')
  const [method, setMethod] = useState<PaymentMethod>('cash')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (resource.status === 'loading') return <LoadingRows rows={3} />
  if (resource.status === 'error') return <ErrorMessage message={resource.message} />
  const order = resource.data
  const open = order.status === 'pending' || order.status === 'ready'

  // Every write returns the updated order: show it, no refetch
  const run = async (write: () => Promise<Order | void>) => {
    setBusy(true)
    setError(null)
    try {
      const updated = await write()
      if (updated) replace(updated)
      return true
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
      return false
    } finally {
      setBusy(false)
    }
  }

  const setStatus = (status: OrderStatus) =>
    run(() => api<Order>(`/api/orders/${order.id}`, { method: 'PATCH', body: { status } }))

  const addPayment = async (event: FormEvent) => {
    event.preventDefault()
    const ok = await run(() => api<Order>(`/api/orders/${order.id}/payments`, { method: 'POST', body: { amount, method, note } }))
    if (ok) { setAmount(''); setNote('') }
  }

  const removePayment = (paymentId: number) => {
    if (!window.confirm('¿Borrar este pago? Úsalo solo para corregir un error.')) return
    run(() => api<Order>(`/api/orders/${order.id}/payments/${paymentId}`, { method: 'DELETE' }))
  }

  const removeOrder = async () => {
    if (!window.confirm('¿Borrar este pedido y sus pagos? Si solo ya no va, mejor cancélalo para conservar el historial.')) return
    if (await run(() => api(`/api/orders/${order.id}`, { method: 'DELETE' }))) navigate(back.to, { replace: true })
  }

  return (
    <>
      <Link to={back.to} className="-mt-2 mb-2 inline-flex min-h-11 items-center gap-1.5 text-sm font-medium text-primary hover:underline">
        <ArrowLeft aria-hidden="true" className="size-4" />{back.label}
      </Link>
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-semibold md:text-3xl">{order.item_name}</h1>
            <StatusBadge order={order} />
          </div>
          <p className="flex flex-wrap items-center gap-x-1.5 text-sm text-muted-foreground">
            <span>Para <Link to={`/customers/${order.customer_id}`} state={linkState} className="font-medium text-primary hover:underline">{order.customer_name}</Link></span>
            <span aria-hidden="true">·</span>
            <Folio folio={order.folio} />
          </p>
        </div>
        {!editing && (
          <Button variant="outline" onClick={() => { setEditing(true); setError(null) }}>
            <Pencil aria-hidden="true" />Editar pedido
          </Button>
        )}
      </div>

      {error && <div className="mb-4"><ErrorMessage message={error} /></div>}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="flex min-w-0 flex-col gap-4 lg:col-span-2">
          {editing ? (
            <OrderForm
              order={order}
              onDone={(saved) => { replace(saved); setEditing(false) }}
              onCancel={() => setEditing(false)}
            />
          ) : (
          <section aria-labelledby="estado-h" className="flex flex-col gap-4 rounded-xl border bg-card p-5">
            <h2 id="estado-h" className="text-lg font-semibold">Estado</h2>
            {order.status === 'cancelled'
              ? <p className="text-sm text-muted-foreground">Este pedido está cancelado.</p>
              : <Progress status={order.status} />}
            <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
              <span>
                Entrega: <strong>{formatDay(order.due_date)}</strong>
                {open && <span className="text-muted-foreground"> ({dueLabel(order.due_date).toLowerCase()})</span>}
              </span>
              <span className="text-muted-foreground">Pedido el {formatDay(order.order_date)}</span>
              {order.delivered_at && <span className="text-success-soft-foreground">Entregado el {formatDateTime(order.delivered_at)}</span>}
            </div>
            <div className="flex flex-wrap gap-2">
              {NEXT[order.status].map(({ to, label, icon: Icon, primary }) => (
                <Button key={to} variant={primary ? 'default' : 'outline'} disabled={busy} onClick={() => setStatus(to)}>
                  <Icon aria-hidden="true" />{label}
                </Button>
              ))}
              {open && (
                <Button variant="ghost" className="text-destructive hover:bg-destructive/10 hover:text-destructive" disabled={busy} onClick={() => setStatus('cancelled')}>
                  <XCircle aria-hidden="true" />Cancelar pedido
                </Button>
              )}
            </div>
            {(order.item_description || order.notes) && (
              <dl className="grid gap-3 border-t pt-4 text-sm sm:grid-cols-2">
                {order.item_description && (
                  <div><dt className="font-medium">Descripción</dt><dd className="whitespace-pre-line text-muted-foreground">{order.item_description}</dd></div>
                )}
                {order.notes && (
                  <div><dt className="font-medium">Notas</dt><dd className="whitespace-pre-line text-muted-foreground">{order.notes}</dd></div>
                )}
              </dl>
            )}
          </section>
          )}

          <section className="flex flex-col gap-3 rounded-xl border bg-card p-5">
            <h2 className="text-lg font-semibold">Pagos</h2>
            {order.balance <= 0 && order.paid > 0 && <p className="text-sm text-success-soft-foreground">Pagado por completo.</p>}
            {order.payments.length === 0 ? (
              <p className="text-sm text-muted-foreground">Aún no hay pagos.</p>
            ) : (
              <ul className="flex flex-col divide-y divide-border">
                {order.payments.map((p) => (
                  <li key={p.id} className="flex items-center gap-3 py-2">
                    <span className="font-medium tabular-nums">{formatMoney(p.amount)}</span>
                    <span className="min-w-0 flex-1 truncate text-sm text-muted-foreground">
                      {PAYMENT_METHOD_LABEL[p.method]} · {formatDateTime(p.paid_at)}{p.note && ` · ${p.note}`}
                    </span>
                    <Button variant="ghost" size="icon" aria-label={`Borrar pago de ${formatMoney(p.amount)}`} disabled={busy} onClick={() => removePayment(p.id)}>
                      <Trash2 aria-hidden="true" />
                    </Button>
                  </li>
                ))}
              </ul>
            )}
            {order.balance > 0 && order.status !== 'cancelled' && (
              <form onSubmit={addPayment} className="flex flex-col gap-3 border-t pt-4">
                <h3 className="text-sm font-semibold">Registrar un pago</h3>
                <div className="grid gap-3 sm:grid-cols-[10rem_11rem_1fr]">
                <div>
                  <Field label="Monto">
                    <Input type="number" inputMode="decimal" min="0.01" step="0.01" max={order.balance} required
                      value={amount} onChange={(e) => setAmount(e.target.value)} />
                  </Field>
                </div>
                <div>
                  <Field label="Forma de pago">
                    <NativeSelect className="w-full" value={method} onChange={(e) => setMethod(e.target.value as PaymentMethod)}>
                      {Object.entries(PAYMENT_METHOD_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                    </NativeSelect>
                  </Field>
                </div>
                <div>
                  <Field label="Nota" optional>
                    <Input placeholder="Referencia, quién pagó…" value={note} onChange={(e) => setNote(e.target.value)} />
                  </Field>
                </div>
                </div>
                <div className="flex flex-wrap gap-2">
                <Button type="submit" disabled={busy}>Registrar pago</Button>
                <Button type="button" variant="outline" disabled={busy} onClick={() => setAmount(String(order.balance))}>
                  Liquidar {formatMoney(order.balance)}
                </Button>
                </div>
              </form>
            )}
          </section>
        </div>

        {/* Phones: the balance first, it's what the owner looks for */}
        <aside className="order-first flex flex-col gap-4 lg:order-none">
          <section className="flex flex-col gap-4 rounded-xl border bg-card p-5">
            <Money label="Saldo" value={order.balance} strong />
            <div className="grid grid-cols-2 gap-3 border-t pt-4">
              <Money label="Total" value={order.total} />
              <Money label="Pagado" value={order.paid} />
            </div>
          </section>
          {customerOpen.status === 'ready' && customerOpen.data.some((o) => o.id !== order.id) && (
            <section aria-labelledby="otros-h" className="flex flex-col gap-2 rounded-xl border bg-card p-5 text-sm">
              <h2 id="otros-h" className="font-semibold">Otros pedidos abiertos de {order.customer_name.split(' ')[0]}</h2>
              <ul className="flex flex-col gap-1.5">
                {customerOpen.data.filter((o) => o.id !== order.id).map((o) => (
                  <li key={o.id}>
                    <Link to={`/orders/${o.id}`} state={{ back }} className="text-primary hover:underline">
                      {o.item_name} · {o.status === 'ready' ? 'Listo' : formatDay(o.due_date)}{o.balance > 0 && ` · debe ${formatWholeMoney(o.balance)}`}
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <Button variant="ghost" className="self-start text-destructive hover:bg-destructive/10 hover:text-destructive" disabled={busy} onClick={removeOrder}>
            <Trash2 aria-hidden="true" />Borrar pedido
          </Button>
        </aside>
      </div>
    </>
  )
}
