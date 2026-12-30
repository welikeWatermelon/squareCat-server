from io import BytesIO
from typing import Protocol

from PIL import Image

from app.adoptions.domain import CatLook, CatPortrait, Pattern

FACE_SIZE = 512


class ArtistUnavailableError(Exception):
    """그림을 그려 주는 외부 서비스가 실패했다."""


class NotACatError(Exception):
    """사진에 살아 있는 진짜 고양이가 없다."""


class UnsafePhotoError(Exception):
    """음란하거나 잔인해서 받으면 안 되는 사진이다."""


class CatArtist(Protocol):
    """사진을 보고 네모냥이의 얼굴 그림과 생김새를 만든다."""

    async def draw(self, photo_jpeg: bytes) -> CatPortrait:
        """사진을 먼저 확인하고, 진짜 고양이일 때만 그린다.

        고양이가 없으면 NotACatError, 받으면 안 되는 사진이면 UnsafePhotoError,
        실패하면 ArtistUnavailableError를 던진다.
        """
        ...


class FakeCatArtist:
    """Gemini를 연결하기 전까지 쓰는 가짜. 사진의 평균색으로 얼굴을 채운다."""

    async def draw(self, photo_jpeg: bytes) -> CatPortrait:
        with Image.open(BytesIO(photo_jpeg)) as photo:
            pixel = photo.convert("RGB").resize((1, 1), Image.Resampling.BOX)
        color = "#" + pixel.tobytes().hex().upper()
        look = CatLook(
            pattern=Pattern.SOLID,
            base_color=color,
            mark_color=color,
            patch_color=color,
            chest_color=color,
        )
        output = BytesIO()
        Image.new("RGB", (FACE_SIZE, FACE_SIZE), color).save(output, "PNG")
        return CatPortrait(look=look, face_png=output.getvalue())
