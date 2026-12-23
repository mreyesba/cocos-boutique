import { useLocation, type Location } from 'react-router-dom'

/** Where an order page's back button returns to. Links into an order pass it in
 *  their state, so "back" goes to the list, summary or customer it came from. */
export interface BackTarget {
  to: string
  label: string
}

function labelFor(pathname: string): string {
  if (pathname.startsWith('/summary')) return 'Volver al resumen'
  if (pathname.startsWith('/customers/')) return 'Volver al cliente'
  if (pathname.startsWith('/customers')) return 'Volver a clientes'
  return 'Volver a pedidos'
}

/** The state to put on a link out of the current page. */
export function useBackState(): { back: BackTarget } {
  const location = useLocation()
  return { back: { to: location.pathname + location.search, label: labelFor(location.pathname) } }
}

/** The page that opened this one, else `fallback` (opened from a bookmark or a new tab). */
export function backTarget(location: Location, fallback: BackTarget): BackTarget {
  const back = (location.state as { back?: BackTarget } | null)?.back
  return back && typeof back.to === 'string' && back.to.startsWith('/') ? back : fallback
}
