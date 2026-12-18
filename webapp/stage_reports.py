"""Columnas de etapas: historia registrada y cantidades de metadatos, sin mutar."""
import datetime as dt
from app.core import STATES

STAGES=('recibido','conteo_en_curso','conteo_completado','escaneo_en_curso',
        'expediente_escaneado','codificacion_en_curso','expediente_codificado',
        'revision_en_curso','correcciones_solicitadas','correcciones_en_curso',
        'listo_para_aprobacion','expediente_cerrado')
HISTORY_FIELDS=(('primera_entrada','Primera entrada'),('ultima_entrada','Última entrada'),
    ('ultima_salida','Última salida'),('entradas','Entradas registradas'),
    ('horas_cerradas','Horas en intervalos cerrados'),('intervalos_cronometrados','Intervalos con duración válida'))
METRICS=(('etapa_registrada','Etapa_registrada'),('grupo_etapa','Grupo_etapa_actual'),
    ('inicio_etapa_actual','Inicio_etapa_actual'),('fecha_recepcion_actual','Fecha_recepcion_actual'),
    ('integraciones_total','Integraciones_total'),('integraciones_adicionales','Integraciones_adicionales'),
    ('bloques_activos','Bloques_conteo_activos'),('hojas_confirmadas_parciales','Hojas_confirmadas_parciales'),
    ('hojas_integracion_actual','Hojas_integracion_actual'),('tiff_integracion_actual','TIFF_integracion_actual'),
    ('paginas_integracion_actual','Paginas_integracion_actual'),('paginas_codificadas','Paginas_codificadas'),
    ('paginas_pendientes','Paginas_sin_codigo_vigente'),('conteo_confirmado_actual','Conteo_confirmado_actual'),
    ('escaneo_confirmado_vigente','Escaneo_confirmado_vigente'),('revision_iniciada_actual','Revision_iniciada_actual'),
    ('revision_terminada_vigente','Revision_terminada_vigente'),('validacion_vigente','Validacion_vigente'),
    ('cierre_vigente','Cierre_vigente'),('incidencias_abiertas','Incidencias_abiertas'),
    ('observaciones_pendientes','Observaciones_pendientes'),('observaciones_bloqueantes','Observaciones_bloqueantes_pendientes'),
    ('reescaneos_pendientes','Reescaneos_pendientes'),('entregas_registradas','Entregas_registradas'),
    ('entregas_aprobadas','Entregas_aprobadas'),('ultima_entrega_numero','Ultima_entrega_numero'),
    ('ultima_entrega_estado','Ultima_entrega_estado'),('ultima_entrega_fecha','Ultima_entrega_fecha'),
    ('ultima_entrega_archivos','Ultima_entrega_archivos'),('ultima_entrega_paginas','Ultima_entrega_paginas'),
    ('ultima_revision_inicio','Ultima_revision_inicio'),('ultima_revision_fin','Ultima_revision_fin'),
    ('ultima_revision_estado','Ultima_revision_estado'),('ultima_validacion_fecha','Ultima_validacion_fecha'),
    ('ultima_validacion_resultado','Ultima_validacion_resultado'))
EXTRA_COLUMNS=METRICS+tuple(('etapa_'+key+'_'+field,state+' · '+label)
    for key,state in zip(STAGES,STATES) for field,label in HISTORY_FIELDS)
EXTRA_DATES=('inicio_etapa_actual','fecha_recepcion_actual','ultima_entrega_fecha',
    'ultima_revision_inicio','ultima_revision_fin','ultima_validacion_fecha')+tuple(
    'etapa_'+key+'_'+field for key in STAGES for field in ('primera_entrada','ultima_entrada','ultima_salida'))


def timestamp(value):
    if not value:return None
    try:return dt.datetime.fromisoformat(str(value))
    except (ValueError,TypeError):return None


