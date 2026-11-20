"""Análisis y compactación expresos, con planes privados y reanudación."""
import json
import uuid
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST
from app.compaction import Compaction
from app.content_store import atomic_json
from .views import call
from .reconciliation import allowed, body, private_file, read_token


def job(store, ident):
    private_file(ident)  # Validación estricta del identificador, sin leer el archivo.
    rows = store.rows("SELECT * FROM operaciones_almacen WHERE id=? AND tipo='compactacion'", (ident,))
    if not rows:
        raise ValueError('Compactación inexistente.')
    return rows[0]


def status(store, ident):
    row = job(store, ident)
    result = json.loads(row['resultado'])
    return dict(operation=ident, state=row['estado'], created=row['creado'],
                removed_bytes=result.get('managed_removed_bytes'), backup_bytes=result.get('backup_bytes'), temporary_bytes=result.get('temporary_removed_bytes', 0),
                retained=len(result.get('retained_links', [])) + len(result.get('retained_protected', [])),
                message=result.get('note', 'Operación pendiente: conserva su preparación y reanuda las comprobaciones.'))


@login_required
@require_GET
def index(request):
    if not allowed(request):
        return HttpResponseForbidden('Se requiere administración para gestionar el almacenamiento.')
    def read(store):
        return dict(jobs=[status(store, r['id']) for r in store.rows("SELECT id FROM operaciones_almacen WHERE tipo='compactacion' ORDER BY creado DESC LIMIT 100")])
    return render(request, 'storage.html', dict(data=call(request, read), active='maintenance'))


@login_required
@require_POST
def analyze(request):
    if not allowed(request):
        return JsonResponse({'error': 'Sin permiso de administración.'}, status=403)
    try:
        analysis = call(request, lambda s: Compaction(s).plan())
        ident = uuid.uuid4().hex
        path = private_file(ident)
        path.parent.mkdir(exist_ok=True)
        atomic_json(path, dict(user=request.user.pk, kind='compactacion', plan=analysis))
        token = signing.dumps([request.user.pk, 0, ident], salt='compactacion-plan')
        return JsonResponse(dict(token=token, totals=analysis['totals'], notice=analysis['notice'],
                                 download='/administracion/almacenamiento/plan/?token=' + token))
    except (ValueError, OSError) as error:
        return JsonResponse({'error': str(error)}, status=409)


def read_plan(request, token):
    ident = read_token(request, 0, token, 'compactacion-plan')
    record = json.loads(private_file(ident).read_text(encoding='utf8'))
    if record.get('kind') != 'compactacion' or record['user'] != request.user.pk:
        raise signing.BadSignature()
    return ident, record['plan']


@login_required
@require_GET
def plan_report(request):
    if not allowed(request):
        return HttpResponseForbidden('Informe privado: requiere administración.')
    try:
        ident, plan = read_plan(request, request.GET.get('token', ''))
        response = HttpResponse(json.dumps(plan, ensure_ascii=False, indent=2), content_type='application/json; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="plan-almacenamiento-' + ident + '.json"'
        return response
    except signing.BadSignature:
        return HttpResponseForbidden('Plan vencido o ajeno.')
    except (ValueError, OSError, TypeError):
        return HttpResponse('Plan no disponible.', status=404)


@login_required
@require_POST
def apply(request):
    if not allowed(request):
        return JsonResponse({'error': 'Sin permiso de administración.'}, status=403)
    ident = None
    try:
        values = body(request)
        ident, plan = read_plan(request, values.get('token', ''))
        reason = str(values.get('reason', '')).strip()
        if values.get('confirmed') is not True or not reason or len(reason) > 2000:
            raise ValueError('Revisa el análisis, indica el motivo y confirma la compactación con respaldo.')
        def execute(store):
            result = Compaction(store).start(plan, reason, store.workspace.backups / ('cmp-' + ident[:12]), operation_id=ident)
            if result.get('unchanged'):
                return dict(operation=None, state='Sin cambios', message=result['message'])
            return status(store, ident)
        return JsonResponse(call(request, execute, 'compactacion:' + ident, recovery=True))
    except signing.BadSignature:
        return JsonResponse({'error': 'Plan vencido o ajeno.'}, status=403)
    except (ValueError, OSError, TypeError) as error:
        return JsonResponse({'error': str(error), 'operation': ident}, status=409)


@login_required
@require_POST
def resume(request, ident):
    if not allowed(request):
        return JsonResponse({'error': 'Sin permiso de administración.'}, status=403)
    try:
        values = body(request)
        if values.get('confirmed') is not True:
            raise ValueError('Confirma la operación pendiente que vas a reanudar.')
        def execute(store):
            job(store, ident)
            service = Compaction(store)
            if values.get('new_backup') is True:
                service.retry_backup(ident, store.workspace.backups / ('cmp-r-' + uuid.uuid4().hex[:12]))
            else:
                service.resume(ident)
            return status(store, ident)
        return JsonResponse(call(request, execute, 'reanudar-compactacion:' + uuid.uuid4().hex, recovery=True))
    except (ValueError, OSError, TypeError) as error:
        return JsonResponse({'error': str(error), 'operation': ident}, status=409)


@login_required
@require_GET
def report(request, ident):
    if not allowed(request):
        return HttpResponseForbidden('Informe privado: requiere administración.')
    try:
        row = call(request, lambda s: job(s, ident))
        for key in ('plan', 'resultado'):
            row[key] = json.loads(row[key])
        response = HttpResponse(json.dumps(row, ensure_ascii=False, indent=2), content_type='application/json; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="almacenamiento-' + ident + '.json"'
        return response
    except ValueError:
        return HttpResponse('Operación inexistente.', status=404)
