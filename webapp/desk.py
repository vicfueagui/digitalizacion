"""DTO de la estación TIFF y miniaturas acotadas, sin rutas físicas en el cliente."""
from collections import OrderedDict
import threading
import io
from pathlib import Path
from PIL import Image
from app.coding import CodingService, render_page, page_info
from app.integrations import Integrations
from app.import_policy import visible_name

THUMBNAILS = OrderedDict()
# Una decodificación de pantalla a la vez; nunca ocupa el escritor de SQLite.
IMAGE_SLOT = threading.Lock()
CACHE_LOCK = threading.Lock()
THUMB_LIMIT = 64
THUMB_BYTES = 16 * 1024 * 1024
THUMB_BUCKETS = (160, 256, 384, 512)


def thumbnail_bucket(width=160, dpr=1):
    """Pocos tamaños físicos; entradas del navegador nunca controlan una asignación libre."""
    import math
    width, dpr = float(width), float(dpr)
    if not math.isfinite(width) or not math.isfinite(dpr): raise ValueError('Tamaño no finito.')
    requested = max(80, min(256, width)) * max(1, min(2, dpr))
    return next((n for n in THUMB_BUCKETS if n >= requested), THUMB_BUCKETS[-1])


def display_image(frame, bounds=None):
    """Convertir ANTES de reducir: Pillow usa vecino próximo en modos 1/P."""
    rgb = frame.convert('RGB')
    if bounds:
        rgb.thumbnail(bounds, Image.Resampling.LANCZOS)
    return rgb


def state(store, work, read_only=False):
    if read_only:
        # Verificación técnica: consultar sin completar atajos persistidos.
        catalog_rows=store.rows("SELECT c.*,a.secuencia,a.favorito,n.combinacion,n.numero FROM catalogos c LEFT JOIN atajos a ON a.catalogo_id=c.id LEFT JOIN atajos_numericos n ON n.catalogo_id=c.id WHERE c.tipo='documento' AND c.activo=1 ORDER BY c.codigo")
    else:
        catalog_rows=CodingService(store).catalog()
    current = Integrations(store).current(work)
    context = Integrations(store).context(work)
    w = store.one('trabajos',work)
    rows = store.rows('''SELECT a.*,v.bytes AS file_bytes,EXISTS(SELECT 1 FROM procedencia_paginas p WHERE p.archivo_id=a.id) AS derived
        FROM archivos_tiff a LEFT JOIN versiones_archivo v ON v.id=a.version_id WHERE trabajo_id=? ORDER BY a.id''', (work,))
    files = [dict(id=r['id'],name=visible_name(r),code=r['codigo'] or '',pages=r['paginas'],
                  active=bool(r['activo']),status=r['estado'],imported=r['importado'],date=r['fecha_origen'],
                  integration=r['integracion_id'],version=r['hash_actual'],version_id=r['version_id'],bytes=r['file_bytes'],
                  source_name=r['nombre_origen'],derived=bool(r['derived'])) for r in rows]
    catalog = [dict(id=r['id'],code=r['codigo'],title=r['titulo'],description=r.get('descripcion') or r.get('carpeta') or '',
                    combo=r['combinacion'],number=r['numero'],sequence=r['secuencia']) for r in catalog_rows]
    return dict(work=work,context=context,files=files,catalog=catalog,integration=current['id'],
                closed=w['estado']=='Expediente cerrado' or not w['activo'])


def file_stamp(path):
    stamp=path.stat()
    return (stamp.st_dev,stamp.st_ino,stamp.st_size,stamp.st_mtime_ns,stamp.st_ctime_ns)


def preview_descriptor(store, work, ident, page=0, original=False, thumbnail=False,
                       revision=None,ops=(),full=False,width=160,dpr=1,expected_version=None):
    """Solo SQLite y metadatos: este DTO privado nunca se envía al navegador."""
    coder = CodingService(store)
    row = coder.file(ident)
    if row['trabajo_id'] != work: raise ValueError('TIFF de otro expediente.')
    if expected_version is not None and expected_version != row['hash_actual']:
        raise ValueError('El documento cambió. Actualiza la estación antes de continuar.')
    path = coder.path(row['original'] if original else row['ruta'])
    if revision:
        versions = store.rows('SELECT ruta FROM revisiones_tiff WHERE id=? AND archivo_id=?', (revision,ident))
        if not versions: raise ValueError('Versión ajena al documento.')
        path = coder.path(versions[0]['ruta'])
    if page < 0: raise ValueError('Página fuera del documento.')
    stamp=file_stamp(path)
    bucket = thumbnail_bucket(width,dpr) if thumbnail else 1800
    operations=tuple(map(tuple,ops))
    key=(str(store.workspace.root),ident,str(path),stamp,row['version_id'],row['hash_actual'],
         page,bool(original),revision,bucket,operations)
    return dict(path=path,stamp=stamp,key=key,page=page,ops=operations,thumbnail=thumbnail,
                bounds=(bucket,bucket) if thumbnail or not full else None)


