from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum


class RolUsuario(str, Enum):
    ADMIN = "ADMIN"
    CAJERO = "CAJERO"

    @classmethod
    def desde_opcion(cls, valor: str) -> "RolUsuario":
        limpio = valor.strip().upper()
        for rol in cls:
            if rol.value == limpio:
                return rol
        raise ValueError(f"Rol no válido: '{valor}'. Use ADMIN o CAJERO.")


class MedioPago(str, Enum):
    EFECTIVO = "EFECTIVO"
    YAPE = "YAPE"
    PLIN = "PLIN"

    @property
    def es_digital(self) -> bool:
        return self in (MedioPago.YAPE, MedioPago.PLIN)

    @classmethod
    def desde_opcion(cls, valor: str) -> "MedioPago":
        limpio = valor.strip().upper()
        mapa = {
            "1": cls.EFECTIVO,
            "EFECTIVO": cls.EFECTIVO,
            "2": cls.YAPE,
            "YAPE": cls.YAPE,
            "3": cls.PLIN,
            "PLIN": cls.PLIN,
        }
        if limpio not in mapa:
            raise ValueError(f"Medio de pago inválido: '{valor}'. Seleccione Efectivo, Yape o Plin.")
        return mapa[limpio]


class TipoComprobanteFormal(str, Enum):
    BOLETA = "BOLETA"
    FACTURA = "FACTURA"

    @classmethod
    def desde_opcion(cls, valor: str) -> "TipoComprobanteFormal":
        limpio = valor.strip().upper()
        mapa = {
            "1": cls.BOLETA,
            "BOLETA": cls.BOLETA,
            "2": cls.FACTURA,
            "FACTURA": cls.FACTURA,
        }
        if limpio not in mapa:
            raise ValueError(f"Tipo de comprobante inválido: '{valor}'. Use BOLETA o FACTURA.")
        return mapa[limpio]


@dataclass(frozen=True)
class Usuario:
    id: int
    username: str
    nombre_completo: str
    rol: RolUsuario
    activo: bool = True


@dataclass(frozen=True)
class TurnoCaja:
    id: int
    usuario_id: int
    cajero_nombre: str
    saldo_inicial: Decimal
    fecha_apertura: str
    estado: str = "ABIERTO"
    saldo_cierre: Decimal | None = None
    fecha_cierre: str | None = None


@dataclass(frozen=True)
class ProductoCatalogo:
    id: int
    sku: str
    nombre: str
    categoria: str
    precio_unitario: Decimal
    stock_actual: int
    unidad_medida: str
    image_url: str


@dataclass(frozen=True)
class DetalleItemVenta:
    sku: str
    producto_nombre: str
    categoria: str
    cantidad: int
    precio_unitario: Decimal
    subtotal: Decimal
    image_url: str


@dataclass(frozen=True)
class NotaVenta:
    id: int | None
    numero_nota: str
    turno_id: int
    usuario_id: int
    cajero_nombre: str
    cliente_nombre: str
    detalle: str
    medio_pago: MedioPago
    monto_bruto: Decimal
    comision_pasarela: Decimal
    descuento_promocion: Decimal
    monto_neto: Decimal
    fecha_hora: str
    items: tuple[DetalleItemVenta, ...] = ()


@dataclass(frozen=True)
class ComprobanteFormal:
    id: int | None
    tipo_comprobante: TipoComprobanteFormal
    serie_correlativo: str
    nota_venta_id: int | None
    numero_nota_referencia: str
    documento_cliente: str
    nombre_o_razon_social: str
    direccion_cliente: str
    medio_pago: MedioPago
    subtotal_gravado: Decimal
    igv_monto: Decimal
    comision_pasarela: Decimal
    total_pagar: Decimal
    fecha_emision: str
    emitido_por: str
    items: tuple[DetalleItemVenta, ...] = ()


@dataclass(frozen=True)
class ResumenPeriodo:
    periodo: str
    operaciones: int
    efectivo_neto: Decimal
    digital_bruto: Decimal
    comisiones: Decimal
    descuentos: Decimal
    digital_neto: Decimal
    total_neto: Decimal