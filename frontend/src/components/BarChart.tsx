import { cn } from '@/lib/utils'

export interface Series {
  label: string
  /** Tailwind background class, e.g. bg-series-a */
  color: string
  values: number[]
}

/** A round top for the axis: 33,270 → 40,000. For counts, a multiple of 4 so
 *  every gridline is a whole number: 10 → 12. */
function niceMax(value: number, integer: boolean): number {
  if (integer) return Math.max(4, Math.ceil(value / 4) * 4)
  if (value <= 0) return 1
  const magnitude = 10 ** Math.floor(Math.log10(value))
  const step = [1, 2, 2.5, 4, 5, 10].find((s) => s * magnitude >= value) ?? 10
  return step * magnitude
}

/** Two (or so) series as side-by-side bars per month. Hover or focus a month for
 *  its values (each month is a tab stop that reads them out). */
export default function BarChart({
  title,
  description,
  labels,
  series,
  format,
  integer = false,
}: {
  title: string
  description: string
  labels: string[]
  series: Series[]
  format: (n: number) => string
  integer?: boolean
}) {
  const max = niceMax(Math.max(0, ...series.flatMap((s) => s.values)), integer)
  const ticks = [1, 0.75, 0.5, 0.25, 0].map((f) => max * f)

  return (
    <section className="flex flex-col gap-4 rounded-xl border bg-card p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h3 className="text-lg font-semibold">{title}</h3>
          <p className="text-sm text-muted-foreground">{description}</p>
        </div>
        <ul className="flex gap-4 text-sm" aria-hidden="true">
          {series.map((s) => (
            <li key={s.label} className="flex items-center gap-1.5">
              <span className={cn('size-3 rounded-[3px]', s.color)} />{s.label}
            </li>
          ))}
        </ul>
      </div>

      <div className="overflow-x-auto pt-2">
        <div className="flex min-w-[600px]">
          <div aria-hidden="true" className="flex h-56 w-14 flex-col justify-between pr-2 text-right text-xs text-muted-foreground tabular-nums">
            {ticks.map((t) => <span key={t} className="-my-2">{format(t)}</span>)}
          </div>
          <div className="flex flex-1 flex-col">
            <div role="list" aria-label={title} className="relative flex h-56 items-end gap-2 border-b">
              {ticks.slice(0, -1).map((t, i) => (
                <div key={t} aria-hidden="true" className="pointer-events-none absolute inset-x-0 border-t border-border/60" style={{ top: `${i * 25}%` }} />
              ))}
              {labels.map((label, i) => (
                <div key={label} role="listitem" tabIndex={0}
                  aria-label={`${label}: ${series.map((s) => `${s.label} ${format(s.values[i])}`).join(', ')}`}
                  className="group relative flex h-full flex-1 items-end justify-center gap-0.5 rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-ring">
                  {series.map((s) => (
                    <div
                      key={s.label}
                      className={cn('w-2/5 rounded-t-[4px] transition-opacity group-hover:opacity-80', s.color)}
                      style={{ height: `${(s.values[i] / max) * 100}%` }}
                    />
                  ))}
                  <div aria-hidden="true" className="pointer-events-none absolute bottom-full z-10 mb-1 hidden w-max rounded-lg border bg-popover px-2.5 py-1.5 text-xs shadow-md group-hover:block group-focus-visible:block">
                    <div className="font-semibold capitalize">{label}</div>
                    {series.map((s) => (
                      <div key={s.label} className="flex items-center gap-1.5 tabular-nums">
                        <span className={cn('size-2 rounded-[2px]', s.color)} />{s.label}: {format(s.values[i])}
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
            <div aria-hidden="true" className="flex gap-2 pt-2">
              {labels.map((label) => <span key={label} className="flex-1 text-center text-xs text-muted-foreground capitalize">{label}</span>)}
            </div>
          </div>
        </div>
      </div>

    </section>
  )
}
