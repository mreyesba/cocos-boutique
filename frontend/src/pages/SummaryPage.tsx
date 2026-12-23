import type { ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ArrowRight } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import BarChart from '../components/BarChart.tsx'
import OrderList from '../components/OrderList.tsx'
import { Empty, ErrorMessage, LoadingRows, PageHeader } from '../components/states.tsx'
import { addDays, capitalize, formatDay, formatMonth, formatWholeMoney, parseDay } from '../format.ts'
import { PAYMENT_METHOD_LABEL, type Order, type PaymentMethod, type Summary } from '../types.ts'
import { useResource } from '../useResource.ts'

type Period = 'month' | 'year'

function Card({ label, value, note, tone }: { label: string; value: string; note?: ReactNode; tone?: 'warning' }) {
  return (
    <div className="flex flex-col gap-1 rounded-xl border bg-card px-5 py-4">
      <span className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">{label}</span>
      <span className={cn('font-heading text-3xl font-semibold tabular-nums', tone === 'warning' && 'text-warning')}>{value}</span>
      {note && <span className="text-sm text-muted-foreground">{note}</span>}
    </div>
  )
}

function SectionHeading({ id, title, subtitle }: { id: string; title: string; subtitle: string }) {
  return (
    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 border-b pb-2">
      <h2 id={id} className="text-2xl font-semibold">{title}</h2>
      <span className="text-sm text-muted-foreground">{subtitle}</span>
    </div>
  )
}

function WeekList({ title, range, orders }: { title: string; range: string; orders: Order[] }) {
  return (
    <section className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="text-lg font-semibold">{title}</h3>
        <span className="text-sm text-muted-foreground">{range}</span>
      </div>
      {orders.length ? <OrderList orders={orders} /> : <Empty>Nada que entregar.</Empty>}
    </section>
  )
}

