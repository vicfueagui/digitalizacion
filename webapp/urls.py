from django.urls import path
from . import views
from . import desk_views
from . import desk_import
from . import reconciliation
from . import storage_views
from . import board_actions
from . import delivery_export
from . import ocr_views
from . import ocr_admin
from . import report_views

urlpatterns = [
    path('reportes/',report_views.index,name='reports'),
    path('administracion/conocimiento-ocr/',ocr_admin.index,name='ocr_knowledge'),
    path('expedientes/<int:work>/ocr/decision/', ocr_views.decision, name='ocr_decision'),
    path('expedientes/<int:work>/ocr/<str:ident>/sugerencias/', ocr_views.suggestions, name='ocr_suggestions'),
    path('expedientes/<int:work>/ocr/', ocr_views.access, name='ocr_access'),
    path('expedientes/<int:work>/ocr/analizar/', ocr_views.enqueue, name='ocr_enqueue'),
    path('expedientes/<int:work>/ocr/<str:ident>/', ocr_views.status, name='ocr_status'),
    path('expedientes/<int:work>/ocr/<str:ident>/accion/', ocr_views.control, name='ocr_control'),
    path('expedientes/<int:work>/entrega/<str:delivery>/exportar/', delivery_export.page, name='delivery_export'),
    path('expedientes/<int:work>/entrega/<str:delivery>/exportar/plan/', delivery_export.plan, name='delivery_export_plan'),
    path('expedientes/<int:work>/entrega/<str:delivery>/exportar/archivo/', delivery_export.file, name='delivery_export_file'),
    path('expedientes/<int:work>/entrega/<str:delivery>/exportar/registro/', delivery_export.receipt, name='delivery_export_receipt'),
    path('kanban/<int:work>/mover/',board_actions.move,name='board_move'),
    path('administracion/almacenamiento/', storage_views.index, name='storage'),
    path('administracion/almacenamiento/analizar/', storage_views.analyze, name='storage_analyze'),
    path('administracion/almacenamiento/plan/', storage_views.plan_report, name='storage_plan'),
    path('administracion/almacenamiento/aplicar/', storage_views.apply, name='storage_apply'),
    path('administracion/almacenamiento/<str:ident>/reanudar/', storage_views.resume, name='storage_resume'),
    path('administracion/almacenamiento/<str:ident>/informe/', storage_views.report, name='storage_report'),
    path('administracion/conciliacion/', reconciliation.index, name='reconciliation_index'),
    path('expedientes/<int:work>/conciliar/', reconciliation.station, name='reconciliation'),
    path('expedientes/<int:work>/conciliar/cargar/', reconciliation.upload, name='reconciliation_upload'),
    path('expedientes/<int:work>/conciliar/cancelar-lote/', reconciliation.cancel_upload, name='reconciliation_cancel_upload'),
    path('expedientes/<int:work>/conciliar/plan/', reconciliation.plan, name='reconciliation_plan'),
    path('expedientes/<int:work>/conciliar/aplicar/', reconciliation.apply, name='reconciliation_apply'),
    path('expedientes/<int:work>/conciliar/<str:ident>/reanudar/', reconciliation.resume, name='reconciliation_resume'),
    path('expedientes/<int:work>/conciliar/<str:ident>/informe/', reconciliation.report, name='reconciliation_report'),
    path('expedientes/<int:work>/codificacion/importar/preparar/', desk_import.stage, name='desk_import_stage'),
    path('expedientes/<int:work>/codificacion/importar/confirmar/', desk_import.confirm, name='desk_import_confirm'),
    path('expedientes/<int:work>/codificacion/importar/cancelar/', desk_import.cancel, name='desk_import_cancel'),
    path('preferencias/mesa/', desk_views.preference, name='desk_preferences'),
    path('expedientes/<int:work>/codificacion/', desk_views.station, name='coding_desk'),
    path('expedientes/<int:work>/codificacion/accion/', desk_views.execute, name='desk_action'),
    path('expedientes/<int:work>/codificacion/plan-paginas/', desk_views.page_plan, name='desk_page_plan'),
    path('expedientes/<int:work>/codificacion/ajuste/<int:ident>/<int:page>/', desk_views.edit_preview, name='desk_edit_preview'),
    path('expedientes/<int:work>/codificacion/imagen/<int:ident>/<int:page>/', desk_views.preview, name='desk_preview'),
    path('expedientes/<int:work>/codificacion/historial/<int:ident>/<int:page>/', desk_views.history, name='desk_history'),
    path('acceso/', views.access, name='access'), path('salir/', views.exit_session, name='logout'),
    path('', views.home, name='home'), path('expedientes/', views.works, name='works'),
    path('expedientes/<int:work>/', views.expediente, name='expediente'),
    path('expedientes/<int:work>/conteo/', views.count_desk, name='count_desk'),
    path('expedientes/<int:work>/accion/<str:action>/', views.action, name='work_action'),
    path('expedientes/<int:work>/imagen/<int:file_id>/<int:page>/', views.preview_image, name='image'),
    path('accion/<str:action>/', views.action, name='action'), path('folios/', views.folios, name='folios'),
    path('kanban/', views.kanban, name='kanban'), path('indicadores/', views.indicators, name='indicators'),
    path('ayuda/', views.help_page, name='help'), path('administracion/', views.maintenance, name='maintenance'),
    path('expedientes/<int:work>/entrega/<str:delivery>/', views.delivery_view, name='delivery'),
    path('expedientes/<int:work>/entrega/<str:delivery>/imagen/<int:file_id>/<int:page>/', views.delivery_image, name='delivery_image'),
    path('importar-lista/', views.import_list, name='import_list'), path('importar-lista/vista-previa/', views.import_preview, name='import_preview'),
]
