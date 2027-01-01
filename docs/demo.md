# Catálogo de demostración (ALPHA-008)

El catálogo público de ejemplo está en `/catalogo/demo`. Contiene productos ficticios, fotografías generadas y precios en MXN; no representa un negocio ni admite pedidos reales.

## Inicialización

- El seed de categorías se ejecuta primero y conserva las categorías existentes.
- Con `SEED_DEMO_DATA=true` se crea o actualiza exclusivamente el catálogo de la cuenta interna reservada `demo@precioinbox.invalid`. La cuenta no puede registrarse ni autenticarse. También se reserva el identificador literal `demo` y se rechaza cualquier nombre de catálogo cuya URL normalizada sea `demo`.
- En Docker Compose la demo se habilita por defecto; se puede desactivar con `SEED_DEMO_DATA=false`. En ejecuciones directas del backend se debe habilitar expresamente.
- Reiniciar el backend no debe duplicar productos ni imágenes. Las imágenes originales WebP están en `app/assets/demo/` y se copian al directorio persistente de uploads.
- Si la identidad o URL reservadas ya están ocupadas, se registra una advertencia y se omite la demo. No se toman datos de cuentas existentes. Si la URL reservada está ocupada, los endpoints públicos de esa URL responden 404 para no mostrar el catálogo real como demo; se requiere revisión humana.
- No se modifica el esquema de la base de datos. El esquema de ALPHA-007 debe estar actualizado previamente.

## Retirar el catálogo anterior (operación manual)

El seed antiguo podía usar el primer usuario de la base de datos. El backend no borra datos durante el arranque.

1. Respaldar PostgreSQL y el volumen de uploads.
2. Desplegar primero el backend actualizado y verificar que el nuevo catálogo `demo` está disponible.
3. Inspeccionar el catálogo anterior y sus productos; confirmar que solamente contiene datos de demostración:

```sql
SELECT c.id, c.name, c.slug, c.user_id, u.email
FROM catalogs c JOIN users u ON u.id = c.user_id
WHERE c.slug IN ('dummy', 'demo');

SELECT p.id, p.public_id, p.name, pi.filename
FROM products p JOIN catalogs c ON c.id = p.catalog_id
LEFT JOIN product_images pi ON pi.product_id = p.id
WHERE c.slug = 'dummy';
```

4. Solo si se confirma que es el catálogo creado por el seed antiguo, ejecutar la limpieza en una transacción. Los filtros por URL y nombre original evitan borrar un catálogo distinto. Si el nombre no coincide, detenerse y revisar manualmente; no eliminar la cuenta propietaria.

```sql
BEGIN;

SELECT id, name, user_id
FROM catalogs
WHERE slug = 'dummy' AND name = 'Mercado Colima — Catálogo de muestra'
FOR UPDATE;

DELETE FROM product_images pi
USING products p, catalogs c
WHERE pi.product_id = p.id
  AND p.catalog_id = c.id
  AND c.slug = 'dummy'
  AND c.name = 'Mercado Colima — Catálogo de muestra'
RETURNING pi.filename;

DELETE FROM products p
USING catalogs c
WHERE p.catalog_id = c.id
  AND c.slug = 'dummy'
  AND c.name = 'Mercado Colima — Catálogo de muestra'
RETURNING p.id, p.name;

DELETE FROM catalogs
WHERE slug = 'dummy'
  AND name = 'Mercado Colima — Catálogo de muestra'
RETURNING id, user_id, name;

-- Revisar las filas devueltas e introducir COMMIT; solo si son las esperadas.
-- En caso de duda, introducir ROLLBACK;.
```

No se eliminan usuarios, sesiones, categorías ni productos de otros catálogos. Los archivos físicos del volumen de uploads no se eliminan con SQL; revisar por separado los nombres devueltos, después del respaldo.

## Validación manual antes de publicar

1. Arrancar con `SEED_DEMO_DATA=true` en un entorno de prueba y confirmar que inicia sin errores.
2. Abrir `/api/catalogs/public/demo` y `/api/products/public/demo`. Deben existir nueve productos con categorías y subcategorías activas.
3. Reiniciar y confirmar que permanecen los mismos nueve productos, sus códigos públicos y sus fotos.
4. Confirmar que el registro y el login con la identidad reservada se rechazan.
5. Verificar que otro usuario puede crear su propio catálogo sin interferir con la demo.
6. Abrir la portada, el catálogo y las fichas de producto; buscar café, filtrar artesanías y cerámica, abrir un producto agotado y comprobar que no se ofrecen contactos de WhatsApp reales.

Las fotografías son ilustrativas, creadas para PrecioInbox, no imágenes de proveedores reales.
