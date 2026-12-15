"""POST /runs/{id}/answer: deliver the user's answer to the question a run is waiting on (BACKEND-API-045)."""

from typing import Annotated

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, StringConstraints

from src.agent.questions import QuestionBroker
from src.store.sqlite import Store


class Answer(BaseModel):
    answer: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]


def make_question_router(store: Store, broker: QuestionBroker) -> APIRouter:
    router = APIRouter()

    @router.post("/runs/{run_id}/answer", status_code=202)
    async def answer(run_id: str, body: Answer) -> Response:
        if store.get_run(run_id) is None:
            raise HTTPException(404, f"run {run_id} not found")
        if not broker.answer(run_id, body.answer):
            raise HTTPException(409, "the run is not waiting for an answer")
        return Response(status_code=202)

    return router
