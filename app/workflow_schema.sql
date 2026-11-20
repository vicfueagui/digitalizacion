-- No se infieren confirmaciones ni se reconstruyen fechas históricas al migrar.
ALTER TABLE validaciones ADD COLUMN huella_metadatos TEXT;
ALTER TABLE entregas ADD COLUMN huella_metadatos TEXT;
CREATE TABLE hechos_proceso(
 id INTEGER PRIMARY KEY,
 trabajo_id INTEGER NOT NULL REFERENCES trabajos(id),
 integracion_id INTEGER NOT NULL REFERENCES integraciones(id),
 tipo TEXT NOT NULL CHECK(tipo IN ('escaneo_confirmado','escaneo_reabierto','revision_terminada','reapertura')),
 huella TEXT NOT NULL,
 entrega_id TEXT REFERENCES entregas(id),
 fecha TEXT NOT NULL,
 operador TEXT NOT NULL,
 motivo TEXT NOT NULL CHECK(length(trim(motivo))>0)
);
CREATE INDEX idx_hechos_proceso_ambito ON hechos_proceso(trabajo_id,integracion_id,tipo,id);
CREATE TRIGGER hechos_proceso_inmutables BEFORE UPDATE ON hechos_proceso
 BEGIN SELECT RAISE(ABORT,'Los hechos de proceso son históricos. Registra otra confirmación.'); END;
CREATE TRIGGER hechos_proceso_no_borrar BEFORE DELETE ON hechos_proceso
 BEGIN SELECT RAISE(ABORT,'No borrar evidencia de proceso.'); END;
CREATE TRIGGER hechos_proceso_ambito BEFORE INSERT ON hechos_proceso
 WHEN NOT EXISTS(SELECT 1 FROM integraciones WHERE id=NEW.integracion_id AND trabajo_id=NEW.trabajo_id)
 OR (NEW.entrega_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM entregas WHERE id=NEW.entrega_id AND trabajo_id=NEW.trabajo_id))
 BEGIN SELECT RAISE(ABORT,'Hecho de otro expediente o integración.'); END;

-- Consultas por expediente comprobadas con EXPLAIN: antes recorrían toda la tabla.
CREATE INDEX idx_tiff_trabajo_activo ON archivos_tiff(trabajo_id,activo,id);
CREATE INDEX idx_conteos_trabajo_activo ON conteos(trabajo_id,activo,id);
CREATE INDEX idx_incidencias_trabajo ON incidencias(trabajo_id,id);
