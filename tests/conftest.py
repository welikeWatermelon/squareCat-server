from collections.abc import Iterator
from io import BytesIO
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from app.adoptions.artist import FakeCatArtist
from app.adoptions.dependencies import get_artist, get_quota
from app.adoptions.domain import QuotaLimits
from app.adoptions.quota import SqliteAdoptionQuota
from app.main import create_app


@pytest.fixture
def app(tmp_path: Path) -> FastAPI:
    app = create_app()
    quota = SqliteAdoptionQuota(tmp_path / "test.db", QuotaLimits(3, 100))
    app.dependency_overrides[get_quota] = lambda: quota
    app.dependency_overrides[get_artist] = FakeCatArtist
    return app


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def cat_photo() -> bytes:
    output = BytesIO()
    Image.new("RGB", (40, 30), "#E39A4A").save(output, "PNG")
    return output.getvalue()
