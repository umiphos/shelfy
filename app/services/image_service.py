from uuid import uuid4

from fastapi import HTTPException, UploadFile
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


async def save_product_image(
    product: models.Product,
    file: UploadFile,
    db: Session,
) -> models.ProductImage:
    image_count = (
        db.query(models.ProductImage)
        .filter(models.ProductImage.product_id == product.id)
        .count()
    )
    if image_count >= MAX_IMAGES_PER_PRODUCT:
        raise HTTPException(
            status_code=400, detail="El producto permite máximo 5 imágenes"
        )
    extension = IMAGE_EXTENSIONS.get(file.content_type)
    if not extension:
        raise HTTPException(status_code=400, detail="Formato de imagen no permitido")

    contents = await file.read()
    if len(contents) > MAX_IMAGE_SIZE:
        raise HTTPException(status_code=400, detail="La imagen no puede superar 2 MB")

    filename = f"{uuid4().hex}{extension}"
    settings.product_upload_dir.mkdir(parents=True, exist_ok=True)
    (settings.product_upload_dir / filename).write_bytes(contents)

    image = models.ProductImage(
        product_id=product.id,
        filename=filename,
        position=image_count,
    )
    db.add(image)
    db.commit()
    db.refresh(image)
    return image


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
    delete_image_file(image.filename)
    db.delete(image)
    db.commit()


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
        .order_by(models.ProductImage.position)
        .all()
    )
