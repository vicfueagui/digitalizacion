CREATE TABLE contenidos(
 sha256 TEXT NOT NULL CHECK(length(sha256)=64),
 bytes INTEGER NOT NULL CHECK(bytes>0),
 ruta TEXT NOT NULL UNIQUE,
 paginas INTEGER NOT NULL CHECK(paginas>0),
 creado TEXT NOT NULL,
 PRIMARY KEY(sha256,bytes)
);
CREATE TRIGGER contenido_inmutable BEFORE UPDATE ON contenidos
BEGIN SELECT RAISE(ABORT,'El contenido verificado es inmutable.'); END;
CREATE TRIGGER contenido_no_borrar BEFORE DELETE ON contenidos
BEGIN SELECT RAISE(ABORT,'El contenido registrado se conserva.'); END;
CREATE TABLE entrega_contenidos(
 entrega_id TEXT NOT NULL REFERENCES entregas(id),
 ruta_item TEXT NOT NULL,
 sha256 TEXT NOT NULL,
 bytes INTEGER NOT NULL,
 PRIMARY KEY(entrega_id,ruta_item),
 FOREIGN KEY(sha256,bytes) REFERENCES contenidos(sha256,bytes)
);
CREATE TRIGGER entrega_contenido_inmutable BEFORE UPDATE ON entrega_contenidos
BEGIN SELECT RAISE(ABORT,'La referencia de entrega es inmutable.'); END;
CREATE TRIGGER entrega_contenido_no_borrar BEFORE DELETE ON entrega_contenidos
BEGIN SELECT RAISE(ABORT,'La referencia de entrega histórica se conserva.'); END;
CREATE TABLE rutas_contenido(
 ruta_anterior TEXT PRIMARY KEY,
 sha256 TEXT NOT NULL,
 bytes INTEGER NOT NULL,
 operacion_id TEXT NOT NULL,
 FOREIGN KEY(sha256,bytes) REFERENCES contenidos(sha256,bytes)
);
CREATE TABLE operaciones_almacen(
 id TEXT PRIMARY KEY,
 tipo TEXT NOT NULL,
 estado TEXT NOT NULL,
 creado TEXT NOT NULL,
 operador TEXT NOT NULL,
 plan TEXT NOT NULL,
 resultado TEXT NOT NULL DEFAULT '{}'
);
