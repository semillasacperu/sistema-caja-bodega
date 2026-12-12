from __future__ import annotations

from decimal import Decimal

from domain.exceptions import ProductoNoEncontradoError, StockInsuficienteError
from domain.models import ProductoCatalogo
from domain.rules import a_decimal, redondear_decimal
from repositories.database import DatabaseManager


class CatalogRepository:
    """Acceso a datos para el catálogo de 50 productos en 5 grupos con URLs de imágenes."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db = db_manager

    @staticmethod
    def _fila_a_producto(fila) -> ProductoCatalogo:
        return ProductoCatalogo(
            id=int(fila["id"]),
            sku=str(fila["sku"]),
            nombre=str(fila["nombre"]),
            categoria=str(fila["categoria"]),
            precio_unitario=redondear_decimal(a_decimal(fila["precio_unitario"])),
            stock_actual=int(fila["stock_actual"]),
            unidad_medida=str(fila["unidad_medida"]),
            image_url=str(fila["image_url"]),
        )

    def contar_productos(self) -> int:
        with self.db.conectar() as conn:
            fila = conn.execute("SELECT COUNT(*) AS total FROM productos WHERE activo = 1").fetchone()
            return int(fila["total"]) if fila else 0

    def upsert_producto(
        self,
        sku: str,
        nombre: str,
        categoria: str,
        precio_unitario: Decimal,
        stock_actual: int,
        unidad_medida: str,
        image_url: str,
    ) -> None:
        precio_fmt = str(redondear_decimal(a_decimal(precio_unitario)))
        with self.db.conectar() as conn:
            conn.execute(
                """
                INSERT INTO productos (
                    sku, nombre, categoria, precio_unitario, stock_actual, unidad_medida, image_url, activo
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(sku) DO UPDATE SET
                    nombre = excluded.nombre,
                    categoria = excluded.categoria,
                    precio_unitario = excluded.precio_unitario,
                    image_url = excluded.image_url,
                    unidad_medida = excluded.unidad_medida,
                    activo = 1
                """,
                (
                    sku.strip().upper(),
                    nombre.strip(),
                    categoria.strip(),
                    precio_fmt,
                    int(stock_actual),
                    unidad_medida.strip(),
                    image_url.strip(),
                ),
            )

    def listar_categorias(self) -> list[str]:
        with self.db.conectar() as conn:
            filas = conn.execute(
                "SELECT DISTINCT categoria FROM productos WHERE activo = 1 ORDER BY categoria ASC"
            ).fetchall()
            return [str(f["categoria"]) for f in filas]

    def listar_productos(self, categoria: str | None = None, filtro_texto: str | None = None) -> list[ProductoCatalogo]:
        sql = "SELECT * FROM productos WHERE activo = 1"
        params: list[object] = []

        if categoria and categoria.strip():
            sql += " AND LOWER(categoria) = LOWER(?)"
            params.append(categoria.strip())

        if filtro_texto and filtro_texto.strip():
            sql += " AND (LOWER(nombre) LIKE LOWER(?) OR LOWER(sku) LIKE LOWER(?))"
            patron = f"%{filtro_texto.strip()}%"
            params.extend([patron, patron])

        sql += " ORDER BY categoria ASC, sku ASC"

        with self.db.conectar() as conn:
            filas = conn.execute(sql, tuple(params)).fetchall()
            return [self._fila_a_producto(f) for f in filas]

    def obtener_por_sku(self, sku: str) -> ProductoCatalogo:
        codigo = sku.strip().upper()
        with self.db.conectar() as conn:
            fila = conn.execute(
                "SELECT * FROM productos WHERE UPPER(sku) = ? AND activo = 1",
                (codigo,),
            ).fetchone()
            if fila is None:
                raise ProductoNoEncontradoError(f"No existe producto activo con SKU '{codigo}'.")
            return self._fila_a_producto(fila)

    def descontar_stock(self, sku: str, cantidad: int) -> ProductoCatalogo:
        if cantidad <= 0:
            raise ValueError("La cantidad a descontar debe ser mayor a 0.")
        codigo = sku.strip().upper()
        with self.db.conectar() as conn:
            fila = conn.execute(
                "SELECT * FROM productos WHERE UPPER(sku) = ? AND activo = 1",
                (codigo,),
            ).fetchone()
            if fila is None:
                raise ProductoNoEncontradoError(f"No existe producto con SKU '{codigo}'.")

            stock_actual = int(fila["stock_actual"])
            if stock_actual < cantidad:
                raise StockInsuficienteError(
                    f"Stock insuficiente para '{fila['nombre']}' ({codigo}): disponible {stock_actual}, solicitado {cantidad}."
                )

            nuevo_stock = stock_actual - cantidad
            conn.execute(
                "UPDATE productos SET stock_actual = ? WHERE id = ?",
                (nuevo_stock, int(fila["id"])),
            )
            actualizada = conn.execute(
                "SELECT * FROM productos WHERE id = ?",
                (int(fila["id"]),),
            ).fetchone()
            return self._fila_a_producto(actualizada)