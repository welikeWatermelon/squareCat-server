from datetime import date
from typing import Protocol
from uuid import UUID


class AdoptionQuota(Protocol):
    """기기마다 하루에 쓴 입양 횟수."""

    async def try_use(self, device_id: UUID, day: date, limit: int) -> int | None:
        """한 번 쓰고 남은 횟수를 돌려준다. 이미 다 썼으면 None."""
        ...

    async def give_back(self, device_id: UUID, day: date) -> None:
        """그리기에 실패했을 때 쓴 횟수를 돌려준다."""
        ...


class InMemoryAdoptionQuota:
    """개발용. 서버를 다시 켜면 횟수가 지워지고, 서버가 여러 대면 따로 센다."""

    def __init__(self) -> None:
        self._day: date | None = None
        self._used: dict[UUID, int] = {}

    async def try_use(self, device_id: UUID, day: date, limit: int) -> int | None:
        if self._day != day:
            # 지난 날의 기록이 메모리에 쌓이지 않게 비운다.
            self._day, self._used = day, {}
        used = self._used.get(device_id, 0)
        if used >= limit:
            return None
        self._used[device_id] = used + 1
        return limit - used - 1

    async def give_back(self, device_id: UUID, day: date) -> None:
        if self._day == day and self._used.get(device_id, 0) > 0:
            self._used[device_id] -= 1
