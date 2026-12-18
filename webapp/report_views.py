from urllib.parse import urlencode
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from . import csv_reports as reports
from .views import filters,call
from .domain import STATES


def filtered_url(params):
    keys=('q','folio','digitalizador','estado','prioridad','pendiente','orden','desc')
    query=urlencode({k:params.get(k,'') for k in keys if params.get(k,'')})
    return '/reportes/'+('?' + query if query else '')


@login_required
@require_GET
def index(request):
    f=filters(request);error='';data=dict(rows=[],total=0,missing_dates=0)
    raw={k:request.GET.get(k,'') for k in ('sistema','legajo','desde','hasta','fecha_campo','orden','desc')}
    raw['fecha_campo']=raw['fecha_campo'] or 'fecha_folio';raw['orden']=raw['orden'] or 'nombre'
    try:
        selected=reports.selection(request.GET);config=reports.configuration(request.GET)
        data=call(request,lambda s:reports.build(s,f,config))
    except ValueError as exc:
        error=str(exc);selected=tuple(dict.fromkeys(k for k in request.GET.getlist('col') if k in reports.LABELS))
    if request.GET.get('exportar')=='csv' and not error:
        response=HttpResponse(reports.csv_text(data['rows'],selected),content_type='text/csv; charset=utf-8')
        response['Content-Disposition']='attachment; filename="reporte_expedientes.csv"'
        response['Cache-Control']='private, no-store'
        response['X-Content-Type-Options']='nosniff'
        return response
    selected_set=set(selected)
    column_options=[dict(key=k,label=reports.LABELS[k],selected=k in selected_set) for k in
                    list(selected)+[k for k,_ in reports.COLUMNS if k not in selected_set]]
    return render(request,'reports.html',dict(active='reports',filters=f,config=raw,states=STATES,
        selected=selected,columns=column_options,headings=[reports.LABELS[k] for k in selected],
        preview=[[r.get(k) for k in selected] for r in data['rows'][:50]],
        total=data['total'],missing_dates=data['missing_dates'],error=error,orders=reports.ORDERS,
        date_fields=[(k,reports.LABELS[k]) for k in reports.DATE_FIELDS],default_keys=' '.join(reports.DEFAULTS)),status=400 if error else 200)
