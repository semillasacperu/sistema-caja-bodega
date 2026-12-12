from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal

from domain.exceptions import ComprobanteInvalidoError
from domain.models import ComprobanteFormal, MedioPago, NotaVenta, TipoComprobanteFormal, Usuario
from domain.rules import CERO_DECIMAL, a_decimal, normalizar_nombre, redondear_decimal
from repositories.database import DatabaseManager
from security.decorators import auditar_operacion


class ComprobanteFormalService:
    """Emite Boletas de Venta (DNI) y Facturas (RUC 11 dígitos) con cálculo exacto de IGV."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        igv_pct: Decimal = Decimal("0.18"),
    ) -> None:
        self.db = db_manager
        self.igv_pct = a_decimal(igv_pct)

    @staticmethod
    def validar_documento_cliente(tipo: TipoComprobanteFormal, documento: str) -> str:
        limpio = re.sub(r"\D", "", documento or "")
        if tipo == TipoComprobanteFormal.BOLETA:
            if len(limpio) != 8:
                raise ComprobanteInvalidoError("Para BOLETA el DNI debe contener exactamente 8 dígitos.")
            return limpio

        if len(limpio) != 11 or not limpio.startswith(("10", "20")):
            raise ComprobanteInvalidoError(
                "Para FACTURA el RUC debe tener 11 dígitos y comenzar con 10 o 20."
            )
        return limpio

    def calcular_desglose_igv(self, total_pagar: Decimal | str | int) -> tuple[Decimal, Decimal]:
        total = redondear_decimal(a_decimal(total_pagar))
        if total <= CERO_DECIMAL:
            raise ComprobanteInvalidoError("El importe total del comprobante debe ser mayor a S/ 0.00.")
        factor = Decimal("1") + self.igv_pct
        subtotal_gravado = redondear_decimal(total / factor)
        igv_monto = redondear_decimal(total - subtotal_gravado)
        return subtotal_gravado, igv_monto

    def _siguiente_serie_correlativo(self, conn, tipo: TipoComprobanteFormal) -> str:
        serie = "B001" if tipo == TipoComprobanteFormal.BOLETA else "F001"
        fila = conn.execute(
            "SELECT COUNT(*) AS total FROM comprobantes_formales WHERE tipo_comprobante = ?",
            (tipo.value,),
        ).fetchone()
        numero = (int(fila["total"]) if fila else 0) + 1
        return f"{serie}-{numero:06d}"

    @auditar_operacion("EMITIR_COMPROBANTE_FORMAL")
    def emitir_desde_nota(
        self,
        usuario: Usuario,
        nota: NotaVenta,
        tipo_comprobante: TipoComprobanteFormal,
        documento_cliente: str,
        nombre_o_razon_social: str,
        direccion_cliente: str = "Lima, Perú",
    ) -> ComprobanteFormal:
        doc_validado = self.validar_documento_cliente(tipo_comprobante, documento_cliente)
        razon_limpia = nombre_o_razon_social.strip()
        if len(razon_limpia) < 3:
            raise ComprobanteInvalidoError(
                "Debe indicar el nombre completo (Boleta) o razón social (Factura)."
            )

        total_pagar = redondear_decimal(nota.monto_bruto)
        subtotal_gravado, igv_monto = self.calcular_desglose_igv(total_pagar)
        dir_limpia = direccion_cliente.strip() if direccion_cliente.strip() else "Lima, Perú"
        emitido_por = normalizar_nombre(usuario.nombre_completo)
        ahora = datetime.now().isoformat(timespec="seconds")

        with self.db.conectar() as conn:
            serie_correlativo = self._siguiente_serie_correlativo(conn, tipo_comprobante)
            cur = conn.execute(
                """
                INSERT INTO comprobantes_formales (
                    tipo_comprobante, serie_correlativo, nota_venta_id,
                    numero_nota_referencia, documento_cliente, nombre_o_razon_social,
                    direccion_cliente, medio_pago, subtotal_gravado, igv_monto,
                    comision_pasarela, total_pagar, fecha_emision, emitido_por
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tipo_comprobante.value,
                    serie_correlativo,
                    nota.id,
                    nota.numero_nota,
                    doc_validado,
                    razon_limpia,
                    dir_limpia,
                    nota.medio_pago.value,
                    str(subtotal_gravado),
                    str(igv_monto),
                    str(nota.comision_pasarela),
                    str(total_pagar),
                    ahora,
                    emitido_por,
                ),
            )
            comp_id = int(cur.lastrowid)

        return ComprobanteFormal(
            id=comp_id,
            tipo_comprobante=tipo_comprobante,
            serie_correlativo=serie_correlativo,
            nota_venta_id=nota.id,
            numero_nota_referencia=nota.numero_nota,
            documento_cliente=doc_validado,
            nombre_o_razon_social=razon_limpia,
            direccion_cliente=dir_limpia,
            medio_pago=nota.medio_pago,
            subtotal_gravado=subtotal_gravado,
            igv_monto=igv_monto,
            comision_pasarela=redondear_decimal(nota.comision_pasarela),
            total_pagar=total_pagar,
            fecha_emision=ahora,
            emitido_por=emitido_por,
            items=nota.items,
        )