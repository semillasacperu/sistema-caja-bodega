from __future__ import annotations

import hashlib
import hmac
import os
import sqlite3
from datetime import datetime

from domain.models import RolUsuario, Usuario
from domain.rules import normalizar_nombre
from repositories.database import DatabaseManager
from security.decorators import requiere_rol


class AuthService:
    """Autenticación con PBKDF2-HMAC-SHA256, salt único y control de roles."""

    ITERACIONES = 200_000

    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db = db_manager

    @classmethod
    def _derivar_hash(cls, password: str, salt_hex: str) -> str:
        salt_bytes = bytes.fromhex(salt_hex)
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt_bytes,
            cls.ITERACIONES,
        )
        return dk.hex()

    def asegurar_admin_inicial(self) -> None:
        with self.db.conectar() as conn:
            existente = conn.execute(
                "SELECT id FROM usuarios WHERE username = ?",
                ("admin",),
            ).fetchone()
            if existente is None:
                salt_hex = os.urandom(16).hex()
                pwd_hash = self._derivar_hash("admin123", salt_hex)
                conn.execute(
                    """
                    INSERT INTO usuarios (username, nombre_completo, rol, password_hash, salt_hex, activo, creado_en)
                    VALUES (?, ?, ?, ?, ?, 1, ?)
                    """,
                    (
                        "admin",
                        "Administrador Bodega",
                        RolUsuario.ADMIN.value,
                        pwd_hash,
                        salt_hex,
                        datetime.now().isoformat(timespec="seconds"),
                    ),
                )

    @requiere_rol(RolUsuario.ADMIN)
    def crear_usuario(
        self,
        username: str,
        nombre_completo: str,
        password: str,
        rol: RolUsuario,
        usuario: Usuario | None = None,
    ) -> Usuario:
        limpio_user = username.strip().lower()
        if not limpio_user or len(limpio_user) < 3:
            raise ValueError("El nombre de usuario debe tener al menos 3 caracteres.")
        if not password or len(password) < 4:
            raise ValueError("La contraseña debe tener al menos 4 caracteres.")

        nombre_limpio = normalizar_nombre(nombre_completo)
        salt_hex = os.urandom(16).hex()
        pwd_hash = self._derivar_hash(password, salt_hex)
        ahora = datetime.now().isoformat(timespec="seconds")

        try:
            with self.db.conectar() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO usuarios (username, nombre_completo, rol, password_hash, salt_hex, activo, creado_en)
                    VALUES (?, ?, ?, ?, ?, 1, ?)
                    """,
                    (limpio_user, nombre_limpio, rol.value, pwd_hash, salt_hex, ahora),
                )
                nuevo_id = int(cur.lastrowid)
                actor = usuario.username if usuario else "sistema"
                conn.execute(
                    """
                    INSERT INTO auditoria_operaciones (evento, actor, detalle, fecha_hora)
                    VALUES (?, ?, ?, ?)
                    """,
                    ("CREAR_USUARIO", actor, f"Usuario '{limpio_user}' con rol {rol.value}", ahora),
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"El nombre de usuario '{limpio_user}' ya está registrado.") from exc

        return Usuario(
            id=nuevo_id,
            username=limpio_user,
            nombre_completo=nombre_limpio,
            rol=rol,
            activo=True,
        )

    def autenticar(self, username: str, password: str) -> Usuario:
        limpio_user = username.strip().lower()
        with self.db.conectar() as conn:
            fila = conn.execute(
                "SELECT * FROM usuarios WHERE username = ? AND activo = 1",
                (limpio_user,),
            ).fetchone()

        if fila is None:
            raise ValueError("Credenciales inválidas.")

        hash_calculado = self._derivar_hash(password, str(fila["salt_hex"]))
        hash_almacenado = str(fila["password_hash"])
        if not hmac.compare_digest(hash_calculado, hash_almacenado):
            raise ValueError("Credenciales inválidas.")

        return Usuario(
            id=int(fila["id"]),
            username=str(fila["username"]),
            nombre_completo=normalizar_nombre(str(fila["nombre_completo"])),
            rol=RolUsuario.desde_opcion(str(fila["rol"])),
            activo=bool(fila["activo"]),
        )