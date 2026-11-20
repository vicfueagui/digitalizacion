"""Planes privados por cuenta; el navegador elige IDs, nunca rutas físicas."""
import json
import re
import uuid
from pathlib import Path
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST
from app.content_store import atomic_json, plain_path
from app.coding import digest, page_info
from app.import_policy import validate_name
from app.integrations import Integrations
from app.reconciliation import Reconciliation
from .views import call, authorize
from .desk_import import clear_staged


def allowed(request):
    return authorize(request, 'backup')


def private_file(ident):
    if not isinstance(ident, str) or not re.fullmatch('[a-f0-9]{32}', ident):
        raise ValueError('Identificador privado inválido.')
    path = settings.WORKSPACE / '.web' / 'reconciliation' / (ident + '.json')
    plain_path(path)
    return path


def read_token(request, work, token, salt):
    value = signing.loads(token, salt=salt, max_age=7200)
    if not isinstance(value, list) or len(value) != 3 or value[:2] != [request.user.pk, work] or not re.fullmatch('[a-f0-9]{32}', value[2]):
        raise signing.BadSignature()
    return value[2]


def upload_record(request, work, token):
    if not token:
        return None, []
    ident = read_token(request, work, token, 'reconciliation-upload')
    folder = settings.WORKSPACE / '.web' / 'incoming' / ident
    plain_path(folder)
    record = json.loads((folder / 'reconciliation.json').read_text(encoding='utf8'))
    if record['user'] != request.user.pk or record['work'] != work or record['state'] != 'prepared':
        raise ValueError('El lote ya se cerró o pertenece a otra cuenta.')
    sources = [dict(name=e['name'], route=(folder / e['relative']).relative_to(settings.WORKSPACE).as_posix(),
                    sha256=e['sha'], bytes=e['bytes']) for e in record['entries']]
    return ident, sources


def public_plan(plan):
    entries = []
    for entry in plan['entries']:
        entries.append(dict(action=entry['action'], id=entry['id'], name=entry['name'], code=entry['code'],
            before_version=entry['before_version'], version=entry['version'], before_pages=entry['before_pages'],
            pages=entry['source']['pages'], active=entry['active']))
    return dict(work=plan['work'], integration=plan['integration'], entries=entries, pending=plan['pending'],
                ready=plan['ready'], before=plan['before'], after=plan['after'], notice=plan['notice'])


def body(request):
    value = json.loads(request.body)
    if not isinstance(value, dict):
        raise ValueError('Se requiere un formulario válido.')
    return value


def job(store, ident, work=None):
    if not isinstance(ident, str) or not re.fullmatch('[a-f0-9]{32}', ident):
        raise ValueError('Operación inválida.')
    rows = store.rows("SELECT * FROM operaciones_almacen WHERE id=? AND tipo='conciliacion'", (ident,))
    if not rows:
        raise ValueError('Conciliación inexistente.')
    row = rows[0]
    record = json.loads(row['plan'])
    if work is not None and record['analysis']['work'] != work:
        raise ValueError('La operación pertenece a otro expediente.')
    return row, record


def status(store, ident, work):
    row, record = job(store, ident, work)
    result = json.loads(row['resultado'])
    return dict(operation=ident, state=row['estado'], work=work, integration=record['analysis']['integration'],
                message=result.get('message', 'Operación pendiente: conserva esta página y reanuda su comprobación.'),
                after=result.get('after'), backup_verified=bool(result.get('backup')))


def close_upload(ident, operation):
    if not ident:
        return
    folder = settings.WORKSPACE / '.web' / 'incoming' / ident
    plain_path(folder)
    path = folder / 'reconciliation.json'
    record = json.loads(path.read_text(encoding='utf8'))
    # Se llama solo tras Completada; preparaciones abiertas/interrumpidas se conservan.
    record.update(state='completed', operation=operation)
    atomic_json(path, record)
    clear_staged(folder, record['entries'])


@login_required
@require_GET
def index(request):
    if not allowed(request):
        return HttpResponseForbidden('La conciliación requiere el perfil de administración.')
    def read(store):
        jobs = []
        for row in store.rows("SELECT id,estado,plan,creado FROM operaciones_almacen WHERE tipo='conciliacion' ORDER BY creado DESC LIMIT 100"):
            plan = json.loads(row['plan'])['analysis']
            jobs.append(dict(id=row['id'], state=row['estado'], created=row['creado'], work=plan['work'], integration=plan['integration']))
        return dict(jobs=jobs)
    return render(request, 'reconciliation_index.html', dict(call(request, read), active='maintenance'))


