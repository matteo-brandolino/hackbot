import { Ban, ShieldAlert, ShieldCheck } from "lucide-react"
import type { EndpointScope } from "@/client"

const MARKS = {
  in_scope: { label: "In scope", icon: ShieldCheck },
  out_of_scope: { label: "Out of scope", icon: Ban },
  mixed: { label: "Partly in scope", icon: ShieldAlert },
} as const

/** Nothing when the project has no confirmed scope. */
export function ScopeMark({ scope }: { scope: EndpointScope }) {
  if (scope === "no_scope") return null
  const { label, icon: Icon } = MARKS[scope]
  return (
    <span className={`smark ${scope}`}>
      <Icon size={14} strokeWidth={2.25} aria-hidden="true" />
      {label}
    </span>
  )
}
