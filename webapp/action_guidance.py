"""Guía de lectura: muestra requisitos existentes, sin confirmar hechos ni escribir."""
from app.operations import ROLES
from .domain import PERMISSIONS


def guidance(context, profile, action='', selected_delivery=''):
    if not context.get('workflow'):
        return {'steps': [], 'blockers': [], 'incidents': [], 'corrections': [], 'observations': []}
    stage = context['workflow']
    facts = stage['facts']
    work = context['work']
    base = '/expedientes/{}/'.format(work['id'])
    allowed = ROLES[profile]

    def link(label, target, query=''):
        permission = PERMISSIONS.get(target)
        permitted = allowed is None or permission in allowed
        if target == 'respond':
            permitted = allowed is None or bool({'corregir', 'observar'} & allowed)
        url = base + 'accion/' + target + '/' + query
        if target == 'count': url = base + 'conteo/'
        if target in ('upload', 'code'): url = base + 'codificacion/'
        if target == 'accept': url = '/folios/?folio=' + str(context['current']['folio_id'])
        return dict(label=label, url=url if permitted else '', permission=permission)

    delivery = stage.get('delivery')
    query = '?entrega=' + delivery if delivery else ''
    definitions = [
        ('accepted', 'Recepción física aceptada', 'Cotejar recepción', 'accept'),
        ('assigned', 'Digitalizador asignado', 'Asignar responsable', 'assign'),
        ('count_confirmed', 'Conteo físico confirmado', 'Abrir conteo', 'count'),
        ('tiff', 'TIFF de esta integración incorporados', 'Importar TIFF', 'upload'),
        ('scan_confirmed', 'Escaneo completo confirmado', 'Confirmar escaneo', 'confirm_scan'),
        ('coded', 'Documentos codificados', 'Revisar codificación', 'code'),
        ('resolved', 'Sin incidencias ni correcciones bloqueantes', 'Atender pendientes', 'resolve'),
        ('delivery_current', 'Entrega del inventario actual preparada', 'Organizar / entregar', 'deliver'),
        ('review_started', 'Revisión de la entrega iniciada', 'Iniciar revisión', 'begin_review'),
        ('review_finished', 'Revisión documental terminada', 'Terminar revisión', 'finish_review'),
        ('closed', 'Entrega aprobada', 'Aprobar entrega', 'approve'),
    ]
    completed = dict(facts, coded=bool(facts['coding_total'] and not facts['uncoded']), resolved=not facts['blocking_corrections'])
    steps = []
    for key, label, caption, target in definitions:
        item = dict(key=key, title=label, done=bool(completed.get(key)))
        item.update(link(caption, target, query if target in ('begin_review', 'finish_review', 'approve') else ''))
        if target == 'resolve': item.update(url=base + '#pendientes', permission='')
        steps.append(item)
    by_key = {s['key']: s for s in steps}
    requirements = {
        'confirm_scan': ('accepted', 'assigned', 'count_confirmed', 'tiff'),
        'deliver': ('accepted', 'assigned', 'count_confirmed', 'tiff', 'scan_confirmed', 'coded'),
        'begin_review': ('scan_confirmed', 'delivery_current'),
        'finish_review': ('scan_confirmed', 'delivery_current', 'review_started', 'resolved'),
        'approve': ('scan_confirmed', 'delivery_current', 'review_started', 'resolved', 'review_finished'),
    }
    blockers = [by_key[k] for k in requirements.get(action, ()) if not by_key[k]['done']]
    if action in ('begin_review', 'finish_review', 'approve'):
        if selected_delivery and selected_delivery != delivery:
            blockers.append(dict(title='La entrega elegida es histórica. Revisa la entrega vigente.',
                                 label='Volver a entregas', url=base + '#entregas'))
        if action == 'approve' and not facts['validation_current']:
            item = dict(title='La validación debe estar vigente antes de aprobar.')
            item.update(link('Validar expediente', 'validate'))
            blockers.append(item)
    if facts['closed'] and action in ('confirm_scan', 'resolve_incident', 'begin_review', 'finish_review', 'approve'):
        item = dict(title='El expediente está aprobado. Para corregirlo se requiere reapertura expresa.')
        item.update(link('Reabrir con motivo', 'reopen'))
        blockers = [item]
    if not work['activo']:
        blockers = [dict(title='Este expediente está inactivo. Solicita revisión al responsable.', url='')]

    def pending(rows, predicate, target, field):
        result = []
        for row in rows:
            if predicate(row):
                item = dict(row)
                item['action'] = link('Atender', target, '?{}={}'.format(field, row['id']))
                result.append(item)
        return result
    return dict(steps=steps, blockers=blockers,
        incidents=pending(context.get('incidents', []), lambda r: r['estado'] == 'Abierta', 'resolve_incident', 'incidencia'),
        corrections=pending(context.get('corrections', []), lambda r: r['estado'] == 'Pendiente', 'replace', 'correccion'),
        observations=pending(context.get('observations', []), lambda r: r['estado'] not in ('Validada', 'Anulada'), 'respond', 'observacion'))
