from __future__ import annotations

import gc
import shutil
import tempfile
import unittest
from pathlib import Path

from main import build_application


class BaseSistemaCajaTestCase(unittest.TestCase):
    """Base de pruebas con entorno aislado y limpieza segura de archivos en Windows."""

    def setUp(self) -> None:
        self.temp_dir = Path(tempfile.mkdtemp(prefix="caja_test_"))
        self.ui = build_application(base_dir=self.temp_dir)
        self.admin = self.ui.auth.autenticar("admin", "admin123")

    def tearDown(self) -> None:
        self.ui.caja.db.cerrar_recursos()
        gc.collect()
        shutil.rmtree(self.temp_dir, ignore_errors=True)