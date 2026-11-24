"""Rutas geográficas: sectores (geometrías de demostración)."""
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import reports as svc

router = APIRouter(tags=["geo"])


@router.get("/neighborhoods")
def neighborhoods(db: Annotated[Session, Depends(get_db)]):
    return svc.neighborhoods_geojson(db)
