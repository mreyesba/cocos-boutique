import { useCallback, useEffect, useState } from 'react'
import { api } from './api.ts'

export type Resource<T> =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; data: T }

/** GET `path` (null: nothing yet), refetching when it changes. `reload()` fetches
 *  again; `replace(data)` swaps in what a write already returned. */
export function useResource<T>(path: string | null) {
  const [state, setState] = useState<{ path: string | null; resource: Resource<T> }>({
    path,
    resource: { status: 'loading' },
  })
  const [version, setVersion] = useState(0)

  useEffect(() => {
    if (path === null) return
    const controller = new AbortController()
    api<T>(path, { signal: controller.signal })
      .then((data) => setState({ path, resource: { status: 'ready', data } }))
      .catch((err: unknown) => {
        if (controller.signal.aborted) return
        setState({ path, resource: { status: 'error', message: err instanceof Error ? err.message : String(err) } })
      })
    return () => controller.abort()
  }, [path, version])

  const reload = useCallback(() => setVersion((v) => v + 1), [])
  const replace = useCallback((data: T) => setState({ path, resource: { status: 'ready', data } }), [path])

  // A new path shows "loading" until its own answer arrives, not the old data
  const resource: Resource<T> = state.path === path ? state.resource : { status: 'loading' }
  return { resource, reload, replace }
}
