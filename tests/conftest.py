from collections.abc import Iterator
from io import BytesIO

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from app.adoptions.dependencies import get_quota
from app.adoptions.quota import InMemoryAdoptionQuota
from app.config import Environment, Settings, get_settings
from app.main import create_app


@pytest.fixture
def app() -> FastAPI:
    app = create_app()
    quota = InMemoryAdoptionQuota()
    app.dependency_overrides[get_quota] = lambda: quota
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, environment=Environment.PRODUCTION, daily_adoption_limit=3
    )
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
