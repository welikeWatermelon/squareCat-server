from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import PositiveFloat, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    LOCAL = "local"
    PRODUCTION = "production"


class Settings(BaseSettings):
    """환경변수는 여기에서만 읽는다. 값이 잘못되면 서버가 켜지지 않는다."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # 빠뜨리고 배포해도 문서 화면이 열리지 않게 안전한 쪽을 기본값으로 둔다.
    environment: Environment = Environment.PRODUCTION
    daily_adoption_limit: PositiveInt = 3
    total_daily_adoption_limit: PositiveInt = 300
    # 앱은 30초를 기다린다. 앱이 먼저 포기하면 횟수만 줄 수 있어서 서버가 먼저 끝낸다.
    adoption_timeout_seconds: PositiveFloat = 28
    # 비워 두면 내 컴퓨터(local)에서는 가짜 그림을 쓰고, 배포한 서버는 입양을 막는다.
    gemini_api_key: SecretStr | None = None
    gemini_vision_model: str = "gemini-3.8-flash"
    gemini_image_model: str = "gemini-nano-banana-3"
    database_path: Path = Path("data/squarecat.db")


@lru_cache
def get_settings() -> Settings:
    return Settings()
