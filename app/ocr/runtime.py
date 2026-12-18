"""OCR local aislado. No abre SQLite ni modifica el TIFF fuente.

El subproceso acotado decodifica UNA página; el padre supervisa tiempo,
cancelación y cuota de temporales. Windows Job Objects contiene sus hijos.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from .contracts import OCREngine, OCRPage
from .rules import canonical_hash
from .policy import SCOPE,PREPROCESSING,OSD_MIN_CONFIDENCE

MAX_FILE = 128 * 1024 * 1024
MAX_PAGES = 80
MAX_PIXELS = 20_000_000
MAX_TEMP = 100 * 1024 * 1024
MAX_RESULT = 2 * 1024 * 1024
TRANSFORM = PREPROCESSING
TEMP_NAMES = {'request.json','page.png','recognized.txt','recognized.tsv','result.json'}


class OCRFailure(ValueError):
    """Código estable sin ruta, stderr o texto privado en el mensaje."""


def plain(path, within=None, directory=False):
    path = Path(path).absolute()
    if str(path).startswith(('\\\\', '//')) or '..' in path.parts:
        raise OCRFailure('RUTA_NO_PERMITIDA')
    for part in (path,) + tuple(path.parents):
        st = part.lstat()
        if part.is_symlink() or getattr(st, 'st_file_attributes', 0) & 0x400:
            raise OCRFailure('RUTA_NO_PERMITIDA')
    path = path.resolve()
    if within is not None and Path(within).resolve() not in path.parents:
        raise OCRFailure('RUTA_NO_PERMITIDA')
    if directory and not path.is_dir(): raise OCRFailure('RUTA_NO_PERMITIDA')
    if not directory and not path.is_file(): raise OCRFailure('RUTA_NO_PERMITIDA')
    return path


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''): h.update(chunk)
    return h.hexdigest()


def stamp(path):
    s = path.stat()
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def clean_temporary(root, now=None):
    """Solo derivados propios planos, vencidos hace una hora; no recursión."""
    root=plain(root,directory=True)
    now=time.time() if now is None else now
    used=removed=0
    for folder in root.iterdir():
        folder=plain(folder,root,directory=True)
        files=list(folder.iterdir())
        if not folder.name.startswith('ocr-') or any(p.name not in TEMP_NAMES for p in files):
            raise OCRFailure('TEMPORALES_REQUIEREN_REVISION')
        safe=[plain(p,folder) for p in files]
        newest=max([folder.stat().st_mtime]+[p.stat().st_mtime for p in safe])
        if newest<now-3600:
            for p in safe:p.unlink()
            folder.rmdir();removed+=1
        else:used+=sum(p.stat().st_size for p in safe)
    if used>2*MAX_TEMP:raise OCRFailure('CUOTA_TEMPORAL')
    return removed


def remove_task(folder,root):
    """Esperar la liberación de handles Windows; retirar solo archivos conocidos.

