from __future__ import annotations

import time
from datetime import datetime
from functools import wraps
from typing import Callable

from domain.exceptions import AccesoDenegadoError
from domain.models import RolUsuario, Usuario


def requiere_rol(rol_esperado: RolUsuario) -> Callable:
    """Restringe una operación al rol indicado (ej. RolUsuario.ADMIN)."""

    def decorador(func: Callable) -> Callable:
        @wraps(func)
        def envoltura(*args, **kwargs):
            usuario: Usuario | None = kwargs.get("usuario")
            if usuario is None:
                for arg in args:
                    if isinstance(arg, Usuario):
                        usuario = arg
                        break

            if usuario is None or usuario.rol != rol_esperado:
                raise AccesoDenegadoError(
                    f"Acceso denegado: se requiere rol {rol_esperado.value} para ejecutar '{func.__name__}'."
                )
            return func(*args, **kwargs)

        return envoltura

    return decorador


def auditar_operacion(nombre_evento: str) -> Callable:
    """Registra duración y ejecución de operaciones relevantes."""

    def decorador(func: Callable) -> Callable:
        @wraps(func)
        def envoltura(*args, **kwargs):
            inicio = time.perf_counter()
            resultado = func(*args, **kwargs)
            duracion_ms = (time.perf_counter() - inicio) * 1000.0
            db = getattr(args[0], "db", None) if args else None
            if db is not None and hasattr(db, "conectar"):
                usuario: Usuario | None = kwargs.get("usuario")
                if usuario is None:
                    for arg in args:
                        if isinstance(arg, Usuario):
                            usuario = arg
                            break
                actor = usuario.username if usuario else "sistema"
                try:
                    with db.conectar() as conn:
                        conn.execute(
                            """
                            INSERT INTO auditoria_operaciones (evento, actor, detalle, fecha_hora)
                            VALUES (?, ?, ?, ?)
                            """,
                            (
                                nombre_evento,
                                actor,
                                f"{func.__name__} completado en {duracion_ms:.2f} ms",
                                datetime.now().isoformat(timespec="seconds"),
                            ),
                        )
                except Exception:
                    pass
            return resultado

        return envoltura

    return decorador