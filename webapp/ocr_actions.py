"""Sugerencias y decisiones por el escritor único; código canónico intacto."""
from dataclasses import asdict
import json,time,uuid
from app.coding import CodingService
from app.integrations import Integrations
from app.ocr.jobs import Jobs
from app.ocr.memory import Memory,atomic_store,catalog_snapshot
from app.ocr.rules import canonical_hash,RuleEngine,CODE,ENGINE_VERSION
from app.ocr.normalization import VERSION as NORMALIZER_VERSION
from .ocr_service import expected,descriptor
from app.ocr.policy import SCOPE,PREPROCESSING,compatible_pages


def catalog(store):return catalog_snapshot(CodingService(store).catalog())


def remember(store,worker,ticket,work,row,actor,enabled,suggestion_id=None,action='manual'):
    """Dentro de atomic_store, después del servicio de codificación."""
    values=catalog(store);h=canonical_hash(values);job=None
    if enabled:
        try:
            q=Jobs(store.db);queued=q.enqueue(actor,work,row['id'],expected(row),worker.config_hash,1)
            # Nueva elección consciente permite reintentar la lectura recordada,
            # respetando el límite de intentos. No reintentar un código humano.
            if queued['state'] in ('failed','cancelled'):q.retry(queued['id'],actor)
            job=queued['id']
        except ValueError:pass  # Cuota/límite OCR no debe impedir el código humano.
    ident=Memory(store.db).record(ticket,work,row,row['codigo'],action,actor,h,enabled,job,suggestion_id)
    # Una página ya analizada no exige otra ejecución nativa para aprender.
    if job:
        try:pages=Jobs(store.db).results(job)
        except ValueError:pages=None
        if pages:Memory(store.db).learn(ident,pages,row)
    state=store.db.execute('SELECT learning_state FROM ocr_decisions WHERE id=?',(ident,)).fetchone()[0]
    return dict(decision=ident,learning=state)


def learn_finished(store,job_id):
    q=Jobs(store.db)
    if q.row(job_id)['total']!=1:raise ValueError('Alcance histórico incompatible; requiere análisis explícito de primera página.')
    pages=q.results(job_id)
    if not compatible_pages(pages):raise ValueError('Lectura histórica fuera del alcance vigente; requiere análisis explícito.')
    decisions=store.db.execute("SELECT id,file_id,catalog_hash FROM ocr_decisions WHERE job_id=? AND learning_state='pending'",(job_id,)).fetchall()
    if not decisions:return
    current_catalog=canonical_hash(catalog(store))
    with atomic_store(store):
        for ident,file_id,ch in decisions:
            if ch!=current_catalog:
                store.db.execute("UPDATE ocr_decisions SET learning_state='obsolete' WHERE id=?",(ident,));continue
            Memory(store.db).learn(ident,pages,CodingService(store).file(file_id))


def rules_snapshot(store,catalog_hash):
    """Distinguir ausencia de publicación de un catálogo posterior a la revisión."""
    if not store.db.execute("SELECT 1 FROM sqlite_master WHERE name='ocr_rulesets'").fetchone():
        return [],'none','SIN_REGLAS_ACTIVAS'
    row=store.db.execute("SELECT payload,id,catalog_hash FROM ocr_rulesets WHERE state='published' LIMIT 1").fetchone()
    if not row:return [],'none','SIN_REGLAS_ACTIVAS'
    if row[2]!=catalog_hash:return [],'none','CATALOGO_CAMBIADO'
    return json.loads(row[0]),row[1],None


def published_rules(store):
    rules,ident,_=rules_snapshot(store,canonical_hash(catalog(store)))
    return rules,ident


