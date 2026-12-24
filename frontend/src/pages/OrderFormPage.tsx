import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { NativeSelect } from '@/components/ui/native-select'
import { Textarea } from '@/components/ui/textarea'
import { cn } from '@/lib/utils'
import { api } from '../api.ts'
import Field from '../components/Field.tsx'
import { ErrorMessage, LoadingRows, PageHeader } from '../components/states.tsx'
import { formatMoney, todayIso } from '../format.ts'
import { PAYMENT_METHOD_LABEL, type CustomerSummary, type Order } from '../types.ts'
import { useResource } from '../useResource.ts'

interface FormValues {
  customer_id: string
  item_name: string
  item_description: string
  notes: string
  total: string
  deposit: string
  deposit_method: string
  order_date: string
  due_date: string
}

const blank = (customerId: string | null): FormValues => ({
  customer_id: customerId ?? '',
  item_name: '',
  item_description: '',
  notes: '',
  total: '',
  deposit: '',
  deposit_method: 'cash',
  order_date: todayIso(),
  due_date: '',
})

const fromOrder = (o: Order): FormValues => ({
  customer_id: String(o.customer_id),
  item_name: o.item_name,
  item_description: o.item_description ?? '',
  notes: o.notes ?? '',
  total: String(o.total),
  deposit: '',
  deposit_method: 'cash',
  order_date: o.order_date,
  due_date: o.due_date,
})

/** New order (/orders/new, ?customer=ID preselects) or edit (/orders/:id/edit). */
export default function OrderFormPage() {
  const { orderId } = useParams()
  const editing = orderId !== undefined
  const { resource: existing } = useResource<Order>(editing ? `/api/orders/${orderId}` : null)
  const { resource: customers } = useResource<CustomerSummary[]>(editing ? null : '/api/customers')

  if (editing && existing.status !== 'ready') {
    return existing.status === 'error' ? <ErrorMessage message={existing.message} /> : <LoadingRows rows={3} />
  }
  if (!editing && customers.status !== 'ready') {
    return customers.status === 'error' ? <ErrorMessage message={customers.message} /> : <LoadingRows rows={3} />
  }

  // Keyed so the form's state starts over when the loaded order changes
  return editing && existing.status === 'ready'
    ? <OrderForm key={existing.data.id} order={existing.data} />
    : <OrderForm key="new" customers={customers.status === 'ready' ? customers.data : []} />
}

/** The order form. On its own page it navigates when done; given `onDone`, it's
 *  embedded (the order page edits in place) and hands the saved order back. */
export function OrderForm({ order, customers = [], onDone, onCancel }: {
  order?: Order
  customers?: CustomerSummary[]
  onDone?: (saved: Order) => void
  onCancel?: () => void
}) {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [values, setValues] = useState<FormValues>(() => (order ? fromOrder(order) : blank(params.get('customer'))))
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const set = (field: keyof FormValues) => (e: { target: { value: string } }) =>
    setValues((v) => ({ ...v, [field]: e.target.value }))

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setSaving(true)
    setError(null)
    const common = {
      item_name: values.item_name,
      item_description: values.item_description,
      notes: values.notes,
      total: values.total,
      order_date: values.order_date,
      due_date: values.due_date,
    }
    try {
      const saved = order
        ? await api<Order>(`/api/orders/${order.id}`, { method: 'PATCH', body: common })
        : await api<Order>('/api/orders', {
            method: 'POST',
            body: {
              ...common,
              customer_id: Number(values.customer_id),
              deposit: values.deposit || null,
              deposit_method: values.deposit_method,
            },
          })
      if (onDone) {
        onDone(saved)
        return
      }
      navigate(`/orders/${saved.id}`, { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
      setSaving(false)
    }
  }

  return (
    <>
      {!onDone && <PageHeader title={order ? 'Editar pedido' : 'Nuevo pedido'} subtitle={order ? `Para ${order.customer_name}` : undefined} />}
      <form onSubmit={submit} className={cn('flex flex-col gap-4 rounded-xl border bg-card p-5', !onDone && 'max-w-2xl')}>
        {onDone && <h2 className="text-lg font-semibold">Editar pedido</h2>}
        {!order && (
          customers.length === 0 ? (
            <p className="rounded-lg bg-muted px-3 py-2 text-sm">
              Primero <Link to="/customers/new" className="font-medium text-primary hover:underline">agrega un cliente</Link>.
            </p>
          ) : (
            <Field label="Cliente" hint="¿No está en la lista? Agrégalo en Clientes.">
              <NativeSelect className="w-full" required value={values.customer_id} onChange={set('customer_id')}>
                <option value="">Elige un cliente…</option>
                {customers.map((c) => <option key={c.id} value={c.id}>{c.name} · {c.phone}</option>)}
              </NativeSelect>
            </Field>
          )
        )}
        <Field label="Prenda">
          <Input required maxLength={120} placeholder="Disfraz de dinosaurio, vestido de princesa…" value={values.item_name} onChange={set('item_name')} />
        </Field>
        <Field label="Descripción" optional>
          <Textarea placeholder="Talla o edad, colores, accesorios (capa, corona, máscara)…" value={values.item_description} onChange={set('item_description')} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Precio total" hint={order && order.paid > 0 ? `No puede quedar por debajo de lo ya pagado (${formatMoney(order.paid)}).` : undefined}>
            <Input type="number" inputMode="decimal" min={order ? order.paid : 0} step="0.01" required value={values.total} onChange={set('total')} />
          </Field>
          {!order && (
            <Field label="Anticipo" optional hint="Se registra como el primer pago.">
              <Input type="number" inputMode="decimal" min="0.01" step="0.01" max={values.total || undefined}
                value={values.deposit} onChange={set('deposit')} />
            </Field>
          )}
          {!order && values.deposit && (
            <Field label="Forma de pago del anticipo">
              <NativeSelect className="w-full" value={values.deposit_method} onChange={set('deposit_method')}>
                {Object.entries(PAYMENT_METHOD_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </NativeSelect>
            </Field>
          )}
          <Field label="Fecha del pedido">
            <Input type="date" required value={values.order_date} onChange={set('order_date')} />
          </Field>
          <Field label="Fecha de entrega">
            <Input type="date" required min={values.order_date} value={values.due_date} onChange={set('due_date')} />
          </Field>
        </div>
        <Field label="Notas" optional>
          <Textarea value={values.notes} onChange={set('notes')} />
        </Field>
        {error && <ErrorMessage message={error} />}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" onClick={onCancel ?? (() => navigate(-1))}>{onDone ? 'Descartar' : 'Cancelar'}</Button>
          <Button type="submit" disabled={saving || (!order && customers.length === 0)}>
            {saving ? 'Guardando…' : order ? 'Guardar cambios' : 'Crear pedido'}
          </Button>
        </div>
      </form>
    </>
  )
}
