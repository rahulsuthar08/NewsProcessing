"""Pydantic schemas with clean-then-validate semantics."""

from datetime import datetime
from typing import Annotated
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.article.enums import ArticleStatus


def _clean_required_string(value: object) -> str:
    if value is None:
        raise ValueError("Value is required")
    cleaned = " ".join(str(value).split())
    if not cleaned:
        raise ValueError("Value cannot be empty or whitespace only")
    return cleaned


def _clean_optional_string(value: object) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(str(value).split())
    return cleaned or None


def _clean_url(value: object) -> str:
    cleaned = _clean_required_string(value)
    parsed = urlparse(cleaned)

    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("URL must start with http:// or https://")
    if not parsed.netloc:
        raise ValueError("URL must include a valid host")

    return parsed._replace(fragment="").geturl()


class ArticleCreate(BaseModel):
    """Create-article request body. Fields are cleaned before validation completes."""

    company_name: Annotated[str, Field(min_length=1, max_length=255)]
    url: Annotated[str, Field(min_length=1, max_length=2048)]
    title: Annotated[str, Field(min_length=1, max_length=500)]
    content: Annotated[str, Field(min_length=1)]
    summary: str | None = None
    status: ArticleStatus = ArticleStatus.PENDING

    @field_validator("company_name", "title", "content", mode="before")
    @classmethod
    def clean_required_fields(cls, value: object) -> str:
        return _clean_required_string(value)

    @field_validator("url", mode="before")
    @classmethod
    def clean_and_normalize_url(cls, value: object) -> str:
        return _clean_url(value)

    @field_validator("summary", mode="before")
    @classmethod
    def clean_optional_summary(cls, value: object) -> str | None:
        return _clean_optional_string(value)

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value: object) -> ArticleStatus | object:
        if value is None:
            return ArticleStatus.PENDING
        if isinstance(value, ArticleStatus):
            return value
        if isinstance(value, str):
            return ArticleStatus.from_str(value)
        return value

    @model_validator(mode="after")
    def ensure_cleaned_values(self) -> "ArticleCreate":
        """Final guard so empty values after cleaning never reach persistence."""
        if not self.company_name.strip():
            raise ValueError("company_name cannot be empty after cleaning")
        if not self.url.strip():
            raise ValueError("url cannot be empty after cleaning")
        if not self.title.strip():
            raise ValueError("title cannot be empty after cleaning")
        if not self.content.strip():
            raise ValueError("content cannot be empty after cleaning")
        return self


class ArticleResponse(BaseModel):
    """Serialized article response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    company_name: str
    url: str
    title: str
    content: str
    summary: str | None
    status: ArticleStatus
    created_at: datetime


class ArticleListResponse(BaseModel):
    """Paginated list wrapper for article collections."""

    total: int
    page: int
    page_size: int
    total_pages: int
    items: list[ArticleResponse]


class ErrorResponse(BaseModel):
    """Standard error payload for non-validation failures."""

    detail: str
    error_code: str | None = None