def history_columns(rows,current_state,stored_state):
    # Altas técnicas de importación no acreditan paso por etapas físicas.
    rows=[r for r in rows if 'alta técnica' not in str(r.get('motivo','')).casefold()
          and 'migración técnica' not in str(r.get('motivo','')).casefold()]
    result={}
    for key,state in zip(STAGES,STATES):
        events=[r for r in rows if r['estado']==state]
        starts=[r['inicio'] for r in events if timestamp(r['inicio'])]
        ends=[r['fin'] for r in events if timestamp(r['fin'])]
        hours=[]
        for r in events:
            start,end=timestamp(r['inicio']),timestamp(r['fin'])
            if start is None or end is None:continue
            try:seconds=(end-start).total_seconds()
            except TypeError:continue  # No mezclar zona conocida con fecha sin zona.
            if seconds>=0:hours.append(seconds/3600)
        values=(starts[0] if starts else '',starts[-1] if starts else '',ends[-1] if ends else '',
                len(events),round(sum(hours),4) if hours else None,len(hours))
        result.update(('etapa_'+key+'_'+field,value) for (field,_),value in zip(HISTORY_FIELDS,values))
    opened=[r for r in rows if r['estado']==current_state and r['fin'] is None and timestamp(r['inicio'])]
    result['inicio_etapa_actual']=opened[-1]['inicio'] if opened and current_state==stored_state else ''
    return result


