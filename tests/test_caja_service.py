from __future__ import annotations

import unittest
from decimal import Decimal

from domain.exceptions import TurnoCerradoError, TurnoDuplicadoError
from domain.models import MedioPago
from tests.conftest import BaseSistemaCajaTestCase


class TestCajaService(BaseSistemaCajaTestCase):
    def test_ciclo_turno_venta_yape_y_respaldo(self) -> None:
        with self.assertRaises(TurnoCerradoError):
            self.ui.caja.registrar_venta(
                usuario=self.admin,
                monto_bruto=Decimal("20.00"),
                medio_pago=MedioPago.EFECTIVO,
            )

        turno = self.ui.caja.abrir_turno(self.admin, Decimal("50.00"))
        self.assertEqual(turno.id, 1)

        with self.assertRaises(TurnoDuplicadoError):
            self.ui.caja.abrir_turno(self.admin, Decimal("50.00"))

        nota = self.ui.caja.registrar_venta(
            usuario=self.admin,
            monto_bruto=Decimal("50.00"),
            medio_pago=MedioPago.YAPE,
            detalle="Abarrotes varios",
        )
        self.assertEqual(nota.comision_pasarela, Decimal("0.50"))
        self.assertEqual(nota.monto_neto, Decimal("49.50"))

        turno_cerrado, respaldo = self.ui.caja.cerrar_turno(self.admin)
        self.assertEqual(turno_cerrado.estado, "CERRADO")
        self.assertTrue(respaldo.exists())


if __name__ == "__main__":
    unittest.main()