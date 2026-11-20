"""Versiones declarativas inmutables, simulación y publicación explícita.

No convierte Access ni entrena modelos. Se invoca por el escritor único.
Los textos de prueba son privados y requieren anonimización/revisión humana.
"""
import copy,json,re,time
from .rules import canonical_hash,validate_set,RuleEngine,CODE,IDENT,exact
from .contracts import OCRPage
SCHEMA='''
CREATE TABLE IF NOT EXISTS ocr_rulesets(
 id TEXT PRIMARY KEY, state TEXT NOT NULL, payload TEXT NOT NULL, cases TEXT NOT NULL,
 catalog_hash TEXT NOT NULL, created REAL NOT NULL, author TEXT NOT NULL,
 review TEXT NOT NULL, tests TEXT, approved_by TEXT, predecessor TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS ocr_one_published ON ocr_rulesets(state) WHERE state='published';
CREATE TABLE IF NOT EXISTS ocr_ruleset_events(
 id INTEGER PRIMARY KEY,ruleset_id TEXT NOT NULL REFERENCES ocr_rulesets(id),
 action TEXT NOT NULL,actor TEXT NOT NULL,reason TEXT NOT NULL,created REAL NOT NULL);
CREATE TRIGGER IF NOT EXISTS ocr_rulesets_content_immutable BEFORE UPDATE OF payload,cases,catalog_hash,review,author,created ON ocr_rulesets
 BEGIN SELECT RAISE(ABORT,'Crear otra versión; el contenido histórico es inmutable'); END;
CREATE TRIGGER IF NOT EXISTS ocr_rulesets_no_delete BEFORE DELETE ON ocr_rulesets
 BEGIN SELECT RAISE(ABORT,'Conservar versiones históricas'); END;
'''
def initialize(db):
    if db.in_transaction:raise ValueError('Inicializar fuera de transacción.')
    db.executescript(SCHEMA)

def evaluation_summary(results):
    matrix={};classes={};answered=correct=0
    for r in results:
        actual=r['expected'] or 'DESCONOCIDO';predicted=r['predicted'] or 'ABSTENCION'
        key=(actual,predicted);matrix[key]=matrix.get(key,0)+1
        if r['predicted']:
            answered+=1;correct+=int(r['predicted']==r['expected'])
        for code in {r['expected'],r['predicted']}-{None}:
            c=classes.setdefault(code,dict(code=code,reference=0,predicted=0,correct=0))
            c['reference']+=int(r['expected']==code);c['predicted']+=int(r['predicted']==code)
            c['correct']+=int(r['expected']==code and r['predicted']==code)
    return dict(total=len(results),answered=answered,correct=correct,abstained=len(results)-answered,
                classes=sorted(classes.values(),key=lambda c:c['code']),
                matrix=[dict(expected=a,predicted=p,count=n) for (a,p),n in sorted(matrix.items())],
                sources={s:sum(r['source']==s for r in results) for s in sorted({r['source'] for r in results})})

