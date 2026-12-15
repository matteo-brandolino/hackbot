import { useMutation, useQuery } from "@tanstack/react-query"
import { Link, useParams } from "@tanstack/react-router"
import { Check, Sparkles, StickyNote, UserRound, X } from "lucide-react"
import { type ReactNode, useId, useState } from "react"
import { type NoteLevel, type NotePublic, NotesService } from "@/client"
import { errorMessage, notesQuery } from "@/lib/api"
import { AskAI } from "./AskAI"
import { Markdown } from "./Markdown"
import { useNotesChanged } from "./useNotesChanged"

const LEVELS: Record<NoteLevel, { on: string; related: string }> = {
  project: { on: "project", related: "Elsewhere in this project" },
  area: { on: "area", related: "On its endpoints and requests" },
  endpoint: { on: "endpoint", related: "On its requests" },
  exchange: { on: "request", related: "On other captures of this request" },
}

function useNoteChange<T>(projectId: string, change: (value: T) => unknown) {
  return useMutation({
    mutationFn: async (value: T) => change(value),
    onSuccess: useNotesChanged(projectId),
  })
}

/** Text that outlives a look at another endpoint, or a reload. */
function useDraft(key: string, initial = "") {
  const [text, setText] = useState(() => sessionStorage.getItem(key) ?? initial)
  const write = (value: string) => {
    setText(value)
    if (value === initial) sessionStorage.removeItem(key)
    else sessionStorage.setItem(key, value)
  }
  return [text, write] as const
}

function NoteForm({
  label,
  draftKey,
  initial = "",
  action,
  focus = false,
  onSave,
  onClose,
}: {
  label: string
  draftKey: string
  initial?: string
  action: string
  focus?: boolean
  onSave: (body: string) => Promise<unknown>
  onClose?: () => void
}) {
  const id = useId()
  const [text, write] = useDraft(draftKey, initial)
  const save = useMutation({
    mutationFn: onSave,
    onSuccess: () => {
      write(initial)
      onClose?.()
    },
  })
  const ready = !!text.trim() && text !== initial && !save.isPending
  return (
    <form
      className="noteform"
      onSubmit={(event) => {
        event.preventDefault()
        if (ready) save.mutate(text)
      }}
    >
      <label htmlFor={id}>{label}</label>
      <textarea
        id={id}
        className="field"
        value={text}
        maxLength={100_000}
        placeholder="Markdown works here"
        // biome-ignore lint/a11y/noAutofocus: the hunter just opened this form
        autoFocus={focus}
        onChange={(event) => write(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && (event.ctrlKey || event.metaKey))
            event.currentTarget.form?.requestSubmit()
        }}
      />
      {save.isError && (
        <p className="problem" role="alert">
          {errorMessage(save.error)}
        </p>
      )}
      <div className="nact">
        <button
          type="submit"
          className="btn confirm"
          title="Ctrl+Enter"
          disabled={!ready}
        >
          {action}
        </button>
        {onClose && (
          <button
            type="button"
            className="btn ghost"
            onClick={() => {
              write(initial)
              onClose()
            }}
          >
            Cancel
          </button>
        )}
      </div>
    </form>
  )
}

function TargetLink({
  projectId,
  note,
}: {
  projectId: string
  note: NotePublic
}) {
  const id = note.target_id
  const shared = { className: "ntarget", title: note.target }
  switch (note.level) {
    case "area":
      return (
        <Link
          {...shared}
          to="/projects/$projectId/areas/$areaId"
          params={{ projectId, areaId: id }}
        >
          {note.target}
        </Link>
      )
    case "endpoint":
      return (
        <Link
          {...shared}
          to="/projects/$projectId/endpoints/$endpointId"
          params={{ projectId, endpointId: id }}
        >
          {note.target}
        </Link>
      )
    case "exchange":
      return (
        <Link
          {...shared}
          to="/projects/$projectId/exchanges/$exchangeId"
          params={{ projectId, exchangeId: id }}
        >
          {note.target}
        </Link>
      )
    case "project":
      return null
  }
}

const when = (time: string) =>
  new Date(time).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  })

