"""Proyección SQL de los filtros de Expedientes, sin abrir imágenes ni escribir."""
import csv
import datetime as dt
import io
import json
from .work_table import build as work_table
from app.directory import normalized
from . import stage_reports

# Identificadores cerrados: nunca se admiten nombres SQL desde el formulario.
COLUMNS = (
    ('id','ID'),('folio','Folio'),('fecha_folio','Fecha_folio'),
    ('digitalizador','Digitalizador'),('sistema','Sistema'),('nombre','Nombre'),
    ('curp','Curp'),('legajo','legajo'),('fecha_fisicos','Fecha_fisicos'),
    ('cantidad_fisicos','cantidad_fisicos'),('fecha_digitales','Fecha_digitales'),
    ('cantidad_digitales','cantidad_digitales'),('fecha_codificado','Fecha codificado'),
    ('cantidad_paginas','cantidad paginas'),('estado','Estado'),('prioridad','Prioridad'),
    ('integracion','Integracion'),('conteos_pendientes','Conteos_pendientes'),
    ('tiff_codificados','TIFF_codificados'),('tiff_pendientes','TIFF_sin_codificar'),
    ('ultima_importacion','Ultima_importacion'),('folios_asociados','Folios_asociados'),
    ('expediente_id','ID_expediente'),('digitales_declarados','No_digitales_legado'),
)
COLUMNS += stage_reports.EXTRA_COLUMNS
DEFAULTS = tuple(k for k,_ in COLUMNS[:14])
LABELS = dict(COLUMNS)
DATE_FIELDS = ('fecha_folio','fecha_fisicos','fecha_digitales','fecha_codificado','ultima_importacion')+stage_reports.EXTRA_DATES
ORDERS = (('nombre','Nombre'),('folio_integracion','Folio'),('digitalizador','Digitalizador'),
          ('estado','Estado'),('recibido_integracion','Recepción'),('total_tiff','TIFF activos'),
          ('total_paginas','Páginas'),('uncoded','TIFF pendientes'))


def selection(params):
    if params.get('columnas') != '1' and 'col' not in params:
        return DEFAULTS
    values = tuple(params.getlist('col'))
    if not values: raise ValueError('Selecciona al menos una columna.')
    if len(values)>len(COLUMNS) or len(set(values))!=len(values) or any(k not in LABELS for k in values):
        raise ValueError('La selección de columnas no es válida.')
    return values


def configuration(params):
    result={k:params.get(k,'').strip()[:200] for k in ('sistema','legajo','desde','hasta')}
    if result['legajo']:
        if not result['legajo'].isascii() or not result['legajo'].isdigit() or not 1<=int(result['legajo'])<=2147483647:
            raise ValueError('Legajo debe ser un entero positivo.')
        result['legajo']=str(int(result['legajo']))
    for key in ('desde','hasta'):
        if result[key]:
            try:
                if dt.date.fromisoformat(result[key]).isoformat()!=result[key]:raise ValueError()
            except ValueError:raise ValueError('Usa una fecha válida con formato AAAA-MM-DD.')
    if result['desde'] and result['hasta'] and result['desde']>result['hasta']:
        raise ValueError('La fecha inicial no puede ser posterior a la final.')
    result['fecha_campo']=params.get('fecha_campo','fecha_folio')
    if result['fecha_campo'] not in DATE_FIELDS:raise ValueError('El campo de fecha no es válido.')
    result['orden']=params.get('orden','nombre')
    if result['orden'] not in dict(ORDERS):raise ValueError('El orden no es válido.')
    result['desc']=params.get('desc')=='1'
    return result


def day(value):
    """Fecha registrada, sin usar hoy ni convertir marcas técnicas en hitos."""
    if not value:return ''
    try:return dt.date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:return ''


def csv_cell(value):
    if value is None:return ''
    if isinstance(value,str) and value.lstrip(' \t\r\n\v\f\ufeff').startswith(('=','+','-','@')):
        return "'"+value
    return value


def csv_text(rows, columns):
    if not columns or len(set(columns))!=len(columns) or any(k not in LABELS for k in columns):
        raise ValueError('La selección de columnas no es válida.')
    out=io.StringIO(newline='');writer=csv.writer(out,delimiter=';',lineterminator='\r\n')
    writer.writerow([LABELS[k] for k in columns])
    for row in rows:writer.writerow([csv_cell(row.get(k)) for k in columns])
    return '\ufeff'+out.getvalue()


