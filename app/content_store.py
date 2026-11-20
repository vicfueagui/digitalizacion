"""Contenido TIFF inmutable, publicación verificable y recuperación acotada.

El diario en datos/preparaciones pertenece al workspace y entra en el respaldo.
Publicar bytes no activa documentos. El llamante registra la referencia dentro
de su transacción de negocio; una interrupción conserva el contenido reutilizable.
No se eliminan preparaciones abiertas por fecha ni se sobrescribe un contenido.
"""
import hashlib
import json
import os
import re
import shutil
import stat
import uuid
from pathlib import Path
from .core import now


def atomic_json(path, value):
    temp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    with temp.open('x', encoding='utf-8', newline='\n') as out:
        json.dump(value, out, ensure_ascii=False, sort_keys=True, indent=2)
        out.flush()
        os.fsync(out.fileno())
    os.replace(str(temp), str(path))


def content_route(sha, size):
    if not re.fullmatch('[a-f0-9]{64}', sha) or not isinstance(size, int) or size <= 0:
        raise ValueError('Identificador de contenido inválido.')
    return 'datos/contenidos/{}/{}_{}.tif'.format(sha[:2], sha, size)


def plain_path(path):
    """Rechaza enlaces/reparse points incluso si su destino sigue en la raíz."""
    for item in [path] + list(path.parents):
        if item.exists() or item.is_symlink():
            info = item.lstat()
            if item.is_symlink() or getattr(info, 'st_file_attributes', 0) & 0x400:
                raise ValueError('El almacén no permite enlaces ni puntos de redirección.')


def verify(path, sha, size, pages=None):
    from .coding import digest, page_info
    plain_path(path)
    if not path.is_file() or path.stat().st_size != size or digest(path) != sha:
        raise ValueError('El contenido no coincide con su hash y tamaño; no se sobrescribió.')
    measured = len(page_info(path, True))
    if pages is not None and measured != pages:
        raise ValueError('La cantidad de páginas no coincide con el contenido.')
    return measured


class ContentStore:
    def __init__(self, store):
        self.store = store
        self.workspace = store.workspace

    def path(self, route):
        # Comprobar componentes SIN resolver antes del guard de Workspace.
        unresolved = self.workspace.root / route
        plain_path(unresolved)
        return self.workspace.path(route)

    def prepare(self, source, expected_sha=None, expected_size=None, expected_pages=None, checkpoint=None):
        """Copiar una vez a temporal propio, validar, sellar y publicar sin reemplazo."""
        source = Path(source)
        plain_path(source)
        if not source.is_file():
            raise ValueError('No se encontró la fuente TIFF.')
        from .coding import digest
        size = source.stat().st_size
        sha = digest(source)
        if (expected_sha is not None and sha != expected_sha or
                expected_size is not None and size != expected_size):
            raise ValueError('La fuente cambió después de la vista previa.')
        route = content_route(sha, size)
        target = self.path(route)
        if target.exists():
            pages = verify(target, sha, size, expected_pages)
            return dict(sha256=sha, bytes=size, paginas=pages, ruta=route, operation=None)
        token = uuid.uuid4().hex
        directory = self.path('datos/preparaciones/contenidos/' + token)
        directory.mkdir(parents=True)
        state = dict(id=token, estado='Preparando', creado=now(), sha256=sha,
                     bytes=size, paginas=expected_pages, ruta=route)
        journal = directory / 'operacion.json'
        atomic_json(journal, state)
        if checkpoint:
            checkpoint('preparando')
        staged = directory / 'contenido.tmp'
        with source.open('rb') as inp, staged.open('xb') as out:
            shutil.copyfileobj(inp, out, 1024 * 1024)
            out.flush()
            os.fsync(out.fileno())
        state['paginas'] = verify(staged, sha, size, expected_pages)
        state['estado'] = 'Verificado'
        atomic_json(journal, state)
        if checkpoint:
            checkpoint('verificado')
        return self._publish(directory, state, checkpoint)

    def _publish(self, directory, state, checkpoint=None):
        staged = directory / 'contenido.tmp'
        target = self.path(content_route(state['sha256'], state['bytes']))
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            verify(target, state['sha256'], state['bytes'], state['paginas'])
        else:
            verify(staged, state['sha256'], state['bytes'], state['paginas'])
            staged.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
            try:
                if os.name == 'nt':
                    # Windows rename falla si ya existe; nunca usar replace aquí.
                    os.rename(str(staged), str(target))
                else:
                    # Solo enlazar un temporal ya sellado; jamás una copia editable.
                    os.link(str(staged), str(target))
                    staged.unlink()
            except FileExistsError:
                verify(target, state['sha256'], state['bytes'], state['paginas'])
        if checkpoint:
            checkpoint('publicado')
        verify(target, state['sha256'], state['bytes'], state['paginas'])
        # Solo retirar el temporal del diario cerrado y después de verificar destino.
        if staged.exists():
            staged.chmod(stat.S_IRUSR | stat.S_IWUSR)
            staged.unlink()
        state['estado'] = 'Publicado'
        atomic_json(directory / 'operacion.json', state)
        return dict(sha256=state['sha256'], bytes=state['bytes'], paginas=state['paginas'],
                    ruta=state['ruta'], operation=state['id'])

    def recover(self, token):
        if not re.fullmatch('[a-f0-9]{32}', token):
            raise ValueError('Preparación inválida.')
        directory = self.path('datos/preparaciones/contenidos/' + token)
        state = json.loads((directory / 'operacion.json').read_text(encoding='utf-8'))
        if state.get('id') != token or state.get('ruta') != content_route(state['sha256'], state['bytes']):
            raise ValueError('El diario de preparación no coincide con su contenido.')
        if state['estado'] not in ('Verificado', 'Publicado'):
            raise ValueError('Copia interrumpida antes de verificar. Se conserva para revisión; no se activó ningún documento.')
        return self._publish(directory, state)

    def register(self, content):
        """Sin commit propio: participa en la activación atómica del llamante."""
        route = content_route(content['sha256'], content['bytes'])
        if route != content['ruta']:
            raise ValueError('Ruta de contenido no canónica.')
        path = self.path(route)
        verify(path, content['sha256'], content['bytes'], content['paginas'])
        self.store.db.execute('INSERT OR IGNORE INTO contenidos(sha256,bytes,ruta,paginas,creado) VALUES(?,?,?,?,?)',
                              (content['sha256'], content['bytes'], route, content['paginas'], now()))
        stored = self.store.rows('SELECT * FROM contenidos WHERE sha256=? AND bytes=?',
                                 (content['sha256'], content['bytes']))[0]
        if stored['ruta'] != route or stored['paginas'] != content['paginas']:
            raise ValueError('Metadatos de contenido contradictorios.')
        return route
