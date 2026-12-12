from __future__ import annotations

import unittest

from tests.conftest import BaseSistemaCajaTestCase


class TestCatalogService(BaseSistemaCajaTestCase):
    def test_catalogo_50_productos_en_5_categorias(self) -> None:
        todos = self.ui.catalogo.listar_productos()
        categorias = self.ui.catalogo.listar_categorias()
        self.assertEqual(len(todos), 50)
        self.assertEqual(len(categorias), 5)
        for prod in todos:
            self.assertTrue(prod.image_url.startswith("https://"))


if __name__ == "__main__":
    unittest.main()