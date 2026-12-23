import { useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api } from '../api.ts'
import Field from '../components/Field.tsx'
import { ErrorMessage, LoadingRows, PageHeader } from '../components/states.tsx'
import type { Customer, CustomerDetail } from '../types.ts'
import { useResource } from '../useResource.ts'

type Values = Pick<Customer, 'name' | 'phone'> & { email: string; location: string; rfc: string }

/** New customer (/customers/new) or edit (/customers/:id/edit). */
export default function CustomerFormPage() {
  const { customerId } = useParams()
  const { resource } = useResource<CustomerDetail>(customerId ? `/api/customers/${customerId}` : null)

  if (!customerId) return <CustomerForm key="new" />
  if (resource.status === 'loading') return <LoadingRows rows={3} />
  if (resource.status === 'error') return <ErrorMessage message={resource.message} />
  return <CustomerForm key={resource.data.id} customer={resource.data} />
}

function CustomerForm({ customer }: { customer?: Customer }) {
  const navigate = useNavigate()
  const [values, setValues] = useState<Values>({
    name: customer?.name ?? '',
    phone: customer?.phone ?? '',
    email: customer?.email ?? '',
    location: customer?.location ?? '',
    rfc: customer?.rfc ?? '',
  })
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const set = (field: keyof Values) => (e: { target: { value: string } }) =>
    setValues((v) => ({ ...v, [field]: e.target.value }))

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      const saved = customer
        ? await api<Customer>(`/api/customers/${customer.id}`, { method: 'PATCH', body: values })
        : await api<Customer>('/api/customers', { method: 'POST', body: values })
      navigate(`/customers/${saved.id}`, { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
      setSaving(false)
    }
  }

  return (
    <>
      <PageHeader title={customer ? 'Editar cliente' : 'Nuevo cliente'} />
      <form onSubmit={submit} className="flex max-w-xl flex-col gap-4 rounded-xl border bg-card p-5">
        <Field label="Nombre">
          <Input required maxLength={120} autoComplete="off" value={values.name} onChange={set('name')} />
        </Field>
        <Field label="Teléfono">
          <Input type="tel" required inputMode="tel" autoComplete="off" value={values.phone} onChange={set('phone')} />
        </Field>
        <Field label="Correo" optional>
          <Input type="email" autoComplete="off" value={values.email} onChange={set('email')} />
        </Field>
        <Field label="Ubicación" optional>
          <Input maxLength={255} value={values.location} onChange={set('location')} />
        </Field>
        <Field label="RFC" optional hint="Para facturar. 12 o 13 caracteres.">
          <Input maxLength={15} className="uppercase" value={values.rfc} onChange={set('rfc')} />
        </Field>
        {error && <ErrorMessage message={error} />}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" onClick={() => navigate(-1)}>Cancelar</Button>
          <Button type="submit" disabled={saving}>{saving ? 'Guardando…' : customer ? 'Guardar cambios' : 'Agregar cliente'}</Button>
        </div>
      </form>
    </>
  )
}
