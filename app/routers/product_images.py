from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas.product import ProductCode
from ..services import image_service, product_service

router = APIRouter(prefix="/api/products", tags=["product images"])


def _image_response(image):
    return {
        "id": image.id,
        "position": image.position,
        "url": f"/uploads/products/{image.filename}",
    }


@router.post("/{product_id}/images")
async def upload_product_image(
    product_id: ProductCode,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    product = product_service.get_product(product_id, db)
    image = await image_service.save_product_image(product, file, db)
    return {**_image_response(image), "product_id": product_id}


@router.get("/{product_id}/images")
def get_product_images(product_id: ProductCode, db: Session = Depends(get_db)):
    images = image_service.get_product_images(product_id, db)
    return [_image_response(image) for image in images]


@router.delete("/images/{image_id}")
def delete_product_image(image_id: int, db: Session = Depends(get_db)):
    image_service.delete_product_image(image_id, db)
    return {"message": "Imagen eliminada"}