@login_required
@require_GET
def station(request, work):
    if not allowed(request):
        return HttpResponseForbidden('La conciliación requiere el perfil de administración.')
    try:
        integration = int(request.GET['integracion']) if request.GET.get('integracion') else None
        def read(store):
            data = Reconciliation(store).options(work, integration)
            data['integrations'] = Integrations(store).list(work)
            data['context'] = Integrations(store).context(work)
            data['jobs'] = []
            for row in store.rows("SELECT id,plan FROM operaciones_almacen WHERE tipo='conciliacion' ORDER BY creado DESC"):
                if json.loads(row['plan'])['analysis']['work'] == work:
                    data['jobs'].append(status(store, row['id'], work))
            return data
        data = call(request, read)
        return render(request, 'reconciliation.html', dict(data=data, active='works'))
    except (ValueError, TypeError) as error:
        return HttpResponse(str(error), status=400)


@login_required
@require_POST
def upload(request, work):
    if not allowed(request):
        return JsonResponse({'error': 'Sin permiso de administración.'}, status=403)
    try:
        files = request.FILES.getlist('files')
        if not files or len(files) > 100 or sum(f.size for f in files) > 200 * 1024 * 1024:
            raise ValueError('Selecciona hasta 100 TIFF y 200 MB por lote.')
        call(request, lambda s: Reconciliation(s).options(work))
        folder = settings.WORKSPACE / '.web' / 'incoming' / uuid.uuid4().hex
        plain_path(folder)
        folder.mkdir(parents=True)
        entries = []
        record = dict(user=request.user.pk, work=work, entries=entries, state='receiving')
        atomic_json(folder / 'reconciliation.json', record)
        for index, upload_file in enumerate(files):
            name = validate_name(upload_file.name)
            sub = folder / str(index)
            sub.mkdir()
            dest = sub / name
            with dest.open('xb') as output:
                for chunk in upload_file.chunks():
                    output.write(chunk)
            entries.append(dict(name=name, relative=str(index) + '/' + name, pages=len(page_info(dest, True)),
                                sha=digest(dest), bytes=dest.stat().st_size))
            atomic_json(folder / 'reconciliation.json', record)
        record['state'] = 'prepared'
        atomic_json(folder / 'reconciliation.json', record)
        token = signing.dumps([request.user.pk, work, folder.name], salt='reconciliation-upload')
        return JsonResponse(dict(token=token, files=[dict(name=e['name'], pages=e['pages'], bytes=e['bytes']) for e in entries]))
    except (ValueError, TypeError, OSError, EOFError) as error:
        return JsonResponse({'error': str(error)}, status=400)


@login_required
@require_POST
def plan(request, work):
    if not allowed(request):
        return JsonResponse({'error': 'Sin permiso de administración.'}, status=403)
    try:
        values = body(request)
        if not isinstance(values, dict):
            raise ValueError('Plan inválido.')
        upload_id, sources = upload_record(request, work, values.get('upload'))
        integration = int(values['integration'])
        result = call(request, lambda s: Reconciliation(s).plan(work, values['requests'], sources, integration))
        ident = uuid.uuid4().hex
        path = private_file(ident)
        path.parent.mkdir(exist_ok=True)
        atomic_json(path, dict(user=request.user.pk, work=work, upload=upload_id, plan=result, state='prepared'))
        return JsonResponse(dict(token=signing.dumps([request.user.pk, work, ident], salt='reconciliation-plan'), plan=public_plan(result)))
    except signing.BadSignature:
        return JsonResponse({'error': 'Lote vencido o ajeno. Prepara otra vista previa.'}, status=403)
    except (ValueError, TypeError, OSError, KeyError) as error:
        return JsonResponse({'error': str(error)}, status=409)


