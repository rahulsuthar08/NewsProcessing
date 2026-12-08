"""Business logic / persistence for articles."""

from math import ceil

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.article.enums import ArticleStatus
from app.article.models import Article
from app.article.schemas import ArticleCreate, ArticleListResponse, ArticleResponse
from app.core.exceptions import ArticleAlreadyExistsError
from app.core.logger import get_logger

logger = get_logger("article.service")


def create_article(db: Session, article_in: ArticleCreate) -> Article:
    """Create an article with API-level and DB-level URL uniqueness checks."""
    existing = db.scalar(select(Article).where(Article.url == article_in.url))
    if existing is not None:
        raise ArticleAlreadyExistsError(article_in.url)

    article = Article(
        company_name=article_in.company_name,
        url=article_in.url,
        title=article_in.title,
        content=article_in.content,
        summary=article_in.summary,
        status=article_in.status,
    )
    db.add(article)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        logger.warning("IntegrityError on create | url=%s", article_in.url)
        raise ArticleAlreadyExistsError(article_in.url) from None

    db.refresh(article)
    logger.info(
        "Article created | id=%s | url=%s | status=%s",
        article.id,
        article.url,
        article.status.value,
    )
    return article


def _build_article_filters(
    status: ArticleStatus | None = None,
    company_name: str | None = None,
):
    filters = []
    if status is not None:
        filters.append(Article.status == status)
    if company_name is not None:
        filters.append(func.lower(Article.company_name) == company_name.lower())
    return filters


def list_articles(
    db: Session,
    status: ArticleStatus | None = None,
    company_name: str | None = None,
    page: int = 1,
    page_size: int = 10,
) -> ArticleListResponse:
    """List articles with optional filters and page-based pagination."""
    filters = _build_article_filters(status=status, company_name=company_name)

    count_statement = select(func.count(Article.id))
    if filters:
        count_statement = count_statement.where(*filters)
    total = int(db.scalar(count_statement) or 0)

    total_pages = ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    statement = (
        select(Article)
        .order_by(Article.created_at.desc(), Article.id.desc())
        .offset(offset)
        .limit(page_size)
    )
    if filters:
        statement = statement.where(*filters)

    articles = list(db.scalars(statement).all())
    items = [ArticleResponse.model_validate(article) for article in articles]

    logger.info(
        "Articles listed | total=%s | returned=%s | page=%s | page_size=%s | status=%s | company_name=%s",
        total,
        len(items),
        page,
        page_size,
        status.value if status else None,
        company_name,
    )

    return ArticleListResponse(
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        items=items,
    )
