import { useState, type FormEvent } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useAuth } from '../auth/authContext.ts'
import Field from '../components/Field.tsx'
import PublicFrame from '../components/PublicFrame.tsx'
import { ErrorMessage } from '../components/states.tsx'
import BackendStatus from '../BackendStatus.tsx'

export default function LoginPage() {
  const { user, login, sessionExpired } = useAuth()
  const location = useLocation()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  // Signed in: back to the page that sent us here
  if (user) {
    const from = (location.state as { from?: string } | null)?.from ?? '/'
    return <Navigate to={from} replace />
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      await login(username, password)
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <PublicFrame>
      <form onSubmit={submit} className="flex flex-col gap-4 rounded-xl border bg-card p-6 shadow-sm">
        <h1 className="text-2xl font-semibold">Iniciar sesión</h1>
        {sessionExpired && !error && (
          <p className="rounded-lg bg-warning-soft px-3 py-2 text-sm text-warning-soft-foreground">
            Tu sesión terminó. Vuelve a entrar para continuar.
          </p>
        )}
        <Field label="Usuario">
          <Input autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required />
        </Field>
        <Field label="Contraseña">
          <Input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </Field>
        {error && <ErrorMessage message={error} />}
        <Button type="submit" size="lg" disabled={submitting}>{submitting ? 'Entrando…' : 'Entrar'}</Button>
      </form>
      <div className="mt-6 flex justify-center">
        <BackendStatus />
      </div>
    </PublicFrame>
  )
}
