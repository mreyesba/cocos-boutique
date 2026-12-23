import { useId, type ReactElement, cloneElement } from 'react'
import { Label } from '@/components/ui/label'

/** A label, the control it names, and an optional hint, wired up for screen readers. */
export default function Field({ label, hint, optional, children }: {
  label: string
  hint?: string
  optional?: boolean
  children: ReactElement<{ id?: string; 'aria-describedby'?: string }>
}) {
  const id = useId()
  const hintId = `${id}-hint`
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>
        {label}
        {optional && <span className="font-normal text-muted-foreground">(opcional)</span>}
      </Label>
      {cloneElement(children, { id, 'aria-describedby': hint ? hintId : undefined })}
      {hint && <p id={hintId} className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  )
}
