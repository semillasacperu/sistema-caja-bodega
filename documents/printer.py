from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path

from domain.models import NotaVenta, ResumenPeriodo, Usuario
from domain.rules import formatear_moneda, normalizar_nombre


def _escapar_pdf(texto: str) -> str:
    limpio = texto.encode("latin-1", errors="replace").decode("latin-1")
    return limpio.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def generar_pdf_desde_texto(contenido: str, ruta_pdf: Path) -> Path:
    """Genera un documento PDF válido de una página sin dependencias externas."""
    ruta_pdf.parent.mkdir(parents=True, exist_ok=True)
    lineas = contenido.splitlines() or ["COMPROBANTE"]

    comandos: list[str] = ["BT", "/F1 9 Tf", "36 750 Td", "12 TL"]
    for idx, linea in enumerate(lineas[:55]):
        escapada = _escapar_pdf(linea)
        if idx == 0:
            comandos.append(f"({escapada}) Tj")
        else:
            comandos.append(f"T* ({escapada}) Tj")
    comandos.append("ET")
    stream_data = "\n".join(comandos).encode("latin-1", errors="replace")

    objetos: list[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
            + stream_data
            + b"\nendstream\nendobj\n"
        ),
    ]

    pdf_bytes = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objetos:
        offsets.append(len(pdf_bytes))
        pdf_bytes.extend(obj)

    xref_pos = len(pdf_bytes)
    pdf_bytes.extend(f"xref\n0 {len(objetos) + 1}\n".encode("ascii"))
    pdf_bytes.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf_bytes.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    pdf_bytes.extend(
        (
            f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )

    ruta_pdf.write_bytes(bytes(pdf_bytes))
    return ruta_pdf


class ComprobanteBase(ABC):
    """Clase base abstracta para comprobantes y reportes exportables a TXT y PDF."""

    def __init__(
        self,
        emitido_por: Usuario,
        nombre_bodega: str = "BODEGA EL EXITO - LIMA",
        ancho_linea: int = 46,
    ) -> None:
        self.emitido_por = emitido_por
        self.nombre_bodega = nombre_bodega
        self.ancho_linea = ancho_linea

    @abstractmethod
    def generar_contenido(self) -> str:
        """Renderiza el contenido textual estructurado."""

    def guardar_txt_y_pdf(self, carpeta: Path, nombre_base: str) -> tuple[Path, Path]:
        carpeta.mkdir(parents=True, exist_ok=True)
        contenido = self.generar_contenido()
        ruta_txt = carpeta / f"{nombre_base}.txt"
        ruta_pdf = carpeta / f"{nombre_base}.pdf"
        ruta_txt.write_text(contenido, encoding="utf-8")
        generar_pdf_desde_texto(contenido, ruta_pdf)
        return ruta_txt, ruta_pdf


class NotaVentaComprobante(ComprobanteBase):
    """Comprobante interno correlativo para ventas de bodega."""

    def __init__(self, nota: NotaVenta, emitido_por: Usuario, nombre_bodega: str = "BODEGA EL EXITO - LIMA") -> None:
        super().__init__(emitido_por=emitido_por, nombre_bodega=nombre_bodega, ancho_linea=46)
        self.nota = nota

    def generar_contenido(self) -> str:
        doble = "=" * self.ancho_linea
        sep = "-" * self.ancho_linea
        lineas = [
            doble,
            self.nombre_bodega.center(self.ancho_linea),
            "NOTA DE VENTA INTERNA".center(self.ancho_linea),
            doble,
            f"Nro. Nota : {self.nota.numero_nota}",
            f"Fecha/Hora: {self.nota.fecha_hora}",
            f"Turno #   : {self.nota.turno_id} | Cajero: {normalizar_nombre(self.nota.cajero_nombre)}",
            f"Cliente   : {self.nota.cliente_nombre}",
            f"Canal Pago: {self.nota.medio_pago.value}",
            f"Concepto  : {self.nota.detalle[:32]}",
            sep,
        ]
        if self.nota.items:
            lineas.append("DETALLE DE PRODUCTOS:")
            for item in self.nota.items:
                lineas.append(f"  [{item.sku}] {item.producto_nombre[:24]} x{item.cantidad}")
                lineas.append(f"      URL Img: {item.image_url[:34]}")
            lineas.append(sep)

        lineas.extend(
            [
                f"Subtotal  : {formatear_moneda(self.nota.monto_bruto):>33}",
                f"Descuento : -{formatear_moneda(self.nota.descuento_promocion):>32}",
                f"Comision  : -{formatear_moneda(self.nota.comision_pasarela):>32}",
                sep,
                f"TOTAL NETO: {formatear_moneda(self.nota.monto_neto):>33}",
                doble,
                "¡Gracias por su preferencia!".center(self.ancho_linea),
            ]
        )
        return "\n".join(lineas)


class ResumenPeriodoComprobante(ComprobanteBase):
    """Reporte consolidado de ventas por Día, Semana ISO, Mes o Año."""

    def __init__(
        self,
        resumen: ResumenPeriodo,
        emitido_por: Usuario,
        nombre_bodega: str = "BODEGA EL EXITO - LIMA",
        desglose_diario: list[ResumenPeriodo] | None = None,
    ) -> None:
        super().__init__(emitido_por=emitido_por, nombre_bodega=nombre_bodega, ancho_linea=48)
        self.resumen = resumen
        self.desglose_diario = desglose_diario or []

    def generar_contenido(self) -> str:
        doble = "=" * self.ancho_linea
        sep = "-" * self.ancho_linea
        emitido = datetime.now().isoformat(timespec="seconds")
        lineas = [
            doble,
            self.nombre_bodega.center(self.ancho_linea),
            "RESUMEN CONSOLIDADO DE VENTAS".center(self.ancho_linea),
            doble,
            f"Periodo   : {self.resumen.periodo}",
            f"Emitido el: {emitido}",
            f"Usuario   : {normalizar_nombre(self.emitido_por.nombre_completo)} ({self.emitido_por.rol.value})",
            f"Operaciones: {self.resumen.operaciones}",
            sep,
            f"Efectivo Neto  : {formatear_moneda(self.resumen.efectivo_neto):>30}",
            f"Digital Bruto  : {formatear_moneda(self.resumen.digital_bruto):>30}",
            f"Comisiones     : -{formatear_moneda(self.resumen.comisiones):>29}",
            f"Descuentos     : -{formatear_moneda(self.resumen.descuentos):>29}",
            f"Digital Neto   : {formatear_moneda(self.resumen.digital_neto):>30}",
            sep,
            f"TOTAL NETO     : {formatear_moneda(self.resumen.total_neto):>30}",
            doble,
        ]
        if self.desglose_diario:
            lineas.append("DESGLOSE DIARIO (LUNES A DOMINGO):")
            for dia in self.desglose_diario:
                lineas.append(
                    f"  {dia.periodo}: {dia.operaciones} op | Neto {formatear_moneda(dia.total_neto)}"
                )
            lineas.append(doble)
        return "\n".join(lineas)


class ComprobantePrinter:
    """Coordina la emisión de notas de venta y reportes en TXT/PDF."""

    def __init__(
        self,
        nombre_bodega: str,
        notas_dir: Path,
        reportes_dir: Path,
    ) -> None:
        self.nombre_bodega = nombre_bodega
        self.notas_dir = Path(notas_dir)
        self.reportes_dir = Path(reportes_dir)

    def emitir_nota_venta(self, nota: NotaVenta, emitido_por: Usuario) -> tuple[Path, Path]:
        comp = NotaVentaComprobante(nota=nota, emitido_por=emitido_por, nombre_bodega=self.nombre_bodega)
        return comp.guardar_txt_y_pdf(self.notas_dir, nota.numero_nota)

    def emitir_resumen(
        self,
        resumen: ResumenPeriodo,
        emitido_por: Usuario,
        desglose_diario: list[ResumenPeriodo] | None = None,
    ) -> tuple[Path, Path]:
        comp = ResumenPeriodoComprobante(
            resumen=resumen,
            emitido_por=emitido_por,
            nombre_bodega=self.nombre_bodega,
            desglose_diario=desglose_diario,
        )
        slug = resumen.periodo.lower().replace(" ", "_").replace("-", "")
        return comp.guardar_txt_y_pdf(self.reportes_dir, f"resumen_{slug}")