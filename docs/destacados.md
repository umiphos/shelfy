# ALPHA-016 · Productos destacados

Para una base existente con ALPHA-015, crear y verificar un respaldo de
PostgreSQL con pg_dump -Fc y pg_restore --list. En una ventana de baja
actividad, ejecutar una sola vez antes de actualizar la API.

```sql
BEGIN;
ALTER TABLE products ADD COLUMN featured_position INTEGER;
ALTER TABLE products ADD CONSTRAINT products_catalog_featured_unique
    UNIQUE (catalog_id, featured_position);
COMMIT;
```

En instalaciones nuevas el modelo ya incluye ambos cambios. Actualizar
primero el backend y después el frontend. Si se revierte el código, dejar
la columna nullable para conservar la selección.

La posición guarda la selección del vendedor. En ambos listados puede
haber huecos tras bajas. Ordenar los seleccionados por posición, tomar
hasta un lugar por cada diez publicados o fracción (máximo cinco) y
después excluir agotados de la sección pública. El orden general se conserva.

## Verificación manual

- Con 10 publicados destacar uno. Con 11 seleccionar otro, invertirlos y
  recargar ambas vistas. Comprobar los topes de 41 y 51 publicados.
- Agotar el primero y reponerlo. Debe conservar su lugar. Ocultarlo y
  volver a publicarlo debe quitar la estrella.
- Bajar de 11 a 10 eliminando un producto sin estrella. Intercambiar el
  suspendido con el activo y volver a 11. Verificar la reactivación.
- Probar códigos repetidos, ocultos o ajenos y guardados desde dos pestañas.
  Las solicitudes inválidas deben fallar sin alterar los dos órdenes.
