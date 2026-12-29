"""입양의 타입과 규칙. 웹 프레임워크와 외부 서비스를 모른다."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from enum import StrEnum
from typing import Annotated

from pydantic import StringConstraints

HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9A-Fa-f]{6}$")]

# 한국은 서머타임이 없어서 고정된 시차로 충분하다.
KOREA_TIME = timezone(timedelta(hours=9))


class Pattern(StrEnum):
    SOLID = "solid"
    TABBY = "tabby"
    TUXEDO = "tuxedo"
    CALICO = "calico"


class Ears(StrEnum):
    """왼쪽과 오른쪽은 고양이 자신의 방향이다."""

    POINTY = "pointy"
    FOLDED = "folded"
    TIPPED_LEFT = "tippedLeft"
    TIPPED_RIGHT = "tippedRight"


class HeadWidth(StrEnum):
    NARROW = "narrow"
    NORMAL = "normal"
    WIDE = "wide"


class Accessory(StrEnum):
    NONE = "none"
    COLLAR = "collar"
    COLLAR_BELL = "collarBell"
    NAME_TAG = "nameTag"
    SCARF = "scarf"


@dataclass(frozen=True, slots=True)
class CatLook:
    """사진에서 읽은 생김새."""

    pattern: Pattern
    base_color: HexColor
    mark_color: HexColor
    patch_color: HexColor
    chest_color: HexColor
    ears: Ears = Ears.POINTY
    head_width: HeadWidth = HeadWidth.NORMAL
    accessory: Accessory = Accessory.NONE
    accessory_color: HexColor | None = None
    charm_color: HexColor | None = None


@dataclass(frozen=True, slots=True)
class CatPortrait:
    look: CatLook
    face_png: bytes


@dataclass(frozen=True, slots=True)
class Adoption:
    portrait: CatPortrait
    remaining_today: int


@dataclass(frozen=True, slots=True)
class QuotaLimits:
    per_device: int
    # 기기 번호를 바꿔 가며 부르는 사람이 있어도 하루 비용이 이 수를 넘지 않는다.
    total: int


@dataclass(frozen=True, slots=True)
class QuotaStatus:
    remaining_today: int
    daily_limit: int


def adoption_day(moment: datetime) -> date:
    """하루 제한은 한국 시간 자정에 초기화한다."""
    return moment.astimezone(KOREA_TIME).date()
