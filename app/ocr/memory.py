"""Memoria local de decisiones humanas. No entrena ni publica reglas.

Solo vocabulario documental cerrado: nunca guardar texto OCR completo, nombres,
identificadores o cifras como características aprendidas. Si falta evidencia,
abstenerse. La similitud es un criterio mecánico, no una probabilidad calibrada.
"""
from contextlib import contextmanager
import json
import re
import time
import unicodedata
import uuid
from .rules import canonical_hash
from .policy import compatible_pages

VERSION='document-heading-memory-2-first-page-orientation1'
# Vocabulario revisado de tipos y atributos documentales; no extraer nombres del
# texto ni ampliar automáticamente este vocabulario con palabras desconocidas.
VOCAB=set('ACTA NACIMIENTO MATRIMONIO DEFUNCION DIVORCIO ADOPCION REGISTRO FEDERAL CONTRIBUYENTES CLAVE UNICA POBLACION CURP RFC CONSTANCIA SITUACION FISCAL IDENTIFICACION OFICIAL CREDENCIAL ELECTOR PASAPORTE TITULO CEDULA PROFESIONAL CERTIFICADO ESTUDIOS EDUCACION PRIMARIA SECUNDARIA BACHILLERATO LICENCIATURA MAESTRIA DOCTORADO DIPLOMA CARTA PASANTE CALIFICACIONES SERVICIO SOCIAL COMPROBANTE DOMICILIO RECIBO PAGO NOMINA ESTADO CUENTA BANCARIA CONTRATO NOMBRAMIENTO PERSONAL BASE INTERINO DEFINITIVO TEMPORAL PROVISIONAL ALTA BAJA CAMBIO ADSCRIPCION MOVIMIENTO MOVIMIENTOS SEGURIDAD SOCIAL ISSSTE IMSS LICENCIA MEDICA ADMINISTRATIVA GOCE SUELDO SIN CON PERMISO INCAPACIDAD DIAS ECONOMICOS SOLICITUD AUTORIZACION NEGATIVA NO HOJA UNICA SERVICIOS FORMATO UNICO PERSONAL TRABAJO LABORAL ANTIGUEDAD JUBILACION PENSION RENUNCIA FINIQUITO REINGRESO PRORROGA COMISION SINDICAL SALUD APTITUD MEDICO CLINICO CERTIFICACION EVALUACION DESEMPENO CURSO CAPACITACION RECONOCIMIENTO MERITO DECLARACION PATRIMONIAL COMPATIBILIDAD EMPLEO ACUERDO RESOLUCION OFICIO SANCION ADMINISTRATIVA COMPARECENCIA NOTIFICACION ESTIMULO PREMIO BENEFICIARIOS DESIGNACION TESTAMENTO CURRICULUM SOLICITUD INGRESO CONSTANCIA NO INHABILITACION ANTECEDENTES PENALES LIBERACION CARTILLA MILITAR ACTUALIZACION DATOS CLABE BANCO'.split())
ALIASES={'SERVICIO':'SERVICIOS','TITULOS':'TITULO','CEDULAS':'CEDULA','CONSTANCIAS':'CONSTANCIA'}
SCHEMA='''
CREATE TABLE IF NOT EXISTS ocr_decisions(
 id TEXT PRIMARY KEY, ticket TEXT UNIQUE NOT NULL, work INTEGER NOT NULL, file_id INTEGER NOT NULL,
 version_id TEXT, original_hash TEXT NOT NULL, code TEXT, action TEXT NOT NULL,
 actor TEXT NOT NULL, created REAL NOT NULL, suggestion_id TEXT, remember INTEGER NOT NULL,
 job_id TEXT, learning_state TEXT NOT NULL, catalog_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ocr_examples(
 id TEXT PRIMARY KEY, decision_id TEXT UNIQUE NOT NULL REFERENCES ocr_decisions(id),
 file_id INTEGER NOT NULL, version_id TEXT, original_hash TEXT NOT NULL, code TEXT NOT NULL,
 catalog_hash TEXT NOT NULL, features TEXT NOT NULL, features_hash TEXT NOT NULL,
 feature_version TEXT NOT NULL, actor TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL);
CREATE INDEX IF NOT EXISTS ocr_examples_active ON ocr_examples(active,code);
CREATE TABLE IF NOT EXISTS ocr_memory_events(
 id INTEGER PRIMARY KEY, example_id TEXT, decision_id TEXT, action TEXT NOT NULL,
 actor TEXT NOT NULL, reason TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS ocr_suggestions(
 id TEXT PRIMARY KEY, job_id TEXT NOT NULL, file_id INTEGER NOT NULL, expected TEXT NOT NULL,
 catalog_hash TEXT NOT NULL, rules_hash TEXT NOT NULL, memory_hash TEXT NOT NULL,
 payload TEXT NOT NULL, created REAL NOT NULL);
'''


