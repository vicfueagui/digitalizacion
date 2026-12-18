"""API candidata de análisis: autenticación, rol, CSRF y versión obligatorios."""
import json
import uuid
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST
from .engine import get_engine
from .views import authorize, call
from .ocr_service import descriptor
from app.ocr.jobs import Jobs


def service():
    instance=get_engine().ocr
    if instance is None or instance.error: raise ValueError('OCR no disponible; puedes continuar codificando manualmente.')
    return instance


def identity(request, work):
    if not authorize(request,'code'): raise ValueError('Tu perfil no permite analizar documentos.')
    values=json.loads(request.body)
    if not isinstance(values,dict): raise ValueError('Solicitud inválida.')
    token=signing.loads(values.get('ticket',''),salt='ocr',max_age=3600)
    if token!=[request.user.pk,work]: raise ValueError('Solicitud ajena.')
    return values


@login_required
@require_GET
def access(request,work):
    if not authorize(request,'code'): return JsonResponse({'error':'Sin permiso.'},status=403)
    try:
        call(request,lambda s:s.one('trabajos',work))
        enabled=service()
        return JsonResponse(dict(available=True,ticket=signing.dumps([request.user.pk,work],salt='ocr'),
                                 engine=enabled.config['engine_version']))
    except ValueError:
        from .ocr_diagnostics import unavailable
        code,message=unavailable(getattr(get_engine(),'ocr_error',None))
        return JsonResponse(dict(available=False,diagnostic=code,message=message))


@login_required
@require_POST
def enqueue(request,work):
    try: values=identity(request,work)
    except (ValueError,TypeError,signing.BadSignature): return JsonResponse({'error':'Permiso o formulario vencido.'},status=403)
    try:
        worker=service()
        ident=values.get('file_id')
        if type(ident) is not int: raise ValueError('Selecciona un TIFF.')
        version=values.get('expected')
        def run(store):
            data=descriptor(store,work,ident,version)
            return dict(Jobs(store.db).enqueue(str(request.user.pk),work,ident,version,worker.config_hash,1),physical_total=data['pages'],scope='physical-first-page-v1')
        result=call(request,run)
        worker.wake.set()
        return JsonResponse(result,status=202)
    except (ValueError,TypeError,OSError): return JsonResponse({'error':'No se pudo iniciar. Revisa versión, tamaño y disponibilidad del OCR.'},status=409)


@login_required
@require_GET
def status(request,work,ident):
    if not authorize(request,'code'): return JsonResponse({'error':'Sin permiso.'},status=403)
    try:
        worker=service()
        def run(store):
            q=Jobs(store.db);job=q.row(ident)
            result=q.public(ident,str(request.user.pk),request.user.is_superuser)
            source=descriptor(store,work,job['file_id'],json.loads(job['expected']))
            return dict(result,physical_total=source['pages'],scope='physical-first-page-v1' if job['config_hash']==worker.config_hash and job['total']==1 else 'historical')
        row=call(request,run)
        if row['work']!=work: raise ValueError('Análisis ajeno.')
        return JsonResponse(row)
    except ValueError:return JsonResponse({'error':'Análisis no disponible.'},status=404)


@login_required
@require_POST
def control(request,work,ident):
    try: values=identity(request,work)
    except (ValueError,TypeError,signing.BadSignature): return JsonResponse({'error':'Permiso o formulario vencido.'},status=403)
    try:
        worker=service()
        action=values.get('action')
        if action not in ('cancel','retry'): raise ValueError('Acción inválida.')
        def run(store):
            q=Jobs(store.db)
            row=q.public(ident,str(request.user.pk),request.user.is_superuser)
            if row['work']!=work: raise ValueError('Análisis ajeno.')
            if action=='cancel':q.cancel(ident,str(request.user.pk),request.user.is_superuser)
            else:
                if q.row(ident)['config_hash']!=worker.config_hash or row['total']!=1:raise ValueError('Analiza nuevamente la primera página.')
                q.retry(ident,str(request.user.pk),request.user.is_superuser)
            return q.public(ident,str(request.user.pk),request.user.is_superuser)
        result=call(request,run)
        if action=='cancel':worker.signal_cancel(ident)
        worker.wake.set()
        return JsonResponse(result)
    except ValueError:return JsonResponse({'error':'No se pudo completar esa acción.'},status=409)


@login_required
@require_GET
def suggestions(request,work,ident):
    if not authorize(request,'code'):return JsonResponse({'error':'Sin permiso.'},status=403)
    try:
        worker=service()
        from .ocr_actions import suggestion
        def run(store):
            row=Jobs(store.db).row(ident)
            if row['work']!=work:raise ValueError('Análisis ajeno.')
            return suggestion(store,ident,str(request.user.pk),request.user.is_superuser,config_hash=worker.config_hash)
        result=call(request,run)
        result['ticket']=signing.dumps([request.user.pk,work,result['id'],uuid.uuid4().hex],salt='ocr-decision')
        return JsonResponse(result)
    except (ValueError,OSError):return JsonResponse({'error':'El resultado cambió o caducó; vuelve a analizar el TIFF actual.'},status=409)


@login_required
@require_POST
def decision(request,work):
    if not authorize(request,'code'):return JsonResponse({'error':'Sin permiso.'},status=403)
    try:
        values=json.loads(request.body)
        ticket=values.get('ticket','')
        token=signing.loads(ticket,salt='ocr-decision',max_age=3600)
        if token[:3]!=[request.user.pk,work,values.get('suggestion')]:raise ValueError('Formulario ajeno.')
    except (ValueError,TypeError,AttributeError,signing.BadSignature):return JsonResponse({'error':'Formulario vencido o ajeno.'},status=403)
    try:
        worker=service()
        from .ocr_actions import decide
        result=call(request,lambda s:decide(s,worker,values,work,request.user.get_username(),str(request.user.pk),request.user.is_superuser),ticket)
        worker.wake.set()
        from .desk_views import payload
        return JsonResponse(dict(result=result,state=payload(request,work)))
    except (ValueError,TypeError,OSError):return JsonResponse({'error':'La decisión no se pudo confirmar; revisa la versión y la sugerencia antes de repetir.'},status=409)
