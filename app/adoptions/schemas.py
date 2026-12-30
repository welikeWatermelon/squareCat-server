from base64 import b64encode
from typing import Self

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.adoptions.domain import Accessory, Adoption, Ears, HeadWidth, HexColor, Pattern


class _CamelModel(BaseModel):
    """JSON은 앱(C#)에 맞춰 camelCase로 주고받는다."""

    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, from_attributes=True
    )


class CatLookResponse(_CamelModel):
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


class QuotaResponse(_CamelModel):
    remaining_today: int
    daily_limit: int
    """기기마다 하루에 입양할 수 있는 수. 앱은 이 값으로 안내 문구를 만든다."""


class AdoptionResponse(_CamelModel):
    look: CatLookResponse
    face_image: str
    """머리 앞면에 입힐 정사각형 PNG. base64."""
    remaining_today: int

    @classmethod
    def from_adoption(cls, adoption: Adoption) -> Self:
        return cls(
            look=CatLookResponse.model_validate(adoption.portrait.look),
            face_image=b64encode(adoption.portrait.face_png).decode(),
            remaining_today=adoption.remaining_today,
        )
