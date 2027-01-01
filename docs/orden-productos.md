# ALPHA-015 · Orden de productos

Antes de desplegar el backend, crear y verificar un respaldo de PostgreSQL
(por ejemplo, con `pg_dump -Fc` y `pg_restore --list`). Aplicar una sola vez
en la base existente durante una ventana de baja actividad.

```sql
BEGIN;
ALTER TABLE products ADD COLUMN position INTEGER;
ALTER TABLE products ADD CONSTRAINT products_catalog_position_unique
    UNIQUE (catalog_id, position);
COMMIT;
```

En instalaciones nuevas el modelo ya incluye la columna y la restricción.
Desplegar primero la API y después el frontend.

Los productos sin posición manual se muestran al final por ID de alta ascendente.
Esto incluye los existentes al aplicar el SQL. Al borrar, los huecos se conservan
hasta el siguiente guardado, que renumera desde 1 en una sola transacción.
La numeración visible siempre es consecutiva. Los ocultos conservan su lugar
en el panel y se omiten en público.

Para verificar, intercambiar dos productos, guardar y recargar ambas vistas.
Filtrar por categoría y subcategoría. Eliminar un producto intermedio, agregar
otro y confirmar que aparece al final. Intentar guardar desde una pestaña
con el orden anterior y comprobar que se solicita recargar.
