from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db

router = APIRouter(prefix="/api/categories", tags=["categories"])


@router.get("")
def get_categories(db: Session = Depends(get_db)):
    return (
        db.query(models.Category)
        .filter(models.Category.active.is_(True))
        .order_by(models.Category.name)
        .all()
    )
