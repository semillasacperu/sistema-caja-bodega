from __future__ import annotations

import sqlite3
from abc import ABC, abstractmethod
from contextlib import AbstractContextManager
from pathlib import Path


class RepositorioBase(ABC):
    """Contrato abstracto para la capa de persistencia."""

    @abstractmethod
    def inicializar(self) -> None:
        """Aplica migraciones y prepara la base de datos."""

    @abstractmethod
    def conectar(self) -> AbstractContextManager[sqlite3.Connection]:
        """Abre una conexión transaccional con manejo seguro de cierre."""

    @abstractmethod
    def crear_respaldo(self, etiqueta: str = "cierre") -> Path:
        """Genera una copia de seguridad consistente de la base de datos."""