def validate_bundle(bundle,catalog):
    exact(bundle,('rules','cases'))
    rules=copy.deepcopy(bundle['rules']);validate_set(rules)
    codes={c['code'] for c in catalog}
    for rule in rules:
        if rule['target_code'] not in codes:raise ValueError('Código fuera del catálogo vigente.')
        if rule['source']['type']=='synthetic_test' or rule['source']['validation_status']!='validated':
            raise ValueError('Solo orígenes revisados; las reglas sintéticas o Access pendiente se simulan fuera de publicación.')
        rule['status']='published'  # Contenido final congelado; el estado del conjunto controla su uso.
    cases=bundle['cases']
    if not isinstance(cases,list) or not 2<=len(cases)<=200:raise ValueError('Incluye de 2 a 200 casos anonimizados.')
    byid={}
    for c in cases:
        exact(c,('id','pages','expected_code','expected_abstention','group','source'))
        if not isinstance(c['id'],str) or not IDENT.fullmatch(c['id']) or c['id'] in byid:raise ValueError('ID de caso inválido o duplicado.')
        if not isinstance(c['group'],str) or not IDENT.fullmatch(c['group']):raise ValueError('Grupo anónimo requerido; no escribir nombres.')
        if c['source'] not in ('invented','reviewed_anonymous'):raise ValueError('Declara si el caso es inventado o revisado anónimo.')
        if c['expected_code'] is not None and c['expected_code'] not in codes:raise ValueError('Código esperado no vigente.')
        if c['expected_code'] is not None and c['expected_abstention'] is not None:raise ValueError('Código o abstención, no ambos.')
        if c['expected_code'] is None and c['expected_abstention'] not in ('SIN_TEXTO','EVIDENCIA_INSUFICIENTE','EMPATE','CONFLICTO','CONFLICTO_MULTIPAGINA'):
            raise ValueError('Indica el motivo de abstención esperado.')
        if not isinstance(c['pages'],list) or not 1<=len(c['pages'])<=10 or any(not isinstance(p,str) or len(p)>20000 for p in c['pages']):raise ValueError('Páginas de texto fuera de límite.')
        byid[c['id']]=c
    for rule in rules:
        if any(k not in byid for k in rule['tests']):raise ValueError('Faltan casos referenciados por una regla.')
        linked=[byid[k] for k in rule['tests']]
        if not any(c['expected_code']==rule['target_code'] for c in linked) or not any(c['expected_code']!=rule['target_code'] for c in linked):raise ValueError('Cada regla necesita caso positivo y negativo.')
    encoded=json.dumps(bundle,ensure_ascii=False,allow_nan=False)
    if len(encoded)>500000:raise ValueError('Máximo 500,000 caracteres por versión.')
    # Barrera conservadora adicional, nunca reemplaza la revisión humana.
    if re.search(r'\b[A-Z]{4}\d{6}[A-Z0-9]{8}\b|\b[A-Z]{3,4}\d{6}[A-Z0-9]{3}\b|[\w.+-]+@[\w.-]+\.[A-Z]{2,}|[A-Z]:\\|(?:NOMBRE|DOMICILIO|TELEFONO)\s*:',encoded,re.I):
        raise ValueError('Posible dato personal o ruta privada. Anonimiza antes de guardar.')
    return rules,cases

