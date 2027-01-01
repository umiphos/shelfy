from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas.product import ProductCode, ProductRequest, ProductResponse
from ..services import image_service, product_service
from ..services.auth_service import require_user_id, session_user_id

router = APIRouter(prefix="/api/products", tags=["product images"])


def _image_response(image):
    return {
        "id": image.id,
        "position": image.position,
        "url": f"/uploads/products/{image.filename}",
    }


@router.post("/{product_id}/images")
def upload_product_image(
    product_id: ProductCode,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user_id: int = Depends(require_user_id),
):
    product = product_service.get_owned_product(product_id, user_id, db)
    image = image_service.save_gallery(product.id, [file], db)[-1]
    return {**_image_response(image), "product_id": product_id}


class ProductSave(image_service.GalleryOrder):
    product: ProductRequest
    product_id: ProductCode | None = None
    original: ProductRequest | None = None


@router.post("/with-images", response_model=ProductResponse)
def save_product_with_images(
    payload: str = Form(...),
    files: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    user_id: int = Depends(require_user_id),
):
    try:
        data = ProductSave.model_validate_json(payload)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail="Revisa el producto y sus fotos.") from exc

    if data.product_id is None:
        if not files:
            raise HTTPException(status_code=400, detail="Agrega al menos una foto.")
        product = product_service.stage_new_product(data.product, user_id, db)
    else:
        product = product_service.get_owned_product(data.product_id, user_id, db, lock=True)
        if data.original != ProductRequest.model_validate(product, from_attributes=True):
            raise HTTPException(
                status_code=409, detail="El producto cambió. Recarga antes de editar."
            )
        product_service.stage_product_update(product, data.product, db)

    # La galería confirma también el producto en la misma transacción.
    image_service.save_gallery(product.id, files, db, data)
    return product


@router.get("/{product_id}/images")
def get_product_images(
    product_id: ProductCode,
    db: Session = Depends(get_db),
    user_id: int | None = Depends(session_user_id),
):
    images = image_service.get_product_images(product_id, user_id, db)
    return [_image_response(image) for image in images]


@router.delete("/images/{image_id}")
def delete_product_image(
    image_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(require_user_id),
):
    image_service.delete_product_image(image_id, user_id, db)
    return {"message": "Imagen eliminada"}
