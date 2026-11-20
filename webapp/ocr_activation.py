"""Activación OCR ligada a instalación y ruta; una copia restaurada no se activa."""
import json
from pathlib import Path
from app import VERSION
from app.ocr.runtime import plain,digest,configuration

CODE=Path(__file__).resolve().parent.parent
FIELDS={'mode','version','workspace','release_sha256','runtime','runtime_sha256','psm','enabled','auto_apply','schema'}

def load_configuration(workspace,code_root=None):
    root=Path(workspace).resolve()
    path=root/'.web'/'ocr.json'
    if not path.exists():return None
    raw=json.loads(plain(path,root).read_text(encoding='utf8'))
    if not isinstance(raw,dict):raise ValueError('Configuración OCR inválida.')
    if raw.get('mode')=='operational':
        if set(raw)!=FIELDS or type(raw['enabled']) is not bool or raw['auto_apply'] is not False or raw['schema']!=1:
            raise ValueError('Configuración OCR inválida.')
        if root!=Path(code_root or CODE).resolve() or raw['workspace']!=str(root) or raw['version']!=VERSION:
            raise ValueError('Activación OCR ajena.')
        activation=json.loads(plain(root/'.web'/'activacion.json',root).read_text(encoding='utf8'))
        if activation.get('format')!='web-local-1' or activation.get('workspace')!=str(root) or activation.get('version')!=VERSION:
            raise ValueError('Instalación no activada para OCR.')
        if not isinstance(raw['release_sha256'],str) or len(raw['release_sha256'])!=64 or raw['release_sha256']!=activation.get('release_sha256'):
            raise ValueError('Versión OCR no cotejada.')
        if not raw['enabled']:return None
        if digest(plain(Path(raw['runtime'])/'runtime-manifest.json'))!=raw['runtime_sha256']:
            raise ValueError('Runtime OCR distinto del validado.')
        return configuration(raw['runtime'],raw['psm']),'operational'
    if root==Path('C:/Digitalizacion').resolve():raise ValueError('La operación requiere activación OCR propia.')
    marker=json.loads(plain(root/'DEMO.json',root).read_text(encoding='utf8'))
    if marker.get('demo') is not True or set(raw)!={'runtime','psm','enabled'} or raw['enabled'] is not True:
        raise ValueError('Demostración OCR inválida.')
    return configuration(raw['runtime'],raw['psm']),'demo'
