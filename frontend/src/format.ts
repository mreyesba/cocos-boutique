const money = new Intl.NumberFormat('es-MX', { style: 'currency', currency: 'MXN' })

export const formatMoney = (pesos: number) => money.format(pesos)

/** "2026-12-24" as a local date. new Date("2026-12-24") would be UTC midnight,
 *  which is the 23rd in Mexico. */
export function parseDay(isoDay: string): Date {
  const [y, m, d] = isoDay.split('-').map(Number)
  return new Date(y, m - 1, d)
}

export function todayIso(): string {
  const now = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

/** Days from today to the given day: 0 today, 1 tomorrow, -2 two days ago. */
export function daysFromToday(isoDay: string): number {
  return Math.round((parseDay(isoDay).getTime() - parseDay(todayIso()).getTime()) / 86_400_000)
}

export const formatDay = (isoDay: string) =>
  parseDay(isoDay).toLocaleDateString('es-MX', { weekday: 'short', day: 'numeric', month: 'short' })

export const formatDateTime = (iso: string) =>
  new Date(iso).toLocaleString('es-MX', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

/** "Hoy", "Mañana", "En 5 días", "Hace 2 días". */
export function dueLabel(isoDay: string): string {
  const days = daysFromToday(isoDay)
  if (days === 0) return 'Hoy'
  if (days === 1) return 'Mañana'
  if (days === -1) return 'Ayer'
  return days > 0 ? `En ${days} días` : `Hace ${-days} días`
}

/** Whole pesos, for figures where cents are noise: "$26,830". */
const wholeMoney = new Intl.NumberFormat('es-MX', { style: 'currency', currency: 'MXN', maximumFractionDigits: 0 })
export const formatWholeMoney = (pesos: number) => wholeMoney.format(pesos)

export const capitalize = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)

/** "2026-12" → "Diciembre 2026" (long), "dic" (short) or "diciembre" (name). */
export function formatMonth(yearMonth: string, style: 'long' | 'short' | 'name' = 'long'): string {
  const [y, m] = yearMonth.split('-').map(Number)
  const date = new Date(y, m - 1, 1)
  if (style === 'short') return date.toLocaleDateString('es-MX', { month: 'short' }).replace('.', '')
  const name = date.toLocaleDateString('es-MX', { month: 'long' })
  return style === 'name' ? name : `${capitalize(name)} ${y}`
}

/** The first day of a YYYY-MM month and of the month after it, as YYYY-MM-DD. */
export function monthRange(yearMonth: string): { from: string; before: string } {
  const [y, m] = yearMonth.split('-').map(Number)
  const next = m === 12 ? `${y + 1}-01` : `${y}-${String(m + 1).padStart(2, '0')}`
  return { from: `${yearMonth}-01`, before: `${next}-01` }
}

/** Add days to a YYYY-MM-DD day. */
export function addDays(isoDay: string, days: number): string {
  const d = parseDay(isoDay)
  d.setDate(d.getDate() + days)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

/** "QN7WP6NK" → "QN7W-P6NK": easier to read aloud or copy into WhatsApp. */
export const formatFolio = (folio: string) => `${folio.slice(0, 4)}-${folio.slice(4)}`
