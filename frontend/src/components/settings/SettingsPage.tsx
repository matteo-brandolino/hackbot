import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useRouter } from "@tanstack/react-router"
import { ArrowLeft, CircleCheck, TriangleAlert } from "lucide-react"
import { useState } from "react"
import { type LLMSettingsInput, type LLMStatus, LlmService } from "@/client"
import { errorMessage, llmSettingsQuery, llmStatusQuery } from "@/lib/api"

function Status({
  status,
  contextTokens,
}: {
  status: LLMStatus
  contextTokens: number
}) {
  const loaded = status.loaded_context
  const short = !!loaded && loaded < contextTokens
  if (status.state === "ready" && !short) {
    return (
      <p className="aistate ready">
        <CircleCheck size={16} strokeWidth={2.25} aria-hidden="true" />
        Ready: it answers, and it has this model.
      </p>
    )
  }
  return (
    <p className="aistate">
      <TriangleAlert size={16} strokeWidth={2.25} aria-hidden="true" />
      {short
        ? `Ollama is running this model with a context of ${loaded.toLocaleString()} tokens. Long prompts would be cut: raise it in Ollama, or write that number here.`
        : status.detail}
    </p>
  )
}

function Form({ saved }: { saved: LLMSettingsInput }) {
  const queryClient = useQueryClient()
  const [draft, setDraft] = useState(saved)
  const status = useQuery(llmStatusQuery)
  const save = useMutation({
    mutationFn: async () =>
      (await LlmService.saveSettings({ body: draft })).data,
    onSuccess: (stored) => {
      queryClient.setQueryData(llmSettingsQuery.queryKey, stored)
      setDraft(stored)
      return queryClient.resetQueries({ queryKey: llmStatusQuery.queryKey })
    },
  })
  const edit = (change: Partial<LLMSettingsInput>) => {
    setDraft({ ...draft, ...change })
    save.reset()
  }
  const changed = JSON.stringify(draft) !== JSON.stringify(saved)
  const models = status.data?.models ?? []

  return (
    <form
      className="aiform"
      onSubmit={(event) => {
        event.preventDefault()
        save.mutate()
      }}
    >
      <label>
        Address
        <input
          className="field mono"
          value={draft.base_url}
          maxLength={500}
          required
          autoComplete="off"
          spellCheck={false}
          placeholder="http://192.168.1.10:11434"
          onChange={(event) => edit({ base_url: event.target.value })}
        />
        <small>
          Ollama, or any server with the OpenAI API. What the AI tasks send goes
          there, so keep it on a machine you trust.
        </small>
      </label>
      <label>
        Model
        <input
          className="field mono"
          list="ai-models"
          value={draft.model}
          maxLength={200}
          required
          autoComplete="off"
          spellCheck={false}
          onChange={(event) => edit({ model: event.target.value })}
        />
        <datalist id="ai-models">
          {models.map((model) => (
            <option key={model} value={model} />
          ))}
        </datalist>
        {models.length > 0 && (
          <small>Available there: {models.join(", ")}</small>
        )}
      </label>
      <label>
        Context, in tokens
        <input
          className="field mono"
          type="number"
          min={2048}
          max={2_000_000}
          required
          value={draft.context_tokens || ""}
          onChange={(event) =>
            edit({ context_tokens: Number(event.target.value) })
          }
        />
        <small>
          How much the model reads and writes in one call. Longer prompts are
          split or refused, never cut.
        </small>
      </label>
      {save.isError && (
        <p className="problem" role="alert">
          {errorMessage(save.error)}
        </p>
      )}
      <div className="aiform-act">
        {changed ? (
          <button
            type="submit"
            className="btn confirm large"
            disabled={save.isPending}
          >
            Save
          </button>
        ) : (
          <button
            type="button"
            className="btn ghost large"
            disabled={status.isFetching}
            onClick={() => status.refetch()}
          >
            {status.isFetching ? "Checking…" : "Check again"}
          </button>
        )}
        <div role="status">
          {!changed && status.error && (
            <p className="problem">{errorMessage(status.error)}</p>
          )}
          {!changed && status.data && !status.isFetching && (
            <Status status={status.data} contextTokens={saved.context_tokens} />
          )}
        </div>
      </div>
    </form>
  )
}

export function SettingsPage() {
  const { data, error } = useQuery(llmSettingsQuery)
  const router = useRouter()
  return (
    <main className="page">
      <div className="page-in">
        <button
          type="button"
          className="back backbtn"
          onClick={() =>
            router.history.canGoBack()
              ? router.history.back()
              : router.navigate({ to: "/" })
          }
        >
          <ArrowLeft size={15} strokeWidth={2.25} aria-hidden="true" />
          Back
        </button>
        <h1>Local AI</h1>
        <p className="lede">
          It proposes the scope patterns and the areas of the map, in every
          project. Everything else works without it.
        </p>
        {error && (
          <p className="problem" role="alert">
            {errorMessage(error)}
          </p>
        )}
        {data && <Form saved={data} />}
      </div>
    </main>
  )
}
