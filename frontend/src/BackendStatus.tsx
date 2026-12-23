import { useEffect, useState } from 'react'
import { getReadiness } from './api.ts'

type Status = 'checking' | 'ok' | 'database-down' | 'unreachable'

const LABELS: Record<Status, string> = {
  checking: 'Revisando el servidor…',
  ok: 'Servidor y base de datos en línea',
  'database-down': 'El servidor responde, pero la base de datos no',
  unreachable: 'No hay conexión con el servidor',
}

const DOT: Record<Status, string> = {
  checking: 'bg-muted-foreground',
  ok: 'bg-success-soft-foreground',
  'database-down': 'bg-warning',
  unreachable: 'bg-destructive',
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
    <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
      <span className={`h-2.5 w-2.5 rounded-full ${DOT[status]}`} aria-hidden />
      {LABELS[status]}
    </p>
  )
}
