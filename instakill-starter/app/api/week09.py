from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request
from pydantic import BaseModel, Field, field_validator

from app.db.database import get_connection
from app.repositories.post_repository import PostRepository
from app.services.funnyfy import FunnyfyLLMError, FunnyfyService
from app.services.moderation import ModerationService

router = APIRouter()


class FunnyfyRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)

    @field_validator("text")
    @classmethod
    def text_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Text must not be blank.")
        return value


class FunnyfyResponse(BaseModel):
    original: str
    rewritten: str
    style: str
    model: str


class PostRequest(BaseModel):
    user_id: int = Field(gt=0)
    content: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def content_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Content must not be blank.")
        return value


class PatchPostRequest(BaseModel):
    content: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def content_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Content must not be blank.")
        return value


class PostResponse(BaseModel):
    id: int
    user_id: int
    content: str
    spam_status: str
    created_at: str | None = None


class ModerationRequest(BaseModel):
    text: str = Field(min_length=1)

    @field_validator("text")
    @classmethod
    def text_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Text must not be blank.")
        return value


def get_moderation_service(request: Request) -> ModerationService:
    return request.app.state.moderation_service


def get_funnyfy_service(request: Request) -> FunnyfyService:
    return getattr(request.app.state, "funnyfy_service", FunnyfyService())


def get_post_repository(request: Request) -> PostRepository:
    return getattr(request.app.state, "post_repository", PostRepository())


def verdict_status(verdict: object) -> str:
    if verdict is None:
        return "unchecked"
    if isinstance(verdict, dict):
        is_spam = bool(verdict.get("is_spam"))
    else:
        is_spam = bool(getattr(verdict, "is_spam", False))
    return "spam" if is_spam else "ok"


@router.post("/funnyfy", response_model=FunnyfyResponse)
def funnyfy(
    body: FunnyfyRequest,
    service: Annotated[FunnyfyService, Depends(get_funnyfy_service)],
) -> FunnyfyResponse:
    try:
        return FunnyfyResponse.model_validate(service.funnyfy(body.text))
    except FunnyfyLLMError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.post("/posts", response_model=PostResponse)
def create_post(
    body: PostRequest,
    request: Request,
    repository: Annotated[PostRepository, Depends(get_post_repository)],
) -> PostResponse:
    with get_connection() as connection:
        exists = connection.execute(
            "SELECT 1 FROM user WHERE id = ?", (body.user_id,)
        ).fetchone()
    if not exists:
        raise HTTPException(status_code=404, detail="User not found.")

    active_filter = getattr(request.app.state, "active_spam_filter", None)
    if active_filter is None:
        spam_status = "unchecked"
    else:
        try:
            verdict = active_filter.check(body.content)
            spam_status = verdict_status(verdict)
        except Exception:
            spam_status = "unchecked"
    post = repository.create(body.user_id, body.content, spam_status)
    return PostResponse.model_validate(post.model_dump(mode="json"))


@router.patch("/posts/{post_id}", response_model=PostResponse)
def patch_post(
    post_id: Annotated[int, Path(gt=0)],
    body: PatchPostRequest,
    request: Request,
    repository: Annotated[PostRepository, Depends(get_post_repository)],
) -> PostResponse:
    existing = repository.get(post_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Post not found.")

    active_filter = getattr(request.app.state, "active_spam_filter", None)
    if active_filter is None:
        spam_status = "unchecked"
    else:
        try:
            verdict = active_filter.check(body.content)
            spam_status = verdict_status(verdict)
        except Exception:
            spam_status = "unchecked"
    post = repository.update_content(post_id, body.content, spam_status)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found.")
    return PostResponse.model_validate(post.model_dump(mode="json"))


@router.post("/moderation/check")
def moderation_check(
    body: ModerationRequest,
    service: Annotated[ModerationService, Depends(get_moderation_service)],
) -> dict:
    return service.check_both(body.text)
