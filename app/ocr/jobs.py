"""Cola y caché privadas en la conexión del escritor existente, sin hilos SQL.

Inicialización explícita de candidata. Las rutas y el texto OCR no salen del
servidor. No modifica catálogo, archivos, conteos, entregas o códigos.
"""
from contextlib import contextmanager
from dataclasses import asdict
import json
import time
import uuid
from .rules import canonical_hash
from .contracts import OCRPage

SCHEMA = '''
CREATE TABLE IF NOT EXISTS ocr_jobs(
 id TEXT PRIMARY KEY, request_key TEXT NOT NULL UNIQUE, owner TEXT NOT NULL,
 work INTEGER NOT NULL, file_id INTEGER NOT NULL, expected TEXT NOT NULL,
 config_hash TEXT NOT NULL, state TEXT NOT NULL,
 total INTEGER NOT NULL, completed INTEGER NOT NULL DEFAULT 0,
 attempts INTEGER NOT NULL DEFAULT 0, lease TEXT, error TEXT,
 created REAL NOT NULL, updated REAL NOT NULL);
CREATE INDEX IF NOT EXISTS ocr_jobs_pending ON ocr_jobs(state,created);
CREATE TABLE IF NOT EXISTS ocr_page_cache(
 cache_key TEXT PRIMARY KEY, payload TEXT NOT NULL, bytes INTEGER NOT NULL,
 created REAL NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS ocr_job_pages(
 job_id TEXT NOT NULL REFERENCES ocr_jobs(id), page INTEGER NOT NULL,
 cache_key TEXT NOT NULL, PRIMARY KEY(job_id,page));
CREATE TABLE IF NOT EXISTS ocr_job_events(
 id INTEGER PRIMARY KEY, job_id TEXT NOT NULL REFERENCES ocr_jobs(id),
 action TEXT NOT NULL, actor TEXT NOT NULL, created REAL NOT NULL, detail TEXT NOT NULL);
'''
ACTIVE = ('queued','running')
TTL = 7*24*3600
MAX_CACHE_BYTES = 128*1024*1024


def initialize_candidate(db):
    if db.in_transaction: raise ValueError('Inicializar fuera de otra transacción.')
    db.executescript(SCHEMA)


