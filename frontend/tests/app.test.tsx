import { afterAll, afterEach, beforeAll, describe, expect, test } from 'vitest'
import { render } from 'vitest-browser-react'
import { page } from 'vitest/browser'
import { MemoryRouter } from 'react-router-dom'
import { setupWorker } from 'msw/browser'
import { http, HttpResponse } from 'msw'

import '@/index.css'
import App from '@/App.tsx'
import AuthProvider from '@/auth/AuthProvider.tsx'
import { todayIso } from '@/format.ts'
import type { Order, Summary } from '@/types.ts'

const OWNER = { id: 1, username: 'owner', display_name: 'Coco' }

const day = (offset: number) => {
  const d = new Date()
  d.setDate(d.getDate() + offset)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const order = (overrides: Partial<Order>): Order => ({
  id: 1, folio: 'QN7WP6NK', customer_id: 1, customer_name: 'Ana López', item_name: 'Vestido de gala',
  item_description: null, notes: null, total: 2500, paid: 1000, balance: 1500,
  status: 'pending', order_date: todayIso(), due_date: day(3), delivered_at: null, created_at: new Date().toISOString(),
  payments: [], ...overrides,
})

const ORDERS = [
  order({ id: 1 }),
  order({ id: 2, item_name: 'Saco', due_date: day(-2), balance: 500 }),
  order({ id: 3, item_name: 'Falda', status: 'ready', balance: 0 }),
]

const worker = setupWorker(
  http.get('/api/health/ready', () => HttpResponse.json({ status: 'ok', database: 'ok' })),
)

beforeAll(() => worker.start({ quiet: true, onUnhandledRequest: 'error' }))
afterEach(() => worker.resetHandlers())
afterAll(() => worker.stop())

const renderApp = (route = '/') =>
  render(
    <MemoryRouter initialEntries={[route]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  )

describe('signing in', () => {
  test('logged out lands on the login page, then sees the orders summary', async () => {
    let loggedIn = false
    worker.use(
      http.get('/api/me', () => (loggedIn ? HttpResponse.json(OWNER) : HttpResponse.json({ detail: 'Inicia sesión' }, { status: 401 }))),
      http.post('/api/login', async ({ request }) => {
        const body = (await request.json()) as { password: string }
        if (body.password !== 'secreto') return HttpResponse.json({ detail: 'Usuario o contraseña incorrectos.' }, { status: 401 })
        loggedIn = true
        return HttpResponse.json(OWNER)
      }),
      http.get('/api/orders', () => HttpResponse.json(ORDERS)),
    )
    await renderApp('/')

    await page.getByLabelText('Usuario').fill('owner')
    await page.getByLabelText('Contraseña').fill('mal')
    await page.getByRole('button', { name: 'Entrar' }).click()
    await expect.element(page.getByText('Usuario o contraseña incorrectos.')).toBeVisible()

    await page.getByLabelText('Contraseña').fill('secreto')
    await page.getByRole('button', { name: 'Entrar' }).click()

    await expect.element(page.getByRole('heading', { name: 'Pedidos', exact: true })).toBeVisible()
    // This month: the three orders, overdue one marked
    await expect.element(page.getByText('3 pedidos · 3 abiertos')).toBeVisible()
    await expect.element(page.getByText('Pedido atrasado')).toBeVisible()
  })
})

describe('orders page', () => {
  test('older months unfold, and an order opened from them goes back to the list as it was', async () => {
    worker.use(
      http.get('/api/me', () => HttpResponse.json(OWNER)),
      http.get('/api/orders', ({ request }) => {
        const url = new URL(request.url)
        // November's orders, when that month is unfolded
        if (url.searchParams.get('ordered_before')) return HttpResponse.json([order({ id: 9, item_name: 'Blusa de lino', status: 'delivered', balance: 0 })])
        return HttpResponse.json(ORDERS)
      }),
      http.get('/api/orders/months', () => HttpResponse.json([{ month: '2026-11', orders: 1, total: 900 }])),
      http.get('/api/orders/9', () => HttpResponse.json(order({ id: 9, item_name: 'Blusa de lino', status: 'delivered', balance: 0 }))),
    )
    await renderApp('/')
    await page.getByRole('button', { name: 'Ver meses anteriores' }).click()
    const november = page.getByRole('button', { name: /noviembre/i })
    await november.click()
    await expect.element(november).toHaveAttribute('aria-expanded', 'true')

    await page.getByRole('link', { name: /Blusa de lino/ }).click()
    await expect.element(page.getByRole('heading', { name: 'Blusa de lino' })).toBeVisible()
    await page.getByRole('link', { name: 'Volver a pedidos' }).click()

    await expect.element(page.getByRole('button', { name: /noviembre/i })).toHaveAttribute('aria-expanded', 'true')
    await expect.element(page.getByRole('link', { name: /Blusa de lino/ })).toBeVisible()
  })
})

describe('summary page', () => {
  const zero = { cash: 0, deposit: 0, transfer: 0, other: 0 }
  const SUMMARY: Summary = {
    today: todayIso(), week_start: day(-((new Date().getDay() + 6) % 7)),
    owed: 2000, open_orders: 3,
    this_week: { orders: 2, owed: 2000 }, next_week: { orders: 0, owed: 0 }, late: 1, ready: 1,
    month: {
      month: todayIso().slice(0, 7), collected: 26830, collected_previous: 15440, booked: 33270, booked_orders: 8,
      booked_previous: 3300, booked_orders_previous: 4, delivered: 5,
      collected_by_method: { ...zero, cash: 18330, transfer: 8500 },
    },
    year: Array.from({ length: 12 }, (_, i) => ({
      month: `${todayIso().slice(0, 4)}-${String(i + 1).padStart(2, '0')}`, collected: 1000 * i, booked: 900 * i, booked_orders: i, delivered: i,
    })),
  }

  test('shows this month by default and the year charts on request', async () => {
    worker.use(
      http.get('/api/me', () => HttpResponse.json(OWNER)),
      http.get('/api/summary', () => HttpResponse.json(SUMMARY)),
      http.get('/api/orders', () => HttpResponse.json(ORDERS)),
    )
    await renderApp('/summary')
    await expect.element(page.getByRole('heading', { name: 'Ventas' })).toBeVisible()
    await expect.element(page.getByText('$26,830').first()).toBeVisible()
    await expect.element(page.getByText(/▲ 74% vs\./)).toBeVisible()
    await expect.element(page.getByText('1 pedido atrasado')).toBeVisible()
    await expect.element(page.getByRole('heading', { name: 'Cobrado y vendido por mes' })).not.toBeInTheDocument()

    await page.getByRole('button', { name: 'Este año' }).click()
    await expect.element(page.getByRole('heading', { name: 'Cobrado y vendido por mes' })).toBeVisible()
    await expect.element(page.getByRole('heading', { name: 'Pedidos por mes' })).toBeVisible()
  })
})

describe('order page', () => {
  test('recording a payment shows the new balance; an overpayment shows why it failed', async () => {
    let current = order({ id: 7, payments: [{ id: 1, order_id: 7, amount: 1000, method: 'cash', paid_at: new Date().toISOString(), note: 'Anticipo' }] })
    worker.use(
      http.get('/api/me', () => HttpResponse.json(OWNER)),
      http.get('/api/orders/7', () => HttpResponse.json(current)),
      http.get('/api/orders', () => HttpResponse.json([current])),
      http.post('/api/orders/7/payments', async ({ request }) => {
        const { amount } = (await request.json()) as { amount: string }
        if (Number(amount) > current.balance) {
          return HttpResponse.json({ detail: `El pago es mayor que el saldo (${current.balance})` }, { status: 400 })
        }
        current = { ...current, paid: current.paid + Number(amount), balance: current.balance - Number(amount),
          payments: [...current.payments, { id: 2, order_id: 7, amount: Number(amount), method: 'transfer', paid_at: new Date().toISOString(), note: null }] }
        return HttpResponse.json(current, { status: 201 })
      }),
    )
    await renderApp('/orders/7')
    await expect.element(page.getByRole('heading', { name: 'Vestido de gala' })).toBeVisible()
    await expect.element(page.getByText('QN7W-P6NK')).toBeVisible()

    // The browser's own max= check would stop this; the backend rule is what's under test
    const amount = page.getByLabelText('Monto')
    await amount.fill('2000')
    ;(amount.element() as HTMLInputElement).removeAttribute('max')
    await page.getByRole('button', { name: 'Registrar pago' }).click()
    await expect.element(page.getByText('El pago es mayor que el saldo (1500)')).toBeVisible()

    await amount.fill('500')
    await page.getByRole('button', { name: 'Registrar pago' }).click()
    await expect.element(page.getByText('$1,000.00').first()).toBeVisible()
    await expect.element(page.getByRole('button', { name: 'Borrar pago de $500.00' })).toBeVisible()
  })
})
