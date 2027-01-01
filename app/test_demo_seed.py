import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import main, models
from app.core.demo import DEMO_CATALOG_SLUG, DEMO_USER_EMAIL, DEMO_USER_PASSWORD
from app.database import Base
from app.schemas.auth import LoginRequest, RegisterRequest
from app.schemas.catalog import CatalogRequest
from app.services.auth_service import authenticate_user, register_user
from app.services.catalog_service import create_catalog, get_public_catalog
from app.services.category_seed_service import seed_categories
from app.services.demo_seed_service import DEMO_PRODUCTS, seed_demo_data
from app.services.product_service import get_public_products


@pytest.fixture
def demo_db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'demo.db'}")
    Base.metadata.create_all(bind=engine)
    sessions = sessionmaker(bind=engine)
    with sessions() as db:
        seed_categories(db)
        yield db
    engine.dispose()


def test_demo_seed_is_complete_and_idempotent(tmp_path, demo_db):
    db = demo_db
    real_user = models.User(email="cliente@example.com", password="real")
    db.add(real_user)
    db.flush()
    db.add(models.Catalog(name="Catálogo de cliente", slug="dummy", user_id=real_user.id))
    db.commit()

    seed_demo_data(db, tmp_path)
    seed_demo_data(db, tmp_path)

    catalog = db.query(models.Catalog).filter_by(slug=DEMO_CATALOG_SLUG).one()
    owner = db.get(models.User, catalog.user_id)
    products = db.query(models.Product).filter_by(catalog_id=catalog.id).all()
    assert catalog.name == "Demo"
    assert owner.email == DEMO_USER_EMAIL
    assert owner.password == DEMO_USER_PASSWORD
    assert owner.id != real_user.id
    assert db.query(models.Catalog).filter_by(slug="dummy").one().user_id == real_user.id
    assert len(products) == len(DEMO_PRODUCTS)
    assert db.query(models.ProductImage).count() == len(DEMO_PRODUCTS)
    assert len(list(tmp_path.glob("demo-product-*.webp"))) == len(DEMO_PRODUCTS)
    assert all(p.category and p.subcategory and p.whatsapp is None for p in products)
    assert any(p.status == "sold_out" for p in products)


def test_demo_seed_on_empty_database(tmp_path, demo_db):
    seed_demo_data(demo_db, tmp_path)
    assert demo_db.query(models.User).filter_by(email=DEMO_USER_EMAIL).count() == 1
    assert demo_db.query(models.Product).count() == len(DEMO_PRODUCTS)


def test_demo_slug_collision_does_not_modify_real_catalog(tmp_path, demo_db):
    db = demo_db
    user = models.User(email="cliente@example.com", password="real")
    db.add(user)
    db.flush()
    db.add(models.Catalog(name="Catálogo real", slug=DEMO_CATALOG_SLUG, user_id=user.id))
    db.commit()
    seed_demo_data(db, tmp_path)
    assert db.query(models.Catalog).filter_by(slug=DEMO_CATALOG_SLUG).one().user_id == user.id
    assert db.query(models.Product).count() == 0
    assert not list(tmp_path.glob("demo-product-*.webp"))
    with pytest.raises(HTTPException) as rejected:
        get_public_catalog(DEMO_CATALOG_SLUG, db)
    assert rejected.value.status_code == 404
    with pytest.raises(HTTPException) as rejected:
        get_public_products(DEMO_CATALOG_SLUG, db)
    assert rejected.value.status_code == 404


def test_demo_identity_is_reserved(demo_db):
    for email in (DEMO_USER_EMAIL.upper(), "demo", " DEMO "):
        with pytest.raises(HTTPException) as rejected:
            register_user(RegisterRequest(email=email, password="clave"), demo_db)
        assert rejected.value.status_code == 400
        with pytest.raises(HTTPException) as rejected:
            authenticate_user(LoginRequest(email=email, password=DEMO_USER_PASSWORD), demo_db)
        assert rejected.value.status_code == 401
    user = models.User(email="cliente@example.com", password="real")
    demo_db.add(user)
    demo_db.commit()
    for name in ("Demo", " DEMO ", "Démo", "demo!"):
        with pytest.raises(HTTPException) as rejected:
            create_catalog(CatalogRequest(name=name), user.id, demo_db)
        assert rejected.value.status_code == 400
    catalog = create_catalog(CatalogRequest(name="Demo PrecioInbox"), user.id, demo_db)
    assert catalog.slug == "demo-precioinbox"


def test_demo_failure_does_not_prevent_startup(tmp_path, demo_db, monkeypatch):
    engine = demo_db.get_bind()
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "SessionLocal", sessionmaker(bind=engine))
    monkeypatch.setattr(main.settings, "uploads_dir", tmp_path)
    monkeypatch.setattr(main.settings, "seed_demo_data", True)

    def fail_demo(db, _):
        db.add(models.User(email=DEMO_USER_EMAIL, password=DEMO_USER_PASSWORD))
        db.flush()
        raise OSError("No se pudo copiar una imagen")

    monkeypatch.setattr(main, "seed_demo_data", fail_demo)
    with TestClient(main.app) as client:
        assert client.get("/api/health").json() == {"status": "ok"}

    assert demo_db.query(models.User).filter_by(email=DEMO_USER_EMAIL).count() == 0
    assert demo_db.query(models.Category).count() > 0
