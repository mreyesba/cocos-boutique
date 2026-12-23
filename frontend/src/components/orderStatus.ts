import type { Order, OrderStatus } from '../types.ts'
import { daysFromToday } from '../format.ts'

export const STATUS_LABEL: Record<OrderStatus, string> = {
  pending: 'En proceso',
  ready: 'Listo',
  delivered: 'Entregado',
  cancelled: 'Cancelado',
}

/** Still being made and past its due date. */
export const isOverdue = (order: Pick<Order, 'status' | 'due_date'>) =>
  order.status === 'pending' && daysFromToday(order.due_date) < 0
