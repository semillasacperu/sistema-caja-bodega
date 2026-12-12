from __future__ import annotations

import gc
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from repositories.base import RepositorioBase


class DatabaseManager(RepositorioBase):
    """Gestiona SQLite en modo WAL, migraciones y respaldos consistentes."""

    def __init__(
        self,
        db_path: Path,
        backups_dir: Path,
        migrations_dir: Path,
    ) -> None:
        self.db_path = Path(db_path)
        self.backups_dir = Path(backups_dir)
        self.migrations_dir = Path(migrations_dir)

    def _abrir_conexion_cruda(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA busy_timeout=30000;")
        return conn

    def _resolver_carpeta_migraciones(self) -> Path:
        if self.migrations_dir.exists() and any(self.migrations_dir.glob("*.sql")):
            return self.migrations_dir
        fallback = Path(__file__).resolve().parent / "migrations"
        return fallback

    def inicializar(self) -> None:
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        carpeta_sql = self._resolver_carpeta_migraciones()
        migraciones = sorted(carpeta_sql.glob("*.sql"))
        conn = self._abrir_conexion_cruda()
        try:
            for script_path in migraciones:
                sql_script = script_path.read_text(encoding="utf-8")
                conn.executescript(sql_script)
            conn.commit()
        finally:
            conn.close()

    @contextmanager
    def conectar(self) -> Iterator[sqlite3.Connection]:
        conn = self._abrir_conexion_cruda()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def crear_respaldo(self, etiqueta: str = "cierre") -> Path:
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        destino = self.backups_dir / f"bodega_caja_{etiqueta}_{timestamp}.db"

        src = self._abrir_conexion_cruda()
        dst = sqlite3.connect(str(destino))
        try:
            src.backup(dst)
            dst.commit()
        finally:
            dst.close()
            src.close()
            gc.collect()

        return destino

    def cerrar_recursos(self) -> None:
        gc.collect()