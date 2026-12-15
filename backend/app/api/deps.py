import uuid
from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlmodel import Session

from app.burp import Burp, get_burp
from app.core.config import settings
from app.core.db import engine
from app.llm import LLMClient, LLMError, LLMPromptTooLong, LLMUnavailable
from app.models import LLMSettings, LLMSettingsInput, Project


def get_db() -> Generator[Session]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]


def get_llm_settings(session: SessionDep) -> LLMSettingsInput:
    """Those saved, or the defaults from the environment."""
    saved = session.get(LLMSettings, 1)
    if saved:
        return LLMSettingsInput.model_validate(saved)
    return LLMSettingsInput(
        base_url=settings.LLM_BASE_URL,
        model=settings.LLM_MODEL,
        context_tokens=settings.LLM_CONTEXT_TOKENS,
    )


LLMSettingsDep = Annotated[LLMSettingsInput, Depends(get_llm_settings)]


def get_llm(chosen: LLMSettingsDep) -> LLMClient:
    return LLMClient(**chosen.model_dump(), api_key=settings.LLM_API_KEY)


LLMDep = Annotated[LLMClient, Depends(get_llm)]
BurpDep = Annotated[Burp, Depends(get_burp)]


def get_project(session: SessionDep, project_id: uuid.UUID) -> Project:
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


ProjectDep = Annotated[Project, Depends(get_project)]


def llm_problem(error: LLMError) -> HTTPException:
    status = 502
    if isinstance(error, LLMUnavailable):
        status = 503
    elif isinstance(error, LLMPromptTooLong):
        status = 422
    return HTTPException(status_code=status, detail=str(error))
