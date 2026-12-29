from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from google import genai
from google.genai import types

from app.adoptions.artist import CatArtist, FakeCatArtist
from app.adoptions.domain import QuotaLimits
from app.adoptions.gemini import GeminiCatArtist, GeminiModels
from app.adoptions.quota import AdoptionQuota, SqliteAdoptionQuota
from app.adoptions.service import AdoptionService
from app.clock import Clock, SystemClock
from app.config import Environment, get_settings
from app.errors import ApiError, ErrorCode


@lru_cache
def get_quota() -> AdoptionQuota:
    settings = get_settings()
    limits = QuotaLimits(
        per_device=settings.daily_adoption_limit,
        total=settings.total_daily_adoption_limit,
    )
    return SqliteAdoptionQuota(settings.database_path, limits)


@lru_cache
def get_artist() -> CatArtist:
    settings = get_settings()
    if settings.gemini_api_key:
        client = genai.Client(
            api_key=settings.gemini_api_key.get_secret_value(),
            http_options=types.HttpOptions(
                timeout=int(settings.adoption_timeout_seconds * 1000)
            ),
        )
        models = GeminiModels(
            vision=settings.gemini_vision_model, image=settings.gemini_image_model
        )
        return GeminiCatArtist(client, models)
    if settings.environment is Environment.LOCAL:
        return FakeCatArtist()
    # 배포한 서버에 키를 빠뜨렸을 때 가짜 그림이 사용자에게 나가지 않게 한다.
    raise ApiError(ErrorCode.ARTIST_UNAVAILABLE)


def get_clock() -> Clock:
    return SystemClock()


def get_adoption_service(
    artist: Annotated[CatArtist, Depends(get_artist)],
    quota: Annotated[AdoptionQuota, Depends(get_quota)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> AdoptionService:
    timeout_seconds = get_settings().adoption_timeout_seconds
    return AdoptionService(artist, quota, clock, timeout_seconds)


AdoptionServiceDep = Annotated[AdoptionService, Depends(get_adoption_service)]
