from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..models import Category

CATEGORIES = {
    "Alimentos y bebidas": (
        "Sal y condimentos", "Miel", "Café", "Bebidas", "Conservas", "Salsas",
    ),
    "Botanas y dulces": (
        "Frituras", "Frutas deshidratadas", "Dulces regionales", "Chocolates",
    ),
    "Agricultura y ganadería": (
        "Frutas", "Verduras", "Granos", "Carnes", "Lácteos", "Huevos",
    ),
    "Artesanías y manualidades": (
        "Tejidos", "Bordados", "Cerámica", "Madera", "Resina", "Velas",
    ),
    "Belleza y cuidado personal": (
        "Maquillaje", "Perfumes", "Cuidado facial", "Cuidado capilar", "Higiene personal",
    ),
    "Suplementos y nutrición": (
        "Proteínas", "Creatinas", "Vitaminas", "Aminoácidos", "Preentrenamientos",
    ),
    "Salud y bienestar": (
        "Herbolaria", "Medicina alternativa", "Ortopedia", "Rehabilitación",
    ),
    "Papelería y oficina": (
        "Escritura", "Cuadernos", "Material escolar", "Mercería", "Manualidades",
    ),
    "Servicios": (
        "Fisioterapia", "Medicina estética", "Diseño", "Impresión", "Reparaciones",
    ),
    "General / Otros": (),
}


def seed_categories(db: Session) -> None:
    # PostgreSQL y SQLite. Conservar IDs y estados incluso en arranques concurrentes.
    db.execute(
        text("INSERT INTO categories (name, active) VALUES (:name, true) "
             "ON CONFLICT (name) DO NOTHING"),
        [{"name": name} for name in CATEGORIES],
    )
    ids = dict(db.execute(select(Category.name, Category.id)).all())
    db.execute(
        text("INSERT INTO subcategories (category_id, name, active) "
             "VALUES (:category_id, :name, true) "
             "ON CONFLICT (category_id, name) DO NOTHING"),
        [
            {"category_id": ids[parent], "name": name}
            for parent, names in CATEGORIES.items()
            for name in names
        ],
    )
    db.commit()
