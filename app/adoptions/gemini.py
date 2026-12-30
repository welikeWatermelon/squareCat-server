from dataclasses import dataclass
from enum import StrEnum
from io import BytesIO

from google import genai
from google.genai import errors, types
from PIL import Image, ImageOps
from pydantic import BaseModel, ValidationError

from app.adoptions.artist import (
    FACE_SIZE,
    ArtistUnavailableError,
    NotACatError,
    UnsafePhotoError,
)
from app.adoptions.domain import (
    Accessory,
    CatLook,
    CatPortrait,
    Ears,
    HeadWidth,
    HexColor,
    Pattern,
)
from app.adoptions.prompts import FACE_PROMPT, READING_PROMPT

# 새 Gemini 모델은 안전 필터가 꺼진 채로 시작해서 직접 켠다.
_SAFETY_SETTINGS = [
    types.SafetySetting(
        category=types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
        threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
    )
]
_UNSAFE_PROMPT = {
    types.BlockedReason.SAFETY,
    types.BlockedReason.IMAGE_SAFETY,
    types.BlockedReason.PROHIBITED_CONTENT,
    types.BlockedReason.BLOCKLIST,
}
_UNSAFE_ANSWER = {
    types.FinishReason.SAFETY,
    types.FinishReason.PROHIBITED_CONTENT,
    types.FinishReason.BLOCKLIST,
}


class Subject(StrEnum):
    """사진의 주인공. REAL_CAT일 때만 네모냥이로 만든다."""

    REAL_CAT = "realCat"
    PERSON = "person"
    OTHER_ANIMAL = "otherAnimal"
    DRAWING_OR_TOY = "drawingOrToy"
    NOTHING = "nothing"


class PhotoVerdict(BaseModel):
    """생김새를 읽기 전에 내리는 판단."""

    subject: Subject
    is_safe: bool


class CatFeatures(BaseModel):
    """진짜 고양이일 때만 채우는 생김새."""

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
        return CatLook(**self.model_dump())


class PhotoReading(PhotoVerdict):
    """Gemini가 채워 줄 답의 모양. 판단이 먼저 나오게 생김새를 뒤에 둔다."""

    features: CatFeatures | None


@dataclass(frozen=True, slots=True)
class GeminiModels:
    vision: str
    image: str


class GeminiCatArtist:
    """진짜 고양이인지 먼저 확인한다. 아니면 비싼 그리기를 부르지 않는다."""

    def __init__(self, client: genai.Client, models: GeminiModels) -> None:
        self._client = client
        self._models = models

    async def draw(self, photo_jpeg: bytes) -> CatPortrait:
        photo = types.Part.from_bytes(data=photo_jpeg, mime_type="image/jpeg")
        try:
            features = await self._read_photo(photo)
            face_png = await self._draw_face(photo)
        except (errors.APIError, ValidationError, OSError) as error:
            raise ArtistUnavailableError(str(error)) from error
        return CatPortrait(look=features.to_look(), face_png=face_png)

    async def _read_photo(self, photo: types.Part) -> CatFeatures:
        response = await self._client.aio.models.generate_content(
            model=self._models.vision,
            contents=_ask(photo, READING_PROMPT),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=PhotoReading,
                safety_settings=_SAFETY_SETTINGS,
            ),
        )
        if _is_blocked(response):
            raise UnsafePhotoError
        answer = response.text or ""
        # 고양이가 아니면 생김새가 엉터리일 수 있어서 판단부터 따로 읽는다.
        verdict = PhotoVerdict.model_validate_json(answer)
        if not verdict.is_safe:
            raise UnsafePhotoError
        if verdict.subject is not Subject.REAL_CAT:
            raise NotACatError
        features = PhotoReading.model_validate_json(answer).features
        if features is None:
            raise ArtistUnavailableError("고양이라고 했는데 생김새가 없다")
        return features

    async def _draw_face(self, photo: types.Part) -> bytes:
        response = await self._client.aio.models.generate_content(
            model=self._models.image,
            contents=_ask(photo, FACE_PROMPT),
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=types.ImageConfig(aspect_ratio="1:1", image_size="1K"),
                safety_settings=_SAFETY_SETTINGS,
            ),
        )
        for part in response.parts or []:
            if part.inline_data and part.inline_data.data:
                return _to_face_png(part.inline_data.data)
        raise ArtistUnavailableError("그림이 없는 답을 받았다")


def _is_blocked(response: types.GenerateContentResponse) -> bool:
    """Gemini의 안전 필터가 막았는지."""
    feedback = response.prompt_feedback
    if feedback and feedback.block_reason in _UNSAFE_PROMPT:
        return True
    return any(
        candidate.finish_reason in _UNSAFE_ANSWER
        for candidate in response.candidates or []
    )


def _ask(photo: types.Part, prompt: str) -> types.Content:
    return types.Content(role="user", parts=[photo, types.Part.from_text(text=prompt)])


def _to_face_png(data: bytes) -> bytes:
    """앱이 받는 크기의 정사각형 PNG로 맞춘다."""
    with Image.open(BytesIO(data)) as image:
        face = ImageOps.fit(image.convert("RGB"), (FACE_SIZE, FACE_SIZE))
    output = BytesIO()
    face.save(output, "PNG")
    return output.getvalue()
