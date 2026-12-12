from __future__ import annotations

import getpass
import sys

from config.settings import AppSettings
from domain.models import (
    MedioPago,
    NotaVenta,
    RolUsuario,
    TipoComprobanteFormal,
    Usuario,
)
from domain.rules import a_decimal, formatear_moneda
from documents.boleta_factura import ComprobanteFormalPrinter
from documents.exporters import ExportadorAnalitico
from documents.printer import ComprobantePrinter
from security.auth import AuthService
from services.caja_service import CajaService
from services.catalog_service import CatalogService
from services.comprobante_service import ComprobanteFormalService
from services.reporte_service import ReporteService


class ConsoleUI:
    """Interfaz por consola para autenticación, catálogo, ventas, comprobantes y reportes."""

    def __init__(
        self,
        settings: AppSettings,
        auth_service: AuthService,
        caja_service: CajaService,
        catalog_service: CatalogService,
        comprobante_formal_service: ComprobanteFormalService,
        reporte_service: ReporteService,
        printer: ComprobantePrinter,
        formal_printer: ComprobanteFormalPrinter,
        exporter: ExportadorAnalitico,
    ) -> None:
        self.settings = settings
        self.auth = auth_service
        self.caja = caja_service
        self.catalogo = catalog_service
        self.comprobantes = comprobante_formal_service
        self.reportes = reporte_service
        self.printer = printer
        self.formal_printer = formal_printer
        self.exporter = exporter
        self.usuario_actual: Usuario | None = None

    @staticmethod
    def _leer_password_con_asteriscos(prompt: str = "Contraseña: ") -> str:
        if not sys.stdin.isatty():
            return getpass.getpass(prompt)

        if sys.platform.startswith("win"):
            import msvcrt

            print(prompt, end="", flush=True)
            chars: list[str] = []
            while True:
                ch = msvcrt.getwch()
                if ch in ("\r", "\n"):
                    print()
                    break
                if ch == "\b":
                    if chars:
                        chars.pop()
                        print("\b \b", end="", flush=True)
                elif ch == "\x03":
                    raise KeyboardInterrupt
                else:
                    chars.append(ch)
                    print("*", end="", flush=True)
            return "".join(chars)

        return getpass.getpass(prompt)

    def iniciar_sesion(self) -> bool:
        print("\n=== AUTENTICACION - SISTEMA DE CAJA BODEGA ===")
        print("(Usuario inicial por defecto: admin / clave: admin123)")
        for intento in range(1, 4):
            usuario_txt = input(f"Usuario [intento {intento}/3]: ").strip()
            clave_txt = self._leer_password_con_asteriscos("Contraseña: ")
            try:
                user = self.auth.autenticar(usuario_txt, clave_txt)
                self.usuario_actual = user
                print(f"\nBienvenido, {user.nombre_completo} [{user.rol.value}].")
                turno = self.caja.obtener_turno_abierto()
                if turno is not None:
                    print(
                        f"[RECUPERACION AUTOMATICA] Turno #{turno.id} abierto "
                        f"(apertura: {turno.fecha_apertura}) recuperado desde SQLite."
                    )
                return True
            except ValueError as exc:
                print(f"Error de autenticación: {exc}")
        return False

    def _menu_registrar_venta(self) -> None:
        assert self.usuario_actual is not None
        print("\n--- REGISTRAR VENTA ---")
        print("1. Seleccionar productos del catálogo (50 productos en 5 grupos)")
        print("2. Venta rápida por monto directo")
        modo = input("Seleccione opción [1/2]: ").strip()

        items_sel: list[tuple[str, int]] = []
        monto_bruto = a_decimal("0.00")
        detalle_txt = "Abarrotes varios"

        if modo == "1":
            categorias = self.catalogo.listar_categorias()
            print("\nCategorías disponibles:")
            for idx, cat in enumerate(categorias, start=1):
                print(f"  {idx}. {cat}")
            print("  0. Todas las categorías")
            cat_op = input("Elija categoría: ").strip()
            cat_filtro = None
            if cat_op.isdigit() and 1 <= int(cat_op) <= len(categorias):
                cat_filtro = categorias[int(cat_op) - 1]

            productos = self.catalogo.listar_productos(categoria=cat_filtro)
            for prod in productos:
                print(
                    f"  {prod.sku} | {prod.nombre} | {prod.categoria} | "
                    f"{formatear_moneda(prod.precio_unitario)} | Stock: {prod.stock_actual} | Img: {prod.image_url}"
                )

            while True:
                sku = input("Ingrese SKU del producto (o ENTER para terminar selección): ").strip().upper()
                if not sku:
                    break
                cant_txt = input("Cantidad: ").strip()
                try:
                    cant = int(cant_txt)
                    item = self.catalogo.preparar_item_venta(sku=sku, cantidad=cant)
                    items_sel.append((sku, cant))
                    print(f"Agregado: {item.producto_nombre} x{cant} -> {formatear_moneda(item.subtotal)}")
                except Exception as exc:
                    print(f"Error en selección: {exc}")

            if not items_sel:
                print("No se seleccionaron productos.")
                return
        else:
            monto_bruto = a_decimal(input("Monto bruto (S/): ").strip())
            detalle_txt = input("Concepto / detalle: ").strip() or "Abarrotes varios"

        medio_txt = input("Medio de pago [1=Efectivo, 2=Yape, 3=Plin]: ").strip()
        medio = MedioPago.desde_opcion(medio_txt)
        cliente_txt = input("Nombre del cliente [ENTER para CLIENTE VARIOS]: ").strip() or "CLIENTE VARIOS"

        nota = self.caja.registrar_venta(
            usuario=self.usuario_actual,
            monto_bruto=monto_bruto,
            medio_pago=medio,
            detalle=detalle_txt,
            cliente_nombre=cliente_txt,
            items_catalogo=items_sel if items_sel else None,
        )
        txt_path, pdf_path = self.printer.emitir_nota_venta(nota, self.usuario_actual)
        print(f"Nota {nota.numero_nota} emitida -> Total Neto: {formatear_moneda(nota.monto_neto)}")
        print(f"Archivos generados: {txt_path.name} y {pdf_path.name}")

        emitir_formal = input("¿Desea emitir Boleta o Factura para esta venta? [s/N]: ").strip().lower()
        if emitir_formal == "s":
            self._emitir_comprobante_para_nota(nota)

    def _emitir_comprobante_para_nota(self, nota: NotaVenta) -> None:
        assert self.usuario_actual is not None

        tipo: TipoComprobanteFormal | None = None
        while tipo is None:
            tipo_txt = input(
                "Tipo [1=BOLETA (DNI 8 dígitos), 2=FACTURA (RUC 11 dígitos), 0=Cancelar]: "
            ).strip()
            if tipo_txt in ("0", ""):
                print("Emisión de comprobante formal cancelada. La Nota de Venta quedó registrada.")
                return
            try:
                tipo = TipoComprobanteFormal.desde_opcion(tipo_txt)
            except ValueError as exc:
                print(f"Entrada inválida: {exc} Intente nuevamente o ingrese 0 para cancelar.")

        while True:
            doc_cliente = input("Número de documento (DNI 8 dígitos o RUC 11 dígitos): ").strip()
            nombre_razon = input("Nombre completo o Razón Social: ").strip()
            direccion = input("Dirección [ENTER para Lima, Perú]: ").strip() or "Lima, Perú"
            try:
                comp = self.comprobantes.emitir_desde_nota(
                    usuario=self.usuario_actual,
                    nota=nota,
                    tipo_comprobante=tipo,
                    documento_cliente=doc_cliente,
                    nombre_o_razon_social=nombre_razon,
                    direccion_cliente=direccion,
                )
                break
            except Exception as exc:
                print(f"Dato inválido: {exc}")
                reintentar = input("¿Desea reintentar ingresar los datos del cliente? [S/n]: ").strip().lower()
                if reintentar == "n":
                    print("Emisión de comprobante formal cancelada. La Nota de Venta quedó registrada.")
                    return

        txt_p, pdf_p = self.formal_printer.emitir_comprobante_formal(comp, self.usuario_actual)
        json_p = self.exporter.exportar_comprobante_json(comp)
        print(
            f"Comprobante {comp.serie_correlativo} emitido | Base: {formatear_moneda(comp.subtotal_gravado)} "
            f"| IGV: {formatear_moneda(comp.igv_monto)} | Total: {formatear_moneda(comp.total_pagar)}"
        )
        print(f"Guardado en: {pdf_p} (TXT: {txt_p.name}, JSON: {json_p.name})")

    def _menu_reportes(self) -> None:
        assert self.usuario_actual is not None
        print("\n--- RESUMENES DE VENTAS ---")
        print("1. Por Día (YYYY-MM-DD)")
        print("2. Por Semana ISO (YYYY-WXX)")
        print("3. Por Mes (YYYY-MM)")
        print("4. Por Año (YYYY)")
        op = input("Seleccione periodo: ").strip()

        if op == "1":
            fecha = input("Fecha (YYYY-MM-DD): ").strip()
            res = self.reportes.resumen_por_dia(fecha)
            txt_p, pdf_p = self.printer.emitir_resumen(res, self.usuario_actual)
            csv_p = self.exporter.exportar_resumen_csv(res, f"resumen_{fecha.replace('-', '')}.csv")
            print(f"Total Neto {res.periodo}: {formatear_moneda(res.total_neto)} -> {pdf_p.name}, {csv_p.name} ({txt_p.name})")
        elif op == "2":
            sem = input("Semana ISO (ej. 2026-W50): ").strip()
            res, desglose = self.reportes.resumen_por_semana(sem)
            txt_p, pdf_p = self.printer.emitir_resumen(res, self.usuario_actual, desglose_diario=desglose)
            print(f"Total Neto {res.periodo}: {formatear_moneda(res.total_neto)} -> {pdf_p.name} ({txt_p.name})")
        elif op == "3":
            mes = input("Mes (YYYY-MM): ").strip()
            res = self.reportes.resumen_por_mes(mes)
            print(f"Operaciones: {res.operaciones} | Total Neto {res.periodo}: {formatear_moneda(res.total_neto)}")
        elif op == "4":
            anio = input("Año (YYYY): ").strip()
            res = self.reportes.resumen_por_anio(anio)
            print(f"Operaciones: {res.operaciones} | Total Neto {res.periodo}: {formatear_moneda(res.total_neto)}")
        else:
            print("Opción no válida.")

    def run(self) -> None:
        if not self.iniciar_sesion():
            print("Acceso bloqueado tras 3 intentos.")
            return

        assert self.usuario_actual is not None
        while True:
            turno = self.caja.obtener_turno_abierto()
            estado_turno = f"ABIERTO (#{turno.id})" if turno else "CERRADO"
            print(f"\n=== SISTEMA DE ARQUEO DE CAJA - BODEGA | Estado: {estado_turno} ===")
            print("1. Abrir Turno de Caja")
            print("2. Registrar Venta (Catálogo / Directa) + Nota de Venta / Boleta / Factura")
            print("3. Ver Arqueo Actual del Turno")
            print("4. Resúmenes de Ventas (Día, Semana, Mes, Año) e Impresión")
            print("5. Buscar / Reimprimir Nota de Venta")
            print("6. Cerrar Turno de Caja y Respaldar")
            print("7. Crear Usuario (solo ADMIN)")
            print("8. Salir")

            opcion = input("Seleccione una opción: ").strip()
            try:
                if opcion == "1":
                    saldo_ini = input("Saldo inicial de caja (S/): ").strip()
                    t = self.caja.abrir_turno(self.usuario_actual, saldo_ini)
                    print(f"Turno #{t.id} abierto con saldo inicial {formatear_moneda(t.saldo_inicial)}.")
                elif opcion == "2":
                    self._menu_registrar_venta()
                elif opcion == "3":
                    if turno is None:
                        print("No hay un turno abierto.")
                    else:
                        arq = self.caja.calcular_arqueo_turno(turno.id)
                        print(
                            f"Turno #{turno.id} | Ops: {arq['operaciones']} | "
                            f"Efectivo Esperado: {formatear_moneda(arq['efectivo_esperado'])} | "
                            f"Digital Neto: {formatear_moneda(arq['digital_neto'])} | "
                            f"Total Neto: {formatear_moneda(arq['total_neto'])}"
                        )
                elif opcion == "4":
                    self._menu_reportes()
                elif opcion == "5":
                    nro = input("Ingrese número de nota (ej. NV-0001-000001): ").strip()
                    nota = self.caja.obtener_nota_por_numero(nro)
                    if nota is None:
                        print("Nota no encontrada.")
                    else:
                        txt_p, pdf_p = self.printer.emitir_nota_venta(nota, self.usuario_actual)
                        print(f"Nota reimpresa en {pdf_p.name} y {txt_p.name}.")
                elif opcion == "6":
                    t_cerrado, respaldo = self.caja.cerrar_turno(self.usuario_actual)
                    print(f"Turno #{t_cerrado.id} cerrado. Respaldo guardado en: {respaldo}")
                elif opcion == "7":
                    if self.usuario_actual.rol != RolUsuario.ADMIN:
                        print("Solo un usuario ADMIN puede crear nuevos usuarios.")
                        continue
                    u_name = input("Nombre de usuario: ").strip()
                    n_comp = input("Nombre completo: ").strip()
                    clave = self._leer_password_con_asteriscos("Contraseña: ")
                    rol_str = input("Rol [ADMIN / CAJERO]: ").strip()
                    rol = RolUsuario.desde_opcion(rol_str)
                    nuevo = self.auth.crear_usuario(
                        username=u_name,
                        nombre_completo=n_comp,
                        password=clave,
                        rol=rol,
                        usuario=self.usuario_actual,
                    )
                    print(f"Usuario '{nuevo.username}' creado con rol [{nuevo.rol.value}].")
                elif opcion == "8":
                    print("Cerrando aplicación...")
                    break
                else:
                    print("Opción inválida.")
            except Exception as exc:
                print(f"[AVISO] {exc}")