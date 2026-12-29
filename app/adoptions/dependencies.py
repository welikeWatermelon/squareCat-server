from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.adoptions.artist import CatArtist, FakeCatArtist
from app.adoptions.domain import QuotaLimits
from app.adoptions.quota import AdoptionQuota, SqliteAdoptionQuota
from app.adoptions.service import AdoptionService
from app.clock import Clock, SystemClock
from app.config import get_settings


@lru_cache
def get_quota() -> AdoptionQuota:
    settings = get_settings()
    limits = QuotaLimits(
        per_device=settings.daily_adoption_limit,
        total=settings.total_daily_adoption_limit,
    )
    return SqliteAdoptionQuota(settings.database_path, limits)


def get_artist() -> CatArtist:
    return FakeCatArtist()


def get_clock() -> Clock:
    return SystemClock()


def get_adoption_service(
    artist: Annotated[CatArtist, Depends(get_artist)],
    quota: Annotated[AdoptionQuota, Depends(get_quota)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> AdoptionService:
    return AdoptionService(artist, quota, clock)


AdoptionServiceDep = Annotated[AdoptionService, Depends(get_adoption_service)]
