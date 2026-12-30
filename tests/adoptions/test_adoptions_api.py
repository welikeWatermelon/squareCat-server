import asyncio
from base64 import b64decode
from datetime import UTC, datetime
from io import BytesIO
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx2 import Response
from PIL import Image

from app.adoptions.artist import (
    ArtistUnavailableError,
    FakeCatArtist,
    NotACatError,
    UnsafePhotoError,
)
from app.adoptions.dependencies import get_artist, get_clock
from app.adoptions.domain import CatPortrait
from app.adoptions.photo import MAX_PHOTO_BYTES
from app.config import get_settings


class BrokenArtist:
    def __init__(self, error: Exception) -> None:
        self._error = error

    async def draw(self, photo_jpeg: bytes) -> CatPortrait:
        raise self._error


class SlowArtist:
    async def draw(self, photo_jpeg: bytes) -> CatPortrait:
        await asyncio.sleep(10)
        raise AssertionError


class FixedClock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def now(self) -> datetime:
        return self.moment


def adopt(client: TestClient, photo: bytes, device_id: str | None = None) -> Response:
    return client.post(
        "/v1/adoptions",
        files={"photo": ("cat.jpg", photo)},
        headers={"X-Device-Id": device_id or str(uuid4())},
    )


def test_사진을_보내면_얼굴_그림과_생김새를_받는다(
    client: TestClient, cat_photo: bytes
) -> None:
    response = adopt(client, cat_photo)

    assert response.status_code == 201
    body = response.json()
    assert body["remainingToday"] == 2
    assert body["look"].keys() == {
        "pattern", "baseColor", "markColor", "patchColor", "chestColor",
        "ears", "headWidth", "accessory", "accessoryColor", "charmColor",
    }  # fmt: skip
    assert body["look"]["accessory"] == "none"
    face = Image.open(BytesIO(b64decode(body["faceImage"])))
    assert face.format == "PNG"
    assert face.width == face.height


def test_기기마다_하루_세_마리까지만_입양한다(
    client: TestClient, cat_photo: bytes
) -> None:
    device_id = str(uuid4())
    statuses = [adopt(client, cat_photo, device_id).status_code for _ in range(4)]

    assert statuses == [201, 201, 201, 429]
    assert adopt(client, cat_photo).status_code == 201, "다른 기기는 영향이 없다"


def test_남은_횟수를_미리_볼_수_있다(client: TestClient, cat_photo: bytes) -> None:
    headers = {"X-Device-Id": str(uuid4())}
    before = client.get("/v1/adoptions/quota", headers=headers)
    adopt(client, cat_photo, headers["X-Device-Id"])
    after = client.get("/v1/adoptions/quota", headers=headers)

    assert (before.json(), after.json()) == (
        {"remainingToday": 3, "dailyLimit": 3},
        {"remainingToday": 2, "dailyLimit": 3},
    )


def test_한국_시간_자정이_지나면_다시_입양할_수_있다(
    app: FastAPI, client: TestClient, cat_photo: bytes
) -> None:
    clock = FixedClock(datetime(2027, 1, 1, 14, 59, tzinfo=UTC))  # 한국 23:59
    app.dependency_overrides[get_clock] = lambda: clock
    device_id = str(uuid4())
    for _ in range(3):
        adopt(client, cat_photo, device_id)
    assert adopt(client, cat_photo, device_id).status_code == 429

    clock.moment = datetime(2027, 1, 1, 15, 0, tzinfo=UTC)  # 한국 다음 날 00:00
    assert adopt(client, cat_photo, device_id).status_code == 201


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (NotACatError(), 422, "NOT_A_CAT"),
        (ArtistUnavailableError(), 503, "ARTIST_UNAVAILABLE"),
        (RuntimeError("secret detail"), 500, "INTERNAL_ERROR"),
    ],
)
def test_그리기에_실패하면_횟수를_돌려준다(
    app: FastAPI,
    client: TestClient,
    cat_photo: bytes,
    error: Exception,
    status: int,
    code: str,
) -> None:
    device_id = str(uuid4())
    app.dependency_overrides[get_artist] = lambda: BrokenArtist(error)
    failed = adopt(client, cat_photo, device_id)
    assert failed.status_code == status
    assert failed.json()["code"] == code
    assert "secret" not in failed.text

    app.dependency_overrides[get_artist] = FakeCatArtist
    assert adopt(client, cat_photo, device_id).json()["remainingToday"] == 2


def test_받으면_안_되는_사진은_횟수를_돌려주지_않는다(
    app: FastAPI, client: TestClient, cat_photo: bytes
) -> None:
    device_id = str(uuid4())
    app.dependency_overrides[get_artist] = lambda: BrokenArtist(UnsafePhotoError())
    blocked = adopt(client, cat_photo, device_id)

    assert (blocked.status_code, blocked.json()["code"]) == (422, "PHOTO_NOT_ALLOWED")
    app.dependency_overrides[get_artist] = FakeCatArtist
    assert adopt(client, cat_photo, device_id).json()["remainingToday"] == 1


def test_너무_오래_걸리면_멈추고_횟수를_돌려준다(
    app: FastAPI, cat_photo: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ADOPTION_TIMEOUT_SECONDS", "0.05")
    get_settings.cache_clear()
    app.dependency_overrides[get_artist] = SlowArtist
    headers = {"X-Device-Id": str(uuid4())}
    with TestClient(app) as client:
        response = adopt(client, cat_photo, headers["X-Device-Id"])
        quota = client.get("/v1/adoptions/quota", headers=headers)
    get_settings.cache_clear()

    assert response.status_code == 503
    assert response.json()["code"] == "ARTIST_UNAVAILABLE"
    assert quota.json()["remainingToday"] == 3


def test_사진이_아닌_파일은_거절한다(client: TestClient) -> None:
    response = adopt(client, b"not a photo")

    assert response.status_code == 415
    assert response.json()["code"] == "UNSUPPORTED_PHOTO"


def test_너무_큰_사진은_거절한다(client: TestClient) -> None:
    response = adopt(client, b"0" * (MAX_PHOTO_BYTES + 1))

    assert response.status_code == 413
    assert response.json()["code"] == "PHOTO_TOO_LARGE"


def test_기기_번호가_없거나_틀리면_거절한다(
    client: TestClient, cat_photo: bytes
) -> None:
    assert adopt(client, cat_photo, "not-a-uuid").json()["code"] == "INVALID_REQUEST"
    missing = client.post("/v1/adoptions", files={"photo": ("cat.jpg", cat_photo)})
    assert missing.status_code == 400
