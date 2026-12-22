import { useEffect, useState } from 'react'
import { getReadiness } from './api.ts'

type Status = 'checking' | 'ok' | 'database-down' | 'unreachable'

const LABELS: Record<Status, string> = {
  checking: 'Checking backend…',
  ok: 'Backend and database are up',
  'database-down': 'Backend is up, database is unreachable',
  unreachable: 'Backend is unreachable',
}

const DOT: Record<Status, string> = {
  checking: 'bg-gray-400',
  ok: 'bg-green-500',
  'database-down': 'bg-amber-500',
  unreachable: 'bg-red-500',
}

export default function BackendStatus() {
  const [status, setStatus] = useState<Status>('checking')

  useEffect(() => {
    const controller = new AbortController()
    getReadiness(controller.signal)
      .then((body) => setStatus(body.status === 'ok' ? 'ok' : 'database-down'))
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          console.error(error)
          setStatus('unreachable')
        }
      })
    return () => controller.abort()
  }, [])

  return (
    <p role="status" className="flex items-center gap-2 text-sm text-gray-600">
      <span className={`h-2.5 w-2.5 rounded-full ${DOT[status]}`} aria-hidden />
      {LABELS[status]}
    </p>
  )
}
