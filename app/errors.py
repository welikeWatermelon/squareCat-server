"""사용자에게 알려 줄 오류의 코드, 상태, 문구. 앱은 code로 구분한다."""

from enum import Enum
from http import HTTPStatus


class ErrorCode(Enum):
    INVALID_REQUEST = (HTTPStatus.BAD_REQUEST, "요청 값이 올바르지 않습니다.")
    NOT_FOUND = (HTTPStatus.NOT_FOUND, "없는 주소입니다.")
    METHOD_NOT_ALLOWED = (HTTPStatus.METHOD_NOT_ALLOWED, "쓸 수 없는 방식입니다.")
    PHOTO_TOO_LARGE = (HTTPStatus.CONTENT_TOO_LARGE, "사진이 너무 큽니다.")
    UNSUPPORTED_PHOTO = (
        HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
        "JPEG 또는 PNG 사진만 쓸 수 있습니다.",
    )
    NOT_A_CAT = (
        HTTPStatus.UNPROCESSABLE_CONTENT,
        "사진에서 고양이를 찾지 못했습니다.",
    )
    PHOTO_NOT_ALLOWED = (
        HTTPStatus.UNPROCESSABLE_CONTENT,
        "쓸 수 없는 사진입니다.",
    )
    DAILY_LIMIT_REACHED = (
        HTTPStatus.TOO_MANY_REQUESTS,
        "오늘 입양할 수 있는 수를 모두 썼습니다.",
    )
    SERVICE_LIMIT_REACHED = (
        HTTPStatus.SERVICE_UNAVAILABLE,
        "오늘은 모두가 입양할 수 있는 수를 다 썼습니다. 내일 다시 만나요.",
    )
    INTERNAL_ERROR = (HTTPStatus.INTERNAL_SERVER_ERROR, "서버에 문제가 생겼습니다.")
    ARTIST_UNAVAILABLE = (
        HTTPStatus.SERVICE_UNAVAILABLE,
        "지금은 네모냥이를 그릴 수 없습니다. 잠시 뒤에 다시 시도해 주세요.",
    )

    def __init__(self, status: HTTPStatus, detail: str) -> None:
        self.status = status
        self.detail = detail


class ApiError(Exception):
    def __init__(self, code: ErrorCode) -> None:
        super().__init__(code.name)
        self.code = code