El helper termina antes de entrar aquí. Los hijos del Job Object pueden tardar
unos milisegundos más en soltar su directorio. No ocultar fallos persistentes ni
usar eliminación recursiva sobre rutas derivadas de una petición.
"""
    folder=plain(folder,root,directory=True)
    if not folder.name.startswith('ocr-'):raise OCRFailure('TEMPORALES_REQUIEREN_REVISION')
    deadline=time.monotonic()+3
    while True:
        try:
            files=list(folder.iterdir())
            if any(p.name not in TEMP_NAMES for p in files):raise OCRFailure('TEMPORALES_REQUIEREN_REVISION')
            safe=[plain(p,folder) for p in files]
            for p in safe:p.unlink()
            folder.rmdir();return
        except PermissionError:
            if time.monotonic()>=deadline:raise OCRFailure('TEMPORALES_REQUIEREN_REVISION') from None
            time.sleep(.05)


@contextmanager
def temporary_task(root):
    task=Path(tempfile.mkdtemp(prefix='ocr-',dir=str(plain(root,directory=True))))
    try:yield task
    finally:remove_task(task,root)


def configuration(runtime, psm=3):
    """Ruta fijada por configuración local; nunca tomada del cuerpo HTTP."""
    if type(psm) is not int or psm not in (3, 6, 11): raise OCRFailure('CONFIGURACION_INVALIDA')
    root = plain(runtime, directory=True)
    manifest = json.loads(plain(root / 'runtime-manifest.json').read_text(encoding='utf8'))
    if manifest.get('format') != 'ocr-runtime-1' or manifest.get('version') != '5.5.3':
        raise OCRFailure('MOTOR_NO_VALIDADO')
    files = manifest.get('files', {})
    required = {'tesseract.exe', 'libtesseract-5.dll', 'tessdata/spa.traineddata'}
    if not required <= set(files) or len(files) > 200: raise OCRFailure('MOTOR_NO_VALIDADO')
    for name, expected in files.items():
        if not isinstance(name, str) or '\\' in name or ':' in name or name.startswith('/'):
            raise OCRFailure('MOTOR_NO_VALIDADO')
        # OSD es opcional: su ausencia cambia la identidad, sin deshabilitar spa.
        if name=='tessdata/osd.traineddata' and not (root/name).exists():continue
        if digest(plain(root / name, root)) != expected: raise OCRFailure('MOTOR_ALTERADO')
    return dict(runtime=str(root), engine='tesseract', engine_version=manifest['version'],
                runtime_hash=canonical_hash(files), language='spa', oem=1, psm=psm,
                transform=TRANSFORM, scope=SCOPE, osd_min_confidence=OSD_MIN_CONFIDENCE,
                osd_model_hash=files.get('tessdata/osd.traineddata') if (root/'tessdata/osd.traineddata').is_file() else None,
                model_hash=files['tessdata/spa.traineddata'])


def page_key(original_hash, version, page, config):
    return canonical_hash(dict(original=original_hash, version=version, page=page,
                               configuration={k:v for k,v in config.items() if k!='runtime'}))


class TesseractEngine(OCREngine):
    def __init__(self, config, temporary_root, source_root):
        self.config = dict(config)
        self.diagnostics = None  # Solo runtime; no contiene texto ni rutas de documentos.
        self.temporary_root = plain(temporary_root, directory=True)
        self.source_root = plain(source_root, directory=True)

    def recognize(self, page, configuration=None):
        return self.read(page['path'], page['hash'], page['page'], total_pages=page.get('total_pages'), **(configuration or {}))

    def read(self, source, expected_hash, page, cancel=lambda:False, timeout=45, total_pages=None):
        if type(page) is not int or page!=1: raise OCRFailure('SOLO_PRIMERA_PAGINA')
        if total_pages is not None and (type(total_pages) is not int or not 1<=total_pages<=MAX_PAGES):raise OCRFailure('LIMITE_PAGINAS')
        if not 0 < timeout <= 60: raise OCRFailure('TIEMPO_NO_PERMITIDO')
        source = plain(source, self.source_root)
        if source.suffix.lower() not in ('.tif', '.tiff'): raise OCRFailure('FORMATO_NO_PERMITIDO')
        before = stamp(source)
        if before[2] > MAX_FILE: raise OCRFailure('TIFF_DEMASIADO_GRANDE')
        if cancel(): raise OCRFailure('CANCELADO')
        if digest(source) != expected_hash: raise OCRFailure('ORIGEN_OBSOLETO')
        clean_temporary(self.temporary_root)
        # Solo descendientes nuevos propios de temporary_root se retiran al salir.
        with temporary_task(self.temporary_root) as folder:
            task = Path(folder)
            request = dict(source=str(source), hash=expected_hash, page=1, total_pages=total_pages, config=self.config)
            (task / 'request.json').write_text(json.dumps(request), encoding='utf8')
            helper = Path(__file__).with_name('page_process.py')
            env = dict(os.environ, OMP_THREAD_LIMIT='1', OPENBLAS_NUM_THREADS='1',
                       TEMP=str(task), TMP=str(task), TESSDATA_PREFIX=str(Path(self.config['runtime'])/'tessdata'))
            started = time.monotonic()
            process = subprocess.Popen([sys.executable, '-I', str(helper), str(task)],
                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        cwd=str(task), env=env, shell=False,
                        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            try:
                while process.poll() is None:
                    if cancel(): raise OCRFailure('CANCELADO')
                    if time.monotonic()-started > timeout: raise OCRFailure('TIEMPO_AGOTADO')
                    if sum(p.stat().st_size for p in task.iterdir() if p.is_file()) > MAX_TEMP:
                        raise OCRFailure('CUOTA_TEMPORAL')
                    time.sleep(.1)
                result_path = task / 'result.json'
                if process.returncode or not result_path.is_file(): raise OCRFailure('ERROR_OCR')
                if result_path.stat().st_size > MAX_RESULT: raise OCRFailure('RESULTADO_DEMASIADO_GRANDE')
                result = json.loads(result_path.read_text(encoding='utf8'))
                self.diagnostics = dict(python=result.get('python'),status=result.get('status'),
                                        elapsed_ms=int((time.monotonic()-started)*1000))
                if result.get('status') != 'OK': raise OCRFailure(result.get('status', 'ERROR_OCR'))
                if stamp(source) != before or digest(source) != expected_hash: raise OCRFailure('ORIGEN_OBSOLETO')
                text = result['text']
                words = result['words']
                if not isinstance(text, str) or len(text)>100_000 or len(words)>20_000:
                    raise OCRFailure('RESULTADO_DEMASIADO_GRANDE')
                return OCRPage(expected_hash, page, text, 'tesseract', self.config['engine_version'],
                               words=tuple(words), elapsed_ms=int((time.monotonic()-started)*1000),
                               configuration=dict({k:v for k,v in self.config.items() if k!='runtime'},
                                                  physical_total=total_pages,orientation=result.get('orientation',dict(status='unconfirmed',rotation_cw=0))))
            finally:
                if process.poll() is None: process.kill()
                process.wait(timeout=10)
