from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db

router = APIRouter(prefix="/api/categories", tags=["categories"])


@router.get("")
def get_categories(db: Session = Depends(get_db)):
    categories = (
        db.query(models.Category)
        .filter(models.Category.active.is_(True))
        .order_by(models.Category.name)
        .all()
    )
    result = {
        c.id: {"id": c.id, "name": c.name, "active": c.active, "subcategories": []}
        for c in categories
    }
    children = (
        db.query(models.Subcategory)
        .filter(models.Subcategory.active.is_(True))
        .order_by(models.Subcategory.name)
    )
    for child in children:
        if child.category_id in result:
            result[child.category_id]["subcategories"].append(
                {"id": child.id, "name": child.name}
            )
    return list(result.values())
