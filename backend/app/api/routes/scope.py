from typing import Any

from fastapi import APIRouter, HTTPException
from sqlmodel import Session, col, delete, select

from app.api.deps import LLMDep, ProjectDep, SessionDep
from app.llm import LLMError, LLMUnavailable
from app.models import (
    Classification,
    Project,
    ScopeCheck,
    ScopeCheckResult,
    ScopeConfirm,
    ScopeExtract,
    ScopeProposals,
    ScopePublic,
    ScopeRule,
    ScopeRuleInput,
    Verdict,
    get_datetime_utc,
)
from app.scope import InvalidPattern, evaluate, parse_pattern
from app.scope_extraction import extract_scope

router = APIRouter(prefix="/projects/{project_id}/scope", tags=["scope"])


def _confirmed_rules(session: Session, project: Project) -> list[ScopeRuleInput]:
    statement = (
        select(ScopeRule)
        .where(ScopeRule.project_id == project.id)
        .order_by(col(ScopeRule.position))
    )
    return [ScopeRuleInput.model_validate(rule) for rule in session.exec(statement)]


def _to_public(session: Session, project: Project) -> ScopePublic:
    return ScopePublic(
        program_rules=project.program_rules,
        confirmed_at=project.scope_confirmed_at,
        rules=_confirmed_rules(session, project),
    )


@router.get("/", response_model=ScopePublic)
def read_scope(session: SessionDep, project: ProjectDep) -> Any:
    """
    The pasted program rules and the confirmed patterns.
    """
    return _to_public(session, project)


@router.post("/extract", response_model=ScopeProposals)
def extract(
    session: SessionDep, project: ProjectDep, llm: LLMDep, body: ScopeExtract
) -> Any:
    """
    Store the pasted rules and ask the local AI for patterns.

    The answer is a proposal: the confirmed scope does not change.
    """
    # Saved first, so the text survives an AI that is offline. The commit also
    # frees the database connection during the slow call.
    project.program_rules = body.program_rules
    session.add(project)
    session.commit()
    try:
        return ScopeProposals(proposals=extract_scope(llm, body.program_rules))
    except LLMUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except LLMError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@router.put("/", response_model=ScopePublic)
def confirm_scope(session: SessionDep, project: ProjectDep, body: ScopeConfirm) -> Any:
    """
    Confirm the scope: these patterns replace the current ones and take effect.
    """
    rules: dict[str, Classification] = {}
    has_target = False
    for rule in body.rules:
        try:
            parsed = parse_pattern(rule.pattern)
        except InvalidPattern as error:
            raise HTTPException(
                status_code=422,
                detail=f"“{rule.pattern}” is not a valid host or path pattern",
            ) from error
        pattern = str(parsed)
        if rules.setdefault(pattern, rule.classification) != rule.classification:
            raise HTTPException(
                status_code=422,
                detail=f"“{pattern}” is listed twice with different classifications",
            )
        if rule.classification == Classification.in_scope:
            has_target |= bool(parsed.host or parsed.network)
    if not has_target:
        raise HTTPException(
            status_code=422, detail="Mark at least one host as in scope"
        )

    session.exec(delete(ScopeRule).where(col(ScopeRule.project_id) == project.id))
    for position, (pattern, classification) in enumerate(rules.items()):
        session.add(
            ScopeRule(
                project_id=project.id,
                position=position,
                pattern=pattern,
                classification=classification,
            )
        )
    project.program_rules = body.program_rules
    project.scope_confirmed_at = get_datetime_utc()
    session.add(project)
    session.commit()
    return _to_public(session, project)


@router.delete("/", response_model=ScopePublic)
def remove_scope(session: SessionDep, project: ProjectDep) -> Any:
    """
    Remove the scope: patterns and pasted rules. Back to "no scope defined".
    """
    session.exec(delete(ScopeRule).where(col(ScopeRule.project_id) == project.id))
    project.program_rules = ""
    project.scope_confirmed_at = None
    session.add(project)
    session.commit()
    return _to_public(session, project)


@router.post("/check", response_model=ScopeCheckResult)
def check_url(session: SessionDep, project: ProjectDep, body: ScopeCheck) -> Any:
    """
    Evaluate a URL against the confirmed scope.
    """
    if project.scope_confirmed_at is None:
        return ScopeCheckResult(verdict=Verdict.no_scope)
    try:
        verdict, pattern = evaluate(_confirmed_rules(session, project), body.url)
    except ValueError as error:
        raise HTTPException(status_code=422, detail="That is not a URL") from error
    return ScopeCheckResult(verdict=verdict, pattern=pattern)
