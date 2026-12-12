from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from domain.models import MedioPago
from tests.conftest import BaseSistemaCajaTestCase


class TestReportesYPdf(BaseSistemaCajaTestCase):
    def test_generador_yield_y_reporte_diario_pdf(self) -> None:
        turno = self.ui.caja.abrir_turno(self.admin, Decimal("50.00"))
        nota = self.ui.caja.registrar_venta(
            usuario=self.admin,
            monto_bruto=Decimal("50.00"),
            medio_pago=MedioPago.YAPE,
        )
        txt_nota, pdf_nota = self.ui.printer.emitir_nota_venta(nota, self.admin)
        self.assertTrue(txt_nota.exists() and pdf_nota.exists())

        ventas_stream = list(self.ui.reportes.generar_ventas_turno(turno.id))
        self.assertEqual(len(ventas_stream), 1)

        hoy = date.today().isoformat()
        res = self.ui.reportes.resumen_por_dia(hoy)
        txt_rep, pdf_rep = self.ui.printer.emitir_resumen(res, self.admin)
        self.assertEqual(res.total_neto, Decimal("49.50"))
        self.assertTrue(txt_rep.exists() and pdf_rep.exists())


if __name__ == "__main__":
    unittest.main()