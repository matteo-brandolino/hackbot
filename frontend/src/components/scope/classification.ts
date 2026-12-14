import { Ban, CircleHelp, ShieldCheck } from "lucide-react"
import type { Classification } from "@/client"

export const CLASSIFICATIONS = [
  { value: "in_scope", label: "In scope", icon: ShieldCheck },
  { value: "out_of_scope", label: "Out of scope", icon: Ban },
  { value: "unclassified", label: "Unclassified", icon: CircleHelp },
] as const satisfies { value: Classification; label: string; icon: unknown }[]

export const labelOf = (value: Classification) =>
  CLASSIFICATIONS.find((item) => item.value === value)!.label
