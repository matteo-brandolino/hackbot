import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link, useBlocker } from "@tanstack/react-router"
import { isCancel } from "axios"
import { ArrowLeft, Plus, Sparkles, TriangleAlert, X } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { type ScopePublic, ScopeService } from "@/client"
import {
  errorMessage,
  projectQuery,
  projectsQuery,
  scopeQuery,
} from "@/lib/api"
import { CLASSIFICATIONS } from "./classification"
import {
  type DraftRule,
  fromSaved,
  mergeProposals,
  newRule,
  toRules,
} from "./draft"

function Seconds() {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000)
    return () => clearInterval(timer)
  }, [])
  return <span aria-hidden="true">{seconds} s</span>
}

function RuleRow({
  rule,
  invalid,
  autoFocus,
  onChange,
  onRemove,
}: {
  rule: DraftRule
  invalid: boolean
  autoFocus: boolean
  onChange: (rule: DraftRule) => void
  onRemove: () => void
}) {
  const name = rule.pattern || "new pattern"
  return (
    <li className={`rule${rule.warning ? " flagged" : ""}`}>
      <input
        className="field mono"
        aria-label="Pattern"
        aria-invalid={invalid || undefined}
        value={rule.pattern}
        maxLength={500}
        autoComplete="off"
        spellCheck={false}
        // biome-ignore lint/a11y/noAutofocus: the hunter just asked for this row
        autoFocus={autoFocus}
        placeholder="api.example.com, *.example.com or /admin/*"
        onChange={(event) =>
          onChange({ ...rule, pattern: event.target.value, warning: undefined })
        }
      />
      <fieldset className="seg">
        <legend className="sr">Classification of {name}</legend>
        {CLASSIFICATIONS.map(({ value, label, icon: Icon }) => (
          <label key={value} className={value}>
            <input
              type="radio"
              name={`class-${rule.key}`}
              checked={rule.classification === value}
              onChange={() =>
                onChange({ ...rule, classification: value, warning: undefined })
              }
            />
            <Icon size={14} strokeWidth={2.25} aria-hidden="true" />
            {label}
          </label>
        ))}
      </fieldset>
      <button
        type="button"
        className="iconbtn"
        aria-label={`Remove ${name}`}
        title="Remove pattern"
        onClick={onRemove}
      >
        <X size={16} strokeWidth={2.25} />
      </button>
      {rule.warning && (
        <p className="warn">
          <TriangleAlert size={14} strokeWidth={2.25} aria-hidden="true" />
          {rule.warning}
        </p>
      )}
    </li>
  )
}

