from __future__ import annotations

import os
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path


@dataclass(frozen=True)
class AppSettings:
    app_name: str
    app_env: str
    root_dir: Path
    db_path: Path
    seed_catalog_path: Path
    migrations_dir: Path
    backups_dir: Path
    notas_venta_dir: Path
    boletas_dir: Path
    facturas_dir: Path
    reportes_dir: Path
    comision_digital_pct: Decimal
    igv_pct: Decimal
    moneda: str
    api_host: str
    api_port: int

    @classmethod
    def cargar(cls, root_dir: Path | None = None) -> "AppSettings":
        return load_settings(root_dir=root_dir)



def load_settings(root_dir: Path | None = None) -> AppSettings:
    base = (root_dir or Path(__file__).resolve().parent.parent).resolve()

    db_rel = os.getenv("DB_PATH", "data/bodega_caja.db")
    seed_rel = os.getenv("SEED_CATALOG_PATH", "repositories/seed/productos_50_bodega.json")
    comision_str = os.getenv("COMISION_DIGITAL_PCT", "0.01")
    igv_str = os.getenv("IGV_PCT", "0.18")
    api_port_str = os.getenv("API_PORT", "8000")

    return AppSettings(
        app_name=os.getenv("APP_NAME", "BODEGA EL EXITO - LIMA").strip(),
        app_env=os.getenv("APP_ENV", "development").strip(),
        root_dir=base,
        db_path=(base / db_rel).resolve(),
        seed_catalog_path=(base / seed_rel).resolve(),
        migrations_dir=(base / "repositories" / "migrations").resolve(),
        backups_dir=(base / "backups").resolve(),
        notas_venta_dir=(base / "output" / "notas_venta").resolve(),
        boletas_dir=(base / "output" / "boletas").resolve(),
        facturas_dir=(base / "output" / "facturas").resolve(),
        reportes_dir=(base / "output" / "reportes").resolve(),
        comision_digital_pct=Decimal(comision_str),
        igv_pct=Decimal(igv_str),
        moneda=os.getenv("DEFAULT_MONEDA", "S/").strip(),
        api_host=os.getenv("API_HOST", "127.0.0.1").strip(),
        api_port=int(api_port_str),
    )
