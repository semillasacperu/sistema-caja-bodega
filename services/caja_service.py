from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path

from domain.exceptions import TurnoCerradoError, TurnoDuplicadoError
from domain.models import DetalleItemVenta, MedioPago, NotaVenta, TurnoCaja, Usuario
from domain.rules import CERO_DECIMAL, a_decimal, normalizar_nombre, redondear_decimal
from repositories.database import DatabaseManager
from security.decorators import auditar_operacion
from services.catalog_service import CatalogService


class CajaService:
    """Orquesta turnos, ventas directas o desde catálogo, arqueo y cierres con respaldo."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        comision_digital_pct: Decimal = Decimal("0.01"),
        catalog_service: CatalogService | None = None,
    ) -> None:
        self.db = db_manager
        self.comision_digital_pct = a_decimal(comision_digital_pct)
        self.catalog_service = catalog_service

    @staticmethod
    def _fila_a_turno(fila) -> TurnoCaja:
        saldo_cierre = (
            redondear_decimal(a_decimal(fila["saldo_cierre"]))
            if fila["saldo_cierre"] is not None
            else None
        )
        return TurnoCaja(
            id=int(fila["id"]),
            usuario_id=int(fila["usuario_id"]),
            cajero_nombre=normalizar_nombre(str(fila["cajero_nombre"])),
            saldo_inicial=redondear_decimal(a_decimal(fila["saldo_inicial"])),
            fecha_apertura=str(fila["fecha_apertura"]),
            estado=str(fila["estado"]),
            saldo_cierre=saldo_cierre,
            fecha_cierre=str(fila["fecha_cierre"]) if fila["fecha_cierre"] is not None else None,
        )

    def obtener_turno_abierto(self) -> TurnoCaja | None:
        with self.db.conectar() as conn:
            fila = conn.execute(
                "SELECT * FROM turnos_caja WHERE estado = 'ABIERTO' ORDER BY id DESC LIMIT 1"
            ).fetchone()
            return self._fila_a_turno(fila) if fila else None

    @auditar_operacion("APERTURA_TURNO")
    def abrir_turno(self, usuario: Usuario, saldo_inicial: Decimal | str | int) -> TurnoCaja:
        actual = self.obtener_turno_abierto()
        if actual is not None:
            raise TurnoDuplicadoError(
                f"Ya existe el Turno #{actual.id} abierto a cargo de {actual.cajero_nombre}."
            )

        saldo_ini = redondear_decimal(a_decimal(saldo_inicial))
        if saldo_ini < CERO_DECIMAL:
            raise ValueError("El saldo inicial de caja no puede ser negativo.")

        ahora = datetime.now().isoformat(timespec="seconds")
        cajero_limpio = normalizar_nombre(usuario.nombre_completo)

        with self.db.conectar() as conn:
            cur = conn.execute(
                """
                INSERT INTO turnos_caja (usuario_id, cajero_nombre, saldo_inicial, fecha_apertura, estado)
                VALUES (?, ?, ?, ?, 'ABIERTO')
                """,
                (usuario.id, cajero_limpio, str(saldo_ini), ahora),
            )
            turno_id = int(cur.lastrowid)

        return TurnoCaja(
            id=turno_id,
            usuario_id=usuario.id,
            cajero_nombre=cajero_limpio,
            saldo_inicial=saldo_ini,
            fecha_apertura=ahora,
            estado="ABIERTO",
        )

    def calcular_ajustes(
        self,
        monto_bruto: Decimal | str | int,
        medio_pago: MedioPago,
        descuento: Decimal | str | int = CERO_DECIMAL,
    ) -> tuple[Decimal, Decimal, Decimal]:
        bruto = redondear_decimal(a_decimal(monto_bruto))
        if bruto <= CERO_DECIMAL:
            raise ValueError("El monto de la venta debe ser mayor a S/ 0.00.")

        desc = redondear_decimal(a_decimal(descuento))
        if desc < CERO_DECIMAL or desc >= bruto:
            raise ValueError("El descuento debe ser mayor o igual a S/ 0.00 y menor al monto bruto.")

        comision = (
            redondear_decimal(bruto * self.comision_digital_pct)
            if medio_pago.es_digital
            else CERO_DECIMAL
        )
        neto = redondear_decimal(bruto - comision - desc)
        if neto < CERO_DECIMAL:
            raise ValueError("El monto neto no puede ser negativo.")

        return comision, desc, neto

    def _siguiente_correlativo(self, conn) -> str:
        fila = conn.execute("SELECT COUNT(*) AS total FROM ventas").fetchone()
        siguiente = (int(fila["total"]) if fila else 0) + 1
        return f"NV-0001-{siguiente:06d}"

    @auditar_operacion("REGISTRAR_VENTA")
    def registrar_venta(
        self,
        usuario: Usuario,
        monto_bruto: Decimal | str | int,
        medio_pago: MedioPago,
        detalle: str = "Abarrotes varios",
        cliente_nombre: str = "CLIENTE VARIOS",
        descuento: Decimal | str | int = CERO_DECIMAL,
        items_catalogo: list[tuple[str, int]] | None = None,
    ) -> NotaVenta:
        turno = self.obtener_turno_abierto()
        if turno is None:
            raise TurnoCerradoError("No hay un turno de caja abierto. Abra un turno primero.")

        items_resueltos: list[DetalleItemVenta] = []
        if items_catalogo:
            if self.catalog_service is None:
                raise RuntimeError("CatalogService no está configurado en CajaService.")
            total_calculado = CERO_DECIMAL
            descripciones: list[str] = []
            for sku, cantidad in items_catalogo:
                item = self.catalog_service.preparar_item_venta(sku=sku, cantidad=cantidad)
                items_resueltos.append(item)
                total_calculado = redondear_decimal(total_calculado + item.subtotal)
                descripciones.append(f"{item.producto_nombre} x{item.cantidad}")
            bruto = total_calculado
            detalle_final = detalle.strip() if detalle.strip() else ", ".join(descripciones)
        else:
            bruto = redondear_decimal(a_decimal(monto_bruto))
            detalle_final = detalle.strip() if detalle.strip() else "Abarrotes varios"

        comision, desc_aplicado, neto = self.calcular_ajustes(bruto, medio_pago, descuento)
        cliente_limpio = cliente_nombre.strip().upper() if cliente_nombre.strip() else "CLIENTE VARIOS"
        cajero_limpio = normalizar_nombre(usuario.nombre_completo)
        ahora = datetime.now().isoformat(timespec="seconds")

        with self.db.conectar() as conn:
            numero_nota = self._siguiente_correlativo(conn)
            cur = conn.execute(
                """
                INSERT INTO ventas (
                    numero_nota, turno_id, usuario_id, cajero_nombre, cliente_nombre,
                    detalle, medio_pago, monto_bruto, comision_pasarela,
                    descuento_promocion, monto_neto, fecha_hora
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    numero_nota,
                    turno.id,
                    usuario.id,
                    cajero_limpio,
                    cliente_limpio,
                    detalle_final,
                    medio_pago.value,
                    str(bruto),
                    str(comision),
                    str(desc_aplicado),
                    str(neto),
                    ahora,
                ),
            )
            venta_id = int(cur.lastrowid)

            for item in items_resueltos:
                conn.execute(
                    """
                    INSERT INTO venta_items (
                        venta_id, sku, producto_nombre, categoria, cantidad,
                        precio_unitario, subtotal, image_url
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        venta_id,
                        item.sku,
                        item.producto_nombre,
                        item.categoria,
                        item.cantidad,
                        str(item.precio_unitario),
                        str(item.subtotal),
                        item.image_url,
                    ),
                )

        if items_catalogo and self.catalog_service is not None:
            for sku, cantidad in items_catalogo:
                self.catalog_service.confirmar_descuento_stock(sku=sku, cantidad=cantidad)

        return NotaVenta(
            id=venta_id,
            numero_nota=numero_nota,
            turno_id=turno.id,
            usuario_id=usuario.id,
            cajero_nombre=cajero_limpio,
            cliente_nombre=cliente_limpio,
            detalle=detalle_final,
            medio_pago=medio_pago,
            monto_bruto=bruto,
            comision_pasarela=comision,
            descuento_promocion=desc_aplicado,
            monto_neto=neto,
            fecha_hora=ahora,
            items=tuple(items_resueltos),
        )

    def obtener_nota_por_numero(self, numero_nota: str) -> NotaVenta | None:
        codigo = numero_nota.strip().upper()
        with self.db.conectar() as conn:
            fila = conn.execute(
                "SELECT * FROM ventas WHERE UPPER(numero_nota) = ?",
                (codigo,),
            ).fetchone()
            if fila is None:
                return None

            item_filas = conn.execute(
                "SELECT * FROM venta_items WHERE venta_id = ? ORDER BY id ASC",
                (int(fila["id"]),),
            ).fetchall()
            items = tuple(
                DetalleItemVenta(
                    sku=str(it["sku"]),
                    producto_nombre=str(it["producto_nombre"]),
                    categoria=str(it["categoria"]),
                    cantidad=int(it["cantidad"]),
                    precio_unitario=redondear_decimal(a_decimal(it["precio_unitario"])),
                    subtotal=redondear_decimal(a_decimal(it["subtotal"])),
                    image_url=str(it["image_url"]),
                )
                for it in item_filas
            )

            return NotaVenta(
                id=int(fila["id"]),
                numero_nota=str(fila["numero_nota"]),
                turno_id=int(fila["turno_id"]),
                usuario_id=int(fila["usuario_id"]),
                cajero_nombre=normalizar_nombre(str(fila["cajero_nombre"])),
                cliente_nombre=str(fila["cliente_nombre"]),
                detalle=str(fila["detalle"]),
                medio_pago=MedioPago.desde_opcion(str(fila["medio_pago"])),
                monto_bruto=redondear_decimal(a_decimal(fila["monto_bruto"])),
                comision_pasarela=redondear_decimal(a_decimal(fila["comision_pasarela"])),
                descuento_promocion=redondear_decimal(a_decimal(fila["descuento_promocion"])),
                monto_neto=redondear_decimal(a_decimal(fila["monto_neto"])),
                fecha_hora=str(fila["fecha_hora"]),
                items=items,
            )

    def calcular_arqueo_turno(self, turno_id: int) -> dict[str, Decimal | int]:
        with self.db.conectar() as conn:
            turno_fila = conn.execute(
                "SELECT * FROM turnos_caja WHERE id = ?",
                (turno_id,),
            ).fetchone()
            if turno_fila is None:
                raise ValueError(f"No existe el turno #{turno_id}.")

            ventas_filas = conn.execute(
                "SELECT * FROM ventas WHERE turno_id = ?",
                (turno_id,),
            ).fetchall()

        saldo_inicial = redondear_decimal(a_decimal(turno_fila["saldo_inicial"]))
        efectivo_neto = CERO_DECIMAL
        digital_bruto = CERO_DECIMAL
        comisiones = CERO_DECIMAL
        descuentos = CERO_DECIMAL
        total_neto = CERO_DECIMAL

        for v in ventas_filas:
            medio = MedioPago.desde_opcion(str(v["medio_pago"]))
            bruto = redondear_decimal(a_decimal(v["monto_bruto"]))
            com = redondear_decimal(a_decimal(v["comision_pasarela"]))
            desc = redondear_decimal(a_decimal(v["descuento_promocion"]))
            neto = redondear_decimal(a_decimal(v["monto_neto"]))

            comisiones = redondear_decimal(comisiones + com)
            descuentos = redondear_decimal(descuentos + desc)
            total_neto = redondear_decimal(total_neto + neto)

            if medio == MedioPago.EFECTIVO:
                efectivo_neto = redondear_decimal(efectivo_neto + neto)
            else:
                digital_bruto = redondear_decimal(digital_bruto + bruto)

        digital_neto = redondear_decimal(digital_bruto - comisiones)
        efectivo_esperado = redondear_decimal(saldo_inicial + efectivo_neto)

        return {
            "turno_id": int(turno_id),
            "operaciones": len(ventas_filas),
            "saldo_inicial": saldo_inicial,
            "efectivo_neto": efectivo_neto,
            "efectivo_esperado": efectivo_esperado,
            "digital_bruto": digital_bruto,
            "comisiones": comisiones,
            "descuentos": descuentos,
            "digital_neto": digital_neto,
            "total_neto": total_neto,
        }

    @auditar_operacion("CIERRE_TURNO")
    def cerrar_turno(self, usuario: Usuario) -> tuple[TurnoCaja, Path]:
        turno = self.obtener_turno_abierto()
        if turno is None:
            raise TurnoCerradoError("No hay ningún turno abierto para cerrar.")

        arqueo = self.calcular_arqueo_turno(turno.id)
        saldo_cierre = redondear_decimal(a_decimal(arqueo["efectivo_esperado"]))
        ahora = datetime.now().isoformat(timespec="seconds")

        with self.db.conectar() as conn:
            conn.execute(
                """
                UPDATE turnos_caja
                SET estado = 'CERRADO', saldo_cierre = ?, fecha_cierre = ?
                WHERE id = ?
                """,
                (str(saldo_cierre), ahora, turno.id),
            )

        ruta_respaldo = self.db.crear_respaldo(etiqueta=f"turno_{turno.id}")

        turno_cerrado = TurnoCaja(
            id=turno.id,
            usuario_id=turno.usuario_id,
            cajero_nombre=turno.cajero_nombre,
            saldo_inicial=turno.saldo_inicial,
            fecha_apertura=turno.fecha_apertura,
            estado="CERRADO",
            saldo_cierre=saldo_cierre,
            fecha_cierre=ahora,
        )
        return turno_cerrado, ruta_respaldo