import time
from app.celery_worker.worker import celery_app
from app.core.database import SessionLocal
from app.article.models import Article
from app.article.helper import articles
from app.article.enums import ArticleStatus

@celery_app.task(bind=True, max_retries=3)
def classify_article(self, article_id: int):
    """Process the article using celery in background and determine the category and summary."""
    db = SessionLocal()
    try:
        article_instance = db.query(Article).filter(Article.id == article_id).first()
        if not article_instance:
            return f"Article {article_id} not found"

        article_instance.status = ArticleStatus.PROCESSING
        db.commit()
        db.refresh(article_instance)

        # Add delay to simulate the processing time to check whether status is getting updated or not
        time.sleep(10)

        identified_category = None
        identified_summary = None

        for item in articles:
            if item['title'] == article_instance.title:
                identified_category = item['category']
                identified_summary = item['summary']
                break

        article_instance.category = identified_category
        article_instance.summary = identified_summary
        article_instance.status = ArticleStatus.COMPLETED
        db.commit()

        return {
            "id": article_instance.id, 
            "status": article_instance.status, 
            "category": article_instance.category, 
            "summary": article_instance.summary
        }
    except Exception as exc:
        db.rollback()
        raise self.retry(exc=exc, countdown=5)
    finally:
        db.close()  # Always release the connection back to the pool