class NestedConnection:
    """Permite que CodingService conserve sus with db sin confirmar a medias."""
    def __init__(self,db): self.db=db
    def __getattr__(self,name): return getattr(self.db,name)
    def __enter__(self): return self
    def __exit__(self,*args): return False
    def commit(self): raise ValueError('La transacción completa se confirma al finalizar la decisión.')
    def rollback(self): raise ValueError('La transacción completa se revierte al finalizar la decisión.')


@contextmanager
def atomic_store(store):
    db=store.db
    if db.in_transaction: raise ValueError('Hay otra transacción activa.')
    db.execute('BEGIN IMMEDIATE');store.db=NestedConnection(db)
    try:
        yield
        db.commit()
    except BaseException:db.rollback();raise
    finally:store.db=db


def initialize(db):
    if db.in_transaction:raise ValueError('Inicialización fuera de una transacción.')
    db.executescript(SCHEMA)


def catalog_snapshot(rows):
    # Incluye semántica y ámbito, no atajos/preferencias de presentación.
    return sorted([dict(code=r['codigo'],title=r['titulo'],folder=r.get('carpeta',''),
                        description=r.get('descripcion') or '') for r in rows],key=lambda r:r['code'])


def features(pages):
    if not compatible_pages(pages):return []
    result=[]
    for page in pages:
        tokens=[];pairs=set()
        for line in page.text.splitlines()[:8]:
            text=''.join(c for c in unicodedata.normalize('NFKD',line.upper()) if not unicodedata.combining(c))
            # Evitar líneas nominativas y códigos personales aunque estén mezclados.
            if re.search(r'\b(NOMBRE|APELLIDO|DOMICILIO|DIRECCION|TELEFONO|CORREO|FOLIO)\s*:',text) or re.search(r'\b[A-Z]{4}\d{6}[A-Z0-9]{8}\b|\b[A-Z]{3,4}\d{6}[A-Z0-9]{3}\b',text):continue
            words=[ALIASES.get(w,w) for w in re.findall(r'\b[A-Z]{2,25}\b',text)]
            known=[w for w in words if w in VOCAB]
            if len(set(known))<2:continue
            tokens.extend(known)
            pairs.update(a+' '+b for a,b in zip(known,known[1:]) if a!=b)
        if len(set(tokens))>=2 and pairs:
            result.append(dict(page=page.page,tokens=sorted(set(tokens))[:60],pairs=sorted(pairs)[:60]))
    return result


def similarity(a,b):
    ta,tb=set(a['tokens']),set(b['tokens']);pa,pb=set(a['pairs']),set(b['pairs'])
    if len(ta&tb)<2 or not pa&pb:return 0.0
    # Todas las palabras negativas deben coincidir: no confundir CON/SIN/NO.
    if ta&{'NO','SIN','NEGATIVA'} != tb&{'NO','SIN','NEGATIVA'}:return 0.0
    return .5*len(ta&tb)/len(ta|tb)+.5*len(pa&pb)/len(pa|pb)


