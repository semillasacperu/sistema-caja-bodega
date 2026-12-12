from __future__ import annotations

import unittest
from decimal import Decimal

from domain.exceptions import ComprobanteInvalidoError
from domain.models import MedioPago, TipoComprobanteFormal
from tests.conftest import BaseSistemaCajaTestCase


class TestComprobantesFormales(BaseSistemaCajaTestCase):
    def test_emision_boleta_y_factura_con_igv(self) -> None:
        self.ui.caja.abrir_turno(self.admin, Decimal("100.00"))
        nota = self.ui.caja.registrar_venta(
            usuario=self.admin,
            monto_bruto=Decimal("0.00"),
            medio_pago=MedioPago.EFECTIVO,
            items_catalogo=[("LAC-001", 2)],
        )
        self.assertEqual(nota.monto_neto, Decimal("8.40"))

        boleta = self.ui.comprobantes.emitir_desde_nota(
            usuario=self.admin,
            nota=nota,
            tipo_comprobante=TipoComprobanteFormal.BOLETA,
            documento_cliente="41234567",
            nombre_o_razon_social="Carlos Pérez",
        )
        b_txt, b_pdf = self.ui.formal_printer.emitir_comprobante_formal(boleta, self.admin)
        self.assertEqual(boleta.serie_correlativo, "B001-000001")
        self.assertTrue(b_txt.exists() and b_pdf.exists())

        factura = self.ui.comprobantes.emitir_desde_nota(
            usuario=self.admin,
            nota=nota,
            tipo_comprobante=TipoComprobanteFormal.FACTURA,
            documento_cliente="20601234567",
            nombre_o_razon_social="Comercial Andina SAC",
        )
        f_txt, f_pdf = self.ui.formal_printer.emitir_comprobante_formal(factura, self.admin)
        self.assertEqual(factura.serie_correlativo, "F001-000001")
        self.assertEqual(
            factura.subtotal_gravado + factura.igv_monto,
            factura.total_pagar,
        )
        self.assertTrue(f_txt.exists() and f_pdf.exists())

        with self.assertRaises(ComprobanteInvalidoError):
            self.ui.comprobantes.emitir_desde_nota(
                usuario=self.admin,
                nota=nota,
                tipo_comprobante=TipoComprobanteFormal.FACTURA,
                documento_cliente="123",
                nombre_o_razon_social="Inválido SAC",
            )


if __name__ == "__main__":
    unittest.main()