from typing import Annotated

from fastapi import APIRouter, Depends, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas.product import ProductCode
from ..services import image_service, product_service

DBSession = Annotated[Session, Depends(get_db)]
router = APIRouter(prefix="/api/products", tags=["product images"])


def _image_response(image, product_id: ProductCode):
    # Los nombres de archivo anteriores contienen la clave interna del producto.
    return {
        "id": image.id,
        "position": image.position,
        "url": f"/api/products/{product_id}/images/{image.id}",
    }


@router.post("/{product_id}/images")
async def upload_product_image(
    product_id: ProductCode,
    file: UploadFile,
    db: DBSession,
):
    product = product_service.get_product(product_id, db)
    image = await image_service.save_product_image(product, file, db)
    return {**_image_response(image, product_id), "product_id": product_id}


@router.get("/{product_id}/images")
def get_product_images(product_id: ProductCode, db: DBSession):
    images = image_service.get_product_images(product_id, db)
    return [_image_response(image, product_id) for image in images]


@router.get("/{product_id}/images/{image_id}", response_class=FileResponse)
def get_product_image(product_id: ProductCode, image_id: int, db: DBSession):
    return FileResponse(image_service.get_image_path(product_id, image_id, db))


@router.delete("/images/{image_id}")
def delete_product_image(image_id: int, db: DBSession):
    image_service.delete_product_image(image_id, db)
    return {"message": "Imagen eliminada"}
