import { StickyNote } from "lucide-react"

/** How many notes something has; nothing when it has none. */
export function NoteCount({ count }: { count: number }) {
  if (!count) return null
  const label = `${count} note${count === 1 ? "" : "s"}`
  return (
    <span className="notecount" title={label}>
      <StickyNote size={12} strokeWidth={2.25} aria-hidden="true" />
      <span aria-hidden="true">{count}</span>
      <span className="sr">{label}</span>
    </span>
  )
}