function Editor({
  projectId,
  saved,
}: {
  projectId: string
  saved: ScopePublic
}) {
  const queryClient = useQueryClient()
  const [text, setText] = useState(saved.program_rules)
  const [draft, setDraft] = useState(() => fromSaved(saved.rules))
  const [added, setAdded] = useState<string>()
  const [removing, setRemoving] = useState(false)
  const abort = useRef<AbortController>(null)
  const path = { project_id: projectId }

  const rules = toRules(draft)
  const rulesChanged = JSON.stringify(rules) !== JSON.stringify(saved.rules)
  const dirty = rulesChanged || text !== saved.program_rules
  const hasTarget = rules.some(
    (r) => r.classification === "in_scope" && !r.pattern.startsWith("/"),
  )

  const store = (scope: ScopePublic) => {
    queryClient.setQueryData(scopeQuery(projectId).queryKey, scope)
    setText(scope.program_rules)
    setDraft(fromSaved(scope.rules))
    queryClient.invalidateQueries({ queryKey: projectsQuery.queryKey })
  }

  const extract = useMutation({
    mutationFn: async () => {
      abort.current = new AbortController()
      const { data } = await ScopeService.extract({
        path,
        body: { program_rules: text },
        signal: abort.current.signal,
      })
      return data.proposals
    },
    onSuccess: (proposals) =>
      setDraft((current) => mergeProposals(current, proposals)),
    // The backend keeps the text even when the AI fails.
    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: scopeQuery(projectId).queryKey,
      }),
  })
  const confirm = useMutation({
    mutationFn: async () =>
      (
        await ScopeService.confirmScope({
          path,
          body: { program_rules: text, rules },
        })
      ).data,
    onSuccess: store,
  })
  const remove = useMutation({
    mutationFn: async () => (await ScopeService.removeScope({ path })).data,
    onSuccess: (scope) => {
      store(scope)
      setRemoving(false)
      extract.reset()
    },
  })

  useEffect(() => () => abort.current?.abort(), [])

  const blocker = useBlocker({
    shouldBlockFn: () => dirty || extract.isPending,
    enableBeforeUnload: () => dirty || extract.isPending,
    withResolver: true,
  })

  const problem = confirm.isError ? errorMessage(confirm.error) : ""
  const extractFailed = extract.isError && !isCancel(extract.error)
  const busy = extract.isPending || confirm.isPending || remove.isPending

  const edit = (next: DraftRule[]) => {
    setDraft(next)
    confirm.reset()
  }

  let hint = "Confirming puts these patterns into effect."
  if (!hasTarget) hint = "Mark at least one host as in scope to confirm."
  else if (!dirty) hint = "In effect. Edit anything to change it."
  else if (saved.confirmed_at)
    hint = "Not in effect yet. The previous scope still applies."

  return (
    <main className="scoped">
      <section className="rules" aria-labelledby="rules-title">
        <Link to="/projects/$projectId" params={{ projectId }} className="back">
          <ArrowLeft size={15} strokeWidth={2.25} aria-hidden="true" />
          Back to project
        </Link>
        <h1 id="rules-title">Program rules</h1>
        <p className="lede">
          Paste the program's scope and rules as they are. Your local AI reads
          them and proposes patterns for you to review.
        </p>
        <textarea
          className="field mono"
          aria-labelledby="rules-title"
          value={text}
          maxLength={100_000}
          spellCheck={false}
          readOnly={extract.isPending}
          placeholder={
            "In scope\n  *.example.com\n\nOut of scope\n  blog.example.com"
          }
          onChange={(event) => setText(event.target.value)}
        />
        <div className="rules-act">
          {extract.isPending ? (
            <>
              <p role="status">
                Your local AI is reading the rules… <Seconds />
              </p>
              <button
                type="button"
                className="btn ghost large"
                onClick={() => abort.current?.abort()}
              >
                Stop
              </button>
            </>
          ) : (
            <button
              type="button"
              className={`btn large ${draft.length ? "ghost" : "confirm"}`}
              disabled={!text.trim() || busy}
              onClick={() => extract.mutate()}
            >
              <Sparkles size={15} strokeWidth={2.25} aria-hidden="true" />
              {draft.length ? "Extract again" : "Extract patterns"}
            </button>
          )}
        </div>
        {extractFailed && (
          <p className="problem" role="alert">
            {errorMessage(extract.error)} Your text is kept. You can add
            patterns by hand, or try again.
          </p>
        )}
      </section>

      <section className="patterns" aria-labelledby="patterns-title">
        <div className="patterns-head">
          <h2 id="patterns-title">Patterns</h2>
          <button
            type="button"
            className="btn ghost"
            disabled={busy}
            onClick={() => {
              const rule = newRule({ pattern: "", classification: "in_scope" })
              setAdded(rule.key)
              edit([...draft, rule])
            }}
          >
            <Plus size={14} strokeWidth={2.5} aria-hidden="true" />
            Add pattern
          </button>
        </div>

        <div className="patterns-body">
          {extract.data?.length === 0 && (
            <p className="vacant" role="status">
              The AI found no hosts or paths in that text.
            </p>
          )}
          {!draft.length && !extract.isPending && (
            <div className="vacant">
              <p>
                No patterns yet. Extract them from the program rules, or add
                them by hand.
              </p>
              <p>
                Scope is optional: for a practice lab you can{" "}
                <Link to="/projects/$projectId" params={{ projectId }}>
                  go on without it
                </Link>
                .
              </p>
            </div>
          )}
          <ul>
            {draft.map((rule) => (
              <RuleRow
                key={rule.key}
                rule={rule}
                autoFocus={rule.key === added}
                invalid={
                  !!rule.pattern.trim() &&
                  problem.includes(`“${rule.pattern.trim()}”`)
                }
                onChange={(next) =>
                  edit(draft.map((r) => (r.key === next.key ? next : r)))
                }
                onRemove={() => edit(draft.filter((r) => r.key !== rule.key))}
              />
            ))}
          </ul>
          {extract.isPending && (
            <div className="skeleton" aria-hidden="true">
              <span />
              <span />
              <span />
            </div>
          )}
          {!!draft.length && (
            <p className="legend">
              Exclusions win over inclusions. Anything not listed, or left
              unclassified, is treated as out of scope. A path on its own
              applies to every in-scope host.
            </p>
          )}
        </div>

        <footer className="confirm-bar">
          {blocker.status === "blocked" ? (
            <>
              <p role="alert">Leave without confirming these changes?</p>
              <button
                type="button"
                className="btn danger large"
                onClick={blocker.proceed}
              >
                Discard and leave
              </button>
              <button
                type="button"
                className="btn ghost large"
                onClick={blocker.reset}
              >
                Keep editing
              </button>
            </>
          ) : removing ? (
            <>
              <p role="alert">
                {remove.isError
                  ? errorMessage(remove.error)
                  : "Remove the patterns and the pasted rules?"}
              </p>
              <button
                type="button"
                className="btn danger large"
                disabled={busy}
                onClick={() => remove.mutate()}
              >
                Remove scope
              </button>
              <button
                type="button"
                className="btn ghost large"
                onClick={() => setRemoving(false)}
              >
                Keep it
              </button>
            </>
          ) : (
            <>
              {problem ? (
                <p className="problem" role="alert">
                  {problem}
                </p>
              ) : (
                <p>{hint}</p>
              )}
              {saved.confirmed_at && (
                <button
                  type="button"
                  className="btn ghost large"
                  disabled={busy}
                  onClick={() => setRemoving(true)}
                >
                  Remove scope
                </button>
              )}
              {saved.confirmed_at && !dirty ? (
                <Link
                  to="/projects/$projectId"
                  params={{ projectId }}
                  className="btn confirm large"
                >
                  Open project
                </Link>
              ) : (
                <button
                  type="button"
                  className="btn confirm large"
                  disabled={!hasTarget || !dirty || busy}
                  onClick={() => confirm.mutate()}
                >
                  {confirm.isPending ? "Confirming…" : "Confirm scope"}
                </button>
              )}
            </>
          )}
        </footer>
      </section>
    </main>
  )
}

export function ScopeEditor({ projectId }: { projectId: string }) {
  const { data: project, error: missing } = useQuery(projectQuery(projectId))
  const { data: scope, error } = useQuery(scopeQuery(projectId))
  const failure = missing ?? error
  if (failure) {
    return (
      <main className="page">
        <div className="page-in">
          <h1>This scope can't be opened</h1>
          <p className="lede">{errorMessage(failure)}</p>
          <Link to="/" className="btn confirm large">
            See all projects
          </Link>
        </div>
      </main>
    )
  }
  if (!project || !scope) return null
  return <Editor key={projectId} projectId={projectId} saved={scope} />
}
