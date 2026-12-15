from typing import Any

from fastapi import APIRouter

from app.api.deps import LLMDep, LLMSettingsDep, SessionDep
from app.llm import LLMError, LLMUnavailable
from app.models import LLMSettings, LLMSettingsInput, LLMState, LLMStatus

router = APIRouter(prefix="/llm", tags=["llm"])


@router.get("/settings", response_model=LLMSettingsInput)
def read_settings(chosen: LLMSettingsDep) -> Any:
    """
    Which AI is used, for every project.
    """
    return chosen


@router.put("/settings", response_model=LLMSettingsInput)
def save_settings(session: SessionDep, body: LLMSettingsInput) -> Any:
    """
    Change address, model and context size of the AI.
    """
    session.merge(LLMSettings(id=1, **body.model_dump()))
    session.commit()
    return body


@router.get("/status", response_model=LLMStatus)
def read_status(llm: LLMDep) -> Any:
    """
    Whether the AI answers, and the models it has. Loads nothing.
    """
    try:
        models = llm.models()
    except LLMUnavailable as error:
        return LLMStatus(state=LLMState.unreachable, detail=str(error))
    except LLMError as error:
        return LLMStatus(state=LLMState.error, detail=str(error))
    if llm.model not in models:
        detail = f"It is reachable, but it does not have the model {llm.model}."
        return LLMStatus(state=LLMState.no_model, detail=detail, models=models)
    return LLMStatus(
        state=LLMState.ready, models=models, loaded_context=llm.loaded_context()
    )
