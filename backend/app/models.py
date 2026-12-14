import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import String
from sqlmodel import Field, SQLModel


def get_datetime_utc() -> datetime:
    return datetime.now(UTC)


# ---------------------------------------------------------------------------
# Project. The pattern to copy for new modules: shared Base, one model per
# input/output shape, one table model.
# ---------------------------------------------------------------------------


class ProjectBase(SQLModel):
    name: str = Field(min_length=1, max_length=120)


class ProjectCreate(ProjectBase):
    pass


class Project(ProjectBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime = Field(default_factory=get_datetime_utc)
    # Program rules exactly as pasted; injected into AI prompts later on.
    program_rules: str = ""
    # None means "no scope defined": nothing may be marked in or out of scope.
    scope_confirmed_at: datetime | None = None


class ScopeCounts(SQLModel):
    in_scope: int = 0
    out_of_scope: int = 0
    unclassified: int = 0


class ProjectPublic(ProjectBase):
    id: uuid.UUID
    created_at: datetime
    scope_confirmed_at: datetime | None
    scope_counts: ScopeCounts


class ProjectsPublic(SQLModel):
    data: list[ProjectPublic]
    count: int


# ---------------------------------------------------------------------------
# Scope. Only confirmed rules are ever stored; AI proposals travel back to the
# hunter and are not persisted.
# ---------------------------------------------------------------------------

MAX_PROGRAM_RULES = 100_000


class Classification(StrEnum):
    in_scope = "in_scope"
    out_of_scope = "out_of_scope"
    unclassified = "unclassified"


class ScopeRuleBase(SQLModel):
    pattern: str = Field(min_length=1, max_length=500)
    classification: Classification


class ScopeRule(ScopeRuleBase, table=True):
    __tablename__ = "scope_rule"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(
        foreign_key="project.id", ondelete="CASCADE", index=True
    )
    position: int
    # Stored as plain text: adding a value later needs no enum migration.
    classification: Classification = Field(sa_type=String(20))


class ScopeRuleInput(ScopeRuleBase):
    pass


class ScopeConfirm(SQLModel):
    program_rules: str = Field(default="", max_length=MAX_PROGRAM_RULES)
    rules: list[ScopeRuleInput] = Field(max_length=1000)


class ScopePublic(SQLModel):
    program_rules: str
    confirmed_at: datetime | None
    rules: list[ScopeRuleInput]


class ScopeExtract(SQLModel):
    program_rules: str = Field(min_length=1, max_length=MAX_PROGRAM_RULES)


class ProposalWarning(StrEnum):
    not_in_text = "not_in_text"
    invalid = "invalid"
    conflicting = "conflicting"


class ScopeProposal(ScopeRuleBase):
    warning: ProposalWarning | None = None


class ScopeProposals(SQLModel):
    proposals: list[ScopeProposal]


class ScopeCheck(SQLModel):
    url: str = Field(min_length=1, max_length=4000)


class Verdict(StrEnum):
    in_scope = "in_scope"
    out_of_scope = "out_of_scope"
    no_scope = "no_scope"


class ScopeCheckResult(SQLModel):
    verdict: Verdict
    # The rule that decided, when one did. None: the target is not listed.
    pattern: str | None = None


class Message(SQLModel):
    message: str
