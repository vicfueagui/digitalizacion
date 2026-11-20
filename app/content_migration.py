"""TIFF 5: separar nombre lógico y ubicación, sin abrir ni mover un TIFF."""
import re


def migrate(store):
    from .import_policy import visible_name
    db = store.db
    expected = {'id', 'trabajo_id', 'ruta', 'original', 'hash_original',
                'hash_actual', 'paginas', 'codigo', 'fecha_origen',
                'creacion_origen', 'importado', 'estado', 'activo',
                'documento_id', 'version_id', 'nombre_origen',
                'integracion_id', 'integracion_ingreso_id'}
    columns = [r[1] for r in db.execute('PRAGMA table_info(archivos_tiff)')]
    if set(columns) != expected:
        raise ValueError('Esquema TIFF extendido desconocido; no se retiró ningún campo.')
    original = db.execute("SELECT sql FROM sqlite_master WHERE name='archivos_tiff'").fetchone()[0]
    replacement, count = re.subn(r'\bruta\s+TEXT\s+NOT\s+NULL\s+UNIQUE\b',
                                'ruta TEXT NOT NULL', original, flags=re.I)
    if count != 1:
        raise ValueError('La restricción física TIFF no coincide con el esquema esperado.')
    replacement = re.sub(r'\barchivos_tiff\b', 'archivos_tiff_contenido', replacement, count=1)
    indexes = list(db.execute("SELECT sql FROM sqlite_master WHERE tbl_name='archivos_tiff' AND type='index' AND sql IS NOT NULL"))
    # También conservar triggers de otras tablas que consultan archivos_tiff.
    # Retirarlos dentro de esta transacción evita un esquema transitoriamente inválido.
    triggers = list(db.execute("SELECT name,sql FROM sqlite_master WHERE type='trigger'"))
    for name, _ in triggers:
        db.execute('DROP TRIGGER "' + name.replace('"', '""') + '"')
    db.execute(replacement)
    names = ','.join(columns)
    db.execute('INSERT INTO archivos_tiff_contenido(' + names + ') SELECT ' + names + ' FROM archivos_tiff')
    db.execute('DROP TABLE archivos_tiff')
    db.execute('ALTER TABLE archivos_tiff_contenido RENAME TO archivos_tiff')
    db.execute("ALTER TABLE archivos_tiff ADD COLUMN nombre_actual TEXT NOT NULL DEFAULT ''")
    for row in store.rows('SELECT * FROM archivos_tiff'):
        db.execute('UPDATE archivos_tiff SET nombre_actual=? WHERE id=?', (visible_name(row), row['id']))
    for (sql,) in indexes:
        db.execute(sql)
    for _, sql in triggers:
        db.execute(sql)
