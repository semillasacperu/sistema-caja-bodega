from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Iterator

from domain.models import MedioPago, NotaVenta, ResumenPeriodo
from domain.rules import CERO_DECIMAL, a_decimal, normalizar_nombre, redondear_decimal
from repositories.database import DatabaseManager


class ReporteService:
    """Genera resúmenes por Día, Semana ISO, Mes y Año, más generador perezoso yield."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db = db_manager

    def generar_ventas_turno(self, turno_id: int) -> Iterator[NotaVenta]:
        """Generador con yield para recorrer ventas de un turno sin cargar todo en RAM."""
        with self.db.conectar() as conn:
            cursor = conn.execute(
                "SELECT * FROM ventas WHERE turno_id = ? ORDER BY id ASC",
                (turno_id,),
            )
            for fila in cursor:
                yield NotaVenta(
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
                )

    @staticmethod
    def _consolidar_filas(etiqueta: str, filas) -> ResumenPeriodo:
        operaciones = len(filas)
        efectivo_neto = CERO_DECIMAL
        digital_bruto = CERO_DECIMAL
        comisiones = CERO_DECIMAL
        descuentos = CERO_DECIMAL
        total_neto = CERO_DECIMAL

        for fila in filas:
            medio = MedioPago.desde_opcion(str(fila["medio_pago"]))
            bruto = redondear_decimal(a_decimal(fila["monto_bruto"]))
            com = redondear_decimal(a_decimal(fila["comision_pasarela"]))
            desc = redondear_decimal(a_decimal(fila["descuento_promocion"]))
            neto = redondear_decimal(a_decimal(fila["monto_neto"]))

            comisiones = redondear_decimal(comisiones + com)
            descuentos = redondear_decimal(descuentos + desc)
            total_neto = redondear_decimal(total_neto + neto)

            if medio == MedioPago.EFECTIVO:
                efectivo_neto = redondear_decimal(efectivo_neto + neto)
            else:
                digital_bruto = redondear_decimal(digital_bruto + bruto)

        digital_neto = redondear_decimal(digital_bruto - comisiones)
        return ResumenPeriodo(
            periodo=etiqueta,
            operaciones=operaciones,
            efectivo_neto=efectivo_neto,
            digital_bruto=digital_bruto,
            comisiones=comisiones,
            descuentos=descuentos,
            digital_neto=digital_neto,
            total_neto=total_neto,
        )

    def resumen_por_dia(self, fecha_iso: str) -> ResumenPeriodo:
        limpio = fecha_iso.strip()
        try:
            date.fromisoformat(limpio)
        except ValueError as exc:
            raise ValueError(
                f"Fecha inválida ('{limpio}'). Use el formato YYYY-MM-DD, por ejemplo: 2026-12-11."
            ) from exc

        patron = f"{limpio}%"
        with self.db.conectar() as conn:
            filas = conn.execute(
                "SELECT * FROM ventas WHERE fecha_hora LIKE ? ORDER BY id ASC",
                (patron,),
            ).fetchall()
        return self._consolidar_filas(f"DIA {limpio}", filas)

    def resumen_por_semana(self, semana_iso: str) -> tuple[ResumenPeriodo, list[ResumenPeriodo]]:
        limpio = semana_iso.strip().upper()
        partes = limpio.split("-W")
        if len(partes) != 2:
            raise ValueError("Formato de semana inválido. Use YYYY-WXX (ej. 2026-W50).")
        anio = int(partes[0])
        semana = int(partes[1])
        lunes = date.fromisocalendar(anio, semana, 1)

        desglose: list[ResumenPeriodo] = []
        with self.db.conectar() as conn:
            for offset in range(7):
                dia_actual = lunes + timedelta(days=offset)
                filas_dia = conn.execute(
                    "SELECT * FROM ventas WHERE fecha_hora LIKE ? ORDER BY id ASC",
                    (f"{dia_actual.isoformat()}%",),
                ).fetchall()
                desglose.append(self._consolidar_filas(dia_actual.isoformat(), filas_dia))

            domingo = lunes + timedelta(days=6)
            inicio_dt = f"{lunes.isoformat()}T00:00:00"
            fin_dt = f"{domingo.isoformat()}T23:59:59"
            filas_semana = conn.execute(
                "SELECT * FROM ventas WHERE fecha_hora >= ? AND fecha_hora <= ? ORDER BY id ASC",
                (inicio_dt, fin_dt),
            ).fetchall()

        consolidado = self._consolidar_filas(f"SEMANA {limpio}", filas_semana)
        return consolidado, desglose

    def resumen_por_mes(self, mes_iso: str) -> ResumenPeriodo:
        limpio = mes_iso.strip()
        datetime.strptime(limpio, "%Y-%m")
        with self.db.conectar() as conn:
            filas = conn.execute(
                "SELECT * FROM ventas WHERE fecha_hora LIKE ? ORDER BY id ASC",
                (f"{limpio}-%",),
            ).fetchall()
        return self._consolidar_filas(f"MES {limpio}", filas)

    def resumen_por_anio(self, anio_str: str) -> ResumenPeriodo:
        limpio = anio_str.strip()
        if not (len(limpio) == 4 and limpio.isdigit()):
            raise ValueError("Año inválido. Use formato YYYY (ej. 2026).")
        with self.db.conectar() as conn:
            filas = conn.execute(
                "SELECT * FROM ventas WHERE fecha_hora LIKE ? ORDER BY id ASC",
                (f"{limpio}-%",),
            ).fetchall()
        return self._consolidar_filas(f"ANIO {limpio}", filas)