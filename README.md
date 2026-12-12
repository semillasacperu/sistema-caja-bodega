# Sistema de Arqueo de Caja y Flujo Dinámico en Bodegas (`sistema_caja`)

Aplicación modular en Python con arquitectura orientada a objetos, persistencia en **SQLite (modo WAL)**, aritmética monetaria exacta con `Decimal` y `ROUND_HALF_UP`, autenticación con `PBKDF2-HMAC-SHA256` y `salt`, decoradores (`@requiere_rol`, `@auditar_operacion`), generador `yield`, expresiones `lambda`, catálogo semilla de **50 productos en 5 categorías** con URLs de imágenes en línea, y emisión de **Notas de Venta**, **Boletas de Venta**, **Facturas** y **Reportes** en TXT y PDF.

## Ejecución rápida

```bash
python main.py