def suggestion(store,job_id,owner,admin=False,persist=True,config_hash=None):
    q=Jobs(store.db);public=q.public(job_id,owner,admin);job=q.row(job_id)
    if config_hash is not None and job['config_hash']!=config_hash:
        raise ValueError('Cambió la configuración OCR; analiza el TIFF nuevamente.')
    version=json.loads(job['expected']);source=descriptor(store,job['work'],job['file_id'],version)
    if job['total']!=1:raise ValueError('Lectura histórica incompatible; analiza la primera página nuevamente.')
    pages=q.results(job_id)
    if not compatible_pages(pages):raise ValueError('Lectura histórica incompatible; analiza la primera página nuevamente.')
    cats=catalog(store);ch=canonical_hash(cats);codes={c['code'] for c in cats}
    eligible={r[0] for r in store.db.execute('''SELECT e.id FROM ocr_examples e JOIN archivos_tiff a ON a.id=e.file_id
        WHERE a.version_id=e.version_id AND a.hash_actual=e.original_hash AND a.codigo=e.code AND a.activo=1''')}
    memory=Memory(store.db).suggest(pages,ch,codes,job['file_id'],eligible)
    rules,rules_id,rules_unavailable=rules_snapshot(store,ch)
    rule_result=RuleEngine().suggest(pages,rules,sorted(c for c in codes if CODE.fullmatch(c)),physical_total=source['pages']) if rules else None
    choices={c['code']:dict(c,title=next(v['title'] for v in cats if v['code']==c['code'])) for c in memory['candidates']}
    if rule_result:
        for c in rule_result.candidates:
            entry=choices.setdefault(c.code,dict(code=c.code,title=next(v['title'] for v in cats if v['code']==c.code),score=c.score,source='rule',examples=[],evidence=[]))
            entry['rules']=list(c.rule_ids)
            entry['rule_evidence']=[asdict(e) for e in c.evidence]
    reason=None if len(choices)==1 else ('CONFLICTO' if choices else 'SIN_EVIDENCIA_SUFICIENTE')
    if memory['abstention']=='CONFLICTO_EJEMPLOS':reason='CONFLICTO_EJEMPLOS'
    if memory['abstention']=='LIMITE_TIEMPO':reason='LIMITE_TIEMPO'
    if rule_result and rule_result.abstention and rule_result.candidates:reason=rule_result.abstention
    reading=dict(expected=1,physical_total=source['pages'],scope=SCOPE,orientation=pages[0].configuration.get('orientation',dict(status='unconfirmed',rotation_cw=0)),processed=len(pages),with_text=sum(bool(p.text.strip()) for p in pages),
                 empty_pages=[p.page for p in pages if not p.text.strip()])
    if not choices:
        if not reading['with_text']:reason='SIN_TEXTO'
        elif memory['abstention']!='LIMITE_TIEMPO':reason=(rule_result.abstention if rule_result else rules_unavailable) or reason
    payload=dict(candidates=list(choices.values())[:3],abstention=reason,can_auto_apply=False,
                 catalog_hash=ch,rules_hash=canonical_hash(rules),memory_hash=memory['memory_hash'],
                 job_id=job_id,file_id=job['file_id'],expected=version,normalizer_version=memory['feature_version'],
                 ruleset_id=rules_id,rule_engine_version=ENGINE_VERSION,rule_normalizer_version=NORMALIZER_VERSION,
                 ocr_hash=canonical_hash([asdict(p) for p in pages]),reading=reading,scope=SCOPE,preprocessing=PREPROCESSING,
                 rule_versions=[dict(id=r['rule_id'],revision=r['revision'],code=r['target_code']) for r in rules])
    ident=canonical_hash(payload)
    if persist:
        with store.db:
            store.db.execute('INSERT OR IGNORE INTO ocr_suggestions VALUES(?,?,?,?,?,?,?,?,?)',
                (ident,job_id,job['file_id'],json.dumps(version),ch,payload['rules_hash'],payload['memory_hash'],json.dumps(payload),time.time()))
    return dict(payload,id=ident,progress=public)


def decide(store,worker,values,work,actor,owner,admin=False):
    ident=values.get('suggestion');choice=values.get('choice');code=values.get('code')
    if choice not in ('accept','correct','reject','skip','report'):raise ValueError('Decisión inválida.')
    if values.get('confirmed') is not True:raise ValueError('Confirma la revisión de este TIFF.')
    old=store.db.execute('SELECT job_id,payload FROM ocr_suggestions WHERE id=?',(ident,)).fetchone()
    if not old:raise ValueError('Sugerencia inexistente; analiza nuevamente.')
    current=suggestion(store,old[0],owner,admin,persist=False,config_hash=worker.config_hash)
    if current['id']!=ident:raise ValueError('Cambió el catálogo, el documento o la memoria; revisa la sugerencia nueva.')
    job=Jobs(store.db).row(old[0])
    if job['work']!=work or current['expected']!=values.get('expected') or job['file_id']!=values.get('file_id'):
        raise ValueError('Selección o versión distinta.')
    if Integrations(store).current(work)['id']!=values.get('integration'):raise ValueError('Cambió la integración.')
    if choice=='accept' and (current['abstention'] or code not in {c['code'] for c in current['candidates']}):
        raise ValueError('La sugerencia necesita elección manual.')
    with atomic_store(store):
        coder=CodingService(store);before=coder.file(job['file_id'])
        if choice in ('accept','correct'):
            coder.assign(job['file_id'],code)
            row=coder.file(job['file_id'])
            recorded=remember(store,worker,values['ticket'],work,row,actor,values.get('remember') is True,ident,choice)
        else:
            row=before;recorded=remember(store,worker,values['ticket'],work,row,actor,False,ident,choice)
        store.audit('archivos_tiff',row['id'],'decisión OCR',dict(codigo=before['codigo'],version=before['version_id']),
                    dict(codigo=row['codigo'],version=row['version_id'],decision=recorded['decision'],suggestion=ident),
                    'Revisión humana OCR: '+choice)
        comment=values.get('comment','Revisión humana desde la estación de codificación.')
        if not isinstance(comment,str) or not comment.strip() or len(comment)>500:raise ValueError('Escribe un motivo breve, de hasta 500 caracteres.')
        Memory(store.db).event(None,recorded['decision'],'decision',actor,comment.strip())
    learning=recorded['learning']
    note={'learned':'Ejemplo recordado.','pending':'Lectura en cola para recordar el ejemplo.','not_queued':'Código guardado; OCR sin capacidad. Analiza y confirma después si deseas recordar el ejemplo.','insufficient':'Código guardado; no se encontró un encabezado suficiente para aprender.'}.get(learning,'Sin aprendizaje nuevo.')
    return dict(message='Decisión registrada. '+note,**recorded)
