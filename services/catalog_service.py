from __future__ import annotations

import json
from pathlib import Path

from domain.exceptions import ProductoNoEncontradoError, StockInsuficienteError
from domain.models import DetalleItemVenta, ProductoCatalogo
from domain.rules import a_decimal, redondear_decimal
from repositories.catalog_repository import CatalogRepository


class CatalogService:
    """Gestiona la carga de los 50 productos en 5 grupos, consulta e inventario."""

    def __init__(self, catalog_repo: CatalogRepository, seed_path: Path) -> None:
        self.repo = catalog_repo
        self.seed_path = Path(seed_path)

    def _resolver_ruta_semilla(self) -> Path | None:
        if self.seed_path.exists():
            return self.seed_path
        fallback = (
            Path(__file__).resolve().parent.parent
            / "repositories"
            / "seed"
            / "productos_50_bodega.json"
        )
        if fallback.exists():
            return fallback
        return None

    def cargar_catalogo_inicial(self) -> int:
        ruta_semilla = self._resolver_ruta_semilla()
        if ruta_semilla is None:
            return self.repo.contar_productos()

        contenido = json.loads(ruta_semilla.read_text(encoding="utf-8"))
        cargados = 0
        for item in contenido:
            self.repo.upsert_producto(
                sku=str(item["sku"]),
                nombre=str(item["nombre"]),
                categoria=str(item["categoria"]),
                precio_unitario=a_decimal(item["precio_unitario"]),
                stock_actual=int(item["stock_actual"]),
                unidad_medida=str(item.get("unidad_medida", "UND")),
                image_url=str(item["image_url"]),
            )
            cargados += 1
        return cargados

    def listar_categorias(self) -> list[str]:
        return self.repo.listar_categorias()

    def listar_productos(
        self,
        categoria: str | None = None,
        filtro_texto: str | None = None,
    ) -> list[ProductoCatalogo]:
        return self.repo.listar_productos(categoria=categoria, filtro_texto=filtro_texto)

    def obtener_producto(self, sku: str) -> ProductoCatalogo:
        return self.repo.obtener_por_sku(sku)

    def preparar_item_venta(self, sku: str, cantidad: int) -> DetalleItemVenta:
        if cantidad <= 0:
            raise ValueError("La cantidad por producto debe ser mayor a 0.")
        producto = self.repo.obtener_por_sku(sku)
        if producto.stock_actual < cantidad:
            raise StockInsuficienteError(
                f"Stock insuficiente para {producto.nombre} ({producto.sku}): "
                f"disponible {producto.stock_actual}, solicitado {cantidad}."
            )
        subtotal = redondear_decimal(producto.precio_unitario * cantidad)
        return DetalleItemVenta(
            sku=producto.sku,
            producto_nombre=producto.nombre,
            categoria=producto.categoria,
            cantidad=cantidad,
            precio_unitario=producto.precio_unitario,
            subtotal=subtotal,
            image_url=producto.image_url,
        )

    def confirmar_descuento_stock(self, sku: str, cantidad: int) -> ProductoCatalogo:
        return self.repo.descontar_stock(sku=sku, cantidad=cantidad)