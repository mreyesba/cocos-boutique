import { API_BASE_URL } from './apiConfig.ts'

export type ReadinessResponse = {
  status: 'ok' | 'unavailable'
  database: 'ok' | 'unreachable'
}

// Always send the session cookie (once auth exists) — see README.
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
