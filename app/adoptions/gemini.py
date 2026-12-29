from dataclasses import dataclass
from io import BytesIO

from google import genai
from google.genai import errors, types
from PIL import Image, ImageOps
from pydantic import BaseModel, ValidationError

from app.adoptions.artist import FACE_SIZE, ArtistUnavailableError, NotACatError
from app.adoptions.domain import (
    Accessory,
    CatLook,
    CatPortrait,
    Ears,
    HeadWidth,
    HexColor,
    Pattern,
)
from app.adoptions.prompts import FACE_PROMPT, FEATURES_PROMPT


class CatFeatures(BaseModel):
    """Gemini가 채워 줄 답의 모양."""

    has_cat: bool
    pattern: Pattern
    base_color: HexColor
    mark_color: HexColor
    patch_color: HexColor
    chest_color: HexColor
    ears: Ears
    head_width: HeadWidth
    accessory: Accessory
    accessory_color: HexColor | None
    charm_color: HexColor | None

    def to_look(self) -> CatLook:
        return CatLook(**self.model_dump(exclude={"has_cat"}))


@dataclass(frozen=True, slots=True)
class GeminiModels:
    vision: str
    image: str


class GeminiCatArtist:
    """특징을 먼저 뽑고 얼굴을 그린다. 고양이가 아니면 비싼 그리기를 부르지 않는다."""

    def __init__(self, client: genai.Client, models: GeminiModels) -> None:
        self._client = client
        self._models = models

    async def draw(self, photo_jpeg: bytes) -> CatPortrait:
        photo = types.Part.from_bytes(data=photo_jpeg, mime_type="image/jpeg")
        try:
            features = await self._read_features(photo)
            if not features.has_cat:
                raise NotACatError
            face_png = await self._draw_face(photo)
        except (errors.APIError, ValidationError, OSError) as error:
            raise ArtistUnavailableError(str(error)) from error
        return CatPortrait(look=features.to_look(), face_png=face_png)

    async def _read_features(self, photo: types.Part) -> CatFeatures:
        response = await self._client.aio.models.generate_content(
            model=self._models.vision,
            contents=_ask(photo, FEATURES_PROMPT),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=CatFeatures,
            ),
        )
        return CatFeatures.model_validate_json(response.text or "")

    async def _draw_face(self, photo: types.Part) -> bytes:
        response = await self._client.aio.models.generate_content(
            model=self._models.image,
            contents=_ask(photo, FACE_PROMPT),
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=types.ImageConfig(aspect_ratio="1:1", image_size="1K"),
            ),
        )
        for part in response.parts or []:
            if part.inline_data and part.inline_data.data:
                return _to_face_png(part.inline_data.data)
        raise ArtistUnavailableError("그림이 없는 답을 받았다")


def _ask(photo: types.Part, prompt: str) -> types.Content:
    return types.Content(role="user", parts=[photo, types.Part.from_text(text=prompt)])


def _to_face_png(data: bytes) -> bytes:
    """앱이 받는 크기의 정사각형 PNG로 맞춘다."""
    with Image.open(BytesIO(data)) as image:
        face = ImageOps.fit(image.convert("RGB"), (FACE_SIZE, FACE_SIZE))
    output = BytesIO()
    face.save(output, "PNG")
    return output.getvalue()
