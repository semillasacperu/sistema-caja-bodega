from __future__ import annotations

from pathlib import Path

from domain.models import ComprobanteFormal, TipoComprobanteFormal, Usuario
from domain.rules import formatear_moneda, normalizar_nombre
from documents.printer import ComprobanteBase


class BoletaVentaComprobante(ComprobanteBase):
    """Comprobante formal tipo Boleta de Venta (DNI 8 dígitos) con desglose IGV."""

    def __init__(
        self,
        comprobante: ComprobanteFormal,
        emitido_por: Usuario,
        nombre_bodega: str = "BODEGA EL EXITO - LIMA",
    ) -> None:
        super().__init__(emitido_por=emitido_por, nombre_bodega=nombre_bodega, ancho_linea=48)
        self.comprobante = comprobante

    def generar_contenido(self) -> str:
        doble = "=" * self.ancho_linea
        sep = "-" * self.ancho_linea
        lineas = [
            doble,
            self.nombre_bodega.center(self.ancho_linea),
            "BOLETA DE VENTA ELECTRONICA / INTERNA".center(self.ancho_linea),
            doble,
            f"Serie-Correlativo: {self.comprobante.serie_correlativo}",
            f"Ref. Nota Venta  : {self.comprobante.numero_nota_referencia}",
            f"Fecha Emision    : {self.comprobante.fecha_emision}",
            f"DNI Cliente      : {self.comprobante.documento_cliente}",
            f"Cliente          : {self.comprobante.nombre_o_razon_social[:28]}",
            f"Direccion        : {self.comprobante.direccion_cliente[:28]}",
            f"Medio de Pago    : {self.comprobante.medio_pago.value}",
            f"Atendido por     : {normalizar_nombre(self.comprobante.emitido_por)}",
            sep,
        ]
        if self.comprobante.items:
            for item in self.comprobante.items:
                lineas.append(f"  {item.sku} | {item.producto_nombre[:22]} x{item.cantidad}")
                lineas.append(f"    P.Unit {formatear_moneda(item.precio_unitario)} -> Subt {formatear_moneda(item.subtotal)}")
            lineas.append(sep)

        lineas.extend(
            [
                f"Op. Gravada (Base): {formatear_moneda(self.comprobante.subtotal_gravado):>27}",
                f"IGV (18%)          : {formatear_moneda(self.comprobante.igv_monto):>27}",
                f"TOTAL A PAGAR      : {formatear_moneda(self.comprobante.total_pagar):>27}",
                doble,
            ]
        )
        return "\n".join(lineas)


class FacturaComprobante(ComprobanteBase):
    """Comprobante formal tipo Factura (RUC 11 dígitos y Razón Social) con desglose IGV."""

    def __init__(
        self,
        comprobante: ComprobanteFormal,
        emitido_por: Usuario,
        nombre_bodega: str = "BODEGA EL EXITO - LIMA",
    ) -> None:
        super().__init__(emitido_por=emitido_por, nombre_bodega=nombre_bodega, ancho_linea=48)
        self.comprobante = comprobante

    def generar_contenido(self) -> str:
        doble = "=" * self.ancho_linea
        sep = "-" * self.ancho_linea
        lineas = [
            doble,
            self.nombre_bodega.center(self.ancho_linea),
            "FACTURA COMERCIAL / ELECTRONICA".center(self.ancho_linea),
            doble,
            f"Serie-Correlativo: {self.comprobante.serie_correlativo}",
            f"Ref. Nota Venta  : {self.comprobante.numero_nota_referencia}",
            f"Fecha Emision    : {self.comprobante.fecha_emision}",
            f"RUC Cliente      : {self.comprobante.documento_cliente}",
            f"Razon Social     : {self.comprobante.nombre_o_razon_social[:28]}",
            f"Domicilio Fiscal : {self.comprobante.direccion_cliente[:28]}",
            f"Medio de Pago    : {self.comprobante.medio_pago.value}",
            f"Emitido por      : {normalizar_nombre(self.comprobante.emitido_por)}",
            sep,
        ]
        if self.comprobante.items:
            for item in self.comprobante.items:
                lineas.append(f"  {item.sku} | {item.producto_nombre[:22]} x{item.cantidad}")
                lineas.append(f"    P.Unit {formatear_moneda(item.precio_unitario)} -> Subt {formatear_moneda(item.subtotal)}")
            lineas.append(sep)

        lineas.extend(
            [
                f"Valor Venta (Base) : {formatear_moneda(self.comprobante.subtotal_gravado):>27}",
                f"IGV (18%)          : {formatear_moneda(self.comprobante.igv_monto):>27}",
                f"IMPORTE TOTAL      : {formatear_moneda(self.comprobante.total_pagar):>27}",
                doble,
            ]
        )
        return "\n".join(lineas)


class ComprobanteFormalPrinter:
    """Exporta Boletas y Facturas en TXT y PDF en sus carpetas correspondientes."""

    def __init__(
        self,
        nombre_bodega: str,
        boletas_dir: Path,
        facturas_dir: Path,
    ) -> None:
        self.nombre_bodega = nombre_bodega
        self.boletas_dir = Path(boletas_dir)
        self.facturas_dir = Path(facturas_dir)

    def emitir_comprobante_formal(
        self,
        comprobante: ComprobanteFormal,
        emitido_por: Usuario,
    ) -> tuple[Path, Path]:
        if comprobante.tipo_comprobante == TipoComprobanteFormal.BOLETA:
            doc: ComprobanteBase = BoletaVentaComprobante(
                comprobante=comprobante,
                emitido_por=emitido_por,
                nombre_bodega=self.nombre_bodega,
            )
            carpeta = self.boletas_dir
        else:
            doc = FacturaComprobante(
                comprobante=comprobante,
                emitido_por=emitido_por,
                nombre_bodega=self.nombre_bodega,
            )
            carpeta = self.facturas_dir

        return doc.guardar_txt_y_pdf(carpeta, comprobante.serie_correlativo)