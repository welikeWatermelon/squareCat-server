import asyncio
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Protocol
from uuid import UUID

from app.adoptions.domain import QuotaLimits, QuotaStatus
from app.errors import ApiError, ErrorCode

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS adoption_usage (
    day TEXT NOT NULL,
    device_id TEXT NOT NULL,
    used INTEGER NOT NULL,
    PRIMARY KEY (day, device_id)
)
"""
_ADD_ONE = """
INSERT INTO adoption_usage (day, device_id, used) VALUES (?, ?, 1)
ON CONFLICT (day, device_id) DO UPDATE SET used = used + 1
"""


class AdoptionQuota(Protocol):
    """기기마다 하루에 쓴 입양 횟수."""

    async def use(self, device_id: UUID, day: date) -> int:
        """한 번 쓰고 남은 횟수를 돌려준다. 한도를 넘으면 ApiError를 던진다."""
        ...

    async def give_back(self, device_id: UUID, day: date) -> None:
        """그리기에 실패했을 때 쓴 횟수를 돌려준다."""
        ...

    async def status(self, device_id: UUID, day: date) -> QuotaStatus: ...


class SqliteAdoptionQuota:
    """서버를 다시 켜도 횟수가 남는다. 서버 한 대에서만 쓴다."""

    def __init__(self, path: Path, limits: QuotaLimits) -> None:
        self._path = path
        self._limits = limits
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._transaction() as db:
            db.execute(_CREATE_TABLE)

    async def use(self, device_id: UUID, day: date) -> int:
        return await asyncio.to_thread(self._use, device_id, day)

    async def give_back(self, device_id: UUID, day: date) -> None:
        await asyncio.to_thread(self._give_back, device_id, day)

    async def status(self, device_id: UUID, day: date) -> QuotaStatus:
        remaining = await asyncio.to_thread(self._remaining, device_id, day)
        return QuotaStatus(remaining, self._limits.per_device)

    def _use(self, device_id: UUID, day: date) -> int:
        with self._transaction() as db:
            db.execute("DELETE FROM adoption_usage WHERE day < ?", (day.isoformat(),))
            used = self._count_device(db, device_id, day)
            if used >= self._limits.per_device:
                raise ApiError(ErrorCode.DAILY_LIMIT_REACHED)
            if self._count_total(db, day) >= self._limits.total:
                raise ApiError(ErrorCode.SERVICE_LIMIT_REACHED)
            db.execute(_ADD_ONE, (day.isoformat(), str(device_id)))
            return self._limits.per_device - used - 1

    def _give_back(self, device_id: UUID, day: date) -> None:
        with self._transaction() as db:
            db.execute(
                "UPDATE adoption_usage SET used = used - 1 "
                "WHERE day = ? AND device_id = ? AND used > 0",
                (day.isoformat(), str(device_id)),
            )

    def _remaining(self, device_id: UUID, day: date) -> int:
        with self._transaction() as db:
            used = self._count_device(db, device_id, day)
        return max(0, self._limits.per_device - used)

    @staticmethod
    def _count_device(db: sqlite3.Connection, device_id: UUID, day: date) -> int:
        row = db.execute(
            "SELECT used FROM adoption_usage WHERE day = ? AND device_id = ?",
            (day.isoformat(), str(device_id)),
        ).fetchone()
        return int(row[0]) if row else 0

    @staticmethod
    def _count_total(db: sqlite3.Connection, day: date) -> int:
        row = db.execute(
            "SELECT COALESCE(SUM(used), 0) FROM adoption_usage WHERE day = ?",
            (day.isoformat(),),
        ).fetchone()
        return int(row[0])

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self._path, timeout=5, isolation_level=None)
        try:
            # 읽고 나서 쓰는 사이에 다른 요청이 끼어들지 못하게 처음부터 잠근다.
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()