class Memory:
    def __init__(self,db):self.db=db

    def record(self,ticket,work,row,code,action,actor,catalog_hash,remember,job_id=None,suggestion_id=None):
        old=self.db.execute('SELECT id FROM ocr_decisions WHERE ticket=?',(ticket,)).fetchone()
        if old:return old[0]
        ident=uuid.uuid4().hex
        self.db.execute('INSERT INTO ocr_decisions VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (ident,ticket,work,row['id'],row['version_id'],row['hash_actual'],code,action,
                         actor,time.time(),suggestion_id,int(remember),job_id,('pending' if job_id else 'not_queued') if remember else 'not_requested',catalog_hash))
        # Una corrección nueva retira el ejemplo del mismo archivo; preserva historial.
        if action in ('manual','accept','correct'):
            self.db.execute("UPDATE ocr_decisions SET learning_state='superseded' WHERE file_id=? AND id<>? AND learning_state='pending'",(row['id'],ident))
            for example in self.db.execute('SELECT id FROM ocr_examples WHERE file_id=? AND active=1',(row['id'],)).fetchall():
                self.retire(example[0],actor,'Nueva decisión sobre el documento')
        return ident

    def learn(self,decision_id,pages,current_row):
        d=self.db.execute('SELECT * FROM ocr_decisions WHERE id=?',(decision_id,)).fetchone()
        if not d:raise ValueError('Decisión inexistente.')
        # Índices fijados por esquema de arriba; usar una proyección explícita.
        d=self.db.execute('SELECT file_id,version_id,original_hash,code,actor,remember,learning_state,catalog_hash FROM ocr_decisions WHERE id=?',(decision_id,)).fetchone()
        if d[6]!='pending':return False
        if not d[5] or [current_row['id'],current_row['version_id'],current_row['hash_actual'],current_row['codigo']]!=list(d[:4]) or not current_row['activo']:
            self.db.execute("UPDATE ocr_decisions SET learning_state='obsolete' WHERE id=?",(decision_id,));return False
        found=features(pages)
        if not found:
            self.db.execute("UPDATE ocr_decisions SET learning_state='insufficient' WHERE id=?",(decision_id,));return False
        if self.db.execute('SELECT count(*) FROM ocr_examples').fetchone()[0]>=5000:
            self.db.execute("UPDATE ocr_decisions SET learning_state='quota' WHERE id=?",(decision_id,));return False
        ident=uuid.uuid4().hex
        self.db.execute('INSERT INTO ocr_examples VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
            (ident,decision_id,d[0],d[1],d[2],d[3],d[7],json.dumps(found),canonical_hash(found),VERSION,d[4],1,time.time()))
        self.db.execute("UPDATE ocr_decisions SET learning_state='learned' WHERE id=?",(decision_id,))
        self.event(ident,decision_id,'learn',d[4],'Encabezado documental de decisión consciente')
        return True

    def event(self,example,decision,action,actor,reason):
        self.db.execute('INSERT INTO ocr_memory_events(example_id,decision_id,action,actor,reason,created) VALUES(?,?,?,?,?,?)',
                        (example,decision,action,actor,reason,time.time()))

    def retire(self,ident,actor,reason):
        if not isinstance(reason,str) or not reason.strip() or len(reason)>500:raise ValueError('Indica un motivo breve.')
        row=self.db.execute('SELECT decision_id,active FROM ocr_examples WHERE id=?',(ident,)).fetchone()
        if not row:raise ValueError('Ejemplo inexistente.')
        if not row[1]:return False
        self.db.execute('UPDATE ocr_examples SET active=0 WHERE id=?',(ident,))
        self.event(ident,row[0],'retire',actor,reason)
        return True

    def suggest(self,pages,catalog_hash,active_codes,exclude_file=None,eligible=None):
        deadline=time.monotonic()+.75
        target=features(pages);found={};limited=False
        rows=self.db.execute('SELECT id,file_id,code,features,features_hash FROM ocr_examples WHERE active=1 AND catalog_hash=? AND feature_version=? ORDER BY id LIMIT 5000',(catalog_hash,VERSION)).fetchall()
        for ident,file_id,code,payload,h in rows:
            if time.monotonic()>=deadline:limited=True;break
            if eligible is not None and ident not in eligible:continue
            if file_id==exclude_file or code not in active_codes:continue
            stored=json.loads(payload)
            for page in target:
                if time.monotonic()>=deadline:limited=True;break
                score=0
                for s in stored:
                    if time.monotonic()>=deadline:limited=True;break
                    score=max(score,similarity(page,s))
                if score<.72:continue
                entry=found.setdefault(code,dict(code=code,score=0,source='memory',examples=[],evidence=[]))
                entry['score']=max(entry['score'],round(score,3))
                if ident not in entry['examples'] and len(entry['examples'])<20:entry['examples'].append(ident)
                evidence=dict(page=page['page'],terms=page['tokens'])
                if evidence not in entry['evidence'] and len(entry['evidence'])<10:entry['evidence'].append(evidence)
        candidates=sorted(found.values(),key=lambda x:(-x['score'],x['code']))[:3]
        reason=None if len(found)==1 else ('CONFLICTO_EJEMPLOS' if len(found)>1 else 'SIN_EJEMPLO_SIMILAR')
        if limited:candidates=[];reason='LIMITE_TIEMPO'
        return dict(candidates=candidates,abstention=reason,memory_hash=canonical_hash([(r[0],r[4]) for r in rows if eligible is None or r[0] in eligible]),feature_version=VERSION)
