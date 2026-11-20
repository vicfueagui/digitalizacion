"""Compactación explícita, por plan y con resguardo completo verificado.

No es una limpieza general. Solo retira rutas conocidas cuya referencia ya
apunta a un contenido comprobado. Conserva desconocidos, preparaciones abiertas,
manifiestos y todo contenido único. Un diario SQLite permite reanudar cada corte.
"""
import json
import re
import stat
import uuid
from pathlib import Path
from .core import now, js
from .content_store import ContentStore, content_route, verify, plain_path
from .delivery import content_hash, referenced_delivery
from .backup import create_backup, verify_backup, sha256, inventory_files

FIELDS = (('archivos_tiff', 'ruta', 'hash_actual'),
          ('archivos_tiff', 'original', 'hash_original'),
          ('revisiones_tiff', 'ruta', 'hash'),
          ('versiones_archivo', 'ruta', 'sha256'))


def protected(path):
    info = path.stat()
    return bool(getattr(info, 'st_file_attributes', 0) & 1 or not info.st_mode & stat.S_IWUSR)


def full_backup(store, destination):
    if (store.workspace.root / '.web').exists():
        from webapp.backup import create_web_backup, verify_web_backup
        result = create_web_backup(store, destination)
        verify_web_backup(result)
        return dict(path=str(result), kind='web', manifest=sha256(result / 'manifest-web.json'))
    result = create_backup(store, destination)
    verify_backup(result)
    return dict(path=str(result), kind='negocio', manifest=sha256(result / 'manifest.json'))


def verify_reserve(record):
    path = Path(record['path'])
    if record['kind'] == 'web':
        from webapp.backup import verify_web_backup
        verify_web_backup(path)
        manifest = path / 'manifest-web.json'
    elif record['kind'] == 'negocio':
        verify_backup(path)
        manifest = path / 'manifest.json'
    else:
        raise ValueError('Tipo de resguardo desconocido.')
    if sha256(manifest) != record['manifest']:
        raise ValueError('El resguardo previo cambió; no se retiran archivos.')