def build(store,works):
    ids=[w['id'] for w in works];history={};aggregates={};extras={};deliveries={};reviews={};validations={}
    for offset in range(0,len(ids),400):
        args=tuple(ids[offset:offset+400]);marks=','.join('?' for _ in args)
        def query(sql):return store.rows(sql.replace('{ids}',marks),args)
        for r in query('SELECT trabajo_id,estado,inicio,fin,motivo FROM historial WHERE trabajo_id IN ({ids}) ORDER BY id'):
            history.setdefault(r['trabajo_id'],[]).append(r)
        for r in query('''SELECT trabajo_id,COUNT(*) AS integraciones_total,
            SUM(CASE WHEN numero>0 THEN 1 ELSE 0 END) AS integraciones_adicionales,
            SUM(COALESCE(fisicos,0)) AS hojas_confirmadas_parciales FROM integraciones
            WHERE trabajo_id IN ({ids}) GROUP BY trabajo_id'''):aggregates[r.pop('trabajo_id')]=r
        for r in query('''SELECT t.id,i.fisicos,i.recibido,t.estado AS etapa_registrada
            FROM trabajos t JOIN integraciones i ON i.id=t.integracion_actual_id WHERE t.id IN ({ids})'''):extras[r.pop('id')]=r
        for sql in (
            '''SELECT trabajo_id,COUNT(*) AS bloques_activos FROM conteos WHERE activo=1 AND trabajo_id IN ({ids}) GROUP BY trabajo_id''',
            '''SELECT a.trabajo_id,
                SUM(CASE WHEN a.integracion_id=t.integracion_actual_id THEN 1 ELSE 0 END) AS tiff_integracion_actual,
                SUM(CASE WHEN a.integracion_id=t.integracion_actual_id THEN a.paginas ELSE 0 END) AS paginas_integracion_actual,
                SUM(CASE WHEN c.id IS NOT NULL THEN a.paginas ELSE 0 END) AS paginas_codificadas,
                SUM(CASE WHEN c.id IS NULL THEN a.paginas ELSE 0 END) AS paginas_pendientes
                FROM archivos_tiff a JOIN trabajos t ON t.id=a.trabajo_id
                LEFT JOIN catalogos c ON c.tipo='documento' AND c.codigo=a.codigo AND c.activo=1 AND c.carpeta IN ('PERSONALES','FEDERAL')
                WHERE a.activo=1 AND a.trabajo_id IN ({ids}) GROUP BY a.trabajo_id''',
            '''SELECT trabajo_id,COUNT(*) AS incidencias_abiertas FROM incidencias WHERE estado='Abierta' AND trabajo_id IN ({ids}) GROUP BY trabajo_id''',
            '''SELECT e.trabajo_id,COUNT(*) AS observaciones_pendientes,SUM(o.bloqueante) AS observaciones_bloqueantes
                FROM observaciones_revision o JOIN entregas e ON e.id=o.entrega_detectada
                WHERE o.estado NOT IN ('Validada','Anulada') AND e.trabajo_id IN ({ids}) GROUP BY e.trabajo_id''',
            '''SELECT a.trabajo_id,COUNT(*) AS reescaneos_pendientes FROM correcciones_tiff c JOIN archivos_tiff a ON a.id=c.archivo_id
                WHERE c.estado='Pendiente' AND a.trabajo_id IN ({ids}) GROUP BY a.trabajo_id''',
            '''SELECT trabajo_id,COUNT(*) AS entregas_registradas,SUM(CASE WHEN estado='Aprobada' THEN 1 ELSE 0 END) AS entregas_aprobadas
                FROM entregas WHERE estado NOT IN ('Preparando','Incompleta') AND trabajo_id IN ({ids}) GROUP BY trabajo_id'''):
            for r in query(sql):aggregates.setdefault(r.pop('trabajo_id'),{}).update(r)
        for r in query('''SELECT e.trabajo_id,e.numero,e.estado,e.creado,COUNT(i.id) AS archivos,COALESCE(SUM(i.paginas),0) AS paginas
            FROM entregas e LEFT JOIN entrega_items i ON i.entrega_id=e.id
            WHERE e.estado NOT IN ('Preparando','Incompleta') AND e.trabajo_id IN ({ids}) GROUP BY e.id ORDER BY e.numero'''):
            deliveries[r['trabajo_id']]=r
        for r in query('''SELECT e.trabajo_id,s.inicio,s.fin,s.estado FROM sesiones_revision s JOIN entregas e ON e.id=s.entrega_id
            WHERE e.trabajo_id IN ({ids}) ORDER BY s.rowid'''):reviews[r['trabajo_id']]=r
        for r in query('SELECT trabajo_id,fecha,resultado FROM validaciones WHERE trabajo_id IN ({ids}) ORDER BY rowid'):
            validations[r['trabajo_id']]=r
    result={}
    zero_fields=('bloques_activos','tiff_integracion_actual','paginas_integracion_actual','paginas_codificadas','paginas_pendientes',
        'incidencias_abiertas','observaciones_pendientes','observaciones_bloqueantes','reescaneos_pendientes','entregas_registradas','entregas_aprobadas')
    for w in works:
        ident=w['id'];facts=w['workflow']['facts'];e=extras[ident]
        r={k:0 for k in zero_fields};r.update(aggregates.get(ident,{}));r.update(
            etapa_registrada=e['etapa_registrada'],grupo_etapa=w['workflow']['column_name'],
            fecha_recepcion_actual=e['recibido'] or '',hojas_integracion_actual=e['fisicos'],
            conteo_confirmado_actual='Sí' if facts['count_confirmed'] else 'No',
            escaneo_confirmado_vigente='Sí' if facts['scan_confirmed'] else 'No',
            revision_iniciada_actual='Sí' if facts['review_started'] else 'No',
            revision_terminada_vigente='Sí' if facts['review_finished'] else 'No',
            validacion_vigente='Sí' if facts['validation_current'] else 'No',cierre_vigente='Sí' if facts['closed'] else 'No')
        r.update(history_columns(history.get(ident,[]),w['estado'],e['etapa_registrada']))
        d=deliveries.get(ident);s=reviews.get(ident);v=validations.get(ident)
        r.update(ultima_entrega_numero=d['numero'] if d else None,ultima_entrega_estado=d['estado'] if d else '',
            ultima_entrega_fecha=d['creado'] if d else '',ultima_entrega_archivos=d['archivos'] if d else None,
            ultima_entrega_paginas=d['paginas'] if d else None,ultima_revision_inicio=s['inicio'] if s else '',
            ultima_revision_fin=(s['fin'] or '') if s else '',ultima_revision_estado=s['estado'] if s else '',
            ultima_validacion_fecha=v['fecha'] if v else '',ultima_validacion_resultado=v['resultado'] if v else '')
        result[ident]=r
    return result
