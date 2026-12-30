import asyncio
import json
from base64 import b64decode, b64encode
from collections.abc import Iterator
from io import BytesIO
from typing import Any

import httpx
import pytest
from google import genai
from google.genai import types
from PIL import Image

from app.adoptions.artist import (
    FACE_SIZE,
    ArtistUnavailableError,
    FakeCatArtist,
    NotACatError,
    UnsafePhotoError,
)
from app.adoptions.dependencies import get_artist
from app.adoptions.domain import Accessory, CatPortrait, Ears
from app.adoptions.gemini import GeminiCatArtist, GeminiModels
from app.config import get_settings
from app.errors import ApiError

FEATURES = {
    "pattern": "tabby",
    "base_color": "#E39A4A",
    "mark_color": "#B9682A",
    "patch_color": "#B9682A",
    "chest_color": "#FFF3E2",
    "ears": "tippedLeft",
    "head_width": "wide",
    "accessory": "nameTag",
    "accessory_color": "#C9833B",
    "charm_color": None,
}
CAT = {"subject": "realCat", "is_safe": True, "features": FEATURES}


class FakeGemini:
    """진짜 SDK가 보내는 HTTP 요청을 받아 정해 둔 답을 돌려준다."""

    def __init__(
        self,
        reading: dict[str, Any],
        *,
        image_status: int = 200,
        blocked: dict[str, Any] | None = None,
    ) -> None:
        self.reading = reading
        self.blocked = blocked
        self.image_status = image_status
        self.requests: list[tuple[str, dict[str, Any]]] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.requests.append((request.url.path, body))
        if "vision-model" in request.url.path:
            if self.blocked:
                return httpx.Response(200, json=self.blocked)
            return self._answer({"text": json.dumps(self.reading)})
        if self.image_status != 200:
            error = {"code": self.image_status, "message": "busy", "status": "X"}
            return httpx.Response(self.image_status, json={"error": error})
        output = BytesIO()
        Image.new("RGB", (1024, 1024), "#E39A4A").save(output, "JPEG")
        data = b64encode(output.getvalue()).decode()
        return self._answer({"inlineData": {"mimeType": "image/jpeg", "data": data}})

    @staticmethod
    def _answer(part: dict[str, Any]) -> httpx.Response:
        content = {"role": "model", "parts": [part]}
        return httpx.Response(200, json={"candidates": [{"content": content}]})

    def draw(self) -> CatPortrait:
        http = httpx.AsyncClient(transport=httpx.MockTransport(self.handle))
        client = genai.Client(
            api_key="test", http_options=types.HttpOptions(httpx_async_client=http)
        )
        artist = GeminiCatArtist(client, GeminiModels("vision-model", "image-model"))
        return asyncio.run(artist.draw(b"jpeg bytes"))


def test_특징과_얼굴_그림을_함께_돌려준다() -> None:
    gemini = FakeGemini(CAT)
    portrait = gemini.draw()

    assert portrait.look.ears is Ears.TIPPED_LEFT
    assert portrait.look.accessory is Accessory.NAME_TAG
    face = Image.open(BytesIO(portrait.face_png))
    assert (face.format, face.size) == ("PNG", (FACE_SIZE, FACE_SIZE))


def test_그림_모델에_정사각형_이미지를_달라고_한다() -> None:
    gemini = FakeGemini(CAT)
    gemini.draw()

    path, body = gemini.requests[1]
    assert path.endswith("image-model:generateContent")
    assert body["generationConfig"]["responseModalities"] == ["IMAGE"]
    assert body["generationConfig"]["imageConfig"]["aspectRatio"] == "1:1"
    sent = body["contents"][0]["parts"][0]["inlineData"]
    assert b64decode(sent["data"]) == b"jpeg bytes"


@pytest.mark.parametrize(
    "subject", ["person", "otherAnimal", "drawingOrToy", "nothing"]
)
@pytest.mark.parametrize("features", [None, {"base_color": "엉터리"}])
def test_진짜_고양이가_아니면_그리지_않는다(
    subject: str, features: dict[str, Any] | None
) -> None:
    gemini = FakeGemini({"subject": subject, "is_safe": True, "features": features})

    with pytest.raises(NotACatError):
        gemini.draw()

    assert len(gemini.requests) == 1


@pytest.mark.parametrize(
    "gemini",
    [
        FakeGemini({"subject": "person", "is_safe": False, "features": None}),
        FakeGemini(CAT | {"is_safe": False}),
        FakeGemini(CAT, blocked={"promptFeedback": {"blockReason": "SAFETY"}}),
        FakeGemini(CAT, blocked={"candidates": [{"finishReason": "SAFETY"}]}),
    ],
    ids=["코스프레 음란물", "고양이와 함께 찍힌 것", "사진이 막힘", "답이 막힘"],
)
def test_받으면_안_되는_사진은_고양이가_있어도_그리지_않는다(
    gemini: FakeGemini,
) -> None:
    with pytest.raises(UnsafePhotoError):
        gemini.draw()

    assert len(gemini.requests) == 1


def test_음란물_필터를_켜고_부른다() -> None:
    gemini = FakeGemini(CAT)
    gemini.draw()

    for _, body in gemini.requests:
        assert body["safetySettings"] == [
            {
                "category": "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                "threshold": "BLOCK_LOW_AND_ABOVE",
            }
        ]


@pytest.mark.parametrize(
    "gemini",
    [
        FakeGemini(CAT, image_status=400),
        FakeGemini(CAT | {"features": FEATURES | {"base_color": "orange"}}),
        FakeGemini(CAT | {"features": None}),
    ],
)
def test_Gemini가_실패하거나_이상한_답을_주면_그릴_수_없다고_한다(
    gemini: FakeGemini,
) -> None:
    with pytest.raises(ArtistUnavailableError):
        gemini.draw()


@pytest.fixture
def _fresh_settings() -> Iterator[None]:
    get_settings.cache_clear()
    get_artist.cache_clear()
    yield
    get_settings.cache_clear()
    get_artist.cache_clear()


@pytest.mark.usefixtures("_fresh_settings")
def test_키가_없으면_내_컴퓨터에서만_가짜_그림을_쓴다(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("ENVIRONMENT", "local")
    assert isinstance(get_artist(), FakeCatArtist)

    get_settings.cache_clear()
    get_artist.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "production")
    with pytest.raises(ApiError):
        get_artist()


@pytest.mark.usefixtures("_fresh_settings")
def test_키가_있으면_Gemini를_쓴다(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test")

    assert isinstance(get_artist(), GeminiCatArtist)
