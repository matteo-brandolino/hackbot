import type {
  Classification,
  ProposalWarning,
  ScopeProposal,
  ScopeRuleInput,
} from "@/client"
import { labelOf } from "./classification"

/** A pattern being reviewed. Nothing here is in effect until confirmed. */
export interface DraftRule {
  key: string
  pattern: string
  classification: Classification
  /** Why this row deserves a look before confirming. */
  warning?: string
}

const WARNINGS: Record<ProposalWarning, string> = {
  not_in_text: "Check this: it isn't written in the pasted rules",
  invalid: "Check this: not a valid host or path pattern",
  conflicting: "Check this: the AI read it both ways",
}

export const newRule = (rule: Omit<DraftRule, "key">): DraftRule => ({
  key: crypto.randomUUID(),
  ...rule,
})

export const fromSaved = (rules: ScopeRuleInput[]) => rules.map(newRule)

export const toRules = (draft: DraftRule[]): ScopeRuleInput[] =>
  draft
    .map(({ pattern, classification }) => ({
      pattern: pattern.trim(),
      classification,
    }))
    .filter((rule) => rule.pattern)

/**
 * Add the AI's proposals without undoing the hunter's work: rows already in the
 * list keep their classification, and a disagreement becomes a warning.
 */
export function mergeProposals(
  draft: DraftRule[],
  proposals: ScopeProposal[],
): DraftRule[] {
  const merged = draft.filter((rule) => rule.pattern.trim())
  for (const proposal of proposals) {
    const { pattern, classification } = proposal
    const index = merged.findIndex((r) => r.pattern.trim() === pattern)
    if (index < 0) {
      merged.push(
        newRule({
          pattern,
          classification,
          warning: proposal.warning ? WARNINGS[proposal.warning] : undefined,
        }),
      )
    } else if (merged[index].classification !== classification) {
      merged[index] = {
        ...merged[index],
        warning: `Check this: the AI now reads it as ${labelOf(classification).toLowerCase()}`,
      }
    }
  }
  return merged
}