function NoteCard({
  projectId,
  note,
  children,
}: {
  projectId: string
  note: NotePublic
  /** What it is about, when that is not what is on screen. */
  children?: ReactNode
}) {
  const [mode, setMode] = useState<"read" | "edit" | "delete">("read")
  const path = { project_id: projectId, note_id: note.id }
  const edit = useNoteChange(projectId, (body: string) =>
    NotesService.editNote({ path, body: { body } }),
  )
  const remove = useNoteChange(projectId, () =>
    NotesService.deleteNote({ path }),
  )
  const promote = useNoteChange(projectId, () =>
    NotesService.promoteNote({ path }),
  )
  const suggestion = note.status === "suggestion"
  const byHuman = note.author === "human"
  const Author = byHuman ? UserRound : Sparkles
  const failure = remove.error ?? promote.error
  return (
    <article className={`note ${suggestion ? "ai" : "human"}`}>
      {children}
      <header className="nmeta">
        <Author size={14} strokeWidth={2.5} aria-hidden="true" />
        <strong>{byHuman ? "You" : note.author}</strong>
        {suggestion && <span className="unsure">AI suggestion</span>}
        {!suggestion && !byHuman && <span>confirmed by you</span>}
        <time dateTime={note.created_at}>{when(note.created_at)}</time>
        {note.edited_at && (
          <span title={`Edited ${when(note.edited_at)}`}>edited</span>
        )}
      </header>
      {mode === "edit" ? (
        <NoteForm
          label="Edit note"
          draftKey={`note ${note.id}`}
          initial={note.body}
          action="Save"
          focus
          onSave={edit.mutateAsync}
          onClose={() => setMode("read")}
        />
      ) : (
        <>
          <Markdown text={note.body} />
          {note.left_out && (
            <details className="excerpt">
              <summary>The AI read an excerpt</summary>
              <p>It did not see: {note.left_out}.</p>
            </details>
          )}
          {failure && (
            <p className="problem" role="alert">
              {errorMessage(failure)}
            </p>
          )}
          <div className="nact">
            {suggestion ? (
              <>
                <button
                  type="button"
                  className="btn confirm"
                  disabled={promote.isPending || remove.isPending}
                  onClick={() => promote.mutate(undefined)}
                >
                  <Check size={13} strokeWidth={2.5} aria-hidden="true" />
                  Confirm note
                </button>
                <button
                  type="button"
                  className="btn ghost"
                  disabled={promote.isPending || remove.isPending}
                  onClick={() => remove.mutate(undefined)}
                >
                  Dismiss
                </button>
              </>
            ) : mode === "read" ? (
              <>
                <button
                  type="button"
                  className="btn ghost"
                  onClick={() => setMode("edit")}
                >
                  Edit
                </button>
                <button
                  type="button"
                  className="btn ghost"
                  onClick={() => setMode("delete")}
                >
                  Delete
                </button>
              </>
            ) : (
              <>
                <button
                  type="button"
                  className="btn danger"
                  disabled={remove.isPending}
                  onClick={() => remove.mutate(undefined)}
                >
                  Delete for good
                </button>
                <button
                  type="button"
                  className="btn ghost"
                  // biome-ignore lint/a11y/noAutofocus: it takes the place of the button just pressed
                  autoFocus
                  onClick={() => setMode("read")}
                >
                  Keep
                </button>
              </>
            )}
          </div>
        </>
      )}
    </article>
  )
}

function Notes({
  projectId,
  level,
  targetId,
}: {
  projectId: string
  level: NoteLevel
  targetId: string
}) {
  const { data, error } = useQuery(notesQuery(projectId, level, targetId))
  const create = useNoteChange(projectId, (body: string) =>
    NotesService.createNote({
      path: { project_id: projectId },
      body: { level, target_id: targetId, body },
    }),
  )
  const { on, related } = LEVELS[level]
  if (error)
    return (
      <p className="vacant problem" role="alert">
        {errorMessage(error)}
      </p>
    )
  if (!data) return null
  return (
    <>
      {data.data.map((note) => (
        <NoteCard key={note.id} projectId={projectId} note={note} />
      ))}
      <NoteForm
        label={`New note on this ${on}`}
        draftKey={`note ${level} ${targetId}`}
        action="Add note"
        onSave={create.mutateAsync}
      />
      {(level === "endpoint" || level === "exchange") && (
        <AskAI
          projectId={projectId}
          level={level}
          targetId={targetId}
          what={on}
        />
      )}
      {data.related.length > 0 && (
        <section className="nrelated">
          <h3>{related}</h3>
          {data.related.map((note) => (
            <NoteCard key={note.id} projectId={projectId} note={note}>
              <TargetLink projectId={projectId} note={note} />
            </NoteCard>
          ))}
        </section>
      )}
    </>
  )
}

/** The right pane: notes on whatever the URL has selected. */
export function NotesPane({ projectId }: { projectId: string }) {
  const { areaId, endpointId, exchangeId } = useParams({ strict: false })
  const [open, setOpen] = useState(false)
  let level: NoteLevel = "project"
  let targetId = projectId
  if (areaId) [level, targetId] = ["area", areaId]
  else if (endpointId) [level, targetId] = ["endpoint", endpointId]
  else if (exchangeId) [level, targetId] = ["exchange", exchangeId]
  const { data } = useQuery(notesQuery(projectId, level, targetId))
  const count = data?.data.length ?? 0

  return (
    <>
      <aside
        id="notes"
        className={`notes${open ? " open" : ""}`}
        aria-label="Notes"
      >
        <div className="nhead">
          <h2>Notes on this {LEVELS[level].on}</h2>
          <button
            type="button"
            className="iconbtn nclose"
            aria-label="Close notes"
            onClick={() => setOpen(false)}
          >
            <X size={16} strokeWidth={2.25} />
          </button>
        </div>
        <Notes
          key={targetId}
          projectId={projectId}
          level={level}
          targetId={targetId}
        />
      </aside>
      {!open && (
        <button
          type="button"
          className="btn large nopen"
          aria-controls="notes"
          aria-expanded={false}
          onClick={() => setOpen(true)}
        >
          <StickyNote size={15} strokeWidth={2.25} aria-hidden="true" />
          Notes{count > 0 && ` (${count})`}
        </button>
      )}
    </>
  )
}