/** "▲ 74% vs. noviembre" — nothing when there's no previous month to compare with. */
function change(now: number, before: number, month: string) {
  if (before <= 0) return null
  const pct = Math.round(((now - before) / before) * 100)
  const arrow = pct > 0 ? '▲' : pct < 0 ? '▼' : '='
  return `${arrow} ${Math.abs(pct)}% vs. ${month}`
}

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`

/** Resumen: this month by default, the whole year on request. Orders first,
 *  since what's due this week is the day-to-day; then sales. */
export default function SummaryPage() {
  const [params, setParams] = useSearchParams()
  const period: Period = params.get('period') === 'year' ? 'year' : 'month'
  const setPeriod = (p: Period) => setParams(p === 'year' ? { period: 'year' } : {}, { replace: true })

  const { resource: summary } = useResource<Summary>('/api/summary')
  const { resource: open } = useResource<Order[]>('/api/orders?status=pending&status=ready')

  if (summary.status === 'loading') return <LoadingRows rows={4} />
  if (summary.status === 'error') return <ErrorMessage message={summary.message} />
  const s = summary.data
  const m = s.month

  const monthName = formatMonth(m.month, 'name')
  const previousName = formatMonth(addMonth(m.month, -1), 'name')
  const thisSunday = addDays(s.week_start, 6)
  const nextSunday = addDays(s.week_start, 13)
  const openOrders = open.status === 'ready' ? open.data : []
  const dueThisWeek = openOrders.filter((o) => o.due_date <= thisSunday)
  const dueNextWeek = openOrders.filter((o) => o.due_date > thisSunday && o.due_date <= nextSunday)

  const methods = (Object.keys(PAYMENT_METHOD_LABEL) as PaymentMethod[])
    .map((key) => ({ key, label: PAYMENT_METHOD_LABEL[key], amount: m.collected_by_method[key] ?? 0 }))
  const used = methods.filter((x) => x.amount > 0).sort((a, b) => b.amount - a.amount)
  const unused = methods.filter((x) => x.amount <= 0)

  const yearLabels = s.year.map((y) => formatMonth(y.month, 'short'))
  const yearTotals = s.year.reduce(
    (t, y) => ({ collected: t.collected + y.collected, booked: t.booked + y.booked, orders: t.orders + y.booked_orders }),
    { collected: 0, booked: 0, orders: 0 },
  )
  const best = s.year.reduce((a, b) => (b.collected > a.collected ? b : a), s.year[0])
  const year = m.month.slice(0, 4)

  const periodButton = (p: Period, label: string) => (
    <button
      type="button"
      aria-pressed={period === p}
      onClick={() => setPeriod(p)}
      className={cn('min-h-10 rounded-lg px-4 text-sm font-medium transition-colors',
        period === p ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground')}
    >
      {label}
    </button>
  )

  return (
    <div className="flex flex-col gap-9">
      <PageHeader
        title="Resumen"
        subtitle={period === 'year' ? `Enero – diciembre ${year}` : `${formatMonth(m.month)} · al ${formatDay(s.today)}`}
        actions={
          <div role="group" aria-label="Periodo" className="flex gap-1 rounded-xl bg-muted p-1">
            {periodButton('month', 'Este mes')}
            {periodButton('year', 'Este año')}
          </div>
        }
      />

      <section aria-labelledby="pedidos-h" className="-mt-4 flex flex-col gap-4">
        <SectionHeading id="pedidos-h" title="Pedidos" subtitle="Qué hay que entregar y cuándo" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card label="Esta semana" value={String(s.this_week.orders)}
            note={<>Por cobrar {formatWholeMoney(s.this_week.owed)}{s.late > 0 && <> · <span className="text-warning">{plural(s.late, 'pedido atrasado', 'pedidos atrasados')}</span></>}</>} />
          <Card label="La próxima semana" value={String(s.next_week.orders)} note={`Por cobrar ${formatWholeMoney(s.next_week.owed)}`} />
          <Card label="Listos para entregar" value={String(s.ready)} note="Esperando a que pasen por ellos" />
          <Card label={`Tomados en ${monthName}`} value={String(m.booked_orders)} note={`${plural(m.delivered, 'entregado', 'entregados')} este mes`} />
        </div>
        {open.status === 'error' ? <ErrorMessage message={open.message} /> : open.status === 'loading' ? <LoadingRows rows={2} /> : (
          <div className="grid items-start gap-4 lg:grid-cols-2">
            <WeekList title="Esta semana" range={`${shortDay(s.week_start)} – ${shortDay(thisSunday)}`} orders={dueThisWeek} />
            <WeekList title="La próxima semana" range={`${shortDay(addDays(s.week_start, 7))} – ${shortDay(nextSunday)}`} orders={dueNextWeek} />
          </div>
        )}
        {period === 'year' && (
          <BarChart
            title="Pedidos por mes"
            description="Tomados: por fecha del pedido. Entregados: por fecha de entrega."
            labels={yearLabels}
            series={[
              { label: 'Tomados', color: 'bg-series-a', values: s.year.map((y) => y.booked_orders) },
              { label: 'Entregados', color: 'bg-series-b', values: s.year.map((y) => y.delivered) },
            ]}
            format={(n) => String(Math.round(n))}
            integer
          />
        )}
      </section>

      <section aria-labelledby="ventas-h" className="flex flex-col gap-4">
        <SectionHeading id="ventas-h" title="Ventas" subtitle="Lo que entró, lo que se vendió y lo que falta cobrar" />
        <div className="grid gap-4 md:grid-cols-3">
          <Card label={`Cobrado en ${monthName}`} value={formatWholeMoney(m.collected)}
            note={change(m.collected, m.collected_previous, previousName) ?? 'Pagos recibidos este mes'} />
          <Card label={`Vendido en ${monthName}`} value={formatWholeMoney(m.booked)}
            note={m.booked_orders ? `${plural(m.booked_orders, 'pedido nuevo', 'pedidos nuevos')} · promedio ${formatWholeMoney(m.booked / m.booked_orders)}` : 'Sin pedidos nuevos'} />
          <Card label="Por cobrar" value={formatWholeMoney(s.owed)} note={`En ${plural(s.open_orders, 'pedido abierto', 'pedidos abiertos')}`} />
        </div>
        {period === 'year' && (
          <BarChart
            title="Cobrado y vendido por mes"
            description="Cobrado: pagos recibidos ese mes. Vendido: valor de los pedidos tomados ese mes, sin cancelados."
            labels={yearLabels}
            series={[
              { label: 'Cobrado', color: 'bg-series-a', values: s.year.map((y) => y.collected) },
              { label: 'Vendido', color: 'bg-series-b', values: s.year.map((y) => y.booked) },
            ]}
            format={(n) => (n >= 1000 ? `$${Math.round(n / 1000)}k` : formatWholeMoney(n))}
          />
        )}
        <div className="grid items-start gap-4 lg:grid-cols-2">
          <section className="flex flex-col gap-3 rounded-xl border bg-card p-5">
            <h3 className="text-lg font-semibold">Forma de pago · {monthName}</h3>
            {m.collected > 0 ? (
              <>
                <div className="flex h-3.5 gap-0.5 overflow-hidden rounded-[4px]" aria-hidden="true">
                  {used.map((x, i) => (
                    <div key={x.key} className={i % 2 ? 'bg-series-b' : 'bg-series-a'} style={{ width: `${(x.amount / m.collected) * 100}%` }} />
                  ))}
                </div>
                <ul className="flex flex-col gap-2 text-sm">
                  {used.map((x, i) => (
                    <li key={x.key} className="flex justify-between gap-3">
                      <span className="flex items-center gap-2"><span aria-hidden="true" className={cn('size-2.5 rounded-[3px]', i % 2 ? 'bg-series-b' : 'bg-series-a')} />{x.label}</span>
                      <span className="tabular-nums">{formatWholeMoney(x.amount)} · {Math.round((x.amount / m.collected) * 100)}%</span>
                    </li>
                  ))}
                  {unused.length > 0 && (
                    <li className="flex justify-between gap-3 text-muted-foreground">
                      <span className="pl-4.5">{unused.map((x) => x.label).join(' · ')}</span><span>$0</span>
                    </li>
                  )}
                </ul>
              </>
            ) : <p className="text-sm text-muted-foreground">Aún no hay pagos este mes.</p>}
          </section>

          {period === 'month' ? (
            <section className="flex flex-col gap-2 rounded-xl border bg-card p-5">
              <h3 className="text-lg font-semibold">{capitalize(monthName)} vs. {previousName}</h3>
              <table className="w-full text-sm tabular-nums">
                <thead>
                  <tr className="text-xs tracking-wide text-muted-foreground uppercase">
                    <th scope="col" className="py-1.5 text-left font-semibold"><span className="sr-only">Concepto</span></th>
                    <th scope="col" className="py-1.5 text-right font-semibold">{formatMonth(m.month, 'short')}</th>
                    <th scope="col" className="py-1.5 text-right font-semibold">{formatMonth(addMonth(m.month, -1), 'short')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {[
                    ['Cobrado', formatWholeMoney(m.collected), formatWholeMoney(m.collected_previous)],
                    ['Vendido', formatWholeMoney(m.booked), formatWholeMoney(m.booked_previous)],
                    ['Pedidos nuevos', String(m.booked_orders), String(m.booked_orders_previous)],
                  ].map(([label, now, before]) => (
                    <tr key={label}>
                      <th scope="row" className="py-2 text-left font-normal">{label}</th>
                      <td className="text-right font-semibold">{now}</td>
                      <td className="text-right text-muted-foreground">{before}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          ) : (
            <section className="flex flex-col gap-3 rounded-xl border bg-card p-5">
              <h3 className="text-lg font-semibold">Este año</h3>
              <dl className="grid grid-cols-2 gap-x-5 gap-y-3">
                {[
                  ['Cobrado', formatWholeMoney(yearTotals.collected)],
                  ['Vendido', formatWholeMoney(yearTotals.booked)],
                  ['Pedidos', String(yearTotals.orders)],
                  ['Mejor mes', best.collected > 0 ? capitalize(formatMonth(best.month, 'name')) : '—'],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">{label}</dt>
                    <dd className="mt-0.5 text-xl font-semibold tabular-nums">{value}</dd>
                  </div>
                ))}
              </dl>
            </section>
          )}
        </div>
      </section>

      {period === 'month' && (
        <Button variant="outline" className="self-start text-primary" onClick={() => { setPeriod('year'); window.scrollTo(0, 0) }}>
          Ver todo el año<ArrowRight aria-hidden="true" />
        </Button>
      )}
    </div>
  )
}

const shortDay = (isoDay: string) => parseDay(isoDay).toLocaleDateString('es-MX', { day: 'numeric', month: 'short' }).replace('.', '')

/** "2026-01" + -1 → "2025-12" */
function addMonth(yearMonth: string, months: number): string {
  const [y, m] = yearMonth.split('-').map(Number)
  const index = y * 12 + (m - 1) + months
  return `${Math.floor(index / 12)}-${String((index % 12) + 1).padStart(2, '0')}`
}
