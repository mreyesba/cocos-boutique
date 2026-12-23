import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, ApiError, SESSION_EXPIRED_EVENT } from '../api.ts'
import type { User } from '../types.ts'
import { AuthContext } from './authContext.ts'

export default function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)
  const [sessionExpired, setSessionExpired] = useState(false)

  // Who's signed in, from the session cookie (which JavaScript can't read)
  useEffect(() => {
    api<User>('/api/me')
      .then(setUser)
      .catch((err: unknown) => {
        if (!(err instanceof ApiError && err.status === 401)) console.error(err)
      })
      .finally(() => setLoading(false))
  }, [])

  // Any request answered 401 mid-session: the cookie expired
  useEffect(() => {
    const expire = () => {
      setUser((current) => {
        if (current) setSessionExpired(true)
        return null
      })
    }
    window.addEventListener(SESSION_EXPIRED_EVENT, expire)
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, expire)
  }, [])

  const login = useCallback(async (username: string, password: string) => {
    setUser(await api<User>('/api/login', { method: 'POST', body: { username, password } }))
    setSessionExpired(false)
  }, [])

  const logout = useCallback(async () => {
    await api('/api/logout', { method: 'POST' })
    setUser(null)
  }, [])

  const value = useMemo(
    () => ({ user, loading, sessionExpired, login, logout }),
    [user, loading, sessionExpired, login, logout],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
