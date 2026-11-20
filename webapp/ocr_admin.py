"""Revisión local con permisos, CSRF y diario durable. Nunca publica fuera del equipo."""
import json,uuid,math
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.http import HttpResponseForbidden
from django.shortcuts import render,redirect
from django.contrib import messages
from django.views.decorators.http import require_http_methods
from .views import call,role
from .ocr_views import service
from .ocr_actions import catalog
from app.ocr.memory import Memory
from app.ocr.governance import Governance
from app.ocr.rules import canonical_hash

def state(store,selected=None):
    examples=store.rows('''SELECT e.id,e.file_id,e.code,e.features,e.active,e.actor,d.work,d.learning_state
        FROM ocr_examples e JOIN ocr_decisions d ON d.id=e.decision_id ORDER BY e.created DESC LIMIT 100''')
    for e in examples:
        e['terms']=' · '.join(sorted({t for p in json.loads(e.pop('features')) for t in p['tokens']}))
    versions=store.rows('SELECT id,state,created,author,tests,catalog_hash FROM ocr_rulesets ORDER BY created DESC LIMIT 50')
    current_hash=canonical_hash(catalog(store))
    for v in versions:
        report=json.loads(v.pop('tests') or '{}');v['passed']=report.get('passed');v['total']=report.get('total');v['catalog_current']=v.pop('catalog_hash')==current_hash
        v['label']={'draft':'Borrador','tested':'Probada','approved':'Aprobada','published':'Publicada','retired':'Retirada'}[v['state']]
    decisions=store.rows('SELECT action,count(*) AS total FROM ocr_decisions GROUP BY action')
    suggestions=store.rows('SELECT payload FROM ocr_suggestions ORDER BY created DESC LIMIT 5000')
    abstained=sum(bool(json.loads(r['payload'])['abstention']) for r in suggestions)
    learned=store.rows("""SELECT CASE WHEN d.learning_state='pending' AND j.state IN ('failed','cancelled') THEN 'read_failed' ELSE d.learning_state END AS learning_state,count(*) AS total
        FROM ocr_decisions d LEFT JOIN ocr_jobs j ON j.id=d.job_id GROUP BY 1""")
    elapsed=sorted(max(0,r[0]) for r in store.db.execute("SELECT updated-created FROM ocr_jobs WHERE state='done' ORDER BY updated DESC LIMIT 5000"))
    latency=dict(n=len(elapsed),p50=round(elapsed[math.ceil(.5*len(elapsed))-1],2) if elapsed else None,p95=round(elapsed[math.ceil(.95*len(elapsed))-1],2) if elapsed else None)
    for d in decisions:d['label']={'manual':'Código manual','accept':'Aceptadas','correct':'Código elegido por el operador','reject':'Rechazadas','skip':'Omitidas','report':'Reportadas'}.get(d['action'],d['action'])
    for d in learned:d['label']={'learned':'Ejemplo recordado','pending':'Lectura pendiente','obsolete':'Documento o catálogo cambiado','not_requested':'Sin aprendizaje solicitado','not_queued':'Sin capacidad para encolar','insufficient':'Sin encabezado suficiente','quota':'Límite de ejemplos alcanzado','read_failed':'Lectura fallida o cancelada; código conservado','superseded':'Sustituida por una elección posterior'}.get(d['learning_state'],d['learning_state'])
    reports=store.rows("SELECT d.work,d.file_id,d.action,e.reason FROM ocr_decisions d LEFT JOIN ocr_memory_events e ON e.decision_id=d.id AND e.action='decision' WHERE d.action='report' ORDER BY d.created DESC LIMIT 30")
    chosen=Governance(store.db).row(selected) if selected else None
    if chosen:
        chosen['bundle']=json.dumps(dict(rules=json.loads(chosen['payload']),cases=json.loads(chosen['cases'])),ensure_ascii=False,indent=2)
        chosen['report']=json.loads(chosen['tests'] or '{}')
    return dict(examples=examples,versions=versions,decisions=decisions,learned=learned,reports=reports,
                metrics=dict(suggestions=len(suggestions),abstained=abstained),latency=latency,chosen=chosen)

@login_required
@require_http_methods(['GET','POST'])
def index(request):
    if role(request.user) not in ('Administrador','Responsable'):return HttpResponseForbidden('Solo Responsable o Administrador puede revisar conocimiento OCR.')
    try:service()
    except ValueError:
        return render(request,'ocr_admin.html',dict(active='maintenance',unavailable=True))
    if request.method=='POST':
        try:
            # CSRF ya pudo leer el stream del formulario multipart. No volver a
            # acceder a request.body después de request.POST.
            if int(request.META.get('CONTENT_LENGTH') or 0)>600000 or sum(len(v) for v in request.POST.values())>600000:raise ValueError('Formulario demasiado grande.')
            ticket=request.POST.get('ticket','');identity=signing.loads(ticket,salt='ocr-admin',max_age=3600)
            if identity[0]!=request.user.pk:raise ValueError('Formulario ajeno.')
            if request.POST.get('confirmed')!='on':raise ValueError('Marca la casilla de revisión de esta acción.')
            action=request.POST.get('action');ident=request.POST.get('id');reason=request.POST.get('reason','').strip()
            if not reason or len(reason)>500:raise ValueError('Indica motivo de hasta 500 caracteres.')
            def run(store):
                repo=Governance(store.db);actor=request.user.get_username()
                if action=='retire_example':
                    with store.db:Memory(store.db).retire(ident,actor,reason)
                    return None
                if action=='draft':
                    return repo.draft(json.loads(request.POST.get('bundle','')),catalog(store),actor,reason)
                if action=='test':repo.test(ident,catalog(store),actor)
                elif action in ('approve','publish','retire'):repo.transition(ident,action,catalog(store),actor,reason)
                elif action=='restore':
                    old=repo.row(ident);rules=json.loads(old['payload'])
                    for r in rules:r['revision']+=1
                    return repo.draft(dict(rules=rules,cases=json.loads(old['cases'])),catalog(store),actor,reason)
                else:raise ValueError('Acción inválida.')
                return ident
            ident=call(request,run,ticket)
            messages.success(request,'Acción registrada. Revisa el resultado antes del siguiente paso.')
            return redirect('/administracion/conocimiento-ocr/'+('?version='+ident if ident else ''))
        except (TypeError,KeyError,signing.BadSignature):
            messages.error(request,'No se confirmó la acción. Revisa el formulario, las pruebas, el catálogo y el historial; vuelve a abrir el formulario antes de repetir.')
        except ValueError as exc:
            messages.error(request,str(exc)+' Revisa el estado antes de repetir con un formulario nuevo.')
    try:data=call(request,lambda s:state(s,request.GET.get('version')))
    except ValueError:data=call(request,state)
    data.update(active='maintenance',ticket=signing.dumps([request.user.pk,uuid.uuid4().hex],salt='ocr-admin'))
    return render(request,'ocr_admin.html',data)