@login_required
@require_POST
def apply(request, work):
    if not allowed(request):
        return JsonResponse({'error': 'Sin permiso de administración.'}, status=403)
    ident = None
    try:
        values = body(request)
        ident = read_token(request, work, values['token'], 'reconciliation-plan')
        record = json.loads(private_file(ident).read_text(encoding='utf8'))
        if record['user'] != request.user.pk or record['work'] != work:
            raise signing.BadSignature()
        if values.get('confirmed') is not True or not str(values.get('reason', '')).strip():
            raise ValueError('Revisa el plan, escribe el motivo y confirma su aplicación con respaldo.')
        reason = str(values['reason']).strip()
        if len(reason) > 2000:
            raise ValueError('El motivo excede 2000 caracteres.')
        def execute(store):
            result = Reconciliation(store).start(record['plan'], reason, store.workspace.backups / ('rec-' + ident[:12]), operation_id=ident)
            if result.get('unchanged'):
                return dict(operation=None, state='Sin cambios', message=result['message'])
            return status(store, ident, work)
        result = call(request, execute, 'conciliacion:' + ident, recovery=True)
        record['state'] = 'completed'
        atomic_json(private_file(ident), record)
        try:
            close_upload(record['upload'], ident)
        except (ValueError, OSError):
            result['cleanup_pending'] = True
        return JsonResponse(result)
    except signing.BadSignature:
        return JsonResponse({'error': 'Plan vencido o ajeno. Genera otra vista previa.'}, status=403)
    except (ValueError, TypeError, OSError, KeyError) as error:
        return JsonResponse({'error': str(error), 'operation': ident}, status=409)


@login_required
@require_POST
def resume(request, work, ident):
    if not allowed(request):
        return JsonResponse({'error': 'Sin permiso de administración.'}, status=403)
    try:
        values = body(request)
        if values.get('confirmed') is not True:
            raise ValueError('Confirma la reanudación de la operación indicada.')
        def execute(store):
            row, record = job(store, ident, work)
            service = Reconciliation(store)
            if values.get('new_backup') is True:
                service.retry_backup(ident, store.workspace.backups / ('rec-r-' + uuid.uuid4().hex[:12]))
            else:
                service.resume(ident)
            return status(store, ident, work)
        result = call(request, execute, 'reanudar:' + uuid.uuid4().hex, recovery=True)
        path = private_file(ident)
        if path.exists():
            record = json.loads(path.read_text(encoding='utf8'))
            record['state'] = 'completed'
            atomic_json(path, record)
            try:
                close_upload(record['upload'], ident)
            except (ValueError, OSError):
                result['cleanup_pending'] = True
        return JsonResponse(result)
    except (ValueError, TypeError, OSError, KeyError) as error:
        return JsonResponse({'error': str(error), 'operation': ident}, status=409)


@login_required
@require_GET
def report(request, work, ident):
    if not allowed(request):
        return HttpResponseForbidden('Informe privado: requiere administración.')
    try:
        def read(store):
            row, record = job(store, ident, work)
            return dict(operation=ident, state=row['estado'], created=row['creado'], operator=row['operador'],
                        plan=record['analysis'], reason=record['reason'], result=json.loads(row['resultado']))
        data = call(request, read)
        response = HttpResponse(json.dumps(data, ensure_ascii=False, indent=2), content_type='application/json; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="conciliacion-' + ident + '.json"'
        return response
    except ValueError as error:
        return HttpResponse(str(error), status=404)


@login_required
@require_POST
def cancel_upload(request, work):
    if not allowed(request):
        return JsonResponse({'error': 'Sin permiso de administración.'}, status=403)
    try:
        values = body(request)
        ident = read_token(request, work, values['token'], 'reconciliation-upload')
        folder = settings.WORKSPACE / '.web' / 'incoming' / ident
        plain_path(folder)
        record = json.loads((folder / 'reconciliation.json').read_text(encoding='utf8'))
        if record['user'] != request.user.pk or record['work'] != work:
            raise signing.BadSignature()
        def discard(store):
            prefix = '.web/incoming/' + ident + '/'
            for row in store.rows("SELECT plan FROM operaciones_almacen WHERE estado!='Completada'"):
                if prefix in row['plan']:
                    raise ValueError('El lote pertenece a una operación pendiente. Reanúdala antes de liberar su preparación.')
            record['state'] = 'cancelled'
            atomic_json(folder / 'reconciliation.json', record)
            clear_staged(folder, record['entries'])
            return dict(message='Lote cancelado. Se liberaron sus copias temporales; los originales seleccionados permanecen intactos.')
        return JsonResponse(call(request, discard, 'cancelar-conciliacion:' + ident, recovery=True))
    except signing.BadSignature:
        return JsonResponse({'error': 'Lote vencido o ajeno.'}, status=403)
    except (ValueError, TypeError, OSError, KeyError) as error:
        return JsonResponse({'error': str(error)}, status=409)
