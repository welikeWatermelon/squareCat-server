from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from app.errors import ApiError, ErrorCode

MAX_PHOTO_BYTES = 10 * 1024 * 1024
MAX_PHOTO_PIXELS = 50_000_000
MAX_SIDE = 1024
JPEG_QUALITY = 90


def prepare_photo(data: bytes) -> bytes:
    """사진을 확인하고 줄여서 새 JPEG로 만든다.

    새로 저장하면서 촬영 위치 같은 EXIF가 빠지므로, 외부 AI에 위치가 넘어가지 않는다.
    """
    if len(data) > MAX_PHOTO_BYTES:
        raise ApiError(ErrorCode.PHOTO_TOO_LARGE)
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG"]) as image:
            # 파일은 작아도 펼치면 거대한 그림이 메모리를 다 쓰지 못하게 먼저 막는다.
            if image.width * image.height > MAX_PHOTO_PIXELS:
                raise ApiError(ErrorCode.PHOTO_TOO_LARGE)
            upright = ImageOps.exif_transpose(image).convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as error:
        raise ApiError(ErrorCode.UNSUPPORTED_PHOTO) from error
    except Image.DecompressionBombError as error:
        raise ApiError(ErrorCode.PHOTO_TOO_LARGE) from error

    upright.thumbnail((MAX_SIDE, MAX_SIDE))
    # Pillow는 info에 남은 EXIF를 다시 쓰기도 해서 빈 그림에 옮겨 담는다.
    clean = Image.new("RGB", upright.size)
    clean.paste(upright)
    output = BytesIO()
    clean.save(output, "JPEG", quality=JPEG_QUALITY)
    return output.getvalue()
