import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Index, String, UniqueConstraint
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


# ---------------------------------------------------------------------------
# Exchange: one request and its response, as captured by Burp.
# ---------------------------------------------------------------------------


class ExchangeBase(SQLModel):
    method: str
    host: str
    path: str
    status: int | None
    media_type: str
    # The source cut the message: what is stored is incomplete.
    request_truncated: bool
    response_truncated: bool
    # The comment written on the item in Burp.
    comment: str
    # None when the source does not say (Burp's official MCP server).
    secure: bool | None = None
    captured_at: datetime | None = None


class Exchange(ExchangeBase, table=True):
    __table_args__ = (
        UniqueConstraint("project_id", "position"),
        UniqueConstraint(
            "project_id", "burp_id", "captured_at", name="uq_exchange_burp_item"
        ),
        Index("ix_exchange_project_digest", "project_id", "digest"),
        Index("ix_exchange_project_path", "project_id", "path_hash"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id", ondelete="CASCADE")
    # Order of arrival within the project.
    position: int
    synced_at: datetime = Field(default_factory=get_datetime_utc)
    # Hash of request + response, to recognise what was already imported.
    digest: bytes
    # Hash of the path, to look for other copies of the same exchange. The path
    # itself can be longer than an index allows.
    path_hash: bytes
    # Burp's number for the item, meaningful only together with captured_at.
    burp_id: int | None = None


class ExchangeContent(SQLModel, table=True):
    """The raw messages, apart from the record so that lists stay light.

    Bytes and not text: traffic may hold NUL, which Postgres text refuses.
    """

    __tablename__ = "exchange_content"

    exchange_id: uuid.UUID = Field(
        foreign_key="exchange.id", ondelete="CASCADE", primary_key=True
    )
    request: bytes
    response: bytes | None


class ExchangeSummary(ExchangeBase):
    id: uuid.UUID
    position: int


class ExchangesPublic(SQLModel):
    data: list[ExchangeSummary]
    count: int


class ExchangeDetail(ExchangeSummary):
    synced_at: datetime
    request: str
    response: str | None
    # Set when the body is not text: its size, and the body is left out above.
    request_binary_size: int | None
    response_binary_size: int | None


class BurpSource(StrEnum):
    extension = "extension"
    mcp = "mcp"


class SyncResult(SQLModel):
    source: BurpSource
    # What Burp has.
    received: int
    added: int
    # Already here, but without the response or cut short: now whole.
    completed: int
    # Items Burp sent in a form that could not be read.
    unreadable: int


class BurpState(StrEnum):
    connected = "connected"
    unreachable = "unreachable"
    error = "error"


class BurpStatus(SQLModel):
    state: BurpState
    source: BurpSource | None = None
    detail: str | None = None


class Message(SQLModel):
    message: str
