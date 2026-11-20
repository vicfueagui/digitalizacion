"""Un drop pide una acción de negocio; nunca escribe un nombre de columna."""
import json
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from app.workflow_facts import Workflow
from app.operations import Operations
from . import domain
from .views import call, role


def transition(store, profile, work, target, fingerprint):
    stage=Workflow(store).check_fingerprint(work,fingerprint)
    def permit(permission):
        try: Operations(store,profile).permit(permission)
        except ValueError as exc: raise PermissionError(str(exc))
    current=stage['column']
    base='/expedientes/{}/'.format(work)
    if target==current:
        return dict(kind='unchanged',message='El expediente ya está en esta columna.',state=stage['state'])
    if target<current and target in (0,1):
        action='reopen' if stage['facts']['closed'] else 'reopen_scan' if stage['facts']['scan_confirmed'] else 'count'
        permit(domain.PERMISSIONS[action])
        url=base+'conteo/' if action=='count' or target==0 and action!='reopen' else base+'accion/'+action+'/'
        return dict(kind='flow',url=url,message='La reapertura exige motivo y confirmación. Los documentos y las entregas anteriores se conservan.')
    if target==3:
        action='observe' if stage['facts']['review_started'] and not stage['facts']['closed'] else 'incident'
        permit(domain.PERMISSIONS[action])
        return dict(kind='flow',url=base+'accion/'+action+'/',message='Registra la incidencia u observación concreta; arrastrar no inventa una corrección.')
    if target==2 and stage['action']=='begin_review':
        permit('revision')
        return dict(kind='execute',action='begin_review',delivery=stage['delivery'])
    if stage['facts']['closed']:
        permit('administrar')
        return dict(kind='flow',url=base+'accion/reopen/',message='El cierre está aprobado. Para cambiarlo, el responsable debe confirmar una reapertura con motivo.')
    action=stage['action']
    permission=domain.PERMISSIONS.get(action, 'proceso' if action in ('count','upload','code') else 'corregir')
    permit(permission)
    return dict(kind='flow',url=domain.stage_url(work,stage),message=stage['explanation'])


@login_required
@require_POST
def move(request,work):
    try:
        data=json.loads(request.body)
        if not isinstance(data,dict): raise ValueError('Solicitud inválida.')
        token=data.get('token','');identity=signing.loads(token,salt='tablero',max_age=7200)
        if not isinstance(identity,list) or len(identity)!=4 or identity[:2]!=[request.user.pk,work]:
            raise signing.BadSignature()
        target=int(data.get('target',-1))
        if not 0<=target<=5: raise ValueError('Columna desconocida.')
        profile=role(request.user)
        # Plan y ejecución en el mismo escritor: el segundo cotejo protege
        # contra cualquier operación intercalada mientras se solicita la cola.
        plan=call(request,lambda s: transition(s,profile,work,target,identity[2]))
        if plan['kind']=='execute':
            result=call(request,lambda s: domain.act(s,profile,plan['action'],work,
                dict(entrega=plan['delivery'],motivo='Inicio de revisión solicitado desde el tablero',_fingerprint=identity[2])),token)
            plan=dict(kind='completed',message=result['message'])
        return JsonResponse(plan)
    except signing.BadSignature:
        return JsonResponse(dict(message='La tarjeta venció o pertenece a otra sesión. Actualiza el tablero.'),status=403)
    except PermissionError as exc:
        return JsonResponse(dict(message=str(exc)),status=403)
    except (ValueError,TypeError,KeyError) as exc:
        return JsonResponse(dict(message=str(exc)),status=409)
