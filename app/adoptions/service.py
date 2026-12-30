import asyncio
import logging
from uuid import UUID

from app.adoptions.artist import (
    ArtistUnavailableError,
    CatArtist,
    NotACatError,
    UnsafePhotoError,
)
from app.adoptions.domain import Adoption, CatPortrait, QuotaStatus, adoption_day
from app.adoptions.photo import prepare_photo
from app.adoptions.quota import AdoptionQuota
from app.clock import Clock
from app.errors import ApiError, ErrorCode

logger = logging.getLogger(__name__)


class AdoptionService:
    def __init__(
        self,
        artist: CatArtist,
        quota: AdoptionQuota,
        clock: Clock,
        timeout_seconds: float,
    ) -> None:
        self._artist = artist
        self._quota = quota
        self._clock = clock
        self._timeout_seconds = timeout_seconds

    async def adopt(self, device_id: UUID, photo: bytes) -> Adoption:
        # 이미지 처리는 CPU를 쓰므로 다른 요청이 멈추지 않게 스레드에서 돌린다.
        clean_photo = await asyncio.to_thread(prepare_photo, photo)

        day = adoption_day(self._clock.now())
        # 그리기 전에 먼저 센다. 동시에 여러 번 눌러도 제한을 넘지 못한다.
        remaining = await self._quota.use(device_id, day)

        try:
            portrait = await self._draw(clean_photo)
        except UnsafePhotoError as error:
            # 횟수를 돌려주면 받으면 안 되는 사진을 하루에 몇 번이고 보낼 수 있다.
            logger.warning("받으면 안 되는 사진을 막았다")
            raise ApiError(ErrorCode.PHOTO_NOT_ALLOWED) from error
        except BaseException:
            # 예상 못 한 오류나 연결 끊김으로 취소돼도 횟수를 잃지 않게 한다.
            await self._quota.give_back(device_id, day)
            raise
        return Adoption(portrait=portrait, remaining_today=remaining)

    async def quota_status(self, device_id: UUID) -> QuotaStatus:
        return await self._quota.status(device_id, adoption_day(self._clock.now()))

    async def _draw(self, photo: bytes) -> CatPortrait:
        try:
            async with asyncio.timeout(self._timeout_seconds):
                return await self._artist.draw(photo)
        except NotACatError as error:
            raise ApiError(ErrorCode.NOT_A_CAT) from error
        except (ArtistUnavailableError, TimeoutError) as error:
            logger.warning("그리기 실패", exc_info=error)
            raise ApiError(ErrorCode.ARTIST_UNAVAILABLE) from error
