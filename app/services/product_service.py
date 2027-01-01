from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models
from ..core.demo import DEMO_CATALOG_SLUG
from ..schemas.product import ProductOrder, ProductRequest
from .catalog_service import get_public_catalog, require_owned_catalog
from .image_service import delete_image_file

PRODUCT_ORDER = (models.Product.position.asc().nulls_last(), models.Product.id)
VALID_PRODUCT_STATUSES = {"available", "sold_out", "hidden"}


def _validate_product(data: ProductRequest, db: Session) -> None:
    if data.price <= 0:
        raise HTTPException(status_code=400, detail="El precio debe ser mayor que cero")
    if data.quantity <= 0:
        raise HTTPException(
            status_code=400, detail="La cantidad debe ser mayor que cero"
        )
    if data.status not in VALID_PRODUCT_STATUSES:
        raise HTTPException(status_code=400, detail="Estado de producto no válido")
    category = (
        db.query(models.Category)
        .filter(
            models.Category.id == data.category_id, models.Category.active.is_(True)
        )
        .first()
    )
    if not category:
        raise HTTPException(status_code=400, detail="Categoría no válida")
    if data.subcategory_id is not None:
        subcategory = db.get(models.Subcategory, data.subcategory_id)
        if (
            not subcategory
            or not subcategory.active
            or subcategory.category_id != category.id
        ):
            raise HTTPException(status_code=400, detail="Subcategoría no válida")


def get_products(catalog_id: int, db: Session) -> list[models.Product]:
    return (
        db.query(models.Product)
        .filter(models.Product.catalog_id == catalog_id)
        .order_by(*PRODUCT_ORDER)
        .all()
    )


def _lock_products(catalog_id: int, db: Session) -> list[models.Product]:
    # Serializar guardados antes de leer el orden vigente y bloquear las bajas.
    db.query(models.Catalog.id).filter_by(id=catalog_id).with_for_update().one()
    return (
        db.query(models.Product)
        .filter_by(catalog_id=catalog_id)
        .order_by(*PRODUCT_ORDER)
        .with_for_update(of=models.Product)
        .all()
    )


def save_featured(catalog_id: int, data: ProductOrder, db: Session) -> None:
    products = _lock_products(catalog_id, db)
    published = {p.public_id: p for p in products if p.status != "hidden"}
    current = sorted(
        (p for p in published.values() if p.featured_position is not None),
        key=lambda p: p.featured_position,
    )
    if data.previous != [p.public_id for p in current]:
        raise HTTPException(status_code=409, detail="Los destacados cambiaron. Recarga la página.")

    codes = set(data.ordered)
    if len(codes) != len(data.ordered) or not codes <= published.keys():
        raise HTTPException(status_code=400, detail="Selección de destacados no válida")

    limit = min(5, (len(published) + 9) // 10)
    # Si bajó el cupo, permitir reordenar o retirar los suspendidos.
    if len(codes) > limit and not codes.issubset(data.previous):
        raise HTTPException(status_code=409, detail="El cupo cambió. Recarga la página.")

    for product in current:
        product.featured_position = None
    db.flush()
    for position, code in enumerate(data.ordered, start=1):
        published[code].featured_position = position
    db.commit()


def save_product_order(catalog_id: int, data: ProductOrder, db: Session) -> None:
    products = _lock_products(catalog_id, db)
    by_code = {product.public_id: product for product in products}
    if list(by_code) != data.previous:
        raise HTTPException(
            status_code=409, detail="El catálogo cambió. Recarga la página."
        )
    if len(data.ordered) != len(products) or set(data.ordered) != by_code.keys():
        raise HTTPException(status_code=400, detail="Orden de productos no válido")

    # Liberar las posiciones antes de intercambiarlas bajo la restricción UNIQUE.
    for product in products:
        product.position = None
    db.flush()
    for position, code in enumerate(data.ordered, start=1):
        by_code[code].position = position
    db.commit()


def _public_products(slug: str, db: Session):
    if slug == DEMO_CATALOG_SLUG:
        get_public_catalog(slug, db)
    return (
        db.query(models.Product)
        .join(models.Catalog)
        .filter(models.Catalog.slug == slug, models.Product.status != "hidden")
    )


def get_public_products(slug: str, db: Session) -> list[models.Product]:
    return _public_products(slug, db).order_by(*PRODUCT_ORDER).all()


def get_public_product(slug: str, product_id: str, db: Session) -> models.Product:
    product = (
        _public_products(slug, db)
        .filter(models.Product.public_id == product_id)
        .first()
    )
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return product


def get_owned_product(
    product_id: str, user_id: int, db: Session, *, lock: bool = False
) -> models.Product:
    query = (
        db.query(models.Product)
        .join(models.Catalog)
        .filter(
            models.Product.public_id == product_id, models.Catalog.user_id == user_id
        )
    )
    if lock:
        query = query.with_for_update(of=models.Product)
    product = query.first()
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return product


def stage_new_product(data: ProductRequest, user_id: int, db: Session) -> models.Product:
    require_owned_catalog(data.catalog_id, user_id, db)
    _validate_product(data, db)
    for _ in range(5):
        code = models.generate_product_code()
        product = models.Product(public_id=code, **data.model_dump())
        product.name = product.name.strip()
        db.add(product)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            # Solo reintentar si otro producto ya tiene este código.
            if not db.query(models.Product.id).filter_by(public_id=code).first():
                raise
            continue
        return product
    raise HTTPException(
        status_code=503, detail="No se pudo asignar un código de producto"
    )


def stage_product_update(
    product: models.Product, data: ProductRequest, db: Session
) -> None:
    _validate_product(data, db)
    if data.status == "hidden":
        product.featured_position = None
    changes = data.model_dump(exclude={"catalog_id"})
    # Un cliente anterior no envía este campo. Un null explícito sí lo elimina.
    if (
        "subcategory_id" not in data.model_fields_set
        and data.category_id == product.category_id
    ):
        changes.pop("subcategory_id")
    for field, value in changes.items():
        setattr(product, field, value)
    product.name = product.name.strip()


def delete_product(product: models.Product, db: Session) -> None:
    images = (
        db.query(models.ProductImage)
        .filter(models.ProductImage.product_id == product.id)
        .all()
    )
    for image in images:
        delete_image_file(image.filename)
        db.delete(image)
    # PostgreSQL comprueba la clave foránea antes de eliminar el producto.
    db.flush()
    db.delete(product)
    db.commit()
