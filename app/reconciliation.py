"""Conciliación explícita de una integración; identidad, contenido y diario separados."""
import json
import re
import uuid
from pathlib import Path
from .core import now, js
from .coding import CodingService, digest, page_info
from .content_store import ContentStore, verify
from .compaction import full_backup, verify_reserve
from .delivery import content_hash
from .import_policy import visible_name, validate_name
from .integrations import Integrations


class Reconciliation:
    def __init__(self, store):
        self.s = store
        self.db = store.db
        self.c = CodingService(store)
        self.blobs = ContentStore(store)

    def basis(self, work):
        return content_hash(dict(work=self.s.one('trabajos', work),
            files=self.s.rows('SELECT * FROM archivos_tiff WHERE trabajo_id=? ORDER BY id', (work,)),
            counts=self.s.rows('SELECT * FROM conteos WHERE trabajo_id=? ORDER BY id', (work,)),
            integrations=Integrations(self.s).list(work),
            catalog=self.s.rows("SELECT * FROM catalogos WHERE tipo='documento' ORDER BY id"),
            versions=self.s.rows('''SELECT v.* FROM versiones_archivo v WHERE v.documento_id IN
                (SELECT documento_id FROM archivos_tiff WHERE trabajo_id=?) ORDER BY v.id''', (work,))))

    def options(self, work, integration=None):
        selected = integration or Integrations(self.s).current(work)['id']
        if not self.s.rows('SELECT id FROM integraciones WHERE id=? AND trabajo_id=?', (selected, work)):
            raise ValueError('La integración pertenece a otro expediente.')
        rows = self.s.rows('SELECT * FROM archivos_tiff WHERE trabajo_id=? AND integracion_id=? ORDER BY id', (work, selected))
        result = []
        for row in rows:
            versions = self.s.rows('''SELECT id,sha256,paginas,creado,accion FROM versiones_archivo
                WHERE documento_id=? ORDER BY creado,id''', (row['documento_id'],))
            for version in versions:
                version['original'] = version['sha256'] == row['hash_original']
            result.append(dict(id=row['id'], name=visible_name(row), active=bool(row['activo']),
                               code=row['codigo'], pages=row['paginas'], version=row['version_id'], versions=versions))
        return dict(work=work, integration=selected, files=result)

    def source(self, source):
        # El adaptador web entrega rutas de su preparación privada, no rutas del cliente.
        route = source.get('route', '')
        if not isinstance(route, str) or not route.startswith(('.web/incoming/', 'datos/preparaciones/conciliacion/')):
            raise ValueError('La fuente debe proceder de una preparación privada del sistema.')
        path = self.blobs.path(route)
        name = validate_name(source['name'])
        pages = len(page_info(path, True))
        sha = digest(path)
        info = path.stat()
        if source.get('sha256', sha) != sha or source.get('bytes', info.st_size) != info.st_size:
            raise ValueError('La fuente de referencia cambió después de cargarla.')
        return dict(route=self.s.workspace.relative(path), name=name, sha256=sha,
                    bytes=info.st_size, pages=pages, modified=info.st_mtime)

    def plan(self, work, requests, sources=(), integration=None):
        self.c.active_work(work)
        scope = self.options(work, integration)
        integration = scope['integration']
        if not isinstance(requests, list) or not 1 <= len(requests) <= 500 or len(sources) > 100:
            raise ValueError('Selecciona de 1 a 500 decisiones y hasta 100 fuentes por lote.')
        sources = [self.source(source) for source in sources]
        all_rows = self.s.rows('SELECT * FROM archivos_tiff WHERE trabajo_id=? ORDER BY id', (work,))
        rows = {row['id']: row for row in all_rows if row['integracion_id'] == integration}
        used = set()
        new_hashes = set()
        entries = []
        pending = []
        def target(ident):
            if ident not in rows:
                raise ValueError('El TIFF pertenece a otro ciclo o integración.')
            if ident in used:
                raise ValueError('No apliques dos decisiones al mismo ID en un plan.')
            used.add(ident)
            return rows[ident]
        for position, request in enumerate(requests):
            if not isinstance(request, dict):
                raise ValueError('Decisión de conciliación inválida.')
            kind = request.get('kind')
            if kind == 'skip':
                continue
            row = None
            source = None
            version = None
            if kind == 'source':
                index = request.get('source')
                if type(index) is not int or not 0 <= index < len(sources):
                    raise ValueError('Fuente ajena al lote preparado.')
                source = sources[index]
                if request.get('id') is not None:
                    row = target(request['id'])
                    if row['hash_actual'] == source['sha256']:
                        kind = 'keep' if row['activo'] else 'recover'
                    else:
                        versions = self.s.rows('SELECT id FROM versiones_archivo WHERE documento_id=? AND sha256=?', (row['documento_id'], source['sha256']))
                        if versions:
                            pending.append(dict(position=position, message='La fuente coincide con una versión histórica. Elige esa versión expresamente.', matches=[dict(id=row['id'], version=v['id']) for v in versions]))
                            continue
                        kind = 'replace'
                else:
                    matches = [r for r in rows.values() if r['hash_actual'] == source['sha256']]
                    historical = []
                    for candidate in rows.values():
                        historical.extend(dict(id=candidate['id'], version=v['id']) for v in self.s.rows('SELECT id FROM versiones_archivo WHERE documento_id=? AND sha256=?', (candidate['documento_id'], source['sha256'])))
                    if len(matches) == 1 and matches[0]['activo']:
                        row = target(matches[0]['id'])
                        kind = 'keep'
                    elif matches or historical:
                        pending.append(dict(position=position, message='El contenido ya tiene identidad o versiones. Elige qué ID recuperar o qué versión restablecer.',
                                            matches=historical or [dict(id=r['id'], version=r['version_id']) for r in matches]))
                        continue
                    else:
                        kind = 'add'
            elif kind in ('recover', 'version', 'retire', 'keep'):
                row = target(request.get('id'))
            else:
                raise ValueError('Acción de conciliación desconocida.')
            if kind == 'add':
                if source['sha256'] in new_hashes:
                    pending.append(dict(position=position, message='Fuente repetida en el lote. Omite esta entrada antes de aplicar.', matches=[]))
                    continue
                new_hashes.add(source['sha256'])
            if kind == 'recover' and row['activo']:
                raise ValueError('El TIFF ya está activo; no necesita recuperación.')
            if kind == 'retire' and not row['activo']:
                raise ValueError('El TIFF ya está retirado.')
            if kind == 'version':
                found = self.s.rows('SELECT * FROM versiones_archivo WHERE id=? AND documento_id=?', (request.get('version'), row['documento_id']))
                if not found:
                    raise ValueError('La versión elegida pertenece a otro documento.')
                version = found[0]
                path = self.c.path(version['ruta'])
                pages = verify(path, version['sha256'], path.stat().st_size, version['paginas'])
                source = dict(route=version['ruta'], name=visible_name(row), sha256=version['sha256'], bytes=path.stat().st_size, pages=pages)
            elif kind not in ('add', 'replace'):
                source = dict(route=row['ruta'], name=visible_name(row), sha256=row['hash_actual'],
                              bytes=self.c.path(row['ruta']).stat().st_size, pages=row['paginas'])
                verify(self.c.path(source['route']), source['sha256'], source['bytes'], source['pages'])
            # Omitir un activo idéntico no lo renombra implícitamente por el lote.
            name = visible_name(row) if kind in ('keep', 'retire') else validate_name(request.get('name') or (source['name'] if kind in ('add', 'replace') else visible_name(row)))
            cat = self.c.code_for_name(name)
            code = row['codigo'] if kind in ('keep', 'retire') else cat['codigo'] if cat else None
            entries.append(dict(action=kind, id=row['id'] if row else None,
                document=row['documento_id'] if row else None,
                before_version=row['version_id'] if row else None,
                version=version['id'] if version else row['version_id'] if row and kind not in ('replace',) else None,
                name=name, code=code, active=bool(row['activo']) if kind == 'keep' else kind != 'retire',
                source=source, before_pages=row['paginas'] if row else 0))
        final = {r['id']: dict(id=r['id'], document=r['documento_id'], name=visible_name(r), code=r['codigo'],
                             pages=r['paginas'], active=bool(r['activo'])) for r in all_rows}
        for index, entry in enumerate(entries):
            key = entry['id'] if entry['id'] is not None else 'new-' + str(index)
            final[key] = dict(id=key, document=entry['document'], name=entry['name'], code=entry['code'],
                              pages=entry['source']['pages'], active=entry['active'])
        active = [r for r in final.values() if r['active']]
        names = [r['name'].casefold() for r in active]
        documents = [r['document'] for r in active if r['document']]
        if len(names) != len(set(names)):
            raise ValueError('El plan dejaría nombres repetidos. Elige un nombre alternativo antes de aplicar.')
        if len(documents) != len(set(documents)):
            raise ValueError('El plan activaría dos registros de la misma identidad. Retira expresamente el sobrante.')
        return dict(format=1, work=work, integration=integration, basis=self.basis(work), requests=requests,
            sources=sources, entries=entries, pending=pending, ready=not pending,
            before=dict(tiff=sum(bool(r['activo']) for r in all_rows), pages=sum(r['paginas'] for r in all_rows if r['activo'])),
            after=dict(tiff=len(active), pages=sum(r['pages'] for r in active), pending_codes=sum(not r['code'] for r in active)),
            counts=self.s.rows('SELECT * FROM conteos WHERE trabajo_id=? ORDER BY id', (work,)),
            notice='Conserva conteos, integraciones, IDs y entregas anteriores. Los cambios invalidan el inventario vigente; las incidencias siguen pendientes. Los nombres por sí solos no identifican documentos.')

    def start(self, plan, reason, destination, checkpoint=None, operation_id=None):
        if not str(reason).strip():
            raise ValueError('Indica el motivo de la conciliación.')
        ident = operation_id or uuid.uuid4().hex
        if not re.fullmatch('[a-f0-9]{32}', ident):
            raise ValueError('Identificador de conciliación inválido.')
        prior = self.s.rows('SELECT * FROM operaciones_almacen WHERE id=?', (ident,))
        if prior:
            saved = json.loads(prior[0]['plan'])
            if prior[0]['tipo'] != 'conciliacion' or content_hash(saved['analysis']) != content_hash(plan) or saved['reason'] != str(reason).strip():
                raise ValueError('La operación pertenece a otro plan. Conserva su diario.')
            return self.resume(ident, checkpoint)
        fresh = self.plan(plan['work'], plan['requests'], plan['sources'], plan['integration'])
        if content_hash(fresh) != content_hash(plan) or not plan['ready']:
            raise ValueError('El plan está obsoleto o tiene decisiones pendientes. Revisa otra vista previa.')
        if not any(e['action'] != 'keep' for e in plan['entries']):
            return dict(message='Sin cambios: se conserva el inventario y las entregas.', unchanged=True)
        record = dict(analysis=plan, reason=str(reason).strip(), destination=str(Path(destination).resolve()))
        with self.db:
            self.db.execute('INSERT INTO operaciones_almacen(id,tipo,estado,creado,operador,plan) VALUES(?,?,?,?,?,?)',
                            (ident, 'conciliacion', 'Preparando', now(), self.s.operador, js(record)))
        return self.resume(ident, checkpoint)

    def resume(self, ident, checkpoint=None):
        checkpoint = checkpoint or (lambda stage: None)
        rows = self.s.rows("SELECT * FROM operaciones_almacen WHERE id=? AND tipo='conciliacion'", (ident,))
        if not rows:
            raise ValueError('Conciliación inexistente.')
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
        if state in ('Preparando', 'Respaldando', 'Respaldada'):
            if self.basis(plan['work']) != plan['basis']:
                raise ValueError('Cambió el expediente desde el plan. No se aplicó la conciliación; conserva su diario.')
            if state == 'Preparando':
                contents = {}
                for index, entry in enumerate(plan['entries']):
                    if entry['action'] in ('keep', 'retire'):
                        continue
                    source = entry['source']
                    contents[str(index)] = self.blobs.prepare(self.c.path(source['route']), source['sha256'], source['bytes'], source['pages'])
                    checkpoint('contenido-' + str(index + 1))
                result['contents'] = contents
                advance('Respaldando')
                state = 'Respaldando'
            if state == 'Respaldando':
                destination = Path(record['destination'])
                if destination.exists():
                    raise ValueError('El destino de respaldo ya existe; conserva lo anterior y reanuda con una carpeta nueva.')
                result['backup'] = full_backup(self.s, destination)
                advance('Respaldada')
                checkpoint('respaldada')
            verify_reserve(result['backup'])
            for content in result['contents'].values():
                verify(self.c.path(content['ruta']), content['sha256'], content['bytes'], content['paginas'])
            if self.basis(plan['work']) != plan['basis']:
                raise ValueError('Cambió el inventario antes de activar. No se aplicó el plan.')
            from .assets import create_document, register_version, lifecycle
            changed = []
            with self.db:
                for index, entry in enumerate(plan['entries']):
                    action = entry['action']
                    if action == 'keep':
                        continue
                    before = self.c.file(entry['id']) if entry['id'] is not None else None
                    if action == 'retire':
                        file_id = entry['id']
                        self.db.execute("UPDATE archivos_tiff SET activo=0,estado='Retirado' WHERE id=?", (file_id,))
                        lifecycle(self.c, file_id, 'Retirado')
                    else:
                        content = result['contents'][str(index)]
                        route = self.blobs.register(content)
                        if action == 'add':
                            file_id = self.db.execute('''INSERT INTO archivos_tiff(trabajo_id,ruta,original,hash_original,hash_actual,
                                paginas,codigo,fecha_origen,creacion_origen,importado,nombre_origen,nombre_actual,
                                integracion_id,integracion_ingreso_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                                (plan['work'], route, route, content['sha256'], content['sha256'], content['paginas'], entry['code'],
                                 entry['source'].get('modified', 0), 0, now(), entry['source']['name'], entry['name'], plan['integration'], plan['integration'])).lastrowid
                            document = create_document(self.s, plan['work'], entry['source']['name'])
                            version = register_version(self.s, document, route, content['sha256'], content['bytes'], content['paginas'],
                                                       'Incorporación por conciliación confirmada', source=file_id)
                            self.db.execute('UPDATE archivos_tiff SET documento_id=?,version_id=? WHERE id=?', (document, version, file_id))
                        else:
                            file_id = entry['id']
                            version = entry['version']
                            if action == 'replace':
                                version = register_version(self.s, before['documento_id'], route, content['sha256'], content['bytes'],
                                                           content['paginas'], 'Sustitución por conciliación confirmada', before['version_id'], source=file_id)
                            if version != before['version_id']:
                                self.db.execute('INSERT INTO revisiones_tiff(archivo_id,ruta,fecha,operacion,hash) VALUES(?,?,?,?,?)',
                                                (file_id, before['ruta'], now(), 'Conciliación: ' + record['reason'], before['hash_actual']))
                                self.db.execute("UPDATE versiones_archivo SET estado='Supersedido' WHERE id=?", (before['version_id'],))
                            self.db.execute('UPDATE versiones_archivo SET ruta=? WHERE id=?', (route, version))
                            self.db.execute("UPDATE archivos_tiff SET ruta=?,hash_actual=?,paginas=?,nombre_actual=?,codigo=?,activo=1,estado='Entrada',version_id=? WHERE id=?",
                                            (route, content['sha256'], content['paginas'], entry['name'], entry['code'], version, file_id))
                            lifecycle(self.c, file_id, 'Activo')
                            if action == 'recover' or version != before['version_id']:
                                for correction in self.s.rows("SELECT id,incidencia_id FROM correcciones_tiff WHERE archivo_id=? AND estado IN ('Página sustituida','Sustituida')", (file_id,)):
                                    self.db.execute("UPDATE correcciones_tiff SET estado='Pendiente',resuelto=NULL,nuevo_id=NULL WHERE id=?", (correction['id'],))
                                    self.db.execute("UPDATE incidencias SET estado='Abierta',resuelto=NULL WHERE id=?", (correction['incidencia_id'],))
                    self.s.audit('archivos_tiff', file_id, 'conciliar ' + action, before, self.c.file(file_id), record['reason'])
                    changed.append(dict(action=action, id=file_id, row=self.c.file(file_id)))
                    checkpoint('registro-' + str(index + 1))
                # El orden del plan no determina el estado de una identidad cuya
                # versión anterior se recupera y cuyo reemplazo se retira juntos.
                for change in changed:
                    document = change['row']['documento_id']
                    active = self.s.rows('SELECT version_id FROM archivos_tiff WHERE documento_id=? AND activo=1', (document,))
                    self.db.execute('UPDATE documentos_logicos SET estado=? WHERE id=?', ('Activo' if active else 'Retirado', document))
                    for item in active:
                        self.db.execute("UPDATE versiones_archivo SET estado='Activo' WHERE id=?", (item['version_id'],))
                self.s.invalidate_inventory(plan['work'], 'Conciliación confirmada: volver a validar y organizar la entrega completa')
                result.update(operation=ident, work=plan['work'], integration=plan['integration'], changes=changed,
                              before=plan['before'], after=plan['after'], proof=self.basis(plan['work']), counts=plan['counts'])
                self.db.execute("UPDATE operaciones_almacen SET estado='Aplicada',resultado=? WHERE id=?", (js(result), ident))
                checkpoint('antes-commit')
            state = 'Aplicada'
            checkpoint('aplicada')
        if state == 'Aplicada':
            if self.basis(plan['work']) != result['proof']:
                raise ValueError('El estado posterior difiere del comprobante. Conserva el diario y revisa antes de otra acción.')
            if self.s.rows('SELECT * FROM conteos WHERE trabajo_id=? ORDER BY id', (plan['work'],)) != result['counts']:
                raise ValueError('El conteo físico cambió; no se certifica la comprobación posterior.')
            for change in result['changes']:
                row = self.c.file(change['id'])
                if row != change['row'] or digest(self.c.path(row['ruta'])) != row['hash_actual']:
                    raise ValueError('La comprobación posterior de identidad/contenido falló.')
            result['message'] = 'Conciliación verificada. Revisa los pendientes y genera la entrega completa actualizada.'
            advance('Completada')
            checkpoint('completada')
        return result

    def retry_backup(self, ident, destination):
        found = self.s.rows("SELECT * FROM operaciones_almacen WHERE id=? AND tipo='conciliacion' AND estado='Respaldando'", (ident,))
        if not found or Path(destination).exists():
            raise ValueError('Se requiere una conciliación pendiente de respaldo y una carpeta nueva.')
        record = json.loads(found[0]['plan'])
        record['destination'] = str(Path(destination).resolve())
        with self.db:
            self.db.execute('UPDATE operaciones_almacen SET plan=? WHERE id=?', (js(record), ident))
        return self.resume(ident)
