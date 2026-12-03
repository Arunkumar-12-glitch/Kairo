from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text

from ..context import Db, public
from ..schemas import HealthOut

router = APIRouter(prefix="/health", tags=["health"], dependencies=[Depends(public)])


@router.get("/live")
def live() -> HealthOut:
    return HealthOut(status="ok")


@router.get("/ready")
def ready(db: Db) -> HealthOut:
    with db.unscoped() as conn:
        conn.execute(text("select 1"))
    return HealthOut(status="ok")
