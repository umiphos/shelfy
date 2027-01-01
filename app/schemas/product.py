from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

ProductCode = Annotated[str, StringConstraints(pattern=r"^PI[0-9]{8}$")]


class ProductOrder(BaseModel):
    previous: list[ProductCode]
    ordered: list[ProductCode]


class ProductRequest(BaseModel):
    catalog_id: int
    name: str
    price: float
    category_id: int
    subcategory_id: int | None = None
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
    id: ProductCode = Field(validation_alias="public_id")
    featured_position: int | None = None
    category: str | None
    subcategory: str | None
