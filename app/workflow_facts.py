"""Hechos de proceso y proyección; las lecturas solo consultan metadatos SQL.

Una validación vigente aquí significa que sus metadatos no cambiaron desde la
comprobación de integridad. Validar/entregar siguen comprobando los binarios.
"""
import hashlib
import json
from .core import STATES, now
from .workflow import derive


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':')).encode('utf-8')).hexdigest()


def select(row, keys):
    return {key: row[key] for key in keys.split()}


class Workflow:
    def __init__(self, store):
        self.s = store
        self.db = store.db

    def snapshots(self, ids=None):
        # Acotar las lecturas a los ciclos solicitados, sin N consultas por fila
        # ni transportar manifiestos/informes que la matriz no utiliza.
        args = tuple(dict.fromkeys(ids)) if ids is not None else ()
        if ids is not None and not args:
            return {}
        if len(args) > 500:
            result = {}
            for offset in range(0,len(args),500):
                result.update(self.snapshots(args[offset:offset+500]))
            return result
        def query(sql, column, where='', order=''):
            conditions = [where] if where else []
            if ids is not None:
                conditions.append(column+' IN ('+','.join('?' for _ in args)+')')
            return self.s.rows(sql+(' WHERE '+' AND '.join(conditions) if conditions else '')+
                               (' ORDER BY '+order if order else ''),args)
        works = query('''SELECT t.*,p.nombre,pi.validacion AS recepcion
            FROM trabajos t JOIN personas p ON p.curp=t.curp
            LEFT JOIN integraciones i ON i.id=t.integracion_actual_id
            LEFT JOIN prestamo_items pi ON pi.id=i.prestamo_item_id''','t.id',order='t.id')
        if not works:
            return {}
        def groups(sql,column='trabajo_id',where='',order='id'):
            result = {}
            for row in query(sql,column,where,order):
                result.setdefault(row['trabajo_id'], []).append(row)
            return result
        integrations = groups('SELECT id,trabajo_id,numero,folio_id,prestamo_item_id,recibido,fisicos,referencia FROM integraciones',order='numero,id')
        counts = groups('SELECT id,trabajo_id,integracion_id,cantidad FROM conteos',where='activo=1')
        files = groups('''SELECT id,trabajo_id,integracion_id,integracion_ingreso_id,activo,
            documento_id,version_id,codigo,paginas,hash_actual,nombre_actual,nombre_origen,ruta
            FROM archivos_tiff''',where='activo=1')
        facts = groups('SELECT id,trabajo_id,integracion_id,tipo,huella,entrega_id FROM hechos_proceso')
        deliveries = groups('SELECT id,trabajo_id,numero,estado,huella_metadatos FROM entregas',where="estado NOT IN ('Preparando','Incompleta')",order='numero')
        validations = groups('SELECT id,trabajo_id,resultado,huella_metadatos FROM validaciones',where='vigente=1',order='rowid')
        sessions = groups('''SELECT s.id,s.entrega_id,s.estado,s.fin,e.trabajo_id FROM sesiones_revision s
            JOIN entregas e ON e.id=s.entrega_id''','e.trabajo_id',order='s.rowid')
        observations = groups('''SELECT o.id,o.estado,o.bloqueante,o.entrega_resuelta,e.trabajo_id FROM observaciones_revision o
            JOIN entregas e ON e.id=o.entrega_detectada''','e.trabajo_id',order='o.id')
        corrections = groups('''SELECT c.id,c.estado,a.trabajo_id FROM correcciones_tiff c
            JOIN archivos_tiff a ON a.id=c.archivo_id''','a.trabajo_id',order='c.id')
        incidents = groups('SELECT id,trabajo_id,estado FROM incidencias')
        catalogue = self.s.rows("SELECT codigo,carpeta,activo FROM catalogos WHERE tipo='documento' ORDER BY codigo")
        codes = {c['codigo'] for c in catalogue if c['activo'] and c['carpeta'] in ('PERSONALES','FEDERAL')}
        result = {}
        for w in works:
            ident = w['id']; current = w['integracion_actual_id']
            batches = integrations.get(ident, [])
            batch = next((i for i in batches if i['id'] == current), None)
            if batch is None:
                raise ValueError('Integración actual inexistente; revisa la copia antes de continuar.')
            active = [f for f in files.get(ident, []) if f['activo']]
            current_files = [f for f in active if f['integracion_id'] == current]
            blocks = [c for c in counts.get(ident, []) if c['integracion_id'] == current]
            events = [f for f in facts.get(ident, []) if f['integracion_id'] == current]
            last_reopen = max((f['id'] for f in events if f['tipo'] == 'reapertura'), default=0)
            scan_events = [f for f in events if f['tipo'] in ('escaneo_confirmado','escaneo_reabierto')]
            scan_basis = digest({'integracion': current, 'fisicos': batch['fisicos'],
                'bloques': [select(c, 'id cantidad') for c in blocks],
                'documentos': [select(f, 'id paginas') for f in current_files]})
            # Ubicaciones físicas y estados de presentación quedan fuera: una
            # compactación no cambia el expediente ni invalida su aprobación.
            inventory = dict(work=select(w, 'id curp legajo folio_id fisicos digitalizador nombre integracion_actual_id'),
                integrations=[select(i, 'id numero folio_id prestamo_item_id recibido fisicos referencia') for i in batches],
                files=[dict(select(f, 'id documento_id version_id codigo paginas hash_actual activo integracion_id integracion_ingreso_id nombre_origen'),
                            nombre=f.get('nombre_actual') or f['ruta'].replace('\\','/').rsplit('/',1)[-1]) for f in active],
                catalogue=catalogue)
            inventory_basis = digest(inventory)
            observation_rows = observations.get(ident, [])
            correction_rows = corrections.get(ident, [])
            incident_rows = incidents.get(ident, [])
            validation_basis = digest(dict(inventory=inventory,
                observations=[select(o, 'id estado bloqueante entrega_resuelta') for o in observation_rows],
                corrections=[select(c, 'id estado') for c in correction_rows],
                incidents=[select(i, 'id estado') for i in incident_rows],
                recepcion=w['recepcion'], conciliacion=w['conciliacion_pendiente']))
            ds = deliveries.get(ident, [])
            delivery = ds[-1] if ds else None
            delivery_current = bool(delivery and delivery['huella_metadatos'] == inventory_basis)
            valid = validations.get(ident, [])
            valid = valid[-1] if valid else None
            validation_current = bool(valid and valid['huella_metadatos'] == validation_basis and valid['resultado'] in ('OK','OK con advertencias'))
            pending_obs = [o for o in observation_rows if o['bloqueante'] and o['estado'] not in ('Validada','Anulada')]
            pending_corrections = [c for c in correction_rows if c['estado'] == 'Pendiente']
            pending_incidents = [i for i in incident_rows if i['estado'] == 'Abierta']
            review_sessions = [s for s in sessions.get(ident, []) if delivery and s['entrega_id'] == delivery['id']]
            review_basis = digest([validation_basis,review_sessions[-1]['id'] if review_sessions else None])
            finish = [f for f in events if f['tipo'] == 'revision_terminada' and f['id'] > last_reopen and delivery and f['entrega_id'] == delivery['id']]
            # Un cierre aprobado histórico sigue cerrado; no se inventa una
            # confirmación física retroactiva para expedientes ya aprobados.
            closed = bool(w['estado'] == STATES[-1] and delivery and delivery['estado'] == 'Aprobada')
            data = dict(closed=closed, accepted=w['recepcion'] == 'Aceptado' or w['procedencia'] == 'Legado importado',
                assigned=bool(w['digitalizador']), count_confirmed=batch['fisicos'] is not None,
                count_blocks=len(blocks), tiff=len(current_files), coding_total=len(active),
                uncoded=sum(f['codigo'] not in codes for f in active),
                scan_confirmed=bool(scan_events and scan_events[-1]['tipo'] == 'escaneo_confirmado' and scan_events[-1]['huella'] == scan_basis),
                blocking_corrections=len(pending_obs)+len(pending_corrections)+len(pending_incidents),
                correction_started=any(o['estado'] in ('En corrección','Resuelta') for o in pending_obs),
                validation_current=validation_current, delivery_current=delivery_current,
                review_started=bool(review_sessions),
                review_finished=bool(finish and finish[-1]['huella'] == review_basis))
            stage = derive(data)
            stage.update(facts=data, work=ident, integration=current, delivery=delivery['id'] if delivery else None,
                         inventory_basis=inventory_basis, validation_basis=validation_basis, scan_basis=scan_basis,review_basis=review_basis)
            stage['fingerprint'] = digest([stage, [f['id'] for f in events],
                [select(s,'id estado fin') for s in review_sessions], valid['id'] if valid else None])
            stage['_stored_state'] = w['estado']
            stage['_active'] = w['activo']
            result[ident] = stage
        return result

    def snapshot(self, work):
        found = self.snapshots([work])
        if work not in found:
            raise ValueError('Expediente inexistente.')
        return found[work]

    def project(self, ids=None, reason='Etapa derivada de la operación confirmada'):
        snapshots = self.snapshots(ids)
        with self.db:
            for ident, stage in snapshots.items():
                if not stage['_active'] or stage['_stored_state'] == stage['state']:
                    continue
                stamp = now()
                self.db.execute('UPDATE historial SET fin=? WHERE trabajo_id=? AND fin IS NULL',(stamp,ident))
                self.db.execute('INSERT INTO historial(trabajo_id,estado,inicio,motivo,operador) VALUES(?,?,?,?,?)',
                    (ident,stage['state'],stamp,reason,self.s.operador))
                self.db.execute('UPDATE trabajos SET estado=?,estado_desde=? WHERE id=?',(stage['state'],stamp,ident))
        return snapshots

    def record(self, work, kind, basis, reason, delivery=None):
        if not str(reason).strip():
            raise ValueError('Indica el motivo o evidencia de esta confirmación.')
        current = self.s.one('trabajos', work)['integracion_actual_id']
        return self.db.execute('''INSERT INTO hechos_proceso
            (trabajo_id,integracion_id,tipo,huella,entrega_id,fecha,operador,motivo)
            VALUES(?,?,?,?,?,?,?,?)''',(work,current,kind,basis,delivery,now(),self.s.operador,reason.strip())).lastrowid

    def check_fingerprint(self, work, fingerprint):
        stage = self.snapshot(work)
        if fingerprint != stage['fingerprint']:
            raise ValueError('El expediente cambió. Revisa la etapa actual y vuelve a confirmar la acción.')
        return stage

    def confirm_scan(self, work, reason, confirmed=False):
        stage = self.snapshot(work); facts = stage['facts']
        if not confirmed:
            raise ValueError('Confirma que cotejaste toda la documentación física de esta integración.')
        if facts['closed'] or not self.s.one('trabajos',work)['activo']:
            raise ValueError('El expediente está cerrado o inactivo; requiere reapertura con motivo.')
        if not all(facts[k] for k in ('accepted','assigned','count_confirmed','tiff')):
            raise ValueError('Falta recepción, asignación, conteo confirmado o TIFF de la integración actual.')
        if not facts['scan_confirmed']:
            with self.db:
                self.record(work,'escaneo_confirmado',stage['scan_basis'],reason)
        self.project([work], reason)

    def reopen(self, work, reason, confirmed=False):
        if not confirmed:
            raise ValueError('Confirma la reapertura; se conservarán todas las entregas y sus aprobaciones.')
        stage = self.snapshot(work)
        if not stage['facts']['closed']:
            raise ValueError('El expediente ya está abierto.')
        with self.db:
            self.record(work,'reapertura',stage['fingerprint'],reason)
            self.record(work,'escaneo_reabierto','',reason)
            self.s.invalidate_inventory(work,reason)
            # Reabrir es una acción expresa; invalidar metadatos por sí solo
            # no puede deshacer el cierre aprobado ni fabricar una reapertura.
            from .review import Reviews
            facts = dict(stage['facts'],closed=False,scan_confirmed=False,review_finished=False)
            Reviews(self.s).state(work,derive(facts)['state'],'No revisado',reason)
        self.project([work],reason)

    def reopen_scan(self, work, reason, confirmed=False):
        stage = self.snapshot(work)
        if not confirmed or stage['facts']['closed']:
            raise ValueError('Confirma reabrir el escaneo; un expediente aprobado exige reapertura del responsable.')
        if not stage['facts']['scan_confirmed']:
            raise ValueError('El escaneo ya está abierto o cambió su inventario.')
        with self.db:
            self.record(work,'escaneo_reabierto','',reason)
            self.record(work,'reapertura',stage['fingerprint'],reason)
            self.s.invalidate_inventory(work,reason)
        self.project([work],reason)
