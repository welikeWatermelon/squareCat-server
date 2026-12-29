import asyncio
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from app.adoptions.domain import QuotaLimits, QuotaStatus
from app.adoptions.quota import SqliteAdoptionQuota
from app.errors import ApiError, ErrorCode

TODAY = date(2027, 1, 1)

type QuotaFactory = Callable[[int, int], SqliteAdoptionQuota]


@pytest.fixture
def make_quota(tmp_path: Path) -> QuotaFactory:
    def make(per_device: int, total: int) -> SqliteAdoptionQuota:
        return SqliteAdoptionQuota(
            tmp_path / "sub" / "q.db", QuotaLimits(per_device, total)
        )

    return make


def test_서버를_다시_켜도_쓴_횟수가_남는다(make_quota: QuotaFactory) -> None:
    device = uuid4()
    asyncio.run(make_quota(3, 100).use(device, TODAY))

    assert asyncio.run(make_quota(3, 100).status(device, TODAY)) == QuotaStatus(2, 3)


def test_동시에_여러_번_눌러도_한도를_넘지_않는다(make_quota: QuotaFactory) -> None:
    quota, device = make_quota(3, 100), uuid4()

    async def press_many() -> list[int | BaseException]:
        presses = (quota.use(device, TODAY) for _ in range(12))
        return await asyncio.gather(*presses, return_exceptions=True)

    results = asyncio.run(press_many())

    assert sorted(r for r in results if isinstance(r, int)) == [0, 1, 2]


def test_기기를_바꿔도_서버_전체_한도를_넘지_않는다(make_quota: QuotaFactory) -> None:
    quota = make_quota(3, 2)
    asyncio.run(quota.use(uuid4(), TODAY))
    asyncio.run(quota.use(uuid4(), TODAY))

    with pytest.raises(ApiError) as caught:
        asyncio.run(quota.use(uuid4(), TODAY))

    assert caught.value.code is ErrorCode.SERVICE_LIMIT_REACHED


def test_다음_날에는_새로_센다(make_quota: QuotaFactory) -> None:
    quota, device = make_quota(1, 100), uuid4()
    asyncio.run(quota.use(device, TODAY))

    assert asyncio.run(quota.use(device, TODAY + timedelta(days=1))) == 0