def render_preview(descriptor,details=False):
    """Decodificar fuera de SQLite, con memoria acotada y caché sincronizada."""
    key=descriptor['key'];thumb=descriptor['thumbnail'];path=descriptor['path']
    def cached():
        if thumb and not details:
            with CACHE_LOCK:
                if key in THUMBNAILS:
                    THUMBNAILS.move_to_end(key)
                    return THUMBNAILS[key]
        return None
    if file_stamp(path)!=descriptor['stamp']:raise ValueError('La imagen cambió antes de abrirla.')
    hit=cached()
    if hit is not None:return hit
    with IMAGE_SLOT:
        # Otra petición pudo generar la misma miniatura mientras esperábamos.
        if file_stamp(path)!=descriptor['stamp']:raise ValueError('La imagen cambió durante la espera.')
        hit=cached()
        if hit is not None:return hit
        frame=render_page(path,descriptor['page'],descriptor['ops'])
        try:
            width,height=frame.size
            out=io.BytesIO()
            with display_image(frame,descriptor['bounds']) as rgb:rgb.save(out,format='PNG')
            result=out.getvalue()
        finally:frame.close()
        if file_stamp(path)!=descriptor['stamp']:raise ValueError('La imagen cambió durante su lectura.')
        if thumb:
            with CACHE_LOCK:
                THUMBNAILS[key]=result
                while len(THUMBNAILS)>THUMB_LIMIT or sum(map(len,THUMBNAILS.values()))>THUMB_BYTES:
                    THUMBNAILS.popitem(last=False)
        if details:
            import base64
            return dict(width=width,height=height,image=base64.b64encode(result).decode('ascii'))
        return result


def preview(store, work, ident, page=0, original=False, thumbnail=False, revision=None,ops=(),full=False,width=160,dpr=1):
    # Adaptador para los consumidores de servicio existentes. HTTP separa pasos.
    return render_preview(preview_descriptor(store,work,ident,page,original,thumbnail,revision,ops,full,width,dpr))


def history(store,work,ident,page,original=False,revision=None):
    coder = CodingService(store)
    row = coder.file(ident)
    if row['trabajo_id'] != work: raise ValueError('TIFF ajeno.')
    path=coder.path(row['original'] if original else row['ruta'])
    if revision:
        matches=store.rows('SELECT ruta FROM revisiones_tiff WHERE id=? AND archivo_id=?',(revision,ident))
        if not matches:raise ValueError('Revisión ajena.')
        path=coder.path(matches[0]['ruta'])
    dimensions = page_info(path)
    if not 0<=page<len(dimensions): raise ValueError('Página inexistente.')
    versions = store.rows('SELECT id,fecha,operacion FROM revisiones_tiff WHERE archivo_id=? ORDER BY id DESC',(ident,))
    origins=store.rows('SELECT pagina,archivo_fuente_id,version_fuente_id,pagina_fuente FROM procedencia_paginas WHERE archivo_id=? ORDER BY pagina',(ident,))
    return dict(width=dimensions[page]['size'][0], height=dimensions[page]['size'][1], versions=versions,origins=origins)


def edits(values):
    import math
    operations=values.get('operations')
    if not isinstance(operations,list) or not 1<=len(operations)<=40: raise ValueError('De 1 a 40 ajustes por página.')
    result=[]
    for op in operations:
        if not isinstance(op,list) or not op: raise ValueError('Ajuste inválido.')
        if op[0]=='rotate' and len(op)==2:
            angle=float(op[1])
            if not math.isfinite(angle) or not -180<=angle<=180: raise ValueError('Ángulo fuera de −180 a 180.')
            result.append(('rotate',angle))
        elif op[0]=='crop' and len(op)==5 and all(type(n) is int and n>=0 for n in op[1:]): result.append(tuple(op))
        else: raise ValueError('Ajuste no permitido.')
    return result
