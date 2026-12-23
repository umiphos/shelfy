from uuid import UUID

from pydantic import BaseModel, Field


class ProductRequest(BaseModel):
    catalog_id: int
    name: str
    price: float
    category_id: int
    quantity: int
    status: str = "available"
    description: str | None = None
    characteristics: str | None = None
    color: str | None = None
    size: str | None = None
    shipping: bool = False
    whatsapp: str | None = None


class ProductResponse(ProductRequest):
    # El cliente sigue usando "id", pero nunca recibe la clave primaria.
    id: UUID = Field(validation_alias="public_id")
