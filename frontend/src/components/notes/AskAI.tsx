import { useMutation, useMutationState } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { Sparkles } from "lucide-react"
import { useState } from "react"
import { type NoteLevel, NotesService } from "@/client"
import { Seconds } from "@/components/shell/Seconds"
import { errorMessage } from "@/lib/api"
import { useNotesChanged } from "./useNotesChanged"

/** Asks for a comment, which comes back as a suggestion among the notes. */
export function AskAI({
  projectId,
  level,
  targetId,
  what,
}: {
  projectId: string
  level: NoteLevel
  targetId: string
  what: string
}) {
  const [open, setOpen] = useState(false)
  const [question, setQuestion] = useState("")
  const mutationKey = ["ask", projectId, targetId]
  const ask = useMutation({
    mutationKey,
    mutationFn: async (text: string) =>
      NotesService.ask({
        path: { project_id: projectId },
        body: { level, target_id: targetId, question: text },
      }),
    onSuccess: useNotesChanged(projectId),
  })
  // Not from `ask`: the hunter may have left and come back since.
  const asked = useMutationState({
    filters: { mutationKey, exact: true },
    select: ({ state }) => state,
  })
  const last = asked[asked.length - 1]

  if (last?.status === "pending") {
    return (
      <div className="ask-ai">
        <p role="status">
          <Sparkles size={14} strokeWidth={2.25} aria-hidden="true" />
          Your local AI is reading this {what}…{" "}
          <Seconds since={last.submittedAt} />
        </p>
        <p>You can go on working: the answer will wait here.</p>
      </div>
    )
  }
  return (
    <div className="ask-ai">
      {last?.status === "error" && (
        <p className="problem" role="alert">
          {errorMessage(last.error)} <Link to="/settings">AI settings</Link>
        </p>
      )}
      {open ? (
        <form
          onSubmit={(event) => {
            event.preventDefault()
            ask.mutate(question)
            setOpen(false)
            setQuestion("")
          }}
        >
          <label htmlFor="ask-ai">What do you want to know? (optional)</label>
          <input
            id="ask-ai"
            className="field"
            value={question}
            maxLength={2000}
            autoComplete="off"
            placeholder="What is worth checking here?"
            // biome-ignore lint/a11y/noAutofocus: the hunter just opened this form
            autoFocus
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={(event) => event.key === "Escape" && setOpen(false)}
          />
          <div className="nact">
            <button type="submit" className="btn confirm">
              Ask
            </button>
            <button
              type="button"
              className="btn ghost"
              onClick={() => setOpen(false)}
            >
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <button
          type="button"
          className="btn ghost"
          onClick={() => setOpen(true)}
        >
          <Sparkles size={13} strokeWidth={2.25} aria-hidden="true" />
          Ask AI about this {what}
        </button>
      )}
    </div>
  )
}
