# Catálogo de demostración (ALPHA-008)

El catálogo público de ejemplo está en `/catalogo/demo-precioinbox`. Contiene productos ficticios, fotografías generadas y precios en MXN; no representa un negocio ni admite pedidos reales.

## Inicialización

- El seed de categorías se ejecuta primero y conserva las categorías existentes.
- Con `SEED_DEMO_DATA=true` se crea o actualiza exclusivamente el catálogo de la cuenta interna reservada `catalogo-demo@precioinbox.invalid`. La cuenta no puede registrarse ni autenticarse.
- En Docker Compose la demo se habilita por defecto; se puede desactivar con `SEED_DEMO_DATA=false`. En ejecuciones directas del backend se debe habilitar expresamente.
- Reiniciar el backend no debe duplicar productos ni imágenes. Las imágenes originales WebP están en `app/assets/demo/` y se copian al directorio persistente de uploads.
- Si la identidad o URL reservadas ya están ocupadas, se registra una advertencia y se omite la demo. No se toman datos de cuentas existentes. Si la URL reservada está ocupada, los endpoints públicos de esa URL responden 404 para no mostrar el catálogo real como demo; se requiere revisión humana.
- No se modifica el esquema de la base de datos. El esquema de ALPHA-007 debe estar actualizado previamente.

## Catálogo anterior

El seed antiguo podía usar el primer usuario de la base de datos. No se reasigna ni se elimina el catálogo `dummy`: cualquier revisión de su propiedad y datos exige validación humana. Se puede inspeccionar sin modificar registros mediante:

```sql
SELECT c.id, c.name, c.slug, c.user_id, u.email
FROM catalogs c JOIN users u ON u.id = c.user_id
WHERE c.slug IN ('dummy', 'demo-precioinbox');
```

## Validación manual antes de publicar

1. Arrancar con `SEED_DEMO_DATA=true` en un entorno de prueba y confirmar que inicia sin errores.
2. Abrir `/api/catalogs/public/demo-precioinbox` y `/api/products/public/demo-precioinbox`. Deben existir nueve productos con categorías y subcategorías activas.
3. Reiniciar y confirmar que permanecen los mismos nueve productos, sus códigos públicos y sus fotos.
4. Confirmar que el registro y el login con la identidad reservada se rechazan.
5. Verificar que otro usuario puede crear su propio catálogo sin interferir con la demo.
6. Abrir la portada, el catálogo y las fichas de producto; buscar café, filtrar artesanías y cerámica, abrir un producto agotado y comprobar que no se ofrecen contactos de WhatsApp reales.

Las fotografías son ilustrativas, creadas para PrecioInbox, no imágenes de proveedores reales.
