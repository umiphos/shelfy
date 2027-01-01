import logging
from dataclasses import dataclass
from pathlib import Path
from shutil import copyfile

from sqlalchemy import text
from sqlalchemy.orm import Session

from .. import models
from ..core.demo import DEMO_CATALOG_SLUG, DEMO_USER_EMAIL, DEMO_USER_PASSWORD

logger = logging.getLogger(__name__)
DEMO_PHOTOS = Path(__file__).resolve().parents[1] / "assets" / "demo"


@dataclass(frozen=True)
class DemoProduct:
    photo: str
    name: str
    price: float
    category: str
    subcategory: str
    quantity: int
    description: str
    characteristics: str
    size: str
    color: str | None = None
    shipping: bool = True
    status: str = "available"


DEMO_PRODUCTS = (
    DemoProduct(
        photo="cafe",
        name="Café artesanal de Colima",
        price=180,
        category="Alimentos y bebidas",
        subcategory="Café",
        quantity=18,
        description="Café en grano de tueste medio, con aroma a cacao y notas de nuez. Ideal para preparar en prensa francesa o cafetera.",
        characteristics="Grano entero · Tueste medio",
        size="500 g",
    ),
    DemoProduct(
        photo="miel",
        name="Miel multifloral",
        price=145,
        category="Alimentos y bebidas",
        subcategory="Miel",
        quantity=12,
        description="Miel dorada de sabor floral suave. Acompaña tu pan tostado, yogur o bebidas calientes.",
        characteristics="Frasco de vidrio",
        size="350 ml",
    ),
    DemoProduct(
        photo="taza",
        name="Taza de barro pintada a mano",
        price=220,
        category="Artesanías y manualidades",
        subcategory="Cerámica",
        quantity=1,
        description="Taza de barro decorada con motivos florales. El acabado y los detalles pueden variar entre piezas.",
        characteristics="Barro esmaltado · Hecha a mano",
        size="350 ml",
        color="Terracota",
    ),
    DemoProduct(
        photo="bolsa",
        name="Bolsa tejida de palma",
        price=390,
        category="Artesanías y manualidades",
        subcategory="Tejidos",
        quantity=4,
        description="Bolsa ligera de palma tejida con asas reforzadas, perfecta para ir al mercado o salir de paseo.",
        characteristics="Fibra natural · Asas trenzadas",
        size="Mediana",
        color="Natural",
    ),
    DemoProduct(
        photo="camote",
        name="Chips de camote",
        price=45,
        category="Botanas y dulces",
        subcategory="Frituras",
        quantity=15,
        description="Rebanadas crujientes de camote con un toque de sal. Una botana para disfrutar en cualquier momento.",
        characteristics="Bolsa individual",
        size="100 g",
        shipping=False,
    ),
    DemoProduct(
        photo="limon",
        name="Limón mexicano",
        price=35,
        category="Agricultura y ganadería",
        subcategory="Frutas",
        quantity=10,
        description="Limones frescos para preparar aguas, aderezos y platillos. Se venden por kilogramo.",
        characteristics="Fruta fresca · Venta por peso",
        size="1 kg",
        shipping=False,
    ),
    DemoProduct(
        photo="mermelada",
        name="Conserva de mango",
        price=85,
        category="Alimentos y bebidas",
        subcategory="Conservas",
        quantity=0,
        description="Conserva artesanal de mango con trocitos de fruta. Ideal para acompañar pan, quesos o postres.",
        characteristics="Frasco de vidrio",
        size="250 g",
        status="sold_out",
    ),
    DemoProduct(
        photo="cuaderno",
        name="Cuaderno artesanal de bolsillo",
        price=120,
        category="Papelería y oficina",
        subcategory="Cuadernos",
        quantity=8,
        description="Cuaderno de cubierta kraft y encuadernación cosida, pensado para apuntes, dibujos y listas.",
        characteristics="80 hojas sin líneas",
        size="A6",
        color="Kraft",
    ),
    DemoProduct(
        photo="vela",
        name="Vela artesanal de soya",
        price=165,
        category="Artesanías y manualidades",
        subcategory="Velas",
        quantity=6,
        description="Vela de cera de soya en un vaso de vidrio sencillo, con un aroma delicado a vainilla.",
        characteristics="Mecha de algodón · Vaso reutilizable",
        size="180 g",
        color="Marfil",
    ),
)


