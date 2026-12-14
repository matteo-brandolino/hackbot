import { CircleDashed, ShieldCheck } from "lucide-react"
import type { ProjectPublic } from "@/client"

/** Scope state as icon + words. "No scope" must never look like "in scope". */
export function ScopeStatus({ project }: { project: ProjectPublic }) {
  if (!project.scope_confirmed_at) {
    return (
      <span className="zone none">
        <CircleDashed size={14} strokeWidth={2.25} aria-hidden="true" />
        No scope defined
      </span>
    )
  }
  const { in_scope, out_of_scope, unclassified } = project.scope_counts
  return (
    <span className="zone">
      <ShieldCheck size={14} strokeWidth={2.25} aria-hidden="true" />
      Scope set: {in_scope} in, {out_of_scope} out
      {unclassified ? `, ${unclassified} unclassified` : ""}
    </span>
  )
}
