from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from .. import models
from ..core.config import settings

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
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
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="Formato de imagen no permitido")

    contents = await file.read()
    if len(contents) > MAX_IMAGE_SIZE:
        raise HTTPException(status_code=400, detail="La imagen no puede superar 2 MB")

    extension = Path(file.filename or "").suffix.lower()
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


def delete_product_image(image_id: int, db: Session) -> None:
    image = (
        db.query(models.ProductImage).filter(models.ProductImage.id == image_id).first()
    )
    if not image:
        raise HTTPException(status_code=404, detail="Imagen no encontrada")
    delete_image_file(image.filename)
    db.delete(image)
    db.commit()


def _images_for_product(product_id: UUID, db: Session):
    return (
        db.query(models.ProductImage)
        .join(models.Product)
        .filter(models.Product.public_id == product_id)
    )


def get_product_images(product_id: UUID, db: Session) -> list[models.ProductImage]:
    return (
        _images_for_product(product_id, db).order_by(models.ProductImage.position).all()
    )


def get_image_path(product_id: UUID, image_id: int, db: Session) -> Path:
    image = (
        _images_for_product(product_id, db)
        .filter(models.ProductImage.id == image_id)
        .first()
    )
    if image:
        path = settings.product_upload_dir / image.filename
        if path.is_file():
            return path
    raise HTTPException(status_code=404, detail="Imagen no encontrada")
