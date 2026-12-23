import { useEffect, useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api, ApiError } from '../api.ts'
import Field from '../components/Field.tsx'
import PublicFrame from '../components/PublicFrame.tsx'
import { ErrorMessage } from '../components/states.tsx'

interface RequestInfo {
  client_name: string | null
  redirect_host: string
  scopes: string[] | null
}

type Load = { status: 'loading' } | { status: 'error'; message: string } | { status: 'ready'; info: RequestInfo }

/** Where an MCP client (e.g. Claude) sends the owner to grant it access.
 *  Opened by the backend's /authorize with ?request_id=...; on success the
 *  browser goes back to the client with a one-time code. */
export default function McpSignInPage() {
  const [params] = useSearchParams()
  const requestId = params.get('request_id')
  const [load, setLoad] = useState<Load>({ status: 'loading' })
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [done, setDone] = useState(false)

  useEffect(() => {
    if (!requestId) return
    api<RequestInfo>(`/api/oauth/mcp/request?request_id=${encodeURIComponent(requestId)}`)
      .then((info) => setLoad({ status: 'ready', info }))
      .catch((err: unknown) => setLoad({ status: 'error', message: err instanceof Error ? err.message : String(err) }))
  }, [requestId])

  const shown: Load = requestId ? load : { status: 'error', message: 'Falta la solicitud. Vuelve a empezar desde tu cliente MCP.' }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      const { redirect_url } = await api<{ redirect_url: string }>('/api/oauth/mcp/approve', {
        method: 'POST',
        body: { request_id: requestId, username, password },
      })
      setDone(true)
      window.location.replace(redirect_url)
    } catch (err) {
      // 401 = wrong credentials, retry; anything else ends this request
      if (err instanceof ApiError && err.status !== 401) setLoad({ status: 'error', message: err.message })
      else setError(err instanceof Error ? err.message : String(err))
      setSubmitting(false)
    }
  }

  return (
    <PublicFrame>
      <div className="flex flex-col gap-4 rounded-xl border bg-card p-6 shadow-sm">
        <h1 className="text-2xl font-semibold">Conectar un cliente MCP</h1>
        {shown.status === 'loading' && <p className="text-sm text-muted-foreground">Cargando…</p>}
        {shown.status === 'error' && <ErrorMessage message={shown.message} />}
        {done && <p className="text-sm">Listo. Regresando a tu cliente…</p>}
        {shown.status === 'ready' && !done && (
          <form onSubmit={submit} className="flex flex-col gap-4">
            <div className="flex flex-col gap-1 rounded-lg bg-muted px-3 py-2 text-sm">
              <p><strong>{shown.info.client_name ?? 'Un cliente'}</strong> quiere acceder a los clientes, pedidos y pagos de la boutique.</p>
              <p>Al entrar, volverás a <strong>{shown.info.redirect_host}</strong>.</p>
              <p className="text-muted-foreground">Si no iniciaste esto tú, cierra esta página.</p>
            </div>
            <Field label="Usuario">
              <Input autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required />
            </Field>
            <Field label="Contraseña">
              <Input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
            </Field>
            {error && <ErrorMessage message={error} />}
            <Button type="submit" size="lg" disabled={submitting}>{submitting ? 'Verificando…' : 'Entrar y permitir acceso'}</Button>
          </form>
        )}
      </div>
    </PublicFrame>
  )
}
