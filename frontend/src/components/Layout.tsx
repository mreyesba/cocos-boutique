import { useState } from 'react'
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { ChartColumn, LogOut, Menu, ShoppingBag, Users, X } from 'lucide-react'
import { useAuth } from '../auth/authContext.ts'
import { cn } from '@/lib/utils'

// `section`: the paths that count as being in that part of the app
const NAV = [
  { to: '/', label: 'Pedidos', icon: ShoppingBag, section: (path: string) => path === '/' || path.startsWith('/orders') },
  { to: '/customers', label: 'Clientes', icon: Users, section: (path: string) => path.startsWith('/customers') },
  { to: '/summary', label: 'Resumen', icon: ChartColumn, section: (path: string) => path.startsWith('/summary') },
]

/** Frame for signed-in pages: brand, navigation, who's signed in. */
export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  // Tied to the page it was opened on, so navigating closes it
  const [menuOpenAt, setMenuOpenAt] = useState<string | null>(null)
  const menuOpen = menuOpenAt === location.pathname

  const links = (
    <nav aria-label="Principal" className="flex flex-col gap-1 md:flex-row">
      {NAV.map(({ to, label, icon: Icon, section }) => {
        const isActive = section(location.pathname)
        return (
        <Link
          key={to}
          to={to}
          aria-current={isActive ? 'page' : undefined}
          className={cn(
            'flex min-h-10 items-center gap-2 rounded-lg px-3 text-sm font-medium transition-colors',
            isActive ? 'bg-sidebar-primary text-sidebar-primary-foreground' : 'text-sidebar-foreground hover:bg-sidebar-accent',
          )}
        >
          <Icon aria-hidden="true" className="size-4" />
          {label}
        </Link>
        )
      })}
    </nav>
  )

  const account = (
    <div className="flex items-center justify-between gap-3 md:justify-end">
      <span className="text-sm text-sidebar-foreground">{user?.display_name}</span>
      <button
        type="button"
        onClick={() => logout().then(() => navigate('/login'))}
        className="flex min-h-10 items-center gap-2 rounded-lg px-3 text-sm font-medium text-sidebar-foreground hover:bg-sidebar-accent"
      >
        <LogOut aria-hidden="true" className="size-4" />
        Salir
      </button>
    </div>
  )

  return (
    <div className="min-h-svh">
      <header className="bg-sidebar">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-6 px-4 py-2.5">
          <span className="font-heading text-xl font-semibold text-sidebar-accent-foreground">Coco’s <span className="font-sans text-base font-normal opacity-80">boutique de disfraces</span></span>
          <div className="hidden flex-1 items-center justify-between gap-6 md:flex">
            {links}
            {account}
          </div>
          <button
            type="button"
            className="flex size-10 items-center justify-center rounded-lg text-sidebar-foreground hover:bg-sidebar-accent md:hidden"
            aria-label={menuOpen ? 'Cerrar menú' : 'Abrir menú'}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpenAt(menuOpen ? null : location.pathname)}
          >
            {menuOpen ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />}
          </button>
        </div>
        {menuOpen && (
          <div className="flex flex-col gap-3 border-t border-sidebar-border px-4 py-3 md:hidden">
            {links}
            {account}
          </div>
        )}
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">
        <Outlet />
      </main>
    </div>
  )
}
