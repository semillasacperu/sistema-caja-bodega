CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    nombre_completo TEXT NOT NULL,
    rol TEXT NOT NULL CHECK (rol IN ('ADMIN', 'CAJERO')),
    password_hash TEXT NOT NULL,
    salt_hex TEXT NOT NULL,
    activo INTEGER NOT NULL DEFAULT 1,
    creado_en TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS turnos_caja (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL,
    cajero_nombre TEXT NOT NULL,
    saldo_inicial TEXT NOT NULL,
    fecha_apertura TEXT NOT NULL,
    estado TEXT NOT NULL CHECK (estado IN ('ABIERTO', 'CERRADO')),
    saldo_cierre TEXT,
    fecha_cierre TEXT,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
);

CREATE TABLE IF NOT EXISTS ventas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    numero_nota TEXT NOT NULL UNIQUE,
    turno_id INTEGER NOT NULL,
    usuario_id INTEGER NOT NULL,
    cajero_nombre TEXT NOT NULL,
    cliente_nombre TEXT NOT NULL,
    detalle TEXT NOT NULL,
    medio_pago TEXT NOT NULL CHECK (medio_pago IN ('EFECTIVO', 'YAPE', 'PLIN')),
    monto_bruto TEXT NOT NULL,
    comision_pasarela TEXT NOT NULL,
    descuento_promocion TEXT NOT NULL,
    monto_neto TEXT NOT NULL,
    fecha_hora TEXT NOT NULL,
    FOREIGN KEY (turno_id) REFERENCES turnos_caja(id),
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
);

CREATE TABLE IF NOT EXISTS auditoria_operaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    evento TEXT NOT NULL,
    actor TEXT NOT NULL,
    detalle TEXT NOT NULL,
    fecha_hora TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_turnos_estado ON turnos_caja(estado);
CREATE INDEX IF NOT EXISTS idx_ventas_turno ON ventas(turno_id);
CREATE INDEX IF NOT EXISTS idx_ventas_fecha ON ventas(fecha_hora);