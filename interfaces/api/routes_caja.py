from __future__ import annotations

from typing import Any

from services.caja_service import CajaService
from services.catalog_service import CatalogService


def crear_router_caja(caja_service: CajaService, catalog_service: CatalogService) -> dict[str, Any]:
    """Adaptador de endpoints listo para exponer con FastAPI en la evolución multi-bodega."""

    def health() -> dict[str, str]:
        return {"status": "ok", "service": "sistema_caja_api"}

    def listar_catalogo(categoria: str | None = None) -> list[dict[str, Any]]:
        productos = catalog_service.listar_productos(categoria=categoria)
        return [
            {
                "sku": p.sku,
                "nombre": p.nombre,
                "categoria": p.categoria,
                "precio_unitario": str(p.precio_unitario),
                "stock_actual": p.stock_actual,
                "image_url": p.image_url,
            }
            for p in productos
        ]

    def estado_turno() -> dict[str, Any]:
        turno = caja_service.obtener_turno_abierto()
        if turno is None:
            return {"turno_abierto": False}
        return {
            "turno_abierto": True,
            "turno_id": turno.id,
            "cajero": turno.cajero_nombre,
            "saldo_inicial": str(turno.saldo_inicial),
        }

    return {
        "health": health,
        "listar_catalogo": listar_catalogo,
        "estado_turno": estado_turno,
    }