class Governance:
    def __init__(self,db):self.db=db
    def event(self,ident,action,actor,reason):
        self.db.execute('INSERT INTO ocr_ruleset_events(ruleset_id,action,actor,reason,created) VALUES(?,?,?,?,?)',(ident,action,actor,reason,time.time()))
    def row(self,ident):
        cur=self.db.execute('SELECT * FROM ocr_rulesets WHERE id=?',(ident,));r=cur.fetchone()
        if not r:raise ValueError('Versión inexistente.')
        return dict(zip([d[0] for d in cur.description],r))
    def draft(self,bundle,catalog,actor,review):
        if not review.strip() or len(review)>500:raise ValueError('Describe la revisión y anonimización.')
        rules,cases=validate_bundle(bundle,catalog);ch=canonical_hash(catalog)
        ident=canonical_hash(dict(rules=rules,cases=cases,catalog=ch))
        if self.db.execute('SELECT 1 FROM ocr_rulesets WHERE id=?',(ident,)).fetchone():return ident
        with self.db:
            self.db.execute('INSERT INTO ocr_rulesets VALUES(?,?,?,?,?,?,?,?,?,?,?)',(ident,'draft',json.dumps(rules),json.dumps(cases),ch,time.time(),actor,review,None,None,None))
            self.event(ident,'draft',actor,review)
        return ident
    def test(self,ident,catalog,actor):
        r=self.row(ident)
        if r['state'] not in ('draft','tested'):raise ValueError('Prueba un borrador; no editar una versión aprobada.')
        if r['catalog_hash']!=canonical_hash(catalog):raise ValueError('Cambió el catálogo; crea otra versión.')
        rules=json.loads(r['payload']);cases={c['id']:c for c in json.loads(r['cases'])}
        active=self.db.execute("SELECT id,tests FROM ocr_rulesets WHERE state='published'").fetchone()
        previous=active[0] if active else None
        # Preservar regresiones publicadas. Reutilizar un ID con otra expectativa se rechaza.
        if active:
            for c in json.loads(active[1])['evaluated_cases']:
                if c['id'] in cases and cases[c['id']]!=c:raise ValueError('Un caso publicado cambió; conserva su ID/contenido y revisa la regresión.')
                cases[c['id']]=c
        if len(cases)>200:raise ValueError('Límite de regresiones; revisión técnica requerida.')
        results=[];deadline=time.monotonic()+3
        codes=sorted(c['code'] for c in catalog if CODE.fullmatch(c['code']))
        for c in cases.values():
            if time.monotonic()>deadline:raise ValueError('Simulación excede el límite; reduce el conjunto de revisión.')
            pages=[OCRPage('0'*64,i+1,t,'reference','1') for i,t in enumerate(c['pages'])]
            out=RuleEngine().suggest(pages,rules,codes)
            predicted=out.candidates[0].code if len(out.candidates)==1 and not out.abstention else None
            results.append(dict(id=c['id'],expected=c['expected_code'],predicted=predicted,abstention=out.abstention,passed=predicted==c['expected_code'] and out.abstention==c['expected_abstention'],source=c['source']))
        # Cada frase debe reconocer su propio positivo, no depender de otra regla.
        for rule in rules:
            positives=[cases[k] for k in rule['tests'] if cases[k]['expected_code']==rule['target_code']]
            if not any((lambda out:not out.abstention and bool(out.candidates) and out.candidates[0].code==rule['target_code'])(RuleEngine().suggest([OCRPage('0'*64,i+1,t,'reference','1') for i,t in enumerate(c['pages'])],[rule],codes)) for c in positives):
                raise ValueError('Una regla no reconoce sus propios casos positivos.')
        report=dict(passed=sum(x['passed'] for x in results),total=len(results),results=results,evaluated_cases=list(cases.values()),dataset_hash=canonical_hash(list(cases.values())),catalog_hash=r['catalog_hash'],previous=previous,real_accuracy=None)
        report['metrics']=evaluation_summary(results)
        with self.db:
            self.db.execute("UPDATE ocr_rulesets SET state='tested',tests=?,predecessor=? WHERE id=?",(json.dumps(report),previous,ident))
            self.event(ident,'test',actor,'%d/%d casos de referencia'%(report['passed'],report['total']))
        return report
    def transition(self,ident,action,catalog,actor,reason):
        if not reason.strip() or len(reason)>500:raise ValueError('Indica motivo de la acción.')
        r=self.row(ident)
        if action=='retire':
            if r['state']!='published':raise ValueError('Solo retirar una versión publicada.')
            with self.db:
                self.db.execute("UPDATE ocr_rulesets SET state='retired' WHERE id=?",(ident,));self.event(ident,action,actor,reason)
            return
        if action not in ('approve','publish'):raise ValueError('Acción desconocida.')
        if r['state']!=('tested' if action=='approve' else 'approved'):raise ValueError('Completa borrador, pruebas y aprobación en ese orden.')
        report=json.loads(r['tests'] or '{}')
        if not report.get('total') or report['passed']!=report['total']:raise ValueError('Hay pruebas fallidas; no publicar.')
        active=self.db.execute("SELECT id FROM ocr_rulesets WHERE state='published'").fetchone()
        if (active[0] if active else None)!=r['predecessor'] or r['catalog_hash']!=canonical_hash(catalog):raise ValueError('Cambió el conjunto o catálogo desde las pruebas; prepara otra versión.')
        with self.db:
            if action=='publish' and active:
                self.db.execute("UPDATE ocr_rulesets SET state='retired' WHERE id=?",(active[0],));self.event(active[0],'superseded',actor,'Sustituida por '+ident)
            self.db.execute('UPDATE ocr_rulesets SET state=?,approved_by=? WHERE id=?',('approved' if action=='approve' else 'published',actor if action=='approve' else r['approved_by'],ident))
            self.event(ident,action,actor,reason)
