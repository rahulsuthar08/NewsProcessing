import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Adjust these imports to match your exact project paths
from app.main import app
from app.core.database import Base, get_db

# Create an in-memory SQLite database
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="function")
def db_session():
    # Create all tables fresh before each test
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        # Drop all tables after each test so the next test starts completely empty
        Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="function")
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_create_article(client):
    response = client.post("/api/v1/articles/", json={
        "company_name": "ABC",
        "url": "https://www.abc.com",
        "title": "ABC News",
        "content": "ABC News is a news organization"
    })    
    assert response.status_code == 201
    assert response.json().get("company_name") == "ABC"


def test_existing_url(client):
    client.post("/api/v1/articles/", json={
        "company_name": "ABC",
        "url": "https://www.abc.com",
        "title": "ABC News",
        "content": "ABC News is a news organization"
    })    
    response = client.post("/api/v1/articles/", json={
        "company_name": "ABC",
        "url": "https://www.abc.com",
        "title": "ABC News",
        "content": "ABC News is a news organization"
    })  
    assert response.status_code == 409
    assert response.json().get("error_code") == "ARTICLE_URL_CONFLICT"

def test_get_articles_no_data(client):
    response = client.get("/api/v1/articles/")
    assert response.status_code == 200
    assert response.json().get("total") == 0
    assert response.json().get("items") == []


def test_get_articles_with_data(client):
    client.post("/api/v1/articles/", json={
        "company_name": "ABC",
        "url": "https://www.abc.com",
        "title": "ABC News",
        "content": "ABC News is a news organization"
    })    
    response = client.get("/api/v1/articles/")
    assert response.status_code == 200
    assert response.json().get("total") == 1
    assert response.json().get("items")[0].get("company_name") == "ABC"