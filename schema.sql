CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    correo TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    telefono TEXT,
    direccion TEXT,
    rol TEXT NOT NULL DEFAULT 'usuario'
        CHECK (rol IN ('usuario', 'admin'))
);

CREATE TABLE IF NOT EXISTS productos (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    categoria TEXT NOT NULL CHECK (categoria IN ('cafe', 'te', 'accesorios')),
    precio INTEGER NOT NULL CHECK (precio >= 0),
    imagen TEXT NOT NULL,
    descripcion TEXT,
    origen TEXT,
    presentacion TEXT,
    disponible INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS pedidos (
    id INTEGER PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    fecha TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    total INTEGER NOT NULL CHECK (total >= 0),
    estado TEXT NOT NULL DEFAULT 'Pendiente',
    direccion TEXT,
    telefono TEXT
);

CREATE TABLE IF NOT EXISTS pedido_items (
    id INTEGER PRIMARY KEY,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    producto_id INTEGER REFERENCES productos(id) ON DELETE SET NULL,
    nombre TEXT NOT NULL,
    precio INTEGER NOT NULL,
    cantidad INTEGER NOT NULL CHECK (cantidad > 0)
);
CREATE TABLE IF NOT EXISTS mensajes_contacto (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    correo TEXT NOT NULL,
    asunto TEXT NOT NULL,
    mensaje TEXT NOT NULL,
    fecha TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);