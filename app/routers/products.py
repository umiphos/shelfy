from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas.product import (
    ProductCode,
    ProductOrder,
    ProductRequest,
    ProductResponse,
)
from ..services import product_service
from ..services.auth_service import require_user_id
from ..services.catalog_service import require_owned_catalog

router = APIRouter(prefix="/api/products", tags=["products"])


@router.get("/{catalog_id}", response_model=list[ProductResponse])
def get_products(
    catalog_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(require_user_id),
):
    require_owned_catalog(catalog_id, user_id, db)
    return product_service.get_products(catalog_id, db)


@router.put("/{catalog_id}/order", status_code=204)
def save_product_order(
    catalog_id: int,
    data: ProductOrder,
    db: Session = Depends(get_db),
    user_id: int = Depends(require_user_id),
):
    require_owned_catalog(catalog_id, user_id, db)
    product_service.save_product_order(catalog_id, data, db)


@router.put("/{catalog_id}/featured", status_code=204)
def save_featured(
    catalog_id: int,
    data: ProductOrder,
    db: Session = Depends(get_db),
    user_id: int = Depends(require_user_id),
):
    require_owned_catalog(catalog_id, user_id, db)
    product_service.save_featured(catalog_id, data, db)


@router.get("/public/{slug}", response_model=list[ProductResponse])
def get_public_products(slug: str, db: Session = Depends(get_db)):
    return product_service.get_public_products(slug, db)


@router.get("/public/{slug}/{product_id}", response_model=ProductResponse)
def get_public_product(
    slug: str, product_id: ProductCode, db: Session = Depends(get_db)
):
    return product_service.get_public_product(slug, product_id, db)


@router.post("", response_model=ProductResponse)
def create_product(
    data: ProductRequest,
    db: Session = Depends(get_db),
    user_id: int = Depends(require_user_id),
):
    product = product_service.stage_new_product(data, user_id, db)
    db.commit()
    return product


@router.get("/item/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: ProductCode,
    db: Session = Depends(get_db),
    user_id: int = Depends(require_user_id),
):
    return product_service.get_owned_product(product_id, user_id, db)


@router.put("/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: ProductCode,
    data: ProductRequest,
    db: Session = Depends(get_db),
    user_id: int = Depends(require_user_id),
):
    product = product_service.get_owned_product(product_id, user_id, db, lock=True)
    product_service.stage_product_update(product, data, db)
    db.commit()
    return product


@router.delete("/{product_id}")
def delete_product(
    product_id: ProductCode,
    db: Session = Depends(get_db),
    user_id: int = Depends(require_user_id),
):
    product = product_service.get_owned_product(product_id, user_id, db)
    product_service.delete_product(product, db)
    return {"message": "Producto eliminado"}
