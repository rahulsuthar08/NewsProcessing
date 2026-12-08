"""Article HTTP endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.article.enums import ArticleStatus
from app.article.schemas import ArticleCreate, ArticleListResponse, ArticleResponse, ErrorResponse
from app.article.service import create_article, list_articles
from app.core.database import get_db
from app.core.exceptions import InvalidQueryParameterError
from app.core.logger import get_logger
from app.celery_worker.tasks import classify_article

logger = get_logger("article.router")

router = APIRouter(prefix="/articles", tags=["Articles"])


def _parse_status_filter(status_value: str | None) -> ArticleStatus | None:
    if status_value is None:
        return None

    cleaned = " ".join(status_value.split())
    if not cleaned:
        raise InvalidQueryParameterError("status query parameter cannot be empty")

    try:
        return ArticleStatus.from_str(cleaned)
    except ValueError as exc:
        raise InvalidQueryParameterError(str(exc)) from exc


def _clean_company_name_filter(company_name: str | None) -> str | None:
    if company_name is None:
        return None

    cleaned = " ".join(company_name.split())
    if not cleaned:
        raise InvalidQueryParameterError("company_name query parameter cannot be empty")
    return cleaned


@router.post(
    "",
    response_model=ArticleResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_409_CONFLICT: {"model": ErrorResponse, "description": "URL already exists"},
        status.HTTP_422_UNPROCESSABLE_ENTITY: {"description": "Validation error after cleaning"},
        status.HTTP_500_INTERNAL_SERVER_ERROR: {"model": ErrorResponse},
    },
    summary="Create a news article",
)
def create_article_endpoint(
    payload: ArticleCreate,
    db: Session = Depends(get_db),
) -> ArticleResponse:
    """
    Create an article.

    Input is cleaned (trim / normalize) before validation. Duplicate URLs return 409.
    """
    logger.debug("Create article | url=%s | company=%s", payload.url, payload.company_name)
    article = create_article(db, payload)
    return ArticleResponse.model_validate(article)


@router.get(
    "",
    response_model=ArticleListResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse, "description": "Invalid query filter"},
        status.HTTP_500_INTERNAL_SERVER_ERROR: {"model": ErrorResponse},
    },
    summary="List news articles",
)
def list_articles_endpoint(
    status_filter: str | None = Query(
        default=None,
        alias="status",
        description="Case-insensitive status filter (Pending, Processing, Completed, Failed)",
    ),
    company_name: str | None = Query(
        default=None,
        description="Case-insensitive exact match on company_name",
    ),
    page: int = Query(
        default=1,
        ge=1,
        description="Page number (1-based)",
    ),
    page_size: int = Query(
        default=10,
        ge=1,
        le=100,
        description="Number of items per page (max 100)",
    ),
    db: Session = Depends(get_db),
) -> ArticleListResponse:
    """Return paginated serialized articles with optional status and company_name filters."""
    parsed_status = _parse_status_filter(status_filter)
    cleaned_company = _clean_company_name_filter(company_name)

    return list_articles(
        db,
        status=parsed_status,
        company_name=cleaned_company,
        page=page,
        page_size=page_size,
    )


@router.post("/{id}/process")
def enqueue_article_processing(id: int):
    task = classify_article.delay(id)
    return {"message": "Task queued", "task_id": task.id}