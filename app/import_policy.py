"""Nombres visibles y decisiones de importación; nunca mezcla ciclos o integraciones."""
import hashlib
import json
from pathlib import PureWindowsPath
import re


def visible_name(row):
    if row.get('nombre_actual'):return row['nombre_actual']
    name=PureWindowsPath(row['ruta']).name
    # Compatibilidad con nombres internos generados por versiones anteriores.
    if not row['activo']:name=re.sub(r'^(?:[0-9a-f]{32}_)?\d+_', '', name, flags=re.I)
    name=re.sub(r'^[0-9a-f]{32}_', '', name, flags=re.I)
    return name


def validate_name(name):
    if not isinstance(name,str) or not name or name!=PureWindowsPath(name).name or len(name)>150:
        raise ValueError('Usa un nombre de archivo de hasta 150 caracteres, sin ruta.')
    if any(ord(c)<32 or c in '<>:"/\\|?*' for c in name) or name.endswith((' ','.')) or PureWindowsPath(name).is_reserved():
        raise ValueError('El nombre no es compatible con Windows; elige otro expresamente.')
    if PureWindowsPath(name).suffix.lower() not in ('.tif','.tiff'):raise ValueError('Conserva la extensión .tif o .tiff.')
    return name


def fingerprint(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode('utf-8')).hexdigest()


def scope_state(coder,work):
    from .integrations import Integrations
    rows=coder.store.rows('SELECT * FROM archivos_tiff WHERE trabajo_id=? ORDER BY id',(work,))
    integration=Integrations(coder.store).current(work)['id']
    catalog=coder.store.rows("SELECT codigo,carpeta,activo,titulo FROM catalogos WHERE tipo='documento' ORDER BY codigo")
    return rows,integration,fingerprint({'integration':integration,'files':rows,'catalog':catalog})


def classify(coder,work,name,sha,rows=None,integration=None):
    """Un nombre es una pista; el contenido y el ámbito determinan la identidad."""
    try:validate_name(name)
    except ValueError as error:return dict(action='invalid',message=str(error),code=None,matches=[])
    if rows is None:rows,integration,_=scope_state(coder,work)
    cat=coder.code_for_name(name);code=cat['codigo'] if cat else None
    same=[r for r in rows if r['integracion_id']==integration and r['hash_actual']==sha]
    active=[r for r in same if r['activo']]
    matches=lambda rr:[dict(id=r['id'],version=r['version_id'],pages=r['paginas'],name=visible_name(r),active=bool(r['activo'])) for r in rr]
    if active:return dict(action='omit',message='Contenido ya activo en esta integración; se conserva su identidad.',code=code,matches=matches(active))
    if same:return dict(action='recover',message='Contenido retirado: elige recuperar su registro y versión existentes.',code=code,matches=matches(same))
    historical=[r for r in rows if r['integracion_id']==integration and r['hash_original']==sha]
    if historical:return dict(action='review',message='Coincide con un original cuya versión actual es distinta. Usa Conciliar para elegir la versión.',code=code,matches=matches(historical))
    collision=[r for r in rows if r['activo'] and visible_name(r).casefold()==name.casefold()]
    if collision:return dict(action='conflict',message='Nombre ocupado por otro contenido o integración; elige un nombre alternativo. No se sobrescribe.',code=code,matches=matches(collision))
    return dict(action='import',message='Código activo reconocido.' if code else 'Nombre conservado; pendiente de codificar con el catálogo activo.',code=code,matches=[])


def preview(coder,work,entries):
    rows,integration,basis=scope_state(coder,work);seen={};names={};result=[]
    for index,entry in enumerate(entries):
        item=dict(entry);decision=classify(coder,work,item['name'],item['sha'],rows,integration)
        if item.get('error'):decision=dict(action='invalid',message=item['error'],code=None,matches=[])
        elif item['sha'] in seen:
            decision=dict(action='omit_batch',message='Contenido repetido en este lote; se conserva la primera entrada.',code=decision.get('code'),matches=[],first=seen[item['sha']])
        elif decision['action']=='import' and item['name'].casefold() in names:
            decision=dict(action='conflict',message='Otro archivo del lote usa el mismo nombre con diferente contenido.',code=decision.get('code'),matches=[])
        if item['sha']:seen.setdefault(item['sha'],index)
        names.setdefault(item['name'].casefold(),index)
        item.update(decision);item['duplicate']=decision['action'] in ('omit','omit_batch');result.append(item)
    return dict(entries=result,integration=integration,basis=basis)
