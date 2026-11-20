"""Solo temporales propios de operaciones Completada con contenido preservado."""
import json
import re
import stat
from pathlib import PurePosixPath
from .content_store import ContentStore, verify


def candidates(store):
    blobs = ContentStore(store)
    result = []
    seen = set()
    for operation in store.rows("SELECT * FROM operaciones_tiff WHERE estado='Completada' AND tipo IN ('editar contenido','paginas') ORDER BY id"):
        info = json.loads(operation['detalle'])
        if operation['tipo'] == 'editar contenido':
            if not info.get('content'):
                continue  # Diario anterior sin prueba suficiente: conservar.
            entries = [dict(temp=info.get('temporal', ''), content=info['content'])]
        else:
            entries = [e for e in info.get('files', []) if e.get('temp') and e.get('content')]
        for entry in entries:
            route = entry['temp']
            if not isinstance(route, str):
                raise ValueError('Ruta temporal inválida en un diario cerrado; se conserva.')
            if operation['tipo'] == 'editar contenido':
                allowed = bool(re.fullmatch(r'datos/preparaciones/ediciones/[a-f0-9]{32}/contenido\.tmp', route))
            else:
                folder = PurePosixPath(info.get('folder', ''))
                allowed = (folder.name and re.fullmatch('[a-f0-9]{32}', folder.name)
                           and folder.parent == PurePosixPath('datos/tiff/trabajo_' + str(operation['trabajo_id']) + '/derivados')
                           and PurePosixPath(route).parent == folder
                           and re.fullmatch(r'derivado-\d{4}\.tmp', PurePosixPath(route).name))
            if not allowed:
                raise ValueError('El diario no identifica un temporal propio permitido; no se libera.')
            path = blobs.path(route)
            if not path.exists():
                continue
            if route in seen:
                raise ValueError('Dos diarios reclaman el mismo temporal; se conserva para revisión.')
            seen.add(route)
            for table, fields in (('archivos_tiff', ('ruta', 'original')), ('revisiones_tiff', ('ruta',)), ('versiones_archivo', ('ruta',))):
                if store.rows('SELECT id FROM ' + table + ' WHERE ' + ' OR '.join(field + '=?' for field in fields) + ' LIMIT 1', tuple(route for field in fields)):
                    raise ValueError('El temporal aún tiene referencias de negocio; no se libera.')
            content = entry['content']
            found = store.rows('SELECT * FROM contenidos WHERE sha256=? AND bytes=?', (content['sha256'], content['bytes']))
            if not found or found[0]['ruta'] != content['ruta']:
                raise ValueError('Falta el contenido preservado del temporal cerrado; no se libera.')
            verify(blobs.path(content['ruta']), content['sha256'], content['bytes'], content['paginas'])
            verify(path, content['sha256'], content['bytes'], content['paginas'])
            if path.stat().st_nlink != 1 or getattr(path.stat(), 'st_file_attributes', 0) & 1 or not path.stat().st_mode & stat.S_IWUSR:
                continue  # No forzar atributos ni retirar enlaces múltiples.
            result.append(dict(operation=operation['id'], route=route, content=content))
    return result


def release(store, entry):
    """Revalidación posterior al respaldo; interrupción tras unlink es idempotente."""
    blobs = ContentStore(store)
    rows = store.rows("SELECT estado FROM operaciones_tiff WHERE id=?", (entry['operation'],))
    if not rows or rows[0]['estado'] != 'Completada':
        raise ValueError('La preparación dejó de estar cerrada; no se libera.')
    content = entry['content']
    verify(blobs.path(content['ruta']), content['sha256'], content['bytes'], content['paginas'])
    path = blobs.path(entry['route'])
    if path.exists():
        current = next((item for item in candidates(store) if item['route'] == entry['route']), None)
        if current != entry:
            raise ValueError('Cambió el temporal desde el análisis; se conserva.')
        path.unlink()
    return content['bytes']
