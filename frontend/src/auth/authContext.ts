import { createContext, useContext } from 'react'
import type { User } from '../types.ts'

// Apart from AuthProvider.tsx because fast refresh only works on files that
// export nothing but components.

export interface AuthContextValue {
  user: User | null
  loading: boolean
  /** True when a session ended on its own (not via Salir), so login can say why */
  sessionExpired: boolean
  login: (username: string, password: string) => Promise<void>
  logout: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside <AuthProvider>')
  return value
}
