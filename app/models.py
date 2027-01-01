from datetime import datetime
from secrets import randbelow

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    email: Mapped[str] = mapped_column(
        String,
        unique=True,
        index=True,
    )

    password: Mapped[str] = mapped_column(
        String,
    )


class UserSession(Base):
    __tablename__ = "user_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime]


class Catalog(Base):
    __tablename__ = "catalogs"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String,
    )

    slug: Mapped[str] = mapped_column(
        String,
        unique=True,
        index=True,
        nullable=False,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        unique=True,
        nullable=False,
    )


def generate_product_code() -> str:
    return f"PI{randbelow(100_000_000):08d}"


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("catalog_id", "position"),
        UniqueConstraint("catalog_id", "featured_position"),
    )

    featured_position: Mapped[int | None] = mapped_column()

    # Sin posición manual, los productos se muestran al final por orden de alta.
    position: Mapped[int | None] = mapped_column()

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    public_id: Mapped[str] = mapped_column(
        String(10), default=generate_product_code, unique=True, index=True
    )

    catalog_id: Mapped[int] = mapped_column(
        ForeignKey("catalogs.id"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    price: Mapped[float] = mapped_column(
        nullable=False,
    )

    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id"),
        nullable=False,
        index=True,
    )

    subcategory_id: Mapped[int | None] = mapped_column(ForeignKey("subcategories.id"))
    category_record: Mapped["Category"] = relationship(lazy="joined", viewonly=True)
    subcategory_record: Mapped["Subcategory | None"] = relationship(
        "Subcategory", lazy="joined", viewonly=True
    )

    @property
    def category(self) -> str | None:
        row = self.category_record
        return row.name if row and row.active else None

    @property
    def subcategory(self) -> str | None:
        row = self.subcategory_record
        if self.category and row and row.active and row.category_id == self.category_id:
            return row.name
        return None

    quantity: Mapped[int] = mapped_column(
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String,
        default="available",
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    characteristics: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    color: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    size: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    shipping: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
    )

    whatsapp: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )


class ProductImage(Base):
    __tablename__ = "product_images"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"),
        nullable=False,
        index=True,
    )

    filename: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    position: Mapped[int] = mapped_column(
        nullable=False,
        default=0,
    )


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String,
        unique=True,
        nullable=False,
    )

    active: Mapped[bool] = mapped_column(
        default=True,
        nullable=False,
    )


class Subcategory(Base):
    __tablename__ = "subcategories"
    __table_args__ = (UniqueConstraint("category_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    name: Mapped[str] = mapped_column(String)
    active: Mapped[bool] = mapped_column(default=True)
