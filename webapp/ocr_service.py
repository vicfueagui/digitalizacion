"""Un worker OCR; todas las escrituras pasan por Engine.call.

Se habilita expresamente en demo o instalación con extensión OCR validada. La falta del motor no impide abrir ni codificar manualmente.
"""
import json
from pathlib import Path
import threading
import time
from app.coding import CodingService
from app.ocr.jobs import Jobs, initialize_candidate
from app.ocr.runtime import TesseractEngine, configuration, plain, page_key, OCRFailure, digest
from app.ocr.rules import canonical_hash
from app.ocr.policy import SCOPE,PREPROCESSING,compatible_pages


def expected(row):
    return [row['version_id'],row['hash_actual'],row['codigo'],row['activo']]


def descriptor(store, work, ident, version):
    coder=CodingService(store)
    row=coder.file(ident)
    if row['trabajo_id']!=work or not row['activo'] or expected(row)!=version:
        raise OCRFailure('ORIGEN_OBSOLETO')
    path=plain(coder.path(row['ruta']),store.workspace.root)
    return dict(path=str(path),hash=row['hash_actual'],version=row['version_id'],pages=row['paginas'])


class OCRService:
    def __init__(self, engine, config, mode="demo", recognizer=None, maintenance=False):
        self.engine=engine
        self.maintenance=maintenance
        self.config=config
        self.config_hash=canonical_hash({k:v for k,v in config.items() if k!='runtime'})
        self.stopped=threading.Event()
        self.wake=threading.Event()
        self.thread=None
        self.error=None
        self.cancelled_ids=set()
        self.cancel_lock=threading.Lock()
        temp=engine.workspace/'.web'/'ocr-tmp'
        temp.mkdir(exist_ok=True)
        # Un motor alternativo se integra por OCREngine.recognize, sin cambiar
        # la cola, las escrituras ni la política de aceptación humana.
        self.recognizer=recognizer if recognizer is not None else TesseractEngine(config,temp,engine.workspace)
        if mode=='operational':
            from app.ocr.schema import verify
            engine.call('ocr',lambda s:verify(s.db))
        else:
            engine.call('ocr',lambda s:initialize_candidate(s.db))
            from app.ocr.memory import initialize
            engine.call('ocr',lambda s:initialize(s.db))
            from app.ocr.governance import initialize as initialize_governance
            engine.call('ocr',lambda s:initialize_governance(s.db))
        # La comprobación del actualizador valida disponibilidad sin reanudar
        # tareas ni aprendizaje preexistentes. El arranque normal mantiene su flujo.
        if maintenance:return
        engine.call('ocr',lambda s:Jobs(s.db).recover())
        # Si el proceso cayó entre terminar OCR y aprender, reanudar la intención
        # humana persistida sin volver a codificar ni repetir una decisión.
        from .ocr_actions import learn_finished
        pending=engine.call('ocr',lambda s:[r[0] for r in s.db.execute("SELECT DISTINCT d.job_id FROM ocr_decisions d JOIN ocr_jobs j ON j.id=d.job_id WHERE d.learning_state='pending' AND j.state='done'")])
        for ident in pending:
            try:engine.call('ocr',lambda s:learn_finished(s,ident))
            except ValueError:pass  # Caché vencida: conservar intención, requiere análisis explícito.

    def start(self):
        self.thread=threading.Thread(target=self.run,name='OCR-local',daemon=True)
        self.thread.start()

    def close(self):
        self.stopped.set();self.wake.set()
        if self.thread: self.thread.join(timeout=65)
        if self.thread and self.thread.is_alive(): raise RuntimeError('OCR aún está cerrando; conservar workspace bloqueado.')

    def db(self, function):
        return self.engine.call('ocr',lambda s:function(Jobs(s.db)))

    def signal_cancel(self, ident):
        with self.cancel_lock:self.cancelled_ids.add(ident)

    def run(self):
        if self.maintenance:
            self.stopped.wait();return
        try:
            while not self.stopped.is_set():
                job=self.db(lambda q:q.claim())
                if job is None:
                    self.wake.wait(1);self.wake.clear();continue
                self.process(job)
                with self.cancel_lock:self.cancelled_ids.discard(job['id'])
        except Exception:
            # Sin detalles privados. Un reinicio explícito recupera la tarea.
            self.error='TRABAJADOR_DETENIDO'

    def process(self, job):
        ident,lease=job['id'],job['lease']
        version=json.loads(job['expected'])
        started=time.monotonic()
        def cancelled():
            # No bloquear el supervisor de timeout esperando al escritor SQLite.
            with self.cancel_lock:return self.stopped.is_set() or ident in self.cancelled_ids
        def check_source(store):
            return descriptor(store,job['work'],job['file_id'],version)
        try:
            if job['config_hash']!=self.config_hash or job['total']!=1: raise OCRFailure('CONFIGURACION_OBSOLETA')
            for page in (1,):
                if cancelled(): raise OCRFailure('CANCELADO')
                if not self.db(lambda q:q.current(ident,lease)):return
                if time.monotonic()-started>180: raise OCRFailure('TIEMPO_DOCUMENTO')
                source=self.engine.call('ocr',check_source)
                key=page_key(source['hash'],source['version'],page,self.config)
                result=self.db(lambda q:q.cached(key))
                if result is not None and not compatible_pages([result]):result=None
                if result is not None and digest(plain(source['path'],self.engine.workspace))!=source['hash']:
                    raise OCRFailure('ORIGEN_OBSOLETO')
                if result is None:
                    result=self.recognizer.recognize(dict(path=source['path'],hash=source['hash'],page=1,total_pages=source['pages']),
                        dict(cancel=cancelled,timeout=min(45,max(.1,180-(time.monotonic()-started)))))
                if not compatible_pages([result]):raise OCRFailure('CONFIGURACION_OBSOLETA')
                def save(store):
                    check_source(store)
                    return Jobs(store.db).save_page(ident,lease,page,key,result)
                if not self.engine.call('ocr',save): return
            def finish(store):
                check_source(store)
                return Jobs(store.db).finish(ident,lease)
            self.engine.call('ocr',finish)
            from .ocr_actions import learn_finished
            self.engine.call('ocr',lambda s:learn_finished(s,ident))
        except OCRFailure as exc:
            if self.stopped.is_set(): return  # El arranque siguiente recupera la lease.
            self.db(lambda q:q.finish(ident,lease,str(exc)))
        except Exception:
            self.db(lambda q:q.finish(ident,lease,'ERROR_OCR'))


def attach(engine, maintenance=False):
    engine.ocr=None
    engine.ocr_error=None
    try:
        from .ocr_activation import load_configuration
        loaded=load_configuration(engine.workspace)
        if loaded is None:return
        config,mode=loaded
        engine.ocr=OCRService(engine,config,mode,maintenance=maintenance)
        engine.ocr.start()
    except OCRFailure as error:
        engine.ocr=None
        from .ocr_diagnostics import unavailable
        engine.ocr_error=unavailable(str(error))[0]
    except FileNotFoundError:
        engine.ocr=None
        engine.ocr_error='MOTOR_NO_ENCONTRADO'
    except (ValueError,TypeError,KeyError):
        engine.ocr=None
        engine.ocr_error='CONFIGURACION_INVALIDA'
    except Exception:
        engine.ocr=None
        engine.ocr_error='OCR_NO_DISPONIBLE'
