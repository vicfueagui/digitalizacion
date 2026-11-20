"""Preparar una exportación en el equipo del usuario sin modificar la entrega."""
import hashlib
import json
from pathlib import PurePosixPath
from .core import curp
from .delivery import Deliveries, content_hash, referenced_delivery, canonical_json
from .manifests import checked_files, plain_path

CHUNK_SIZE = 4 * 1024 * 1024


def selected(store, role, work, ident, expected=None):
    service = Deliveries(store, role)
    service.ops.permit('entrega')
    row = service.get(ident)
    if row['trabajo_id'] != work:
        raise ValueError('La entrega no pertenece a este expediente.')
    if row['estado'] not in ('Publicada', 'En revisión', 'Aprobada', 'Con observaciones'):
        raise ValueError('La entrega está incompleta; no se puede exportar.')
    manifest = json.loads(row['manifest'])
    if content_hash(manifest) != row['manifest_hash'] or expected and expected != row['manifest_hash']:
        raise ValueError('La entrega cambió o su manifiesto no coincide. Abre nuevamente la exportación.')
    return row, manifest


def layout(manifest):
    """Conservar clasificación y nombres de la instantánea, incluso histórica."""
    folder = curp(manifest.get('curp', ''))
    items = manifest.get('items', [])
    checked_files({i['ruta']: i['sha256'] for i in items}, lambda n: n.startswith(('FEDERAL/', 'PERSONALES/')))
    if not items or len({i['ruta'] for i in items}) != len(items):
        raise ValueError('Inventario de exportación vacío o repetido.')
    groups = {}
    for item in items:
        path = PurePosixPath(item['ruta'])
        expected = {'HL': 'FEDERAL', 'DP': 'PERSONALES', 'FP': 'PERSONALES'}.get(item['codigo'].split('-')[0])
        if (len(path.parts) != 2 or path.parts[0] != item['carpeta'] or
                path.name != item['nombre_canonico'] or path.suffix.lower() not in ('.tif', '.tiff') or
                expected and item['carpeta'] != expected):
            raise ValueError('La clasificación de esta entrega requiere revisión. No se reclasificó su evidencia histórica.')
        if not isinstance(item['bytes'], int) or item['bytes'] <= 0:
            raise ValueError('Tamaño TIFF inválido.')
        groups[item['carpeta']] = groups.get(item['carpeta'], 0) + 1
    return folder, groups


def prepare(store, role, work, ident):
    row, _ = selected(store, role, work, ident)
    manifest, sources = referenced_delivery(store.db, store.workspace, row)
    folder, groups = layout(manifest)
    files = []
    for item in manifest['items']:
        # Se usa el contenido de la entrega seleccionada, nunca el TIFF actual.
        source = sources[item['ruta']]
        digest, size, chunks = hashlib.sha256(), 0, []
        with source.open('rb') as stream:
            for block in iter(lambda: stream.read(CHUNK_SIZE), b''):
                digest.update(block)
                size += len(block)
                chunks.append(hashlib.sha256(block).hexdigest())
        if digest.hexdigest() != item['sha256'] or size != item['bytes']:
            raise ValueError('Un TIFF cambió mientras se preparaba la exportación.')
        files.append(dict(path=item['ruta'], size=size, sha256=item['sha256'], chunks=chunks,
                          source=store.workspace.relative(source)))
    return dict(folder=folder, groups=groups, number=row['numero'], manifest_hash=row['manifest_hash'],
                manifest=canonical_json(manifest), files=files, chunk_size=CHUNK_SIZE,
                total_bytes=sum(i['size'] for i in files))


def source_file(store, role, work, ident, expected, route, source, sha, size):
    _, manifest = selected(store, role, work, ident, expected)
    matches = [i for i in manifest['items'] if (i['ruta'], i['sha256'], i['bytes']) == (route, sha, size)]
    if len(matches) != 1:
        raise ValueError('Archivo ajeno a la entrega.')
    # source llega exclusivamente dentro de una firma del servidor, no del formulario.
    checked_files({source: sha}, lambda n: n.startswith(('datos/contenidos/', 'datos/entregas/')))
    path = plain_path(store.workspace.root, source)
    if not path.is_file() or path.stat().st_size != size:
        raise ValueError('El TIFF de la entrega no está disponible íntegramente.')
    return path
