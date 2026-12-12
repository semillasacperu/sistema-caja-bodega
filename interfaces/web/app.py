from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from config.settings import AppSettings
from domain.models import MedioPago, RolUsuario, TipoComprobanteFormal, Usuario
from domain.rules import a_decimal, formatear_moneda
from documents.boleta_factura import ComprobanteFormalPrinter
from documents.exporters import ExportadorAnalitico
from documents.printer import ComprobantePrinter
from repositories.catalog_repository import CatalogRepository
from repositories.database import DatabaseManager
from security.auth import AuthService
from services.caja_service import CajaService
from services.catalog_service import CatalogService
from services.comprobante_service import ComprobanteFormalService
from services.reporte_service import ReporteService

BASE_WEB_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_WEB_DIR / "templates"
STATIC_DIR = BASE_WEB_DIR / "static"


class LoginRequest(BaseModel):
    username: str
    password: str


class AbrirTurnoRequest(BaseModel):
    username: str
    saldo_inicial: str = "0.00"


class CerrarTurnoRequest(BaseModel):
    username: str


class ItemCarritoInput(BaseModel):
    sku: str
    cantidad: int = Field(gt=0)


class RegistrarVentaRequest(BaseModel):
    username: str
    medio_pago: str = "EFECTIVO"
    cliente_nombre: str = "CLIENTE VARIOS"
    detalle: str = "Venta catálogo bodega"
    items: list[ItemCarritoInput] = Field(default_factory=list)
    monto_directo: str | None = None


class EmitirComprobanteFormalRequest(BaseModel):
    username: str
    numero_nota: str
    tipo_comprobante: str  # "BOLETA" o "FACTURA"
    documento_cliente: str
    nombre_o_razon_social: str
    direccion_cliente: str = "Lima, Perú"


def _serializar_decimal(valor: Any) -> str:
    return str(valor)


