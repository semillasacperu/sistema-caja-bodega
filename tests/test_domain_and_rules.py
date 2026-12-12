from __future__ import annotations

import unittest
from decimal import Decimal

from domain.models import MedioPago, RolUsuario, TipoComprobanteFormal
from domain.rules import a_decimal, formatear_moneda, normalizar_nombre, redondear_decimal


class TestDomainAndRules(unittest.TestCase):
    def test_decimal_y_redondeo_round_half_up(self) -> None:
        monto = a_decimal("50.00")
        comision = redondear_decimal(monto * Decimal("0.01"))
        self.assertEqual(comision, Decimal("0.50"))
        self.assertEqual(formatear_moneda(monto - comision), "S/ 49.50")

    def test_normalizar_nombre_y_enums(self) -> None:
        self.assertEqual(normalizar_nombre("LUis lópez león"), "Luis López León")
        self.assertEqual(RolUsuario.desde_opcion("admin"), RolUsuario.ADMIN)
        self.assertTrue(MedioPago.desde_opcion("yape").es_digital)
        self.assertFalse(MedioPago.desde_opcion("1").es_digital)
        self.assertEqual(TipoComprobanteFormal.desde_opcion("2"), TipoComprobanteFormal.FACTURA)


if __name__ == "__main__":
    unittest.main()