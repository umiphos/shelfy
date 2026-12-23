from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect

from . import models
from .core.config import settings
from .database import Base, SessionLocal, engine
from .routers import auth, catalogs, categories, health, product_images, products
from .services.demo_seed_service import seed_demo_data


def ensure_product_public_ids() -> None:
    """create_all no añade columnas a tablas existentes."""
    with engine.begin() as conn:
        if conn.dialect.name == "sqlite":
            conn.exec_driver_sql("BEGIN IMMEDIATE")
        if any(c["name"] == "public_id" for c in inspect(conn).get_columns("products")):
            return

        if conn.dialect.name == "postgresql":
            conn.exec_driver_sql(
                "ALTER TABLE products ADD COLUMN IF NOT EXISTS public_id UUID "
                "NOT NULL DEFAULT gen_random_uuid()"
            )
        else:
            # SQLite almacena los UUID de SQLAlchemy como 32 caracteres hexadecimales.
            conn.exec_driver_sql("ALTER TABLE products ADD COLUMN public_id CHAR(32)")
            ids = conn.exec_driver_sql("SELECT id FROM products").scalars().all()
            if ids:
                conn.exec_driver_sql(
                    "UPDATE products SET public_id = ? WHERE id = ?",
                    [(uuid4().hex, product_id) for product_id in ids],
                )
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_products_public_id ON products (public_id)"
        )


def ensure_default_category() -> None:
    with SessionLocal() as db:
        category = (
            db.query(models.Category)
            .filter(models.Category.name == "General / Otros")
            .first()
        )
        if not category:
            db.add(models.Category(name="General / Otros", active=True))
            db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_product_public_ids()
    settings.product_upload_dir.mkdir(parents=True, exist_ok=True)
    ensure_default_category()
    if settings.seed_demo_data:
        with SessionLocal() as db:
            seed_demo_data(db, settings.product_upload_dir)
    yield


app = FastAPI(title=settings.app_title, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(catalogs.router)
app.include_router(products.router)
app.include_router(product_images.router)
app.include_router(categories.router)
