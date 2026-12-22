import { afterAll, afterEach, beforeAll, describe, expect, test } from 'vitest'
import { render } from 'vitest-browser-react'
import { setupWorker } from 'msw/browser'
import { http, HttpResponse } from 'msw'

import BackendStatus from '@/BackendStatus.tsx'

const worker = setupWorker()

beforeAll(() => worker.start({ quiet: true, onUnhandledRequest: 'error' }))
afterEach(() => worker.resetHandlers())
afterAll(() => worker.stop())

describe('BackendStatus', () => {
  test('shows healthy when backend and database are up', async () => {
    worker.use(http.get('/api/health/ready', () => HttpResponse.json({ status: 'ok', database: 'ok' })))
    const screen = await render(<BackendStatus />)
    await expect.element(screen.getByText('Backend and database are up')).toBeVisible()
  })

  test('shows database down on 503', async () => {
    worker.use(
      http.get('/api/health/ready', () =>
        HttpResponse.json({ status: 'unavailable', database: 'unreachable' }, { status: 503 }),
      ),
    )
    const screen = await render(<BackendStatus />)
    await expect.element(screen.getByText('Backend is up, database is unreachable')).toBeVisible()
  })

  test('shows unreachable when the request fails', async () => {
    worker.use(http.get('/api/health/ready', () => HttpResponse.error()))
    const screen = await render(<BackendStatus />)
    await expect.element(screen.getByText('Backend is unreachable')).toBeVisible()
  })
})
