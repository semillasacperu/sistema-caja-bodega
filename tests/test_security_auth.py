from __future__ import annotations

import unittest

from domain.exceptions import AccesoDenegadoError
from domain.models import RolUsuario
from tests.conftest import BaseSistemaCajaTestCase


class TestSecurityAuth(BaseSistemaCajaTestCase):
    def test_autenticacion_y_rol_admin(self) -> None:
        cajero = self.ui.auth.crear_usuario(
            username="cajero1",
            nombre_completo="Luis López León",
            password="clave123",
            rol=RolUsuario.CAJERO,
            usuario=self.admin,
        )
        autenticado = self.ui.auth.autenticar("cajero1", "clave123")
        self.assertEqual(autenticado.rol, RolUsuario.CAJERO)
        self.assertEqual(autenticado.nombre_completo, "Luis López León")

        with self.assertRaises(AccesoDenegadoError):
            self.ui.auth.crear_usuario(
                username="cajero2",
                nombre_completo="Otro Cajero",
                password="clave123",
                rol=RolUsuario.CAJERO,
                usuario=cajero,
            )


if __name__ == "__main__":
    unittest.main()