class Jobs:
    def __init__(self, connection, clock=time.time):
        self.db, self.clock = connection, clock

    @contextmanager
    def transaction(self):
        if self.db.in_transaction:
            # Una decisión humana puede registrar código + aprendizaje en una
            # sola transacción externa. No confirmar esa transacción aquí.
            name='ocr_'+uuid.uuid4().hex
            self.db.execute('SAVEPOINT '+name)
            try:
                yield
                self.db.execute('RELEASE '+name)
            except BaseException:
                self.db.execute('ROLLBACK TO '+name);self.db.execute('RELEASE '+name);raise
            return
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def row(self, ident):
        cur = self.db.execute('SELECT * FROM ocr_jobs WHERE id=?',(ident,))
        data = cur.fetchone()
        if data is None: raise ValueError('Análisis inexistente.')
        return dict(zip([d[0] for d in cur.description], data))

    def event(self, ident, action, actor, detail=''):
        self.db.execute('INSERT INTO ocr_job_events(job_id,action,actor,created,detail) VALUES(?,?,?,?,?)',
                        (ident,action,actor,self.clock(),detail))

    def enqueue(self, owner, work, file_id, expected, config_hash, total):
        if not owner or len(str(owner))>100 or type(total) is not int or not 1<=total<=80:
            raise ValueError('Solicitud OCR inválida.')
        if not isinstance(expected,list) or len(expected)!=4: raise ValueError('Falta versión del documento.')
        key = canonical_hash([str(owner),work,file_id,expected,config_hash])
        with self.transaction():
            old = self.db.execute('SELECT id FROM ocr_jobs WHERE request_key=?',(key,)).fetchone()
            if old:
                previous=self.row(old[0])
                if previous['state']=='done':
                    try:self.results(old[0])
                    except ValueError:
                        # Petición nueva explícita después de la caducidad.
                        if self.db.execute("SELECT count(*) FROM ocr_jobs WHERE state IN ('queued','running')").fetchone()[0]>=32:
                            raise ValueError('La cola está llena.')
                        self.db.execute("UPDATE ocr_jobs SET state='queued',completed=0,attempts=0,error=NULL,updated=? WHERE id=?",(self.clock(),old[0]))
                        self.db.execute('DELETE FROM ocr_job_pages WHERE job_id=?',(old[0],))
                        self.event(old[0],'refresh_expired',str(owner))
                return self.public(old[0],str(owner))
            if self.db.execute("SELECT count(*) FROM ocr_jobs WHERE state IN ('queued','running')").fetchone()[0]>=32:
                raise ValueError('La cola tiene 32 documentos; espera a que termine alguno.')
            if self.db.execute('SELECT count(*) FROM ocr_jobs').fetchone()[0]>=5000:
                raise ValueError('Se alcanzó el límite de análisis de esta candidata.')
            ident=uuid.uuid4().hex
            self.db.execute('''INSERT INTO ocr_jobs(id,request_key,owner,work,file_id,expected,config_hash,
                state,total,created,updated) VALUES(?,?,?,?,?,?,?,'queued',?,?,?)''',
                (ident,key,str(owner),work,file_id,json.dumps(expected),config_hash,total,self.clock(),self.clock()))
            self.event(ident,'enqueue',str(owner))
            return self.public(ident,str(owner))

    def public(self, ident, owner, admin=False):
        row=self.row(ident)
        if row['owner']!=str(owner) and not admin: raise ValueError('Análisis ajeno.')
        return {k:row[k] for k in ('id','work','file_id','state','total','completed','attempts','error','updated')}

    def recover(self):
        """Solo al arranque, bajo bloqueo exclusivo de workspace y sin worker."""
        with self.transaction():
            ids=self.db.execute("SELECT id,attempts FROM ocr_jobs WHERE state='running'").fetchall()
            for ident,attempts in ids:
                self.db.execute('UPDATE ocr_jobs SET state=?,lease=NULL,error=?,updated=? WHERE id=?',
                    ('queued' if attempts<3 else 'failed','PROCESO_INTERRUMPIDO',self.clock(),ident))
                self.event(ident,'recover','system')
        return len(ids)

    def claim(self):
        with self.transaction():
            if self.db.execute("SELECT 1 FROM ocr_jobs WHERE state='running' LIMIT 1").fetchone(): return None
            row=self.db.execute("SELECT id FROM ocr_jobs WHERE state='queued' ORDER BY created,id LIMIT 1").fetchone()
            if row is None: return None
            lease=uuid.uuid4().hex
            self.db.execute("UPDATE ocr_jobs SET state='running',lease=?,attempts=attempts+1,error=NULL,updated=? WHERE id=?",
                            (lease,self.clock(),row[0]))
            self.event(row[0],'start','worker')
            return self.row(row[0])

    def current(self, ident, lease):
        row=self.row(ident)
        return row['state']=='running' and row['lease']==lease

    def cancel(self, ident, owner, admin=False):
        self.public(ident,owner,admin)
        with self.transaction():
            row=self.row(ident)
            if row['state'] not in ACTIVE: return False
            self.db.execute("UPDATE ocr_jobs SET state='cancelled',lease=NULL,error='CANCELADO',updated=? WHERE id=?",
                            (self.clock(),ident))
            self.event(ident,'cancel',str(owner))
        return True

    def retry(self, ident, owner, admin=False):
        self.public(ident,owner,admin)
        with self.transaction():
            row=self.row(ident)
            if row['state'] not in ('failed','cancelled') or row['attempts']>=3:
                raise ValueError('Este análisis no admite otro intento.')
            if self.db.execute("SELECT count(*) FROM ocr_jobs WHERE state IN ('queued','running')").fetchone()[0]>=32:
                raise ValueError('La cola está llena.')
            self.db.execute("UPDATE ocr_jobs SET state='queued',lease=NULL,error=NULL,updated=? WHERE id=?",(self.clock(),ident))
            self.event(ident,'retry',str(owner))

    def cached(self, key):
        row=self.db.execute('SELECT payload FROM ocr_page_cache WHERE cache_key=? AND expires>?',(key,self.clock())).fetchone()
        if not row: return None
        data=json.loads(row[0]);data['words']=tuple(data['words'])
        return OCRPage(**data)

    def save_page(self, ident, lease, page, key, result):
        payload=json.dumps(asdict(result),ensure_ascii=False,separators=(',',':'))
        size=len(payload.encode('utf8'))
        if size>2*1024*1024 or result.status!='OK': raise ValueError('Resultado OCR no almacenable.')
        with self.transaction():
            if not self.current(ident,lease): return False
            row=self.row(ident)
            if not 1<=page<=row['total'] or result.page!=page or result.original_hash!=json.loads(row['expected'])[1]:
                raise ValueError('Resultado ajeno al documento.')
            self.db.execute('DELETE FROM ocr_page_cache WHERE expires<=?',(self.clock(),))
            used=self.db.execute('SELECT coalesce(sum(bytes),0) FROM ocr_page_cache').fetchone()[0]
            # No borrar evidencia vigente de otros análisis para alojar uno nuevo.
            existing=self.db.execute('SELECT bytes FROM ocr_page_cache WHERE cache_key=?',(key,)).fetchone()
            if used+size-(existing[0] if existing else 0)>MAX_CACHE_BYTES: raise ValueError('CUOTA_CACHE')
            self.db.execute('INSERT OR REPLACE INTO ocr_page_cache VALUES(?,?,?,?,?)',
                            (key,payload,size,self.clock(),self.clock()+TTL))
            self.db.execute('INSERT OR REPLACE INTO ocr_job_pages VALUES(?,?,?)',(ident,page,key))
            count=self.db.execute('SELECT count(*) FROM ocr_job_pages WHERE job_id=?',(ident,)).fetchone()[0]
            self.db.execute('UPDATE ocr_jobs SET completed=?,updated=? WHERE id=?',(count,self.clock(),ident))
        return True

    def finish(self, ident, lease, error=None):
        with self.transaction():
            if not self.current(ident,lease): return False
            row=self.row(ident)
            if error is None and row['completed']!=row['total']: raise ValueError('Faltan páginas.')
            self.db.execute('UPDATE ocr_jobs SET state=?,lease=NULL,error=?,updated=? WHERE id=?',
                            ('failed' if error else 'done',error,self.clock(),ident))
            self.event(ident,'failed' if error else 'done','worker',error or '')
        return True

    def results(self, ident):
        row=self.row(ident)
        keys=self.db.execute('SELECT cache_key FROM ocr_job_pages WHERE job_id=? ORDER BY page',(ident,)).fetchall()
        values=[self.cached(k[0]) for k in keys]
        if row['state']!='done' or len(values)!=row['total'] or any(v is None for v in values):
            raise ValueError('Resultados incompletos o caducados; se requiere un nuevo análisis.')
        return values
