from io import BytesIO

import pytest
from PIL import Image

from app.adoptions.photo import MAX_SIDE, prepare_photo
from app.errors import ApiError, ErrorCode

ORIENTATION, GPS_INFO = 0x0112, 0x8825


def test_촬영_위치를_지운다() -> None:
    exif = Image.Exif()
    exif.get_ifd(GPS_INFO)[1] = "N"
    exif[ORIENTATION] = 1
    source = BytesIO()
    Image.new("RGB", (20, 20)).save(source, "JPEG", exif=exif)
    assert Image.open(BytesIO(source.getvalue())).getexif().get_ifd(GPS_INFO)

    result = Image.open(BytesIO(prepare_photo(source.getvalue())))

    assert not result.getexif()


def test_큰_사진은_비율을_지키며_줄인다() -> None:
    source = BytesIO()
    Image.new("RGB", (3000, 1500)).save(source, "JPEG")

    result = Image.open(BytesIO(prepare_photo(source.getvalue())))

    assert result.size == (MAX_SIDE, MAX_SIDE // 2)


def test_돌려서_찍은_사진을_바로_세운다() -> None:
    exif = Image.Exif()
    exif[ORIENTATION] = 6
    source = BytesIO()
    Image.new("RGB", (40, 20)).save(source, "JPEG", exif=exif)

    assert Image.open(BytesIO(prepare_photo(source.getvalue()))).size == (20, 40)


def test_펼치면_거대한_그림은_거절한다() -> None:
    source = BytesIO()
    Image.new("1", (8000, 8000)).save(source, "PNG")

    with pytest.raises(ApiError) as caught:
        prepare_photo(source.getvalue())

    assert caught.value.code is ErrorCode.PHOTO_TOO_LARGE


def test_잘린_사진은_거절한다() -> None:
    source = BytesIO()
    Image.effect_noise((200, 200), 80).save(source, "JPEG")

    with pytest.raises(ApiError) as caught:
        prepare_photo(source.getvalue()[:2000])

    assert caught.value.code is ErrorCode.UNSUPPORTED_PHOTO
