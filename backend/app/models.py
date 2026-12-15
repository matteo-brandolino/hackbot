import re
import uuid
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import field_validator
from sqlalchemy import ARRAY, Index, String, UniqueConstraint
from sqlmodel import Field, SQLModel

from app import noise

HUMAN = "human"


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
    # Noise filter: see app/exclusion.py.
    excluded_extensions: list[str] = Field(
        default_factory=lambda: list(noise.EXTENSIONS), sa_type=ARRAY(String)
    )
    excluded_hosts: list[str] = Field(
        default_factory=lambda: list(noise.HOSTS), sa_type=ARRAY(String)
    )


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
# Settings of the AI: one row, for the whole app.
# ---------------------------------------------------------------------------


class LLMSettingsInput(SQLModel):
    base_url: str = Field(max_length=500)
    model: str = Field(min_length=1, max_length=200)
    # What the model can read and write in one call.
    context_tokens: int = Field(ge=2048, le=2_000_000)

    @field_validator("base_url")
    @classmethod
    def is_address(cls, value: str) -> str:
        if not re.fullmatch(r"https?://[^\s/?#]+[^\s?#]*", value.strip()):
            raise ValueError("Write an address such as http://192.168.1.10:11434")
        return value.strip().rstrip("/").removesuffix("/v1")


class LLMSettings(LLMSettingsInput, table=True):
    __tablename__ = "llm_settings"

    id: int = Field(default=1, primary_key=True)


class LLMState(StrEnum):
    ready = "ready"
    # Reachable, but it does not have the chosen model.
    no_model = "no_model"
    unreachable = "unreachable"
    error = "error"


class LLMStatus(SQLModel):
    state: LLMState
    detail: str | None = None
    models: list[str] = []
    # When lower than the one in the settings, long prompts would be cut.
    loaded_context: int | None = None


# ---------------------------------------------------------------------------
# Exclusion: what a sync leaves in Burp, and what is hidden if already stored.
# ---------------------------------------------------------------------------


class Exclusion(StrEnum):
    scope = "scope"
    host = "host"
    asset = "asset"


class FilterInput(SQLModel):
    extensions: list[str] = Field(max_length=500)
    hosts: list[str] = Field(max_length=2000)


class FilterPublic(FilterInput):
    default_extensions: list[str]
    default_hosts: list[str]
    # Exchanges stored earlier that this filter, or the scope, now hides.
    hidden: int


class LeftOut(SQLModel):
    scope: int
    host: int
    asset: int


# ---------------------------------------------------------------------------
# The map: logical endpoints, grouped in functional areas. See app/app_map.py.
# ---------------------------------------------------------------------------


