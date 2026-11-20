"""Derivación pura de etapa y siguiente acción a partir de hechos comprobados.

No abre TIFF, no escribe historial ni inventa fechas. El adaptador de hechos y
las acciones confirmadas deben usar esta misma matriz en todas las vistas.
"""
from .core import STATES

COLUMNS = ('Recibidos / Por asignar', 'En digitalización', 'En revisión',
           'Correcciones', 'Por aprobar', 'Cerrados')


def derive(facts):
    """Las confirmaciones físicas/revisión no se infieren de tener TIFF/códigos."""
    def result(index, action, explanation, column=None):
        if column is None:
            column = 0 if index == 0 else 1 if index < 7 else 2 if index == 7 else 3 if index < 10 else 4 if index == 10 else 5
        return dict(state=STATES[index], action=action, explanation=explanation,
                    column=column, column_name=COLUMNS[column])
    if facts.get('closed'):
        return result(11, 'consult', 'Cierre registrado. Una nueva modificación requiere reapertura con motivo.')
    if not facts.get('accepted'):
        return result(0, 'accept', 'Falta confirmar la recepción física del expediente.')
    if not facts.get('assigned'):
        return result(0, 'assign', 'Asigna un digitalizador para continuar este ciclo.')
    if not facts.get('count_confirmed'):
        return result(1 if facts.get('count_blocks', 0) else 0, 'count',
                      'Captura o corrige los bloques y confirma el total físico de esta integración.')
    if facts.get('blocking_corrections', 0):
        return result(9 if facts.get('correction_started') else 8, 'resolve',
                      'Resuelve y valida las observaciones o incidencias pendientes; el sistema no las cierra por importar documentos.')
    count = facts.get('tiff', 0)
    if not count:
        return result(2, 'upload', 'Conteo confirmado. Falta incorporar la documentación digital.')
    if not facts.get('scan_confirmed'):
        return result(3, 'confirm_scan', 'Tener TIFF no acredita haber terminado: coteja la documentación física y confirma el escaneo completo.')
    uncoded = facts.get('uncoded', count)
    if uncoded:
        return result(4 if uncoded == facts.get('coding_total', count) else 5, 'code', 'Completa los nombres y códigos válidos del inventario activo.')
    if not facts.get('delivery_current'):
        if not facts.get('validation_current'):
            return result(6, 'validate', 'Valida el inventario actualizado antes de organizar la entrega completa.')
        return result(6, 'deliver', 'Organiza la entrega completa actualizada; se conservan las entregas anteriores.')
    if not facts.get('review_started'):
        return result(6, 'begin_review', 'La entrega está preparada. Inicia su revisión documental; todavía no está aprobada.')
    if not facts.get('review_finished') or not facts.get('validation_current'):
        return result(7, 'finish_review', 'Coteja la entrega exacta, registra observaciones si procede y confirma la revisión terminada.')
    return result(10, 'approve', 'Revisión terminada y validación vigente. Falta la aprobación expresa del responsable.')
