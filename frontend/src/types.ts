// Shapes the API returns (backend/app/src/schemas.py). Money is a number of pesos.

export type OrderStatus = 'pending' | 'ready' | 'delivered' | 'cancelled'

export const OPEN_STATUSES: OrderStatus[] = ['pending', 'ready']

export type PaymentMethod = 'cash' | 'deposit' | 'transfer' | 'other'

export const PAYMENT_METHOD_LABEL: Record<PaymentMethod, string> = {
  cash: 'Efectivo',
  deposit: 'Depósito',
  transfer: 'Transferencia',
  other: 'Otro',
}

export interface User {
  id: number
  username: string
  display_name: string
}

export interface Customer {
  id: number
  name: string
  phone: string
  email: string | null
  location: string | null
  rfc: string | null
  created_at: string
}

export interface CustomerSummary extends Customer {
  open_orders: number
  balance: number
}

export interface Payment {
  id: number
  order_id: number
  amount: number
  method: PaymentMethod
  paid_at: string
  note: string | null
}

export interface Order {
  id: number
  folio: string // 8 characters; show with formatFolio
  customer_id: number
  customer_name: string
  item_name: string
  item_description: string | null
  notes: string | null
  total: number
  paid: number
  balance: number
  status: OrderStatus
  order_date: string // YYYY-MM-DD
  due_date: string   // YYYY-MM-DD
  delivered_at: string | null
  created_at: string
  payments: Payment[]
}

export interface CustomerDetail extends Customer {
  orders: Order[]
  open_orders: number
  balance: number
}

export interface OrderMonth {
  month: string // YYYY-MM
  orders: number
  total: number // not counting cancelled orders
}

export interface WeekLoad {
  orders: number
  owed: number
}

export interface MonthSummary {
  month: string
  collected: number
  collected_previous: number
  booked: number
  booked_orders: number
  booked_previous: number
  booked_orders_previous: number
  delivered: number
  collected_by_method: Record<PaymentMethod, number>
}

export interface YearMonth {
  month: string
  collected: number
  booked: number
  booked_orders: number
  delivered: number
}

export interface Summary {
  today: string
  week_start: string
  owed: number
  open_orders: number
  this_week: WeekLoad
  next_week: WeekLoad
  late: number
  ready: number
  month: MonthSummary
  year: YearMonth[]
}
