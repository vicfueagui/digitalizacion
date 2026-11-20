"""Operaciones documentales sobre referencias a contenidos inmutables."""
import json
import uuid
from pathlib import Path
from .core import now, js
from .content_store import ContentStore
from .import_policy import visible_name, validate_name


class ContentCoding:
    def available_name(self, work, name, exclude=None, alternate=False):
        name = validate_name(name)
        occupied = {visible_name(r).casefold() for r in self.files(work) if r['id'] != exclude}
        candidate = name
        number = 2
        while candidate.casefold() in occupied:
            if not alternate:
                raise ValueError('Nombre ocupado. Elige un nombre alternativo; no se sobrescribió.')
            candidate = '{} ({}){}'.format(Path(name).stem, number, Path(name).suffix)
            number += 1
        return candidate

    def import_files(self, work, paths, allow_duplicates=False, on_import=None, names=None, recover_ids=()):
        from .coding import digest, page_info
        from .import_policy import classify
        from .assets import imported
        self.active_work(work)
        paths = list(paths)
        if names is not None and len(names) != len(paths):
            raise ValueError('Falta el nombre elegido de un TIFF.')
        result = dict(importados=0, duplicados=0, recuperados=0, errores=[])
        self.work_dir(work).mkdir(parents=True, exist_ok=True)
        blobs = ContentStore(self.store)
        for index, supplied in enumerate(paths):
            supplied = Path(supplied)
            source = supplied.resolve()
            try:
                name = validate_name(names[index] if names is not None else supplied.name)
                if source.suffix.lower() not in ('.tif', '.tiff'):
                    raise ValueError('No es un TIFF.')
                if self.path('datos') == source or self.path('datos') in source.parents:
                    raise ValueError('Selecciona fuentes externas; utiliza recuperación para contenido gestionado.')
                pages = len(page_info(source, True))
                sha = digest(source)
                decision = classify(self, work, name, sha)
                if decision['action'] == 'omit':
                    result['duplicados'] += 1
                    if not allow_duplicates:
                        continue
                if not allow_duplicates and decision['action'] == 'recover':
                    chosen = [m for m in decision['matches'] if m['id'] in recover_ids]
                    if len(chosen) != 1:
                        raise ValueError('TIFF retirado: confirma qué registro recuperar; no se creó un duplicado.')
                    self.restore_removed(chosen[0]['id'], 'Recuperación de importación confirmada', name=name)
                    result['recuperados'] += 1
                    continue
                if not allow_duplicates and decision['action'] in ('conflict', 'review', 'invalid'):
                    raise ValueError(decision['message'])
                name = self.available_name(work, name, alternate=allow_duplicates)
                info = source.stat()
                op = self.log(work, None, 'importar contenido', dict(nombre=name, sha256=sha, bytes=info.st_size))
                content = blobs.prepare(source, sha, info.st_size, pages)
                with self.store.db:
                    route = blobs.register(content)
                    ident = self.store.db.execute('''INSERT INTO archivos_tiff(
                        trabajo_id,ruta,original,hash_original,hash_actual,paginas,codigo,
                        fecha_origen,creacion_origen,importado,nombre_actual) VALUES(?,?,?,?,?,?,?,?,?,?,?)''',
                        (work, route, route, sha, sha, pages, decision['code'], info.st_mtime,
                         info.st_ctime, now(), name)).lastrowid
                    imported(self, ident, Path(supplied.name))
                    if on_import:
                        on_import(ident)
                    self.invalidate(work)
                    self.store.audit('archivos_tiff', ident, 'importar', None,
                                     dict(nombre=name, sha256=sha, ruta=route), 'Contenido verificado; fuente externa intacta')
                    self.finish(op, 'Completada')
                result['importados'] += 1
            except Exception as error:
                result['errores'].append(supplied.name + ': ' + str(error))
                if self.store.rows("SELECT id FROM operaciones_tiff WHERE trabajo_id=? AND estado='Preparada'", (work,)):
                    result['errores'].append('Importación detenida. Usa Recuperar operación antes de continuar.')
                    break
        return result

    def rename(self, ident, name, code=None):
        row, _ = self.checked(ident)
        name = self.available_name(row['trabajo_id'], name, exclude=ident)
        cat = self.code_for_name(name)
        if not cat:
            raise ValueError('El nombre debe comenzar con un código activo, por ejemplo DP-01 (2).tif.')
        if visible_name(row) == name and row['codigo'] == cat['codigo']:
            return row
        with self.store.db:
            self.store.db.execute("UPDATE archivos_tiff SET nombre_actual=?,codigo=?,estado='Entrada' WHERE id=?", (name, cat['codigo'], ident))
            self.invalidate(row['trabajo_id'])
            self.store.audit('archivos_tiff', ident, 'renombrar', row, self.file(ident), 'Codificación ' + cat['codigo'])
        return self.file(ident)

    def assign(self, ident, code):
        row, _ = self.checked(ident)
        if row['codigo'] == code:
            return row
        if not any(c['codigo'] == code for c in self.catalog()):
            raise ValueError('Código no activo.')
        name = self.available_name(row['trabajo_id'], code + Path(visible_name(row)).suffix,
                                   exclude=ident, alternate=True)
        return self.rename(ident, name, code)

    def _activate_content(self, row, content, previous, action, details, checkpoint=None):
        from .assets import register_version
        blobs = ContentStore(self.store)
        ident = row['id']
        # Los binarios se prepararon antes. Todas las referencias cambian juntas.
        with self.store.db:
            route = blobs.register(content)
            previous_route = blobs.register(previous)
            current = self.file(ident)
            if current != row:
                raise ValueError('El documento cambió durante la preparación; vuelve a revisar.')
            self.store.db.execute('UPDATE versiones_archivo SET ruta=? WHERE id=?', (previous_route, row['version_id']))
            self.store.db.execute('INSERT INTO revisiones_tiff(archivo_id,ruta,fecha,operacion,hash) VALUES(?,?,?,?,?)',
                                  (ident, previous_route, now(), action, row['hash_actual']))
            self.store.db.execute("UPDATE versiones_archivo SET estado='Supersedido' WHERE id=?", (row['version_id'],))
            version = register_version(self.store, row['documento_id'], route, content['sha256'],
                                       content['bytes'], content['paginas'], action, row['version_id'], source=ident)
            self.store.db.execute('UPDATE archivos_tiff SET ruta=?,hash_actual=?,paginas=?,version_id=? WHERE id=?',
                                  (route, content['sha256'], content['paginas'], version, ident))
            self.invalidate(row['trabajo_id'])
            self.store.audit('archivos_tiff', ident, action, row, self.file(ident), js(details))
            if checkpoint:
                checkpoint()
        return self.file(ident)

    def save_edit(self, ident, page, ops, checkpoint=None):
        from .coding import combined_operations, render_page, page_info, stream_edit
        row, path = self.checked(ident)
        if not 0 <= page < row['paginas']:
            raise ValueError('Página inexistente.')
        effective = combined_operations(ops)
        same = not effective
        if effective:
            with render_page(path, page) as before, render_page(path, page, effective) as after:
                same = (before.size, before.mode, before.tobytes(), before.getpalette()) == (after.size, after.mode, after.tobytes(), after.getpalette())
            original_dpi = page_info(path)[page]['dpi']
            replacement = next((op for op in effective if op[0] == 'replace_page'), None)
            changed_dpi = page_info(replacement[1])[int(replacement[2])]['dpi'] if replacement else original_dpi
            if sum(float(op[1]) for op in effective if op[0] == 'rotate') % 180 == 90:
                changed_dpi = (changed_dpi[1], changed_dpi[0])
            same = same and changed_dpi == original_dpi
        if same:
            if checkpoint:
                with self.store.db:
                    checkpoint()
            return row
        blobs = ContentStore(self.store)
        previous = blobs.prepare(path, row['hash_actual'], expected_pages=row['paginas'])
        folder = self.path('datos/preparaciones/ediciones/' + uuid.uuid4().hex)
        folder.mkdir(parents=True)
        temp = folder / 'contenido.tmp'
        op = self.log(row['trabajo_id'], ident, 'editar contenido', dict(version=row['version_id'], temporal=self.relative(temp)))
        try:
            stream_edit(path, temp, page, effective)
            content = blobs.prepare(temp, expected_pages=row['paginas'])
            def completed():
                self.store.db.execute('UPDATE operaciones_tiff SET detalle=? WHERE id=?',
                    (js(dict(version=row['version_id'], temporal=self.relative(temp), content=content)), op))
                self.finish(op, 'Completada')
                if checkpoint:
                    checkpoint()
            result = self._activate_content(row, content, previous, 'Edición de página', dict(pagina=page+1, ops=effective), completed)
        except Exception:
            with self.store.db:
                self.finish(op, 'Fallida sin cambios')
            raise
        # Solo este temporal, tras commit. Un corte conserva su diario y el archivo.
        if temp.exists():
            temp.unlink()
        return result

    def restore_original(self, ident, revision_id=None):
        row, path = self.checked(ident)
        original = row['original']
        sha = row['hash_original']
        label = 'Restaurar original'
        if revision_id is not None:
            revisions = self.store.rows('SELECT * FROM revisiones_tiff WHERE id=? AND archivo_id=?', (revision_id, ident))
            if not revisions:
                raise ValueError('La revisión pertenece a otro documento.')
            original, sha = revisions[0]['ruta'], revisions[0]['hash']
            label = 'Restaurar revisión ' + str(revision_id)
        blobs = ContentStore(self.store)
        restored = blobs.prepare(self.path(original), sha, expected_pages=row['paginas'])
        if row['hash_actual'] == sha:
            return row
        previous = blobs.prepare(path, row['hash_actual'], expected_pages=row['paginas'])
        def reopen():
            for correction in self.store.rows("SELECT * FROM correcciones_tiff WHERE archivo_id=? AND estado='Página sustituida'", (ident,)):
                self.store.db.execute("UPDATE correcciones_tiff SET estado='Pendiente',resuelto=NULL,nuevo_id=NULL WHERE id=?", (correction['id'],))
                self.store.db.execute("UPDATE incidencias SET estado='Abierta',resuelto=NULL WHERE id=?", (correction['incidencia_id'],))
        return self._activate_content(row, restored, previous, label, dict(revision=revision_id), reopen)

    def exclude(self, ident, reason, checkpoint=None):
        from .assets import lifecycle
        row, _ = self.checked(ident)
        if not reason.strip():
            raise ValueError('Indica por qué se retira el TIFF.')
        with self.store.db:
            self.store.db.execute("UPDATE archivos_tiff SET activo=0,estado='Retirado' WHERE id=?", (ident,))
            lifecycle(self, ident, 'Retirado')
            self.invalidate(row['trabajo_id'])
            self.store.audit('archivos_tiff', ident, 'retirar', row, self.file(ident), reason)
            if checkpoint:
                checkpoint()

    def restore_removed(self, ident, reason, name=None):
        from .coding import digest
        from .assets import lifecycle
        row = self.file(ident)
        self.active_work(row['trabajo_id'])
        if row['activo']:
            raise ValueError('El archivo ya está activo.')
        if not reason.strip():
            raise ValueError('Indica motivo.')
        if self.store.rows('SELECT id FROM archivos_tiff WHERE trabajo_id=? AND documento_id=? AND activo=1', (row['trabajo_id'], row['documento_id'])):
            raise ValueError('Ya hay una versión activa de este documento. Retírala con motivo antes de recuperar la anterior.')
        if digest(self.path(row['ruta'])) != row['hash_actual']:
            raise ValueError('No se pudo verificar el TIFF retirado.')
        name = self.available_name(row['trabajo_id'], name or visible_name(row))
        cat = self.code_for_name(name)
        with self.store.db:
            self.store.db.execute("UPDATE archivos_tiff SET nombre_actual=?,codigo=?,activo=1,estado='Entrada' WHERE id=?", (name, cat['codigo'] if cat else None, ident))
            lifecycle(self, ident, 'Activo')
            self.invalidate(row['trabajo_id'])
            self.store.audit('archivos_tiff', ident, 'restaurar retirado', row, self.file(ident), reason)
        return self.file(ident)

    def plan(self, work):
        from .delivery import Deliveries
        workrow = self.active_work(work)
        if workrow['fisicos'] is None:
            raise ValueError('Confirma primero el conteo físico para generar el reporte.')
        report = Deliveries(self.store).inventory(work)
        if report['resultado'] not in ('OK', 'OK con advertencias'):
            raise ValueError('Organización bloqueada: ' + '; '.join(i['mensaje'] for i in report['problemas']))
        return [dict(id=i['archivo_id'], source=self.file(i['archivo_id'])['ruta'], target=i['ruta'],
                     carpeta=i['carpeta'], codigo=i['codigo'], paginas=i['paginas']) for i in report['items']]

    def organize(self, work):
        from .delivery import Deliveries
        self.active_work(work)
        # prepare ya comprueba conteo, integración e inventario completo.
        # La vista previa plan sigue disponible sin repetirla al confirmar.
        delivery = Deliveries(self.store)
        ident = delivery.prepare(work)
        return self.path(delivery.get(ident)['ruta'])

    def recover(self, work):
        pending = self.store.rows("SELECT * FROM operaciones_tiff WHERE trabajo_id=? AND estado='Preparada' AND tipo IN ('importar contenido','editar contenido')", (work,))
        for op in pending:
            # La activación y el cierre del diario son el mismo commit. Si sigue
            # Preparada no se activó. No mover/quitar contenidos compartidos.
            with self.store.db:
                self.finish(op['id'], 'Recuperada sin aplicar')
                self.store.audit('operaciones_tiff', op['id'], 'recuperar contenido', op, None,
                                 'Referencias conservadas; preparación retenida para revisión o reutilización')
        return len(pending) + self._recover_legacy(work)
