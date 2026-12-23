import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app import database, main, models


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'products.db'}")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys = ON")

    sessions = sessionmaker(bind=engine)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "SessionLocal", sessions)
    monkeypatch.setattr(database, "SessionLocal", sessions)
    monkeypatch.setattr(main.settings, "uploads_dir", tmp_path)
    monkeypatch.setattr(main.settings, "seed_demo_data", False)
    yield sessions
    engine.dispose()


@pytest.fixture
def client(isolated_db):
    with TestClient(main.app) as client, isolated_db() as db:
        db.add(models.User(id=1, email="test@example.com", password="disabled"))
        db.flush()
        db.add(models.Catalog(id=1, name="Catálogo", slug="prueba", user_id=1))
        db.commit()
        yield client


def test_product_crud_uses_only_public_ids(client, isolated_db):
    data = {
        "catalog_id": 1,
        "category_id": 1,
        "name": "Café",
        "price": 100,
        "quantity": 5,
    }
    first = client.post("/api/products", json=data).json()
    second = client.post("/api/products", json=data).json()
    public_id = first["id"]
    assert re.fullmatch(r"PI[0-9]{8}", public_id)
    assert public_id != second["id"]
    assert "public_id" not in first
    listed = client.get("/api/products/1").json()
    assert {p["id"] for p in listed} == {public_id, second["id"]}
    assert client.get(f"/api/products/item/{public_id}").json() == first

    with isolated_db() as db:
        internal_id = db.query(models.Product).filter_by(public_id=public_id).one().id
    assert client.get(f"/api/products/item/{internal_id}").status_code == 422
    assert client.delete(f"/api/products/{internal_id}").status_code == 422

    data["name"] = "Café molido"
    updated = client.put(f"/api/products/{public_id}", json=data).json()
    assert updated["id"] == public_id
    assert updated["name"] == data["name"]
    assert client.delete(f"/api/products/{public_id}").status_code == 200
    assert client.get(f"/api/products/item/{public_id}").status_code == 404
    assert client.get("/api/products/1").json() == [second]


def test_existing_and_new_images_do_not_disclose_product_id(client, isolated_db):
    with isolated_db() as db:
        product = models.Product(
            id=98765, catalog_id=1, category_id=1, name="Taza", price=1, quantity=1
        )
        db.add(product)
        db.flush()
        public_id = product.public_id
        db.add(models.ProductImage(product_id=product.id, filename="98765_1.png"))
        db.commit()
    path = main.settings.product_upload_dir / "98765_1.png"
    path.write_bytes(b"legacy")
    endpoint = f"/api/products/{public_id}/images"
    image = client.get(endpoint).json()[0]
    assert "filename" not in image
    assert image["url"] == f"{endpoint}/{image['id']}"
    assert client.get(image["url"]).content == b"legacy"
    other = client.post(
        "/api/products",
        json={
            "catalog_id": 1,
            "category_id": 1,
            "name": "Otra taza",
            "price": 2,
            "quantity": 1,
        },
    ).json()
    assert client.get(image["url"].replace(public_id, other["id"])).status_code == 404
    assert client.get("/uploads/products/98765_1.png").status_code == 404
    assert client.get("/api/products/98765/images").status_code == 422

    upload = client.post(
        endpoint, files={"file": ("photo.png", b"new", "image/png")}
    ).json()
    assert upload["product_id"] == public_id
    assert "filename" not in upload
    assert client.get(upload["url"]).content == b"new"
    assert client.delete(f"/api/products/{public_id}").status_code == 200
    assert not path.exists()


def test_public_product_belongs_to_slug_and_is_visible(client, isolated_db):
    with isolated_db() as db:
        db.add(models.User(id=2, email="other@example.com", password="disabled"))
        db.flush()
        db.add(models.Catalog(id=2, name="Otro", slug="otro", user_id=2))
        db.commit()
    data = {
        "catalog_id": 1,
        "category_id": 1,
        "name": "Café",
        "price": 100,
        "quantity": 5,
    }
    first = client.post("/api/products", json=data).json()
    other = client.post("/api/products", json={**data, "catalog_id": 2}).json()
    hidden = client.post("/api/products", json={**data, "status": "hidden"}).json()
    public = "/api/products/public/prueba"
    assert client.get(public).json() == [first]
    assert client.get(f"{public}/{first['id']}").json() == first
    assert client.get(f"{public}/{other['id']}").status_code == 404
    assert client.get(f"{public}/{hidden['id']}").status_code == 404
    assert client.get(f"{public}/12345").status_code == 422
    assert client.get(f"/api/products/item/{hidden['id']}").json() == hidden


def test_retries_duplicate_codes_and_keeps_leading_zeros(client, monkeypatch):
    values = iter([42, 42, 12345678])
    monkeypatch.setattr(models, "randbelow", lambda limit: next(values))
    data = {
        "catalog_id": 1,
        "category_id": 1,
        "name": "Café",
        "price": 100,
        "quantity": 5,
    }
    assert client.post("/api/products", json=data).json()["id"] == "PI00000042"
    assert client.post("/api/products", json=data).json()["id"] == "PI12345678"
