from __future__ import annotations

import csv
import json
from pathlib import Path

from domain.models import ComprobanteFormal, ResumenPeriodo


class ExportadorAnalitico:
    """Exporta reportes y comprobantes a CSV, JSON y estructura UBL 2.1 base."""

    def __init__(self, export_dir: Path) -> None:
        self.export_dir = Path(export_dir)

    def exportar_resumen_csv(self, resumen: ResumenPeriodo, nombre_archivo: str = "reporte_resumen.csv") -> Path:
        self.export_dir.mkdir(parents=True, exist_ok=True)
        ruta = self.export_dir / nombre_archivo
        with ruta.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(
                [
                    "periodo",
                    "operaciones",
                    "efectivo_neto",
                    "digital_bruto",
                    "comisiones",
                    "descuentos",
                    "digital_neto",
                    "total_neto",
                ]
            )
            writer.writerow(
                [
                    resumen.periodo,
                    resumen.operaciones,
                    str(resumen.efectivo_neto),
                    str(resumen.digital_bruto),
                    str(resumen.comisiones),
                    str(resumen.descuentos),
                    str(resumen.digital_neto),
                    str(resumen.total_neto),
                ]
            )
        return ruta

    def exportar_comprobante_json(self, comprobante: ComprobanteFormal) -> Path:
        self.export_dir.mkdir(parents=True, exist_ok=True)
        ruta = self.export_dir / f"{comprobante.serie_correlativo}_ubl_payload.json"
        payload = {
            "ubl_version": "2.1",
            "tipo_documento": comprobante.tipo_comprobante.value,
            "serie_correlativo": comprobante.serie_correlativo,
            "fecha_emision": comprobante.fecha_emision,
            "cliente": {
                "documento": comprobante.documento_cliente,
                "nombre_razon_social": comprobante.nombre_o_razon_social,
                "direccion": comprobante.direccion_cliente,
            },
            "totales": {
                "subtotal_gravado": str(comprobante.subtotal_gravado),
                "igv": str(comprobante.igv_monto),
                "total_pagar": str(comprobante.total_pagar),
            },
            "items": [
                {
                    "sku": it.sku,
                    "producto": it.producto_nombre,
                    "categoria": it.categoria,
                    "cantidad": it.cantidad,
                    "precio_unitario": str(it.precio_unitario),
                    "subtotal": str(it.subtotal),
                    "image_url": it.image_url,
                }
                for it in comprobante.items
            ],
        }
        ruta.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return ruta