import { Link, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { useAuth } from './auth/authContext.ts'
import Layout from './components/Layout.tsx'
import CustomerDetailPage from './pages/CustomerDetailPage.tsx'
import CustomerFormPage from './pages/CustomerFormPage.tsx'
import CustomersPage from './pages/CustomersPage.tsx'
import LoginPage from './pages/LoginPage.tsx'
import McpSignInPage from './pages/McpSignInPage.tsx'
import OrderDetailPage from './pages/OrderDetailPage.tsx'
import OrderFormPage from './pages/OrderFormPage.tsx'
import OrdersPage from './pages/OrdersPage.tsx'
import SummaryPage from './pages/SummaryPage.tsx'

/** Signed-in pages; anyone else goes to log in and comes back afterwards. */
function RequireUser() {
  const { user } = useAuth()
  const location = useLocation()
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  return <Layout />
}

function NotFound() {
  return (
    <div className="flex flex-col items-center gap-3 py-16 text-center">
      <h1 className="text-2xl font-semibold">Página no encontrada</h1>
      <Link to="/" className="text-sm font-medium text-primary hover:underline">Volver a pedidos</Link>
    </div>
  )
}

export default function App() {
  const { loading } = useAuth()

  // Wait for /api/me, or a signed-in user would flash through the login page.
  // A hosted backend can take a while to wake up, so say so.
  if (loading) return <p className="py-24 text-center text-muted-foreground">Cargando…</p>

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/oauth2.0/mcp" element={<McpSignInPage />} />
      <Route element={<RequireUser />}>
        <Route path="/" element={<OrdersPage />} />
        <Route path="/orders/new" element={<OrderFormPage />} />
        <Route path="/orders/:orderId" element={<OrderDetailPage />} />
        <Route path="/orders/:orderId/edit" element={<OrderFormPage />} />
        <Route path="/summary" element={<SummaryPage />} />
        <Route path="/customers" element={<CustomersPage />} />
        <Route path="/customers/new" element={<CustomerFormPage />} />
        <Route path="/customers/:customerId" element={<CustomerDetailPage />} />
        <Route path="/customers/:customerId/edit" element={<CustomerFormPage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
