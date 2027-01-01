import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .core.config import settings
from .database import Base, SessionLocal, engine
from .routers import auth, catalogs, categories, health, product_images, products
from .services.category_seed_service import seed_categories
from .services.demo_seed_service import seed_demo_data


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    settings.product_upload_dir.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        seed_categories(db)
    if settings.seed_demo_data:
        try:
            with SessionLocal() as db:
                seed_demo_data(db, settings.product_upload_dir)
        except Exception:
            logging.getLogger(__name__).exception(
                "No se pudo inicializar el catálogo de demostración"
            )
    yield


settings.product_upload_dir.mkdir(parents=True, exist_ok=True)

app = FastAPI(title=settings.app_title, lifespan=lifespan)
app.mount("/uploads", StaticFiles(directory=settings.uploads_dir), name="uploads")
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
