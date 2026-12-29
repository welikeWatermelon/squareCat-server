from datetime import UTC, datetime
from typing import Protocol


class Clock(Protocol):
    """현재 시각. 테스트에서 시각을 바꿀 수 있게 따로 둔다."""

    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)
