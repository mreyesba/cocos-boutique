import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ChevronDown, Plus, Search } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { cn } from '@/lib/utils'
import OrderList from '../components/OrderList.tsx'
import { Empty, ErrorMessage, LoadingRows, PageHeader } from '../components/states.tsx'
import { formatMonth, formatWholeMoney, monthRange, todayIso } from '../format.ts'
import type { Order, OrderMonth } from '../types.ts'
import { useResource } from '../useResource.ts'

const MONTHS_PER_PAGE = 6
const isOpen = (o: Order) => o.status === 'pending' || o.status === 'ready'

/** Open orders first, soonest due; then the rest, soonest due. */
function byUrgency(a: Order, b: Order) {
  if (isOpen(a) !== isOpen(b)) return isOpen(a) ? -1 : 1
  return a.due_date.localeCompare(b.due_date) || a.id - b.id
}

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`

/** This month's orders plus any still open from before. */
function CurrentMonth({ month }: { month: string }) {
  const { from } = monthRange(month)
  const { resource: open } = useResource<Order[]>('/api/orders?status=pending&status=ready')
  const { resource: ordered } = useResource<Order[]>(`/api/orders?ordered_from=${from}`)

  if (open.status === 'error') return <ErrorMessage message={open.message} />
  if (ordered.status === 'error') return <ErrorMessage message={ordered.message} />
  if (open.status !== 'ready' || ordered.status !== 'ready') return <LoadingRows rows={4} />

  const byId = new Map([...ordered.data, ...open.data].map((o) => [o.id, o]))
  const orders = [...byId.values()].sort(byUrgency)
  const openCount = orders.filter(isOpen).length
  return (
    <section aria-labelledby="month-h" className="flex flex-col gap-2">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="month-h" className="text-xl font-semibold">{formatMonth(month)}</h2>
        <span className="text-sm text-muted-foreground">
          {plural(orders.length, 'pedido', 'pedidos')} · {plural(openCount, 'abierto', 'abiertos')}
        </span>
      </div>
      {orders.length ? <OrderList orders={orders} /> : (
        <Empty>Aún no hay pedidos este mes. <Link to="/orders/new" className="font-medium text-primary hover:underline">Crea uno</Link>.</Empty>
      )}
    </section>
  )
}

function MonthOrders({ month }: { month: string }) {
  const { from, before } = monthRange(month)
  const { resource } = useResource<Order[]>(`/api/orders?ordered_from=${from}&ordered_before=${before}`)
  if (resource.status === 'loading') return <div className="px-3 pb-3"><LoadingRows rows={2} /></div>
  if (resource.status === 'error') return <div className="px-3 pb-3"><ErrorMessage message={resource.message} /></div>
  return <div className="px-3 pb-3"><OrderList orders={[...resource.data].sort(byUrgency)} /></div>
}

/** Past months, folded. What's unfolded lives in the URL, so coming back from
 *  an order finds the list as it was left. */
function OlderMonths({ before }: { before: string }) {
  const [params, setParams] = useSearchParams()
  const { resource } = useResource<OrderMonth[]>(`/api/orders/months?before=${before}`)
  const unfolded = new Set((params.get('open') ?? '').split(',').filter(Boolean))
  const shown = Number(params.get('older')) || MONTHS_PER_PAGE

  const update = (key: string, value: string | null) =>
    setParams((p) => {
      const next = new URLSearchParams(p)
      if (value) next.set(key, value)
      else next.delete(key)
      return next
    }, { replace: true })

  const toggle = (month: string) => {
    const set = new Set(unfolded)
    if (set.has(month)) set.delete(month)
    else set.add(month)
    update('open', [...set].join(',') || null)
  }

  if (resource.status === 'loading') return <LoadingRows rows={3} />
  if (resource.status === 'error') return <ErrorMessage message={resource.message} />
  if (resource.data.length === 0) return <Empty>No hay pedidos de meses anteriores.</Empty>

  return (
    <section aria-labelledby="older-h" className="flex flex-col gap-2">
      <h2 id="older-h" className="text-xl font-semibold">Meses anteriores</h2>
      <ul className="divide-y overflow-hidden rounded-xl border bg-card">
        {resource.data.slice(0, shown).map((m) => {
          const expanded = unfolded.has(m.month)
          return (
            <li key={m.month}>
              <button
                type="button"
                aria-expanded={expanded}
                onClick={() => toggle(m.month)}
                className="flex min-h-12 w-full items-center gap-3 px-4 py-3 text-left transition-colors hover:bg-muted"
              >
                <span className="flex-1 font-semibold">{formatMonth(m.month)}</span>
                <span className="text-sm text-muted-foreground tabular-nums">
                  {plural(m.orders, 'pedido', 'pedidos')} · {formatWholeMoney(m.total)}
                </span>
                <ChevronDown aria-hidden="true" className={cn('size-4 text-muted-foreground transition-transform', expanded && 'rotate-180')} />
              </button>
              {expanded && <MonthOrders month={m.month} />}
            </li>
          )
        })}
      </ul>
      {resource.data.length > shown && (
        <Button variant="outline" className="self-start text-primary" onClick={() => update('older', String(shown + MONTHS_PER_PAGE))}>
          Ver más meses
        </Button>
      )}
    </section>
  )
}

function SearchResults({ query }: { query: string }) {
  const { resource } = useResource<Order[]>(`/api/orders?q=${encodeURIComponent(query)}`)
  if (resource.status === 'loading') return <LoadingRows rows={3} />
  if (resource.status === 'error') return <ErrorMessage message={resource.message} />
  const orders = [...resource.data].sort(byUrgency)
  return (
    <section className="flex flex-col gap-2">
      <h2 className="text-sm font-semibold text-muted-foreground">{plural(orders.length, 'resultado', 'resultados')} en todos los meses</h2>
      {orders.length ? <OrderList orders={orders} /> : <Empty>Ningún pedido coincide con “{query}”.</Empty>}
    </section>
  )
}

/** Pedidos: this month (plus anything still open), then older months on request. */
export default function OrdersPage() {
  const [params, setParams] = useSearchParams()
  const [query, setQuery] = useState(params.get('q') ?? '')
  const month = todayIso().slice(0, 7)
  const q = query.trim()

  const setParam = (key: string, value: string | null) =>
    setParams((p) => {
      const next = new URLSearchParams(p)
      if (value) next.set(key, value)
      else next.delete(key)
      return next
    }, { replace: true })

  return (
    <>
      <PageHeader
        title="Pedidos"
        subtitle="Los de este mes, más los que siguen abiertos."
        actions={<Button asChild size="lg"><Link to="/orders/new"><Plus aria-hidden="true" />Nuevo pedido</Link></Button>}
      />
      <div className="flex flex-col gap-6">
        <div className="relative">
          <Search aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            type="search"
            aria-label="Buscar pedidos"
            placeholder="Buscar por prenda, cliente o folio, en todos los meses"
            className="pl-9"
            value={query}
            onChange={(e) => { setQuery(e.target.value); setParam('q', e.target.value.trim() || null) }}
          />
        </div>

        {q ? <SearchResults query={q} /> : (
          <>
            <CurrentMonth month={month} />
            {params.has('older') ? <OlderMonths before={monthRange(month).from} /> : (
              <Button variant="outline" className="self-start text-primary" onClick={() => setParam('older', String(MONTHS_PER_PAGE))}>
                Ver meses anteriores<ChevronDown aria-hidden="true" />
              </Button>
            )}
          </>
        )}
      </div>
    </>
  )
}
