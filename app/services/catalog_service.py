import re
import unicodedata

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import models
from ..core.demo import DEMO_CATALOG_SLUG, DEMO_USER_EMAIL, DEMO_USER_PASSWORD
from ..schemas.catalog import CatalogRequest


def generate_slug(name: str) -> str:
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def get_catalog_by_user(user_id: int, db: Session) -> models.Catalog | None:
    return db.query(models.Catalog).filter(models.Catalog.user_id == user_id).first()


def get_public_catalog(slug: str, db: Session) -> models.Catalog:
    catalog = db.query(models.Catalog).filter(models.Catalog.slug == slug).first()
    if not catalog:
        raise HTTPException(status_code=404, detail="Catálogo no encontrado")
    if slug == DEMO_CATALOG_SLUG:
        owner = db.get(models.User, catalog.user_id)
        if (
            not owner
            or owner.email != DEMO_USER_EMAIL
            or owner.password != DEMO_USER_PASSWORD
        ):
            raise HTTPException(status_code=404, detail="Catálogo de ejemplo no disponible")
    return catalog


def require_owned_catalog(catalog_id: int, user_id: int, db: Session) -> None:
    catalog = db.query(models.Catalog).filter_by(id=catalog_id, user_id=user_id).first()
    if not catalog:
        raise HTTPException(status_code=404, detail="Catálogo no encontrado")


def create_catalog(data: CatalogRequest, user_id: int, db: Session) -> models.Catalog:
    if get_catalog_by_user(user_id, db):
        raise HTTPException(status_code=400, detail="El usuario ya tiene un catálogo")

    name = data.name.strip()
    if not name:
        raise HTTPException(
            status_code=400, detail="El nombre del catálogo es obligatorio"
        )

    base_slug = generate_slug(name)
    if not base_slug:
        raise HTTPException(
            status_code=400,
            detail="El nombre del catálogo no permite generar una URL válida",
        )

    if base_slug == DEMO_CATALOG_SLUG:
        raise HTTPException(status_code=400, detail="El nombre Demo está reservado")

    slug = base_slug
    counter = 2
    while db.query(models.Catalog).filter(models.Catalog.slug == slug).first():
        slug = f"{base_slug}-{counter}"
        counter += 1

    catalog = models.Catalog(name=name, slug=slug, user_id=user_id)
    db.add(catalog)
    db.commit()
    db.refresh(catalog)
    return catalog
