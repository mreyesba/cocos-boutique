import { Badge } from '@/components/ui/badge'
import type { Order } from '../types.ts'
import { isOverdue, STATUS_LABEL } from './orderStatus.ts'

const VARIANT = {
  pending: 'info',
  ready: 'success',
  delivered: 'secondary',
  cancelled: 'outline',
} as const

export default function StatusBadge({ order }: { order: Pick<Order, 'status' | 'due_date'> }) {
  if (isOverdue(order)) return <Badge variant="warning">Pedido atrasado</Badge>
  return <Badge variant={VARIANT[order.status]}>{STATUS_LABEL[order.status]}</Badge>
}
