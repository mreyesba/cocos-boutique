import { API_BASE_URL } from './apiConfig.ts'

export type ReadinessResponse = {
  status: 'ok' | 'unavailable'
  database: 'ok' | 'unreachable'
}

// Fired when the API answers 401 to a signed-in user; the auth provider
// listens and sends them to the login page.
export const SESSION_EXPIRED_EVENT = 'cocos:session-expired'

// Always send the session cookie — see README.
export function apiFetch(path: string, init: RequestInit = {}) {
  return fetch(`${API_BASE_URL}${path}`, { credentials: 'include', ...init })
}

export async function getReadiness(signal?: AbortSignal): Promise<ReadinessResponse> {
  const response = await apiFetch('/api/health/ready', { signal })
  // 503 still carries a JSON body describing what's down.
  if (response.ok || response.status === 503) {
    return response.json()
  }
  throw new Error(`Unexpected status ${response.status}`)
}

/** An error response, with the backend's message made readable. */
export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

type ValidationIssue = { loc?: (string | number)[]; msg: string }

// API field names as the forms label them
const FIELD_LABELS: Record<string, string> = {
  name: 'Nombre', phone: 'Teléfono', email: 'Correo', location: 'Ubicación', rfc: 'RFC',
  customer_id: 'Cliente', item_name: 'Prenda', item_description: 'Descripción', notes: 'Notas',
  total: 'Precio total', deposit: 'Anticipo', order_date: 'Fecha del pedido', due_date: 'Fecha de entrega',
  amount: 'Monto', note: 'Nota', status: 'Estado',
}

// FastAPI says what went wrong in "detail": a string, or for 422 a list of
// field problems. Turn either into one sentence a person can act on.
function describe(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return (detail as ValidationIssue[])
      .map(({ loc, msg }) => {
        const field = loc?.filter((part) => part !== 'body').map((part) => FIELD_LABELS[part] ?? part).join('.')
        return `${field ? `${field}: ` : ''}${msg.replace(/^Value error, /, '')}`
      })
      .join(' · ')
  }
  return `Error ${status}`
}

/** JSON request; throws ApiError for any non-2xx answer. */
export async function api<T>(path: string, init: { method?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<T> {
  const response = await apiFetch(path, {
    method: init.method ?? 'GET',
    signal: init.signal,
    headers: init.body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: init.body === undefined ? undefined : JSON.stringify(init.body),
  })
  if (response.status === 401 && path !== '/api/login' && path !== '/api/me') {
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(response.status, describe(response.status, body))
  }
  return (response.status === 204 ? undefined : await response.json()) as T
}