def _get_or_create_demo_catalog(db: Session) -> models.Catalog | None:
    # No adoptar ninguna cuenta ni catálogo preexistentes de usuarios reales.
    db.execute(
        text("INSERT INTO users (email, password) VALUES (:email, :password) "
             "ON CONFLICT (email) DO NOTHING"),
        {"email": DEMO_USER_EMAIL, "password": DEMO_USER_PASSWORD},
    )
    user = db.query(models.User).filter_by(email=DEMO_USER_EMAIL).one()
    if user.password != DEMO_USER_PASSWORD:
        logger.warning("La identidad reservada de la demo está ocupada. No se sembrarán datos.")
        return None

    db.execute(
        text("INSERT INTO catalogs (name, slug, user_id) VALUES (:name, :slug, :user_id) "
             "ON CONFLICT DO NOTHING"),
        {
            "name": "Mercado Colima — Catálogo de muestra",
            "slug": DEMO_CATALOG_SLUG,
            "user_id": user.id,
        },
    )
    # Serializar el seed de productos cuando dos instancias arrancan en PostgreSQL.
    catalog = (
        db.query(models.Catalog)
        .filter_by(slug=DEMO_CATALOG_SLUG, user_id=user.id)
        .with_for_update()
        .first()
    )
    if not catalog:
        logger.warning("La URL o cuenta reservada de la demo está ocupada. No se sembrarán datos.")
    return catalog


def _ensure_demo_image(
    product: models.Product,
    definition: DemoProduct,
    upload_dir: Path,
    db: Session,
) -> None:
    filename = f"demo-product-{product.public_id}-{definition.photo}.webp"
    upload_dir.mkdir(parents=True, exist_ok=True)
    copyfile(DEMO_PHOTOS / f"{definition.photo}.webp", upload_dir / filename)

    image = db.query(models.ProductImage).filter_by(
        product_id=product.id, filename=filename
    ).first()
    if image is None:
        db.add(models.ProductImage(product_id=product.id, filename=filename, position=0))


def seed_demo_data(db: Session, product_upload_dir: Path) -> None:
    """Crear o actualizar exclusivamente el catálogo de demostración."""
    catalog = _get_or_create_demo_catalog(db)
    if catalog is None:
        db.rollback()
        return

    categories = {
        c.name: c.id for c in db.query(models.Category).filter_by(active=True)
    }
    subcategories = {
        (s.category_id, s.name): s.id
        for s in db.query(models.Subcategory).filter_by(active=True)
    }
    for definition in DEMO_PRODUCTS:
        category_id = categories.get(definition.category)
        if category_id is None:
            logger.warning("Categoría de demo no disponible: %s", definition.category)
            continue
        subcategory_id = subcategories.get((category_id, definition.subcategory))
        product = db.query(models.Product).filter_by(
            catalog_id=catalog.id, name=definition.name
        ).first()
        values = {
            "category_id": category_id,
            "subcategory_id": subcategory_id,
            "price": definition.price,
            "quantity": definition.quantity,
            "status": definition.status,
            "description": definition.description,
            "characteristics": definition.characteristics,
            "color": definition.color,
            "size": definition.size,
            "shipping": definition.shipping,
            "whatsapp": None,
        }
        if product is None:
            product = models.Product(catalog_id=catalog.id, name=definition.name, **values)
            db.add(product)
            db.flush()
        else:
            for field, value in values.items():
                setattr(product, field, value)

        _ensure_demo_image(product, definition, product_upload_dir, db)

    db.commit()
