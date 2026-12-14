import { useMutation } from "@tanstack/react-query"
import { Ban, CircleDashed, ShieldCheck } from "lucide-react"
import { useState } from "react"
import { type ScopeCheckResult, ScopeService } from "@/client"
import { errorMessage } from "@/lib/api"

function Answer({ result }: { result: ScopeCheckResult }) {
  if (result.verdict === "no_scope") {
    return (
      <p className="verdict">
        <CircleDashed size={16} strokeWidth={2.25} aria-hidden="true" />
        No scope defined
      </p>
    )
  }
  const inside = result.verdict === "in_scope"
  const Icon = inside ? ShieldCheck : Ban
  return (
    <p className={`verdict ${result.verdict}`}>
      <Icon size={16} strokeWidth={2.25} aria-hidden="true" />
      <strong>{inside ? "In scope" : "Out of scope"}</strong>
      {result.pattern ? (
        <span>
          because of <code>{result.pattern}</code>
        </span>
      ) : (
        <span>because no in-scope pattern covers it</span>
      )}
    </p>
  )
}

/** Ask the confirmed scope about one URL. */
export function ScopeCheck({ projectId }: { projectId: string }) {
  const [url, setUrl] = useState("")
  const check = useMutation({
    mutationFn: async () =>
      (
        await ScopeService.checkUrl({
          path: { project_id: projectId },
          body: { url: url.trim() },
        })
      ).data,
  })

  return (
    <form
      className="check"
      onSubmit={(event) => {
        event.preventDefault()
        if (url.trim()) check.mutate()
      }}
    >
      <label htmlFor="check-url">Check a URL</label>
      <div className="create-row">
        <input
          id="check-url"
          className="field mono"
          value={url}
          autoComplete="off"
          spellCheck={false}
          placeholder="https://"
          onChange={(event) => {
            setUrl(event.target.value)
            check.reset()
          }}
        />
        <button
          type="submit"
          className="btn ghost large"
          disabled={!url.trim() || check.isPending}
        >
          Check
        </button>
      </div>
      <div aria-live="polite" className="check-answer">
        {check.data && <Answer result={check.data} />}
        {check.isError && (
          <p className="problem">{errorMessage(check.error)}</p>
        )}
      </div>
    </form>
  )
}
