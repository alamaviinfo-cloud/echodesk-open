"""Survey errors: an `error.surveys.*` code, its HTTP status and, for answers and definitions, the question
(or section) key at fault — answered as `{"detail": code, "question_key": key}` by the routes' `run`."""

from asgiref.sync import sync_to_async
from fastapi.responses import JSONResponse


class SurveyError(Exception):
    def __init__(self, code: str, status: int = 400, question_key: str = ""):
        super().__init__(code)
        self.code = code if code.startswith("error.") else f"error.surveys.{code}"
        self.status = status
        self.question_key = question_key


def error_response(exc: SurveyError) -> JSONResponse:
    content = {"detail": exc.code}
    if exc.question_key:
        content["question_key"] = exc.question_key
    return JSONResponse(status_code=exc.status, content=content)


async def run(fn, *args, **kwargs):
    """A sync service through sync_to_async; its SurveyError becomes the JSON answer."""
    try:
        return await sync_to_async(fn)(*args, **kwargs)
    except SurveyError as exc:
        return error_response(exc)
