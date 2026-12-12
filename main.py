from __future__ import annotations

from pathlib import Path

from config.settings import load_settings
from documents.boleta_factura import ComprobanteFormalPrinter
from documents.exporters import ExportadorAnalitico
from documents.printer import ComprobantePrinter
from interfaces.cli.console_ui import ConsoleUI
from repositories.catalog_repository import CatalogRepository
from repositories.database import DatabaseManager
from security.auth import AuthService
from services.caja_service import CajaService
from services.catalog_service import CatalogService
from services.comprobante_service import ComprobanteFormalService
from services.reporte_service import ReporteService


def build_application(base_dir: Path | None = None) -> ConsoleUI:
    root_dir = base_dir or Path(__file__).resolve().parent
    settings = load_settings(root_dir)

    db_manager = DatabaseManager(
        db_path=settings.db_path,
        backups_dir=settings.backups_dir,
        migrations_dir=settings.migrations_dir,
    )
    db_manager.inicializar()

    catalog_repo = CatalogRepository(db_manager=db_manager)
    catalog_service = CatalogService(
        catalog_repo=catalog_repo,
        seed_path=settings.seed_catalog_path,
    )
    catalog_service.cargar_catalogo_inicial()

    auth_service = AuthService(db_manager=db_manager)
    auth_service.asegurar_admin_inicial()

    caja_service = CajaService(
        db_manager=db_manager,
        comision_digital_pct=settings.comision_digital_pct,
        catalog_service=catalog_service,
    )
    reporte_service = ReporteService(db_manager=db_manager)
    comprobante_formal_service = ComprobanteFormalService(
        db_manager=db_manager,
        igv_pct=settings.igv_pct,
    )

    printer = ComprobantePrinter(
        nombre_bodega=settings.app_name,
        notas_dir=settings.notas_venta_dir,
        reportes_dir=settings.reportes_dir,
    )
    formal_printer = ComprobanteFormalPrinter(
        nombre_bodega=settings.app_name,
        boletas_dir=settings.boletas_dir,
        facturas_dir=settings.facturas_dir,
    )
    exporter = ExportadorAnalitico(export_dir=settings.reportes_dir)

    return ConsoleUI(
        settings=settings,
        auth_service=auth_service,
        caja_service=caja_service,
        catalog_service=catalog_service,
        comprobante_formal_service=comprobante_formal_service,
        reporte_service=reporte_service,
        printer=printer,
        formal_printer=formal_printer,
        exporter=exporter,
    )


def main() -> None:
    app = build_application()
    app.run()


if __name__ == "__main__":
    main()