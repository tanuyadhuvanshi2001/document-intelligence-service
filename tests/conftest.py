import hashlib
import numpy as np
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app.database import Base, get_db
from app.main import app
from app.services import embedding_service


# in-memory sqlite for tests - fast, no leftover files
TEST_DB_URL = "sqlite:///:memory:"


def _fake_embedding(text: str):
    """
    Deterministic hash-based fake embedding so tests don't need to
    download the real sentence-transformers model / hit the network.
    Good enough to test the plumbing (storage, retrieval, scoring),
    not meant to test actual semantic quality.
    """
    h = hashlib.sha256(text.encode()).digest()
    vec = np.frombuffer(h, dtype=np.uint8).astype(float)
    return (vec / np.linalg.norm(vec)).tolist()


@pytest.fixture(autouse=True)
def patch_embeddings(monkeypatch):
    monkeypatch.setattr(embedding_service, "generate_embedding", _fake_embedding)
    # give each test its own chroma dir so tests don't leak into each other
    import tempfile
    tmp_dir = tempfile.mkdtemp()
    monkeypatch.setattr(embedding_service.settings, "CHROMA_PERSIST_DIR", tmp_dir)
    embedding_service._chroma_client = None
    embedding_service._collection = None
    yield


@pytest.fixture
def client():
    # StaticPool keeps a single connection alive for the whole test so the
    # in-memory sqlite db doesn't get wiped between requests/sessions.
    engine = create_engine(
        TEST_DB_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    TestingSessionLocal = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
