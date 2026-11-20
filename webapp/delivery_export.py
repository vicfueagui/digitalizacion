"""Exportación local por elección expresa de carpeta en el navegador."""
import json
import uuid
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.http import FileResponse, HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST
from app import delivery_export as export
from app.operations import Operations
from .views import call, role, authorize

SALT = 'exportacion-carpeta-085'


def permitted(request):
    return authorize(request, 'export_delivery')


def ticket(request, data, kind):
    value = signing.loads(data, salt=SALT, max_age=3600)
    if not isinstance(value, dict) or value.get('user') != request.user.pk or value.get('kind') != kind:
        raise signing.BadSignature()
    return value


@login_required
@require_GET
def page(request, work, delivery):
    if not permitted(request):
        return HttpResponseForbidden('Tu perfil no permite exportar entregas.')
    try:
        profile = role(request.user)
        row, manifest = call(request, lambda s: export.selected(s, profile, work, delivery))
        folder, groups = export.layout(manifest)
        return render(request, 'delivery_export.html', dict(work_id=work, delivery=row, folder=folder,
                      groups=sorted(groups.items()), total=len(manifest['items']), active='works'))
    except (ValueError, OSError, KeyError, TypeError):
        return HttpResponse('Entrega no disponible para exportar. Revisa su manifiesto y clasificación.', status=409)


@login_required
@require_POST
def plan(request, work, delivery):
    if not permitted(request):
        return JsonResponse({'error': 'Tu perfil no permite exportar entregas.'}, status=403)
    try:
        profile = role(request.user)
        result = call(request, lambda s: export.prepare(s, profile, work, delivery))
        identity = dict(user=request.user.pk, work=work, delivery=delivery, manifest_hash=result['manifest_hash'])
        for item in result['files']:
            signed = signing.dumps(dict(identity, kind='file', route=item['path'], source=item.pop('source'),
                                        sha=item['sha256'], size=item['size']), salt=SALT, compress=True)
            # Las firmas viajan en cabecera; no quedan en URL, historial ni Referer.
            item['ticket'] = signed
        result['download'] = reverse('delivery_export_file', kwargs=dict(work=work, delivery=delivery))
        result['receipt'] = signing.dumps(dict(identity, kind='receipt', operation=uuid.uuid4().hex), salt=SALT)
        return JsonResponse(result)
    except (ValueError, OSError, KeyError, TypeError):
        return JsonResponse({'error': 'No se pudo verificar íntegramente la entrega. No se creó la copia; revisa el manifiesto.'}, status=409)


@login_required
@require_GET
def file(request, work, delivery):
    if not permitted(request):
        return JsonResponse({'error': 'Sin permiso para exportar.'}, status=403)
    try:
        value = ticket(request, request.headers.get('X-Export-Ticket', ''), 'file')
        if value['work'] != work or value['delivery'] != delivery:
            raise signing.BadSignature()
        profile = role(request.user)
        path = call(request, lambda s: export.source_file(s, profile, work, delivery, value['manifest_hash'],
                         value['route'], value['source'], value['sha'], value['size']))
        return FileResponse(path.open('rb'), content_type='image/tiff')
    except signing.BadSignature:
        return JsonResponse({'error': 'La autorización de exportación venció o pertenece a otra sesión.'}, status=403)
    except (ValueError, OSError, KeyError, TypeError):
        return JsonResponse({'error': 'El archivo no está disponible íntegramente. La copia permanece incompleta.'}, status=409)


@login_required
@require_POST
def receipt(request, work, delivery):
    if not permitted(request):
        return JsonResponse({'error': 'Sin permiso para registrar exportación.'}, status=403)
    try:
        data = json.loads(request.body)
        value = ticket(request, data.get('ticket', ''), 'receipt')
        if value['work'] != work or value['delivery'] != delivery or data.get('completed') is not True:
            raise signing.BadSignature()
        profile = role(request.user)
        def record(store):
            row, _ = export.selected(store, profile, work, delivery, value['manifest_hash'])
            with store.db:
                Operations(store, profile).event(work, 'Exportar entrega ' + str(row['numero']),
                    'El navegador informó copia verificada en carpeta elegida por el usuario. Huella de entrega: ' + row['manifest_hash'])
            return {'recorded': True}
        return JsonResponse(call(request, record, 'exportacion-carpeta:' + value['operation']))
    except signing.BadSignature:
        return JsonResponse({'error': 'La autorización venció o pertenece a otra sesión.'}, status=403)
    except (ValueError, OSError, KeyError, TypeError):
        return JsonResponse({'error': 'No se confirmó el registro en el historial. Conserva la copia verificada.'}, status=409)
