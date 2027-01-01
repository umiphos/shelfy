import logging
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from pydantic import BaseModel, Field, StrictInt
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import models
from ..core.config import settings

IMAGE_EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_IMAGE_SIZE = 2 * 1024 * 1024
MAX_IMAGES_PER_PRODUCT = 5


def delete_image_file(filename: str) -> None:
    filepath = settings.product_upload_dir / filename
    if filepath.exists():
        filepath.unlink()


class GalleryOrder(BaseModel):
    previous: list[StrictInt]
    # Each null consumes the next uploaded file.
    order: list[StrictInt | None] = Field(max_length=MAX_IMAGES_PER_PRODUCT)


def _ordered_images(product_id: int, db: Session):
    return (
        db.query(models.ProductImage)
        .filter_by(product_id=product_id)
        .populate_existing()
        .order_by(models.ProductImage.position, models.ProductImage.id)
        .all()
    )


def _lock_gallery(product_id: int, db: Session):
    product = db.query(models.Product.id).filter_by(id=product_id).with_for_update().first()
    if not product:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return _ordered_images(product_id, db)


def _remove_files(filenames):
    for filename in filenames:
        try:
            delete_image_file(filename)
        except OSError:
            logging.getLogger(__name__).exception("No se pudo borrar %s", filename)


def _read_image(file: UploadFile):
    extension = IMAGE_EXTENSIONS.get(file.content_type)
    if not extension:
        raise HTTPException(status_code=400, detail="Formato de imagen no permitido")
    contents = file.file.read(MAX_IMAGE_SIZE + 1)
    if len(contents) > MAX_IMAGE_SIZE:
        raise HTTPException(status_code=400, detail="La imagen no puede superar 2 MB")
    if not contents:
        raise HTTPException(status_code=400, detail="La imagen está vacía")
    return f"{uuid4().hex}{extension}", contents


def save_gallery(
    product_id: int,
    files: list[UploadFile],
    db: Session,
    gallery: GalleryOrder | None = None,
) -> list[models.ProductImage]:
    current = {img.id: img for img in _lock_gallery(product_id, db)}
    if gallery and gallery.previous != list(current):
        raise HTTPException(
            status_code=409, detail="Las fotos cambiaron. Recarga el producto antes de editar."
        )
    order = gallery.order if gallery else [*current, *([None] * len(files))]
    if len(order) > MAX_IMAGES_PER_PRODUCT:
        raise HTTPException(status_code=400, detail="El producto permite máximo 5 imágenes")
    kept = [i for i in order if i is not None]
    if (
        len(kept) != len(set(kept))
        or not current.keys() >= set(kept)
        or order.count(None) != len(files)
    ):
        raise HTTPException(status_code=400, detail="Orden de imágenes inválido")

    uploads = iter([_read_image(file) for file in files])
    created = []
    result = []
    try:
        for position, image_id in enumerate(order):
            if image_id is None:
                filename, contents = next(uploads)
                created.append(filename)
                (settings.product_upload_dir / filename).write_bytes(contents)
                image = models.ProductImage(product_id=product_id, filename=filename)
                db.add(image)
            else:
                image = current.pop(image_id)
            image.position = position
            result.append(image)

        removed = [image.filename for image in current.values()]
        for image in current.values():
            db.delete(image)
        db.commit()
    except Exception:
        db.rollback()
        _remove_files(created)
        raise
    _remove_files(removed)
    return result


def delete_product_image(image_id: int, user_id: int, db: Session) -> None:
    image = (
        db.query(models.ProductImage)
        .join(models.Product)
        .join(models.Catalog)
        .filter(models.ProductImage.id == image_id, models.Catalog.user_id == user_id)
        .first()
    )
    if not image:
        raise HTTPException(status_code=404, detail="Imagen no encontrada")
    images = _lock_gallery(image.product_id, db)
    if image not in images:
        raise HTTPException(status_code=404, detail="Imagen no encontrada")
    filename = image.filename
    images.remove(image)
    db.delete(image)
    for position, remaining in enumerate(images):
        remaining.position = position
    db.commit()
    _remove_files([filename])


def get_product_images(
    product_id: str, user_id: int | None, db: Session
) -> list[models.ProductImage]:
    visibility = models.Product.status != "hidden"
    if user_id is not None:
        visibility = or_(visibility, models.Catalog.user_id == user_id)
    return (
        db.query(models.ProductImage)
        .join(models.Product)
        .join(models.Catalog)
        .filter(models.Product.public_id == product_id, visibility)
        .order_by(models.ProductImage.position, models.ProductImage.id)
        .all()
    )
