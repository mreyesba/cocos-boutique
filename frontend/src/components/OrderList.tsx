import { Link } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'
import type { Order } from '../types.ts'
import { dueLabel, formatDay, formatMoney } from '../format.ts'
import { isOverdue } from './orderStatus.ts'
import StatusBadge from './StatusBadge.tsx'
import { cn } from '@/lib/utils'
import { useBackState } from '../backLink.ts'

/** Orders as tappable rows: item, customer, due date, status and what's owed. */
export default function OrderList({ orders, showCustomer = true }: { orders: Order[]; showCustomer?: boolean }) {
  // The order page's back button returns here
  const back = useBackState()
  return (
    <ul className="flex flex-col divide-y divide-border overflow-hidden rounded-xl border bg-card">
      {orders.map((order) => {
        const open = order.status === 'pending' || order.status === 'ready'
        return (
          <li key={order.id}>
            <Link to={`/orders/${order.id}`} state={back} className="flex items-center gap-3 px-4 py-3 transition-colors hover:bg-muted">
              <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                <span className="truncate font-medium">{order.item_name}</span>
                <span className="line-clamp-2 text-sm text-muted-foreground">
                  {showCustomer && <>{order.customer_name} · </>}
                  <span className={cn(isOverdue(order) && 'font-medium text-warning')}>
                    {formatDay(order.due_date)}{open && ` (${dueLabel(order.due_date).toLowerCase()})`}
                  </span>
                </span>
              </div>
              <div className="flex shrink-0 flex-col items-end gap-1">
                <StatusBadge order={order} />
                {open && order.balance > 0 && (
                  <span className="text-sm text-muted-foreground tabular-nums">Debe {formatMoney(order.balance)}</span>
                )}
              </div>
              <ChevronRight aria-hidden="true" className="size-4 shrink-0 text-muted-foreground" />
            </Link>
          </li>
        )
      })}
    </ul>
  )
}
