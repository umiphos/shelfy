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


ORIGIN = "http://localhost:5173"
API_URL = "https://api.example.com"


def login(client, email):
    credentials = {"email": email, "password": "test-password"}
    account = client.post("/api/register", json=credentials)
    assert account.status_code == 200
    response = client.post("/api/login", json=credentials)
    assert response.status_code == 200
    assert response.json()["id"] == account.json()["id"]
    assert "HttpOnly" in response.headers["set-cookie"]
    return account.json()["id"]


@pytest.fixture
def client(isolated_db):
    with TestClient(main.app, base_url=API_URL, headers={"Origin": ORIGIN}) as client:
        assert login(client, "test@example.com") == 1
        assert client.post("/api/catalogs", json={"name": "Prueba"}).status_code == 200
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


def test_product_images_use_opaque_static_urls(client):
    data = {
        "catalog_id": 1,
        "category_id": 1,
        "name": "Taza",
        "price": 1,
        "quantity": 1,
    }
    product = client.post("/api/products", json=data).json()
    endpoint = f"/api/products/{product['id']}/images"
    upload = client.post(
        endpoint, files={"file": ("photo.png", b"new", "image/png")}
    ).json()
    assert upload["product_id"] == product["id"]
    assert re.fullmatch(r"/uploads/products/[0-9a-f]{32}\.png", upload["url"])
    assert client.get(endpoint).json()[0]["url"] == upload["url"]
    assert client.get("/api/products/12345/images").status_code == 422
    path = main.settings.uploads_dir / upload["url"].removeprefix("/uploads/")
    assert path.read_bytes() == b"new"
    assert client.delete(f"/api/products/{product['id']}").status_code == 200
    assert not path.exists()


def test_public_product_belongs_to_slug_and_is_visible(client):
    data = {
        "catalog_id": 1,
        "category_id": 1,
        "name": "Café",
        "price": 100,
        "quantity": 5,
    }
    first = client.post("/api/products", json=data).json()
    hidden = client.post("/api/products", json={**data, "status": "hidden"}).json()
    public = "/api/products/public/prueba"
    assert client.get(public).json() == [first]
    assert client.get(f"{public}/{first['id']}").json() == first
    assert client.get(f"/api/products/public/otro/{first['id']}").status_code == 404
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


def test_management_is_limited_to_owner(client):
    data = {
        "catalog_id": 1,
        "category_id": 1,
        "name": "Café",
        "price": 100,
        "quantity": 5,
    }
    photo = {"file": ("photo.png", b"new", "image/png")}
    public = client.post("/api/products", json=data).json()
    hidden = client.post("/api/products", json={**data, "status": "hidden"}).json()
    product_url = f"/api/products/{hidden['id']}"
    item_url = f"/api/products/item/{hidden['id']}"
    images_url = f"{product_url}/images"
    image = client.post(images_url, files=photo).json()
    public_images_url = f"/api/products/{public['id']}/images"
    assert client.post(public_images_url, files=photo).status_code == 200
    delete_image_url = f"/api/products/images/{image['id']}"

    other = TestClient(main.app, base_url=API_URL, headers={"Origin": ORIGIN})
    assert other.get("/api/catalogs/1").status_code == 401
    assert other.get(item_url).status_code == 401
    assert other.delete(product_url).status_code == 401
    assert other.get("/api/catalogs/public/prueba").status_code == 200
    assert other.get("/api/products/public/prueba").json() == [public]
    assert other.get(f"/api/products/public/prueba/{public['id']}").json() == public
    assert len(other.get(public_images_url).json()) == 1
    assert other.get(images_url).json() == []

    user_id = login(other, "other@example.com")
    own_catalog = other.post("/api/catalogs", json={"name": "Otro", "user_id": 1})
    assert own_catalog.status_code == 200
    assert own_catalog.json()["user_id"] == user_id
    assert other.get("/api/catalogs/1").status_code == 404
    assert other.get("/api/products/1").status_code == 404
    assert other.get(item_url).status_code == 404
    assert other.post("/api/products", json=data).status_code == 404
    assert other.put(product_url, json=data).status_code == 404
    assert other.delete(product_url).status_code == 404
    assert other.post(images_url, files=photo).status_code == 404
    assert other.delete(delete_image_url).status_code == 404
    assert other.get(images_url).json() == []

    assert (
        client.delete(
            delete_image_url, headers={"Origin": "https://untrusted.example.com"}
        ).status_code
        == 403
    )
    assert client.get(item_url).json() == hidden
    assert len(client.get(images_url).json()) == 1
    assert client.delete(delete_image_url).status_code == 200


def test_logout_revokes_session(client):
    token = client.cookies["__Host-precioinbox-session"]
    assert client.post("/api/logout").status_code == 200
    assert "__Host-precioinbox-session" not in client.cookies
    client.cookies.set("__Host-precioinbox-session", token)
    assert client.get("/api/catalogs/1").status_code == 401