def create_app() -> FastAPI:
    settings = AppSettings.cargar()
    db_manager = DatabaseManager(settings.db_path, settings.backups_dir, settings.migrations_dir)
    db_manager.inicializar()

    auth_service = AuthService(db_manager)
    auth_service.asegurar_admin_inicial()

    catalog_repo = CatalogRepository(db_manager)
    catalog_service = CatalogService(catalog_repo, settings.seed_catalog_path)
    catalog_service.cargar_catalogo_inicial()

    caja_service = CajaService(db_manager, comision_digital_pct=settings.comision_digital_pct, catalog_service=catalog_service)
    comprobante_service = ComprobanteFormalService(db_manager)
    reporte_service = ReporteService(db_manager)

    printer = ComprobantePrinter(settings.app_name, settings.notas_venta_dir, settings.reportes_dir)
    formal_printer = ComprobanteFormalPrinter(settings.app_name, settings.boletas_dir, settings.facturas_dir)
    exporter = ExportadorAnalitico(settings.reportes_dir)

    app = FastAPI(title="Sistema de Caja Bodega - Interfaz Web", version="1.0.0")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    web_output_dir = settings.root_dir / "output"
    web_output_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/output", StaticFiles(directory=str(web_output_dir)), name="output")

    def _resolver_usuario(username: str) -> Usuario:
        limpio = username.strip().lower()
        if not limpio:
            raise HTTPException(status_code=401, detail="Debe iniciar sesión con un usuario válido.")
        with db_manager.conectar() as conn:
            fila = conn.execute(
                "SELECT * FROM usuarios WHERE username = ? AND activo = 1",
                (limpio,),
            ).fetchone()
        if fila is None:
            raise HTTPException(status_code=404, detail=f"Usuario '{limpio}' no encontrado o inactivo.")
        return Usuario(
            id=int(fila["id"]),
            username=str(fila["username"]),
            nombre_completo=str(fila["nombre_completo"]),
            rol=RolUsuario.desde_opcion(str(fila["rol"])),
            activo=bool(fila["activo"]),
        )

    @app.get("/", response_class=HTMLResponse)
    def home() -> HTMLResponse:
        html_path = TEMPLATES_DIR / "index.html"
        return HTMLResponse(content=html_path.read_text(encoding="utf-8"))

    @app.post("/api/auth/login")
    def login(payload: LoginRequest) -> dict[str, Any]:
        try:
            user = auth_service.autenticar(payload.username, payload.password)
            return {
                "ok": True,
                "usuario": {
                    "id": user.id,
                    "username": user.username,
                    "nombre_completo": user.nombre_completo,
                    "rol": user.rol.value,
                },
            }
        except Exception as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

    @app.get("/api/catalogo")
    def obtener_catalogo(categoria: str | None = None, buscar: str | None = None) -> dict[str, Any]:
        categorias = catalog_service.listar_categorias()
        cat_arg = None if not categoria or categoria.upper() in ("ALL", "TODAS", "0") else categoria
        productos = catalog_service.listar_productos(categoria=cat_arg)

        if buscar and buscar.strip():
            q = buscar.strip().lower()
            productos = [
                p for p in productos
                if q in p.sku.lower() or q in p.nombre.lower() or q in p.categoria.lower()
            ]

        return {
            "categorias": categorias,
            "productos": [
                {
                    "sku": p.sku,
                    "nombre": p.nombre,
                    "categoria": p.categoria,
                    "precio_unitario": _serializar_decimal(p.precio_unitario),
                    "precio_formateado": formatear_moneda(p.precio_unitario),
                    "stock_actual": p.stock_actual,
                    "image_url": p.image_url,
                }
                for p in productos
            ],
        }

    @app.get("/api/turno/estado")
    def estado_turno() -> dict[str, Any]:
        turno = caja_service.obtener_turno_abierto()
        if turno is None:
            return {"abierto": False, "turno": None, "arqueo": None}

        arq = caja_service.calcular_arqueo_turno(turno.id)
        return {
            "abierto": True,
            "turno": {
                "id": turno.id,
                "saldo_inicial": _serializar_decimal(turno.saldo_inicial),
                "saldo_inicial_fmt": formatear_moneda(turno.saldo_inicial),
                "fecha_apertura": str(turno.fecha_apertura),
            },
            "arqueo": {
                "operaciones": arq["operaciones"],
                "efectivo_esperado": _serializar_decimal(arq["efectivo_esperado"]),
                "efectivo_esperado_fmt": formatear_moneda(arq["efectivo_esperado"]),
                "digital_neto": _serializar_decimal(arq["digital_neto"]),
                "digital_neto_fmt": formatear_moneda(arq["digital_neto"]),
                "total_neto": _serializar_decimal(arq["total_neto"]),
                "total_neto_fmt": formatear_moneda(arq["total_neto"]),
            },
        }

    @app.post("/api/turno/abrir")
    def abrir_turno(payload: AbrirTurnoRequest) -> dict[str, Any]:
        user = _resolver_usuario(payload.username)
        try:
            turno = caja_service.abrir_turno(user, payload.saldo_inicial)
            return {
                "ok": True,
                "mensaje": f"Turno #{turno.id} abierto con saldo inicial {formatear_moneda(turno.saldo_inicial)}.",
                "turno_id": turno.id,
            }
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/turno/cerrar")
    def cerrar_turno(payload: CerrarTurnoRequest) -> dict[str, Any]:
        user = _resolver_usuario(payload.username)
        try:
            t_cerrado, respaldo = caja_service.cerrar_turno(user)
            return {
                "ok": True,
                "mensaje": f"Turno #{t_cerrado.id} cerrado. Respaldo: {Path(str(respaldo)).name}",
                "turno_id": t_cerrado.id,
                "respaldo": str(respaldo),
            }
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/ventas")
    def registrar_venta(payload: RegistrarVentaRequest) -> dict[str, Any]:
        user = _resolver_usuario(payload.username)
        try:
            medio = MedioPago.desde_opcion(payload.medio_pago)
            items_sel = [(i.sku.strip().upper(), int(i.cantidad)) for i in payload.items]

            if items_sel:
                for sku, cant in items_sel:
                    catalog_service.preparar_item_venta(sku=sku, cantidad=cant)
                monto_bruto = a_decimal("0.00")
                detalle_txt = payload.detalle.strip() or f"Venta catálogo ({len(items_sel)} ítems)"
            else:
                if not payload.monto_directo:
                    raise ValueError("Seleccione productos del catálogo o indique un monto directo.")
                monto_bruto = a_decimal(payload.monto_directo)
                detalle_txt = payload.detalle.strip() or "Venta rápida directa"

            nota = caja_service.registrar_venta(
                usuario=user,
                monto_bruto=monto_bruto,
                medio_pago=medio,
                detalle=detalle_txt,
                cliente_nombre=payload.cliente_nombre.strip() or "CLIENTE VARIOS",
                items_catalogo=items_sel if items_sel else None,
            )
            txt_p, pdf_p = printer.emitir_nota_venta(nota, user)

            def _rel_output(p: Path) -> str:
                try:
                    rel = p.resolve().relative_to(web_output_dir.resolve())
                    return f"/output/{rel.as_posix()}"
                except ValueError:
                    return f"/output/{p.name}"

            return {
                "ok": True,
                "numero_nota": nota.numero_nota,
                "medio_pago": medio.value,
                "monto_bruto_fmt": formatear_moneda(nota.monto_bruto),
                "comision_fmt": formatear_moneda(nota.comision_pasarela),
                "monto_neto_fmt": formatear_moneda(nota.monto_neto),
                "archivos": {
                    "txt": _rel_output(Path(str(txt_p))),
                    "pdf": _rel_output(Path(str(pdf_p))),
                },
            }
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/comprobantes/emitir")
    def emitir_comprobante(payload: EmitirComprobanteFormalRequest) -> dict[str, Any]:
        user = _resolver_usuario(payload.username)
        try:
            nota = caja_service.obtener_nota_por_numero(payload.numero_nota.strip())
            if nota is None:
                raise ValueError(f"No se encontró la Nota de Venta '{payload.numero_nota}'.")

            tipo = TipoComprobanteFormal.desde_opcion(payload.tipo_comprobante.strip())
            comp = comprobante_service.emitir_desde_nota(
                usuario=user,
                nota=nota,
                tipo_comprobante=tipo,
                documento_cliente=payload.documento_cliente.strip(),
                nombre_o_razon_social=payload.nombre_o_razon_social.strip(),
                direccion_cliente=payload.direccion_cliente.strip() or "Lima, Perú",
            )
            txt_p, pdf_p = formal_printer.emitir_comprobante_formal(comp, user)
            json_p = exporter.exportar_comprobante_json(comp)

            def _rel_output(p: Path) -> str:
                try:
                    rel = p.resolve().relative_to(web_output_dir.resolve())
                    return f"/output/{rel.as_posix()}"
                except ValueError:
                    return f"/output/{p.name}"

            return {
                "ok": True,
                "serie_correlativo": comp.serie_correlativo,
                "subtotal_fmt": formatear_moneda(comp.subtotal_gravado),
                "igv_fmt": formatear_moneda(comp.igv_monto),
                "total_fmt": formatear_moneda(comp.total_pagar),
                "archivos": {
                    "pdf": _rel_output(Path(str(pdf_p))),
                    "txt": _rel_output(Path(str(txt_p))),
                    "json": _rel_output(Path(str(json_p))),
                },
            }
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/reportes")
    def consultar_reportes(tipo: str = "dia", valor: str = "") -> dict[str, Any]:
        try:
            t = tipo.strip().lower()
            v = valor.strip()
            if t == "dia":
                res = reporte_service.resumen_por_dia(v)
            elif t == "semana":
                res, _ = reporte_service.resumen_por_semana(v)
            elif t == "mes":
                res = reporte_service.resumen_por_mes(v)
            elif t == "anio":
                res = reporte_service.resumen_por_anio(v)
            else:
                raise ValueError("Tipo de reporte inválido (use dia, semana, mes o anio).")

            return {
                "ok": True,
                "periodo": res.periodo,
                "operaciones": res.operaciones,
                "efectivo_neto_fmt": formatear_moneda(res.efectivo_neto),
                "digital_neto_fmt": formatear_moneda(res.digital_neto),
                "comisiones_fmt": formatear_moneda(res.comisiones),
                "total_neto_fmt": formatear_moneda(res.total_neto),
            }
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app


app = create_app()














