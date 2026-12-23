import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Mail, MapPin, Pencil, Phone, Plus, ReceiptText, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { api } from '../api.ts'
import OrderList from '../components/OrderList.tsx'
import { Empty, ErrorMessage, LoadingRows, PageHeader } from '../components/states.tsx'
import { formatMoney } from '../format.ts'
import type { CustomerDetail } from '../types.ts'
import { useResource } from '../useResource.ts'

/** A customer and all their orders: the open ones together, with what's owed in total. */
export default function CustomerDetailPage() {
  const { customerId } = useParams()
  const navigate = useNavigate()
  const { resource } = useResource<CustomerDetail>(`/api/customers/${customerId}`)
  const [error, setError] = useState<string | null>(null)

  if (resource.status === 'loading') return <LoadingRows rows={3} />
  if (resource.status === 'error') return <ErrorMessage message={resource.message} />
  const customer = resource.data
  const open = customer.orders.filter((o) => o.status === 'pending' || o.status === 'ready')
    .sort((a, b) => a.due_date.localeCompare(b.due_date))
  const past = customer.orders.filter((o) => o.status === 'delivered' || o.status === 'cancelled')

  const remove = async () => {
    if (!window.confirm(`¿Borrar a ${customer.name}?`)) return
    try {
      await api(`/api/customers/${customer.id}`, { method: 'DELETE' })
      navigate('/customers', { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    }
  }

  const contact = [
    { icon: Phone, text: customer.phone, href: `tel:${customer.phone.replace(/[^\d+]/g, '')}` },
    customer.email && { icon: Mail, text: customer.email, href: `mailto:${customer.email}` },
    customer.location && { icon: MapPin, text: customer.location },
    customer.rfc && { icon: ReceiptText, text: `RFC ${customer.rfc}` },
  ].filter(Boolean) as { icon: typeof Phone; text: string; href?: string }[]

  return (
    <>
      <PageHeader
        title={customer.name}
        actions={
          <>
            <Button asChild variant="outline"><Link to={`/customers/${customer.id}/edit`}><Pencil aria-hidden="true" />Editar</Link></Button>
            <Button asChild><Link to={`/orders/new?customer=${customer.id}`}><Plus aria-hidden="true" />Nuevo pedido</Link></Button>
          </>
        }
      />
      {error && <div className="mb-4"><ErrorMessage message={error} /></div>}

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="flex flex-col gap-6 lg:col-span-2">
          <section className="flex flex-col gap-2">
            <h2 className="font-sans text-sm font-semibold text-muted-foreground">Pedidos abiertos · {open.length}</h2>
            {open.length ? <OrderList orders={open} showCustomer={false} /> : <Empty>No tiene pedidos abiertos.</Empty>}
          </section>
          {past.length > 0 && (
            <section className="flex flex-col gap-2">
              <h2 className="font-sans text-sm font-semibold text-muted-foreground">Historial · {past.length}</h2>
              <OrderList orders={past} showCustomer={false} />
            </section>
          )}
        </div>

        <aside className="flex flex-col gap-4">
          <section className="flex flex-col gap-1 rounded-xl border bg-card p-5">
            <span className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">Debe en total</span>
            <span className="font-heading text-3xl font-semibold tabular-nums">{formatMoney(customer.balance)}</span>
            <span className="text-sm text-muted-foreground">
              {customer.open_orders === 1 ? 'En 1 pedido abierto' : `En ${customer.open_orders} pedidos abiertos`}
            </span>
          </section>
          <section className="flex flex-col gap-2 rounded-xl border bg-card p-5 text-sm">
            {contact.map(({ icon: Icon, text, href }) => (
              <div key={text} className="flex items-center gap-2">
                <Icon aria-hidden="true" className="size-4 shrink-0 text-muted-foreground" />
                {href ? <a href={href} className="truncate text-primary hover:underline">{text}</a> : <span className="truncate">{text}</span>}
              </div>
            ))}
          </section>
          {customer.orders.length === 0 && (
            <Button variant="ghost" className="self-start text-destructive hover:bg-destructive/10 hover:text-destructive" onClick={remove}>
              <Trash2 aria-hidden="true" />Borrar cliente
            </Button>
          )}
        </aside>
      </div>
    </>
  )
}
