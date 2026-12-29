from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.adoptions.artist import CatArtist, FakeCatArtist
from app.adoptions.quota import AdoptionQuota, InMemoryAdoptionQuota
from app.adoptions.service import AdoptionService
from app.clock import Clock, SystemClock
from app.config import Settings, get_settings


@lru_cache
def get_quota() -> AdoptionQuota:
    """횟수를 메모리에 두므로 서버가 켜져 있는 동안 하나만 쓴다."""
    return InMemoryAdoptionQuota()


def get_artist() -> CatArtist:
    return FakeCatArtist()


def get_clock() -> Clock:
    return SystemClock()


def get_adoption_service(
    artist: Annotated[CatArtist, Depends(get_artist)],
    quota: Annotated[AdoptionQuota, Depends(get_quota)],
    clock: Annotated[Clock, Depends(get_clock)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AdoptionService:
    return AdoptionService(artist, quota, clock, settings.daily_adoption_limit)


AdoptionServiceDep = Annotated[AdoptionService, Depends(get_adoption_service)]