class Compaction:
    def __init__(self, store):
        self.s = store
        self.db = store.db
        self.ws = store.workspace
        self.blobs = ContentStore(store)

    def references(self):
        records = []
        for table, field, hashfield in FIELDS:
            for row in self.s.rows('SELECT id,' + field + ',' + hashfield + ' FROM ' + table + ' ORDER BY id'):
                records.append(dict(table=table, field=field, id=row['id'],
                                    route=self.ws.relative(row[field]), sha=row[hashfield]))
        deliveries = self.s.rows('SELECT id,ruta,estado,manifest_hash,manifest FROM entregas ORDER BY id')
        return records, deliveries

    def basis(self):
        records, deliveries = self.references()
        return content_hash(dict(records=records, deliveries=deliveries,
            documents=self.s.rows('SELECT * FROM archivos_tiff ORDER BY id'),
            versions=self.s.rows('SELECT * FROM versiones_archivo ORDER BY id'),
            provenance=self.s.rows('SELECT * FROM procedencia_paginas ORDER BY archivo_id,pagina'),
            references=self.s.rows('SELECT * FROM entrega_contenidos ORDER BY entrega_id,ruta_item')))

    def plan(self):
        if self.s.rows("SELECT id FROM operaciones_tiff WHERE estado='Preparada'") or self.s.rows("SELECT id FROM sustituciones_tiff WHERE fase!='Completada'"):
            raise ValueError('Recupera primero las operaciones TIFF pendientes; sus preparaciones no son basura.')
        if self.s.rows("SELECT id FROM operaciones_almacen WHERE estado!='Completada'"):
            raise ValueError('Hay una operación de almacenamiento pendiente. Reanuda su diario.')
        records, deliveries = self.references()
        files = {}
        delivery_bindings = []
        def include(route, expected):
            route = self.ws.relative(route)
            plain_path(self.ws.root / route)
            path = self.ws.path(route)
            if route in files:
                if files[route]['sha256'] != expected:
                    raise ValueError('Una misma ruta tiene referencias a contenidos distintos; requiere conciliación.')
                return files[route]
            size = path.stat().st_size
            pages = verify(path, expected, size)
            record = dict(route=route, sha256=expected, bytes=size, paginas=pages,
                          target=content_route(expected, size), links=path.stat().st_nlink, protected=protected(path))
            files[route] = record
            return record
        for record in records:
            include(record['route'], record['sha'])
        for delivery in deliveries:
            if delivery['estado'] in ('Preparando', 'Incompleta'):
                raise ValueError('Conserva y revisa las entregas incompletas antes de compactar.')
            manifest, sources = referenced_delivery(self.db, self.ws, delivery)
            for item in manifest['items']:
                content = include(sources[item['ruta']], item['sha256'])
                delivery_bindings.append(dict(delivery=delivery['id'], item=item['ruta'], route=content['route']))
        # Los mapas anteriores conservan procedencias/rutas históricas aun después
        # de una edición o de una compactación interrumpida.
        for alias in self.s.rows('SELECT * FROM rutas_contenido ORDER BY ruta_anterior'):
            if self.ws.path(alias['ruta_anterior']).is_file():
                record = include(alias['ruta_anterior'], alias['sha256'])
                if record['bytes'] != alias['bytes']:
                    raise ValueError('Cambió una ruta histórica; no se compacta.')
        unknown = []
        for path in self.ws.path('datos').rglob('*'):
            if path.suffix.lower() not in ('.tif', '.tiff') or not path.is_file():
                continue
            route = self.ws.relative(path)
            if route not in files:
                unknown.append(dict(route=route, bytes=path.stat().st_size))
        unique = {(v['sha256'], v['bytes']) for v in files.values()}
        from .closed_temporaries import candidates
        temporaries = candidates(self.s)
        removable = [v for v in files.values() if v['route'] != v['target'] and v['links'] == 1 and not v['protected']]
        return dict(format=1, basis=self.basis(), references=records, deliveries=delivery_bindings,
                    files=sorted(files.values(), key=lambda r:r['route']), unknown=unknown, closed_temporaries=temporaries,
                    totals=dict(referenced_paths=len(files), unique_contents=len(unique),
                                referenced_bytes=sum(v['bytes'] for v in files.values()),
                                unique_bytes=sum(size for _, size in unique),
                                removable_paths=len(removable), unknown_paths=len(unknown),
                                protected_paths=sum(v['protected'] and v['route'] != v['target'] for v in files.values()),
                                closed_temporaries=len(temporaries), temporary_bytes=sum(t['content']['bytes'] for t in temporaries)),
                    notice='Análisis de rutas conocidas. Se conservarán desconocidos, archivos protegidos y enlaces múltiples. El respaldo consume espacio adicional; no equivale a espacio libre del volumen.')

    def start(self, plan, reason, destination, checkpoint=None, operation_id=None):
        if not str(reason).strip():
            raise ValueError('Explica el motivo de la compactación.')
        ident = operation_id or uuid.uuid4().hex
        if not re.fullmatch('[a-f0-9]{32}', ident):
            raise ValueError('Identificador de compactación inválido.')
        prior = self.s.rows('SELECT * FROM operaciones_almacen WHERE id=?', (ident,))
        if prior:
            saved = json.loads(prior[0]['plan'])
            if prior[0]['tipo'] != 'compactacion' or saved['analysis'] != plan or saved['reason'] != str(reason).strip():
                raise ValueError('La operación pertenece a otro plan. Conserva su diario.')
            return self.resume(ident, checkpoint)
        # Recalcular también archivos, no solo confiar en un JSON suministrado.
        fresh = self.plan()
        if fresh != plan:
            raise ValueError('El análisis quedó obsoleto; prepara y revisa otro plan.')
        if all(item['route'] == item['target'] for item in plan['files']) and not plan.get('closed_temporaries'):
            return dict(unchanged=True, message='Sin cambios: las referencias conocidas ya usan contenido único. Los desconocidos se conservan.')
        record = dict(analysis=plan, reason=str(reason).strip(), destination=str(Path(destination).resolve()))
        with self.db:
            self.db.execute('INSERT INTO operaciones_almacen(id,tipo,estado,creado,operador,plan) VALUES(?,?,?,?,?,?)',
                            (ident, 'compactacion', 'Respaldando', now(), self.s.operador, js(record)))
        return self.resume(ident, checkpoint)

    def resume(self, ident, checkpoint=None):
        checkpoint = checkpoint or (lambda stage: None)
        rows = self.s.rows("SELECT * FROM operaciones_almacen WHERE id=? AND tipo='compactacion'", (ident,))
        if not rows:
            raise ValueError('Compactación inexistente.')
        operation = rows[0]
        record = json.loads(operation['plan'])
        plan = record['analysis']
        result = json.loads(operation['resultado'])
        state = operation['estado']
        if state == 'Completada':
            return result
        def advance(value):
            with self.db:
                self.db.execute('UPDATE operaciones_almacen SET estado=?,resultado=? WHERE id=?', (value, js(result), ident))
        if state in ('Respaldando', 'Respaldada', 'Preparando'):
            if self.basis() != plan['basis']:
                raise ValueError('Las referencias cambiaron; conserva el resguardo y revisa el plan. No se retiran archivos.')
            if state == 'Respaldando':
                destination = Path(record['destination'])
                # Un corte en el resguardo nunca permite omitirlo ni sobreescribirlo.
                if destination.exists():
                    raise ValueError('El destino de respaldo ya existe. Verifica o conserva el incompleto y selecciona un destino nuevo para reanudar.')
                result['backup'] = full_backup(self.s, destination)
                advance('Respaldada')
                checkpoint('respaldada')
            verify_reserve(result['backup'])
            advance('Preparando')
            contents = {}
            for index, item in enumerate(plan['files']):
                contents[item['route']] = self.blobs.prepare(self.ws.path(item['route']), item['sha256'], item['bytes'], item['paginas'])
                checkpoint('contenido-' + str(index + 1))
            if self.basis() != plan['basis']:
                raise ValueError('Las referencias cambiaron durante la preparación; no se activó el plan.')
            with self.db:
                for route, content in contents.items():
                    target = self.blobs.register(content)
                    if route != target:
                        old = self.s.rows('SELECT * FROM rutas_contenido WHERE ruta_anterior=?', (route,))
                        if old and (old[0]['sha256'], old[0]['bytes']) != (content['sha256'], content['bytes']):
                            raise ValueError('Mapa histórico contradictorio; no se sustituye.')
                        self.db.execute('INSERT OR IGNORE INTO rutas_contenido VALUES(?,?,?,?)', (route, content['sha256'], content['bytes'], ident))
                for ref in plan['references']:
                    # Tabla/campo proceden del análisis recalculado, nunca del cliente.
                    if (ref['table'], ref['field']) not in {(t, f) for t, f, _ in FIELDS}:
                        raise ValueError('Referencia de compactación desconocida.')
                    self.db.execute('UPDATE ' + ref['table'] + ' SET ' + ref['field'] + '=? WHERE id=?',
                                    (contents[ref['route']]['ruta'], ref['id']))
                for ref in plan['deliveries']:
                    content = contents[ref['route']]
                    existing = self.s.rows('SELECT sha256,bytes FROM entrega_contenidos WHERE entrega_id=? AND ruta_item=?', (ref['delivery'], ref['item']))
                    if existing and (existing[0]['sha256'], existing[0]['bytes']) != (content['sha256'], content['bytes']):
                        raise ValueError('La entrega ya refiere otro contenido.')
                    self.db.execute('INSERT OR IGNORE INTO entrega_contenidos VALUES(?,?,?,?)', (ref['delivery'], ref['item'], content['sha256'], content['bytes']))
                result.update(activated_basis=self.basis(), removed=[], retained_links=[], retained_protected=[], released_temporaries=[], operation=ident)
                self.db.execute("UPDATE operaciones_almacen SET estado='Activada',resultado=? WHERE id=?", (js(result), ident))
                self.s.audit('operaciones_almacen', ident, 'activar compactación', plan['totals'], None, record['reason'])
                checkpoint('antes-commit')
            state = 'Activada'
            checkpoint('activada')
        if state in ('Activada', 'Verificada'):
            verify_reserve(result['backup'])
            if self.basis() != result['activated_basis']:
                raise ValueError('Cambió una referencia después de activar. No se retiran más archivos; revisa el diario.')
            inventory_files(self.s.path, self.ws)
            advance('Verificada')
            checkpoint('verificada')
            # SQLite ya apunta al contenido; cada retirada vuelve a comprobar ambos
            # extremos. Si el proceso muere tras unlink, el mapa permite reanudar.
            for index, item in enumerate(plan['files']):
                route = item['route']
                if route == item['target']:
                    continue
                source = self.ws.path(route)
                target = self.blobs.path(item['target'])
                verify(target, item['sha256'], item['bytes'], item['paginas'])
                if source.exists():
                    plain_path(self.ws.root / route)
                    if source.stat().st_nlink != 1:
                        if route not in result['retained_links']:
                            result['retained_links'].append(route)
                        continue
                    if protected(source):
                        if route not in result.setdefault('retained_protected', []):
                            result['retained_protected'].append(route)
                        continue
                    verify(source, item['sha256'], item['bytes'], item['paginas'])
                    # No chmod, no rutas calculadas fuera del workspace, no borrado recursivo.
                    source.unlink()
                if route not in result['removed']:
                    result['removed'].append(route)
                advance('Verificada')
                checkpoint('retirada-' + str(index + 1))
            from .closed_temporaries import release
            for entry in plan.get('closed_temporaries', []):
                release(self.s, entry)
                if entry['route'] not in result.setdefault('released_temporaries', []):
                    result['released_temporaries'].append(entry['route'])
                advance('Verificada')
                checkpoint('temporal-liberado')
            inventory_files(self.s.path, self.ws)
            result.update(managed_removed_bytes=sum(i['bytes'] for i in plan['files'] if i['route'] in result['removed']),
                          temporary_removed_bytes=sum(i['content']['bytes'] for i in plan.get('closed_temporaries', []) if i['route'] in result.get('released_temporaries', [])),
                          backup_bytes=sum(p.stat().st_size for p in Path(result['backup']['path']).rglob('*') if p.is_file()),
                          unknown_preserved=plan['unknown'],
                          note='Bytes de rutas retiradas del almacén, no espacio libre neto del disco. El resguardo privado se conserva aparte.')
            advance('Completada')
            checkpoint('completada')
        return result

    def retry_backup(self, ident, destination):
        rows = self.s.rows("SELECT * FROM operaciones_almacen WHERE id=? AND tipo='compactacion' AND estado='Respaldando'", (ident,))
        if not rows:
            raise ValueError('La operación no está esperando un respaldo.')
        target = Path(destination).resolve()
        if target.exists():
            raise ValueError('Elige una carpeta nueva; el respaldo anterior se conserva.')
        record = json.loads(rows[0]['plan'])
        record['destination'] = str(target)
        with self.db:
            self.db.execute('UPDATE operaciones_almacen SET plan=? WHERE id=?', (js(record), ident))
        return self.resume(ident)
