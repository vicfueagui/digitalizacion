"""Importación transaccional de BORRADORES, por conexión del escritor existente.

No se importa desde el arranque ni se modifica el catálogo. Inicializar únicamente
en la candidata y por migración explícita; nunca abrir una segunda conexión de
negocio desde un worker. Este repositorio histórico no publica. La publicación
revisada de paquetes rules + cases corresponde a Governance y ocr_rulesets;
la estación no consume ocr_drafts directamente.
"""
import json
from datetime import datetime, timezone
from .rules import canonical_hash, validate_set

SCHEMA='''
CREATE TABLE IF NOT EXISTS ocr_imports(
 id TEXT PRIMARY KEY, source_sha256 TEXT NOT NULL, payload_sha256 TEXT NOT NULL,
 catalog_sha256 TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('draft','reverted')),
 actor TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ocr_drafts(
 import_id TEXT NOT NULL REFERENCES ocr_imports(id), rule_id TEXT NOT NULL,
 source_key TEXT NOT NULL, payload TEXT NOT NULL, payload_sha256 TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('draft','quarantined')),
 reason TEXT, PRIMARY KEY(import_id,rule_id));
CREATE TABLE IF NOT EXISTS ocr_knowledge_events(
 id INTEGER PRIMARY KEY, import_id TEXT NOT NULL REFERENCES ocr_imports(id),
 action TEXT NOT NULL, actor TEXT NOT NULL, created_at TEXT NOT NULL, detail TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS ocr_drafts_immutable_update BEFORE UPDATE ON ocr_drafts
 BEGIN SELECT RAISE(ABORT,'Historical draft is immutable; create a new import'); END;
CREATE TRIGGER IF NOT EXISTS ocr_drafts_immutable_delete BEFORE DELETE ON ocr_drafts
 BEGIN SELECT RAISE(ABORT,'Historical draft is immutable'); END;
'''

def initialize_candidate(connection):
    if connection.in_transaction:raise ValueError('Inicialización fuera de una transacción activa.')
    connection.executescript(SCHEMA)

def stamp():return datetime.now(timezone.utc).isoformat()

class KnowledgeRepository:
    def __init__(self,connection):self.db=connection

    def preview(self,source_sha256,rules,active_codes):
        import re
        if not isinstance(source_sha256,str) or not re.fullmatch('[0-9a-f]{64}',source_sha256):raise ValueError('Huella de fuente inválida.')
        validate_set(rules)
        catalog=sorted(set(active_codes));catalog_hash=canonical_hash(catalog)
        payload=canonical_hash(rules)
        ident=canonical_hash(dict(source=source_sha256,payload=payload,catalog=catalog_hash))
        old=self.db.execute('SELECT state FROM ocr_imports WHERE id=?',(ident,)).fetchone()
        if old:
            state=old[0]
            return dict(id=ident,source=source_sha256,payload=payload,catalog=catalog_hash,
                        created=0,quarantined=0,conflicts=0,unchanged=len(rules),reverted=state=='reverted',entries=[])
        existing={row[0]:row[1] for row in self.db.execute('''SELECT d.rule_id,d.payload_sha256 FROM ocr_drafts d
            JOIN ocr_imports i ON i.id=d.import_id WHERE i.state='draft' AND d.status='draft' ''')}
        semantics={};entries=[];created=quarantined=conflicts=0
        for r in rules:
            reason=None;h=canonical_hash(r)
            semantic=canonical_hash(r['conditions'])
            key=(r['source']['object_name'],r['source']['source_key'])
            if r['rule_id'] in existing and existing[r['rule_id']]!=h:reason='REGLA_EXISTENTE_REQUIERE_RESOLUCION';conflicts+=1
            elif semantic in semantics:reason='CONDICIONES_DUPLICADAS_REQUIEREN_REVISION';conflicts+=1
            elif key in (tuple(e['source_key']) for e in entries):reason='CLAVE_ORIGEN_DUPLICADA';conflicts+=1
            elif r['target_code'] not in catalog:reason='CODIGO_NO_VIGENTE'
            elif r['source']['type'].startswith('access_') and r['source']['database_sha256']!=source_sha256:reason='ORIGEN_DISCREPANTE'
            elif r['source']['validation_status']!='validated' and r['source']['type']!='synthetic_test':reason='ORIGEN_NO_VALIDADO'
            semantics[semantic]=r['target_code']
            if reason:quarantined+=1
            else:created+=1
            entries.append(dict(rule_id=r['rule_id'],source_key=list(key),payload=r,sha256=h,
                                status='quarantined' if reason else 'draft',reason=reason))
        return dict(id=ident,source=source_sha256,payload=payload,catalog=catalog_hash,created=created,
                    quarantined=quarantined,conflicts=conflicts,unchanged=0,reverted=False,entries=entries)

    def apply(self,source_sha256,rules,active_codes,reviewed_preview_hash,actor):
        if not isinstance(actor,str) or not actor.strip() or len(actor)>100:raise ValueError('Falta responsable.')
        if self.db.in_transaction:raise ValueError('Usa una operación del escritor fuera de otra transacción.')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            preview=self.preview(source_sha256,rules,active_codes)
            if canonical_hash(preview)!=reviewed_preview_hash:raise ValueError('La propuesta cambió; revisa diferencias nuevamente.')
            if preview['conflicts']:raise ValueError('Hay colisiones que requieren resolución manual.')
            if preview['unchanged']:
                self.db.rollback();return preview
            self.db.execute('INSERT INTO ocr_imports VALUES(?,?,?,?,?,?,?)',
                (preview['id'],source_sha256,preview['payload'],preview['catalog'],'draft',actor,stamp()))
            for e in preview['entries']:
                self.db.execute('INSERT INTO ocr_drafts VALUES(?,?,?,?,?,?,?)',
                    (preview['id'],e['rule_id'],json.dumps(e['source_key']),json.dumps(e['payload'],ensure_ascii=False,sort_keys=True),e['sha256'],e['status'],e['reason']))
            self.db.execute('INSERT INTO ocr_knowledge_events(import_id,action,actor,created_at,detail) VALUES(?,?,?,?,?)',
                (preview['id'],'import_draft',actor,stamp(),json.dumps({k:preview[k] for k in ('created','quarantined','conflicts')})))
            self.db.commit();return preview
        except BaseException:
            self.db.rollback();raise

    def revert(self,ident,actor,reason):
        if not isinstance(actor,str) or not actor.strip() or not isinstance(reason,str) or not reason.strip() or len(reason)>500:raise ValueError('Indica responsable y motivo.')
        if self.db.in_transaction:raise ValueError('Otra transacción está activa.')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            row=self.db.execute('SELECT state FROM ocr_imports WHERE id=?',(ident,)).fetchone()
            if not row:raise ValueError('Importación inexistente.')
            if row[0]=='reverted':self.db.rollback();return False
            self.db.execute("UPDATE ocr_imports SET state='reverted' WHERE id=?",(ident,))
            self.db.execute('INSERT INTO ocr_knowledge_events(import_id,action,actor,created_at,detail) VALUES(?,?,?,?,?)',
                (ident,'revert_draft',actor,stamp(),reason))
            self.db.commit();return True
        except BaseException:self.db.rollback();raise

    def publish(self,*args,**kwargs):
        raise ValueError('Este repositorio solo importa borradores históricos. Usa Governance con casos, pruebas y aprobación humana para publicar un conjunto revisado.')
