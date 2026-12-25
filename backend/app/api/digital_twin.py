from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.dependencies import CurrentUser, Database
from app.schemas.digital_twin import Bottlenecks, CriticalPath, DigitalTwin, Graph, ReadinessReport
from app.services.digital_twin import Twin, load

router = APIRouter(prefix="/api/v1/goals/{gid}", tags=["Goal Digital Twin"])


def current_twin(gid: UUID, user: CurrentUser, db: Database) -> Twin:
    return load(db, user.id, gid)


OwnedTwin = Annotated[Twin, Depends(current_twin)]


@router.get("/digital-twin")
def digital_twin(twin: OwnedTwin, db: Database) -> DigitalTwin:
    return twin.summary(db)


@router.get("/graph")
def graph(twin: OwnedTwin) -> Graph:
    return twin.graph()


@router.get("/critical-path")
def critical_path(twin: OwnedTwin) -> CriticalPath:
    return twin.critical_path()


@router.get("/readiness")
def readiness(twin: OwnedTwin) -> ReadinessReport:
    return twin.readiness()


@router.get("/bottlenecks")
def bottlenecks(twin: OwnedTwin) -> Bottlenecks:
    return twin.bottlenecks()
