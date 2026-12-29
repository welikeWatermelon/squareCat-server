from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, UploadFile, status

from app.adoptions.dependencies import AdoptionServiceDep
from app.adoptions.photo import MAX_PHOTO_BYTES
from app.adoptions.schemas import AdoptionResponse, QuotaResponse
from app.error_handlers import ErrorResponse

router = APIRouter(prefix="/adoptions", tags=["adoptions"])

DeviceId = Annotated[UUID, Header(alias="X-Device-Id")]

_ERRORS: dict[int | str, dict[str, object]] = {
    code: {"model": ErrorResponse} for code in (400, 413, 415, 422, 429, 503)
}


@router.post("", status_code=status.HTTP_201_CREATED, responses=_ERRORS)
async def create_adoption(
    photo: UploadFile,
    device_id: DeviceId,
    service: AdoptionServiceDep,
) -> AdoptionResponse:
    """고양이 사진을 네모냥이로 바꾼다. 사진은 저장하지 않는다."""
    # 제한보다 1바이트만 더 읽으면 너무 큰 파일인지 알 수 있다.
    data = await photo.read(MAX_PHOTO_BYTES + 1)
    return AdoptionResponse.from_adoption(await service.adopt(device_id, data))


@router.get("/quota", responses={400: {"model": ErrorResponse}})
async def read_quota(device_id: DeviceId, service: AdoptionServiceDep) -> QuotaResponse:
    """오늘 더 입양할 수 있는 수와 하루 한도."""
    return QuotaResponse.model_validate(await service.quota_status(device_id))
