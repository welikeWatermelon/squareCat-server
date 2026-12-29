import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app


def test_서버가_켜졌는지_확인할_수_있다(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_없는_주소도_같은_오류_모양으로_알려준다(client: TestClient) -> None:
    response = client.get("/nope")

    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    ("environment", "status"), [("local", 200), ("production", 404)]
)
def test_문서_화면은_내_컴퓨터에서만_열린다(
    monkeypatch: pytest.MonkeyPatch, environment: str, status: int
) -> None:
    monkeypatch.setenv("ENVIRONMENT", environment)
    get_settings.cache_clear()
    try:
        assert TestClient(create_app()).get("/docs").status_code == status
    finally:
        get_settings.cache_clear()
