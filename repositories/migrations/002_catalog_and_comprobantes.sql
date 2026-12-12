CREATE TABLE IF NOT EXISTS productos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku TEXT NOT NULL UNIQUE,
    nombre TEXT NOT NULL,
    categoria TEXT NOT NULL,
    precio_unitario TEXT NOT NULL,
    stock_actual INTEGER NOT NULL DEFAULT 0,
    unidad_medida TEXT NOT NULL DEFAULT 'UND',
    image_url TEXT NOT NULL,
    activo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS venta_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    venta_id INTEGER NOT NULL,
    sku TEXT NOT NULL,
    producto_nombre TEXT NOT NULL,
    categoria TEXT NOT NULL,
    cantidad INTEGER NOT NULL,
    precio_unitario TEXT NOT NULL,
    subtotal TEXT NOT NULL,
    image_url TEXT NOT NULL,
    FOREIGN KEY (venta_id) REFERENCES ventas(id)
);

CREATE TABLE IF NOT EXISTS comprobantes_formales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo_comprobante TEXT NOT NULL CHECK (tipo_comprobante IN ('BOLETA', 'FACTURA')),
    serie_correlativo TEXT NOT NULL UNIQUE,
    nota_venta_id INTEGER,
    numero_nota_referencia TEXT NOT NULL,
    documento_cliente TEXT NOT NULL,
    nombre_o_razon_social TEXT NOT NULL,
    direccion_cliente TEXT NOT NULL,
    medio_pago TEXT NOT NULL CHECK (medio_pago IN ('EFECTIVO', 'YAPE', 'PLIN')),
    subtotal_gravado TEXT NOT NULL,
    igv_monto TEXT NOT NULL,
    comision_pasarela TEXT NOT NULL,
    total_pagar TEXT NOT NULL,
    fecha_emision TEXT NOT NULL,
    emitido_por TEXT NOT NULL,
    FOREIGN KEY (nota_venta_id) REFERENCES ventas(id)
);

CREATE INDEX IF NOT EXISTS idx_productos_categoria ON productos(categoria);
CREATE INDEX IF NOT EXISTS idx_venta_items_venta ON venta_items(venta_id);
CREATE INDEX IF NOT EXISTS idx_comprobantes_tipo ON comprobantes_formales(tipo_comprobante);