class FunctionalArea(SQLModel, table=True):
    __tablename__ = "functional_area"
    __table_args__ = (UniqueConstraint("project_id", "host", "prefix"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id", ondelete="CASCADE")
    name: str
    position: int
    # Which traffic lands here by itself; None for an area created by hand.
    host: str | None = None
    prefix: str | None = None
    # Renamed by hand: kept even when empty.
    edited: bool = False
    # Kept, so that the next sync does not create it again.
    removed: bool = False


class Endpoint(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("project_id", "key"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id", ondelete="CASCADE")
    area_id: uuid.UUID | None = Field(
        default=None, foreign_key="functional_area.id", ondelete="SET NULL", index=True
    )
    host: str
    # With placeholders, and without query: /user/{id}
    path: str
    key: bytes
    # The area the AI proposes, until the hunter decides.
    suggested_area: str | None = None
    # The path was written by hand: matching traffic goes here.
    pinned: bool = False
    # The area was chosen by hand.
    placed: bool = False
    # Kept, so that the next sync does not create it again.
    removed: bool = False


class EndpointScope(StrEnum):
    no_scope = "no_scope"
    in_scope = "in_scope"
    out_of_scope = "out_of_scope"
    # Some of its requests are in scope and some are not.
    mixed = "mixed"


class EndpointSummary(SQLModel):
    id: uuid.UUID
    area_id: uuid.UUID | None
    host: str
    path: str
    methods: list[str]
    # Requests captured, repeated ones included.
    hits: int
    scope: EndpointScope
    # On the endpoint and on its requests.
    notes: int
    # From the AI, to be decided on.
    suggested_notes: int


class AreaPublic(SQLModel):
    id: uuid.UUID
    name: str
    host: str | None
    # Only files that are read: listed last.
    static: bool
    notes: int
    endpoints: list[EndpointSummary]


class MapPublic(SQLModel):
    areas: list[AreaPublic]
    # In no area: theirs was deleted.
    loose: list[EndpointSummary]
    removed: list[EndpointSummary]


# ---------------------------------------------------------------------------
# Notes, at every level of a project. See app/notes.py.
# ---------------------------------------------------------------------------


class NoteLevel(StrEnum):
    project = "project"
    area = "area"
    endpoint = "endpoint"
    exchange = "exchange"


class NoteStatus(StrEnum):
    # From the AI, until the hunter promotes or dismisses it.
    suggestion = "suggestion"
    confirmed = "confirmed"


class NoteInput(SQLModel):
    # Markdown.
    body: str = Field(max_length=100_000)

    @field_validator("body")
    @classmethod
    def has_text(cls, value: str) -> str:
        value = value.replace("\x00", "").strip()
        if not value:
            raise ValueError("Write something in the note")
        return value


class NoteCreate(NoteInput):
    level: NoteLevel
    target_id: uuid.UUID


class NoteAsk(SQLModel):
    level: NoteLevel
    target_id: uuid.UUID
    question: str = Field(default="", max_length=2000)


class Note(SQLModel, table=True):
    __table_args__ = (Index("ix_note_target", "project_id", "level", "target_id"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id", ondelete="CASCADE")
    level: NoteLevel = Field(sa_type=String(10))
    # A row of the table of that level: no foreign key can say so, and the code
    # that removes such rows has to move their notes first.
    target_id: uuid.UUID
    body: str
    # "human", or the name of a model.
    author: str = HUMAN
    status: NoteStatus = Field(
        default=NoteStatus.confirmed,
        sa_type=String(10),
        sa_column_kwargs={"server_default": "confirmed"},
    )
    # What the AI did not see of the traffic it comments on.
    left_out: str | None = None
    created_at: datetime = Field(default_factory=get_datetime_utc)
    edited_at: datetime | None = None


class NotePublic(SQLModel):
    id: uuid.UUID
    level: NoteLevel
    target_id: uuid.UUID
    # What it is about, in words: the name of an area, the path of an endpoint.
    target: str
    body: str
    author: str
    status: NoteStatus
    left_out: str | None
    created_at: datetime
    edited_at: datetime | None


class NotesPublic(SQLModel):
    # On the thing itself, oldest first.
    data: list[NotePublic]
    # On what it contains, newest first. For a request: on its other captures.
    related: list[NotePublic]


class SuggestedArea(SQLModel):
    name: str
    # The map already has an area with this name.
    existing: bool
    endpoints: list[EndpointSummary]


class SuggestionsPublic(SQLModel):
    areas: list[SuggestedArea]


class ParameterPlace(StrEnum):
    path = "path"
    query = "query"
    body = "body"


class Parameter(SQLModel):
    place: ParameterPlace
    name: str
    values: list[str]


class EndpointDetail(EndpointSummary):
    removed: bool
    parameters: list[Parameter]


class AreaInput(SQLModel):
    name: str = Field(min_length=1, max_length=120)

    @field_validator("name", mode="before")
    @classmethod
    def strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class AcceptedArea(AreaInput):
    endpoint_ids: list[uuid.UUID] = Field(min_length=1, max_length=5000)


class SuggestionsReview(SQLModel):
    """What the hunter decided. Suggestions in neither list stay open."""

    accept: list[AcceptedArea] = []
    dismiss: list[uuid.UUID] = []


class EndpointCreate(SQLModel):
    host: str = Field(min_length=1, max_length=260)
    path: str = Field(max_length=2000)
    area_id: uuid.UUID | None = None


class EndpointUpdate(SQLModel):
    """Only the fields sent are changed."""

    path: str | None = Field(default=None, max_length=2000)
    area_id: uuid.UUID | None = None
    removed: bool | None = None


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
        Index("ix_exchange_project_dedup", "project_id", "dedup_key"),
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
    # Same method, host, path with query, and request body: the same request,
    # captured again. Listed once, every capture is kept.
    dedup_key: bytes
    # None for noise, which is not on the map.
    endpoint_id: uuid.UUID | None = Field(
        default=None, foreign_key="endpoint.id", ondelete="SET NULL", index=True
    )
    excluded_by: Exclusion | None = Field(default=None, sa_type=String(10))
    # Size of a media body that was not stored.
    response_omitted_size: int | None = None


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
    # How many times this request was captured.
    hits: int
    # On any of its captures.
    notes: int
    suggested_notes: int


class ExchangesPublic(SQLModel):
    data: list[ExchangeSummary]
    count: int
    # Captures stored but excluded by the filter or the scope.
    hidden: int


class Capture(SQLModel):
    id: uuid.UUID
    status: int | None
    time: datetime


class ExchangeDetail(ExchangeSummary):
    synced_at: datetime
    request: str
    response: str | None
    # Set when the body is not text: its size, and the body is left out above.
    request_binary_size: int | None
    response_binary_size: int | None
    response_omitted_size: int | None
    excluded_by: Exclusion | None
    endpoint_id: uuid.UUID | None
    # Every capture of this request, this one included, newest first.
    captures: list[Capture]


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
    # Not imported, because of the scope or the noise filter. Still in Burp.
    left_out: LeftOut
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
