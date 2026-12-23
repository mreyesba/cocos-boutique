import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ChevronRight, Plus, Search } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Empty, ErrorMessage, LoadingRows, PageHeader } from '../components/states.tsx'
import { formatMoney } from '../format.ts'
import type { CustomerSummary } from '../types.ts'
import { useResource } from '../useResource.ts'

export default function CustomersPage() {
  const [query, setQuery] = useState('')
  const { resource } = useResource<CustomerSummary[]>('/api/customers')

  const q = query.trim().toLowerCase()
  const customers = resource.status === 'ready'
    ? resource.data.filter((c) => !q || [c.name, c.phone, c.email ?? ''].some((t) => t.toLowerCase().includes(q)))
    : []

  return (
    <>
      <PageHeader
        title="Clientes"
        actions={
          <Button asChild size="lg">
            <Link to="/customers/new"><Plus aria-hidden="true" />Nuevo cliente</Link>
          </Button>
        }
      />
      <div className="relative mb-4">
        <Search aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input type="search" aria-label="Buscar clientes" placeholder="Buscar por nombre, teléfono o correo" className="pl-9"
          value={query} onChange={(e) => setQuery(e.target.value)} />
      </div>

      {resource.status === 'loading' && <LoadingRows />}
      {resource.status === 'error' && <ErrorMessage message={resource.message} />}
      {resource.status === 'ready' && customers.length === 0 && (
        <Empty>{q ? 'Ningún cliente coincide con la búsqueda.' : 'Aún no hay clientes.'}</Empty>
      )}
      {customers.length > 0 && (
        <ul className="flex flex-col divide-y divide-border overflow-hidden rounded-xl border bg-card">
          {customers.map((c) => (
            <li key={c.id}>
              <Link to={`/customers/${c.id}`} className="flex items-center gap-3 px-4 py-3 transition-colors hover:bg-muted">
                <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                  <span className="truncate font-medium">{c.name}</span>
                  <span className="truncate text-sm text-muted-foreground">{c.phone}{c.email && ` · ${c.email}`}</span>
                </div>
                <div className="flex shrink-0 flex-col items-end gap-0.5 text-sm">
                  <span className="text-muted-foreground">
                    {c.open_orders === 0 ? 'Sin pedidos abiertos' : c.open_orders === 1 ? '1 pedido abierto' : `${c.open_orders} pedidos abiertos`}
                  </span>
                  {c.balance > 0 && <span className="font-medium tabular-nums">Debe {formatMoney(c.balance)}</span>}
                </div>
                <ChevronRight aria-hidden="true" className="size-4 shrink-0 text-muted-foreground" />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
