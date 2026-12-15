import { Sparkles, StickyNote } from "lucide-react"

const some = (count: number, what: string) =>
  `${count} ${what}${count === 1 ? "" : "s"}`

/** How many notes something has, and AI suggestions to decide on. */
export function NoteCount({
  item,
}: {
  item: { notes: number; suggested_notes: number }
}) {
  const { notes, suggested_notes: suggested } = item
  return (
    <>
      {suggested > 0 && (
        <span className="notecount ai" title={some(suggested, "AI suggestion")}>
          <Sparkles size={12} strokeWidth={2.25} aria-hidden="true" />
          <span aria-hidden="true">{suggested}</span>
          <span className="sr">{some(suggested, "AI suggestion")}</span>
        </span>
      )}
      {notes > 0 && (
        <span className="notecount" title={some(notes, "note")}>
          <StickyNote size={12} strokeWidth={2.25} aria-hidden="true" />
          <span aria-hidden="true">{notes}</span>
          <span className="sr">{some(notes, "note")}</span>
        </span>
      )}
    </>
  )
}
