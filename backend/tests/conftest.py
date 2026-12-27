import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app


@pytest.fixture()
def db_session():
    assert settings.TEST_DATABASE_URL, "TEST_DATABASE_URL manquant dans .env"
    assert settings.TEST_DATABASE_URL != settings.DATABASE_URL, "Test sur la vraie base !"

    engine = create_engine(settings.TEST_DATABASE_URL)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    session = TestingSessionLocal()
    yield session, TestingSessionLocal
    session.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def client(db_session, monkeypatch):
    _, TestingSessionLocal = db_session

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    # Une fenêtre indépendante par test, avec le vrai limiteur actif.
    app.state.limiter.reset()
    app.dependency_overrides[get_db] = override_get_db
    # Les tâches de fond des notifications doivent écrire dans la base de TEST.
    monkeypatch.setattr(
        "app.services.queue_notification_service.SessionLocal", TestingSessionLocal
    )
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def db(db_session):
    return db_session[0]