def build(store, filters, config):
    # Mismo ámbito y orden que Expedientes; no se aplica su paginación de 40 filas.
    works,_=work_table(store,filters,config['orden'],config['desc'])
    extras={};files={};coding_dates={};count_dates={};scan_dates={}
    ids=[w['id'] for w in works]
    for offset in range(0,len(ids),400):
        args=tuple(ids[offset:offset+400]);marks=','.join('?' for _ in args)
        for r in store.rows('''SELECT t.id,f.numero,f.fecha_recepcion,
            COALESCE(NULLIF(d.nombre,''),pi.sistema_declarado,'') AS sistema
            FROM trabajos t JOIN integraciones i ON i.id=t.integracion_actual_id
            JOIN folios f ON f.id=i.folio_id LEFT JOIN prestamo_items pi ON pi.id=i.prestamo_item_id
            LEFT JOIN directorio d ON d.id=pi.sistema_id AND d.tipo='sistema'
            WHERE t.id IN ('''+marks+')',args):extras[r['id']]=r
        for r in store.rows('''SELECT id,trabajo_id,codigo,importado FROM archivos_tiff
            WHERE activo=1 AND trabajo_id IN ('''+marks+')',args):files.setdefault(r['trabajo_id'],[]).append(r)
        for r in store.rows('''SELECT t.id AS trabajo_id,a.fecha,a.despues FROM auditoria a
            JOIN trabajos t ON CAST(t.id AS TEXT)=a.registro
            WHERE a.entidad='trabajos' AND a.accion='confirmar conteo' AND t.id IN ('''+marks+') ORDER BY a.id',args):
            try:after=json.loads(r['despues'])
            except (ValueError,TypeError):continue
            if isinstance(after,dict):count_dates[(r['trabajo_id'],after.get('integracion_actual_id'))]=day(r['fecha'])
        for r in store.rows('''SELECT a.registro,a.fecha,a.despues FROM auditoria a
            JOIN archivos_tiff f ON CAST(f.id AS TEXT)=a.registro
            WHERE a.entidad='archivos_tiff' AND a.accion='renombrar' AND f.activo=1
            AND f.trabajo_id IN ('''+marks+') ORDER BY a.id',args):
            try:after=json.loads(r['despues'])
            except (ValueError,TypeError):continue
            if isinstance(after,dict) and after.get('codigo'):
                coding_dates[(int(r['registro']),after['codigo'])]=day(r['fecha'])
        for r in store.rows('''SELECT h.trabajo_id,h.fecha FROM hechos_proceso h
            JOIN trabajos t ON t.id=h.trabajo_id AND t.integracion_actual_id=h.integracion_id
            WHERE h.tipo='escaneo_confirmado' AND t.id IN ('''+marks+') ORDER BY h.id',args):
            scan_dates[r['trabajo_id']]=day(r['fecha'])
    stage_data=stage_reports.build(store,works)
    rows=[];missing=0
    for w in works:
        ident=w['id'];e=extras[ident];active=files.get(ident,[])
        if config['sistema'] and normalized(config['sistema']) not in normalized(e['sistema']):continue
        if config['legajo'] and w['legajo']!=int(config['legajo']):continue
        # Cifras del inventario activo del ciclo principal; no sumar snapshots de entregas.
        dates=[coding_dates.get((f['id'],f['codigo'])) for f in active]
        complete=bool(active) and w['workflow']['facts']['uncoded']==0
        row=dict(id=ident,folio=e['numero'],fecha_folio=day(e['fecha_recepcion']),
            digitalizador=w['digitalizador'],sistema=e['sistema'],nombre=w['nombre'],curp=w['curp'],legajo=w['legajo'],
            cantidad_fisicos=None if w['unconfirmed'] else w['hojas_confirmadas'],
            fecha_fisicos=count_dates.get((ident,w['integracion_actual_id']),'') if not w['unconfirmed'] else '',
            fecha_digitales=scan_dates.get(ident,'') if w['workflow']['facts']['scan_confirmed'] else '',
            cantidad_digitales=w['total_tiff'],cantidad_paginas=w['total_paginas'],
            fecha_codificado=max(dates) if complete and all(dates) else '',estado=w['estado'],prioridad=w['prioridad'],
            integracion=w['integracion'],conteos_pendientes=w['unconfirmed'],
            tiff_codificados=len(active)-w['workflow']['facts']['uncoded'],tiff_pendientes=w['workflow']['facts']['uncoded'],
            ultima_importacion=max((day(f['importado']) for f in active),default=''),folios_asociados=w['folios_asociados'],
            expediente_id=w['expediente_id'],digitales_declarados=w['digitales_declarados'])
        row.update(stage_data[ident])
        value=day(row[config['fecha_campo']])
        if config['desde'] or config['hasta']:
            if not value:missing+=1;continue
            if (config['desde'] and value<config['desde']) or (config['hasta'] and value>config['hasta']):continue
        rows.append(row)
    return dict(rows=rows,total=len(rows),missing_dates=missing)
