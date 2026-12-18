"""Reglas acotadas y deterministas. No ejecuta regex, SQL ni código externo.

Las condiciones ALL/ANY se satisfacen en una MISMA página. NONE puede vetar
cualquier página del documento. Distintas clases/páginas siempre se abstienen;
prioridad ordena alternativas, nunca oculta conflictos. Puntos no son probabilidad.
"""
import hashlib
import json
import re
from datetime import datetime
from time import monotonic
from .contracts import Candidate, Classifier, Evidence, Suggestion
from .normalization import VERSION, normalize, phrase

ENGINE_VERSION='declarative-2-physical-scope'
CODE=re.compile(r'^(DP|FP|HL)-[0-9]{2}$')
IDENT=re.compile(r'^[A-Za-z0-9_.:-]{3,100}$')
SCOPES=('anywhere','heading','first_page','last_page','same_line')

def canonical_hash(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf8')).hexdigest()

def exact(value,required,optional=()):
    if not isinstance(value,dict) or not set(required)<=set(value) or set(value)-set(required)-set(optional):
        raise ValueError('Campos declarativos incompletos o desconocidos.')

def validate(rule):
    exact(rule,('rule_id','revision','status','target_code','source','priority','weight','conditions','action','tests','author','created_at'))
    if not isinstance(rule['rule_id'],str) or not IDENT.fullmatch(rule['rule_id']):raise ValueError('ID de regla inválido.')
    if type(rule['revision']) is not int or not 1<=rule['revision']<=100000:raise ValueError('Revisión inválida.')
    if rule['status'] not in ('draft','tested','published','retired'):raise ValueError('Estado inválido.')
    if not isinstance(rule['target_code'],str) or not CODE.fullmatch(rule['target_code']):raise ValueError('Código mal formado.')
    if rule['action']!='SUGGEST_ONLY':raise ValueError('Solo se permiten sugerencias.')
    for key,maximum in (('priority',1000),('weight',100)):
        if type(rule[key]) is not int or not 1<=rule[key]<=maximum:raise ValueError('Puntaje/prioridad fuera de límites.')
    for key in ('author','created_at'):
        if not isinstance(rule[key],str) or not 1<=len(rule[key])<=100 or not rule[key].strip():raise ValueError('Falta autor/fecha.')
    try:datetime.fromisoformat(rule['created_at'])
    except ValueError:raise ValueError('Fecha ISO requerida.')
    source=rule['source']
    exact(source,('type','database_sha256','object_name','source_key','validation_status'))
    if source['type'] not in ('synthetic_test','access_table','access_vba','approved_human'):raise ValueError('Origen inválido.')
    if source['validation_status'] not in ('pending','validated','rejected'):raise ValueError('Validación de origen inválida.')
    for key in ('object_name','source_key'):
        if not isinstance(source[key],str) or not 1<=len(source[key])<=200:raise ValueError('Origen incompleto.')
    if source['database_sha256'] is not None and (not isinstance(source['database_sha256'],str) or not re.fullmatch('[0-9a-f]{64}',source['database_sha256'])):
        raise ValueError('Huella de origen inválida.')
    if source['type'].startswith('access_') and source['database_sha256'] is None:raise ValueError('Access requiere huella.')
    if not isinstance(rule['tests'],list) or not 2<=len(rule['tests'])<=100 or any(not isinstance(x,str) or not IDENT.fullmatch(x) for x in rule['tests']):
        raise ValueError('Se necesitan referencias a pruebas positivas y negativas.')
    if len(set(rule['tests']))!=len(rule['tests']):raise ValueError('Pruebas duplicadas.')
    groups=rule['conditions'];exact(groups,('all','any','none'))
    for group,conditions in groups.items():
        if not isinstance(conditions,list) or len(conditions)>20:raise ValueError('Demasiadas condiciones.')
        for c in conditions:
            exact(c,('type','value','scope'))
            if c['type'] not in ('phrase','token'):raise ValueError('Operador no soportado; regex y código están deshabilitados.')
            if c['scope'] not in SCOPES:raise ValueError('Ámbito no soportado.')
            if not isinstance(c['value'],str) or not 2<=len(c['value'])<=250:raise ValueError('Condición fuera de límites.')
            tokens=phrase(c['value'])
            if not 1<=len(tokens)<=30 or (c['type']=='token' and len(tokens)!=1):raise ValueError('Término inválido.')
    # Una palabra aislada no sustenta una clasificación. ANY requiere frase diferencial.
    positive=groups['all']+groups['any']
    if not positive or not any(c['type']=='phrase' and len(phrase(c['value']))>=2 for c in positive):
        raise ValueError('Falta una frase diferencial; no clasificar por palabra suelta.')
    if groups['any'] and not groups['all'] and any(len(phrase(c['value']))<2 for c in groups['any']):
        raise ValueError('Cada alternativa necesita evidencia diferencial.')
    # Límite total serializado: no se aceptan objetos con contenido no textual escondido.
    if len(json.dumps(rule,ensure_ascii=False,allow_nan=False))>20000:raise ValueError('Regla demasiado grande.')
    return rule

def validate_set(rules):
    if not isinstance(rules,list) or not 1<=len(rules)<=500:raise ValueError('Conjunto de 1 a 500 reglas.')
    ids=set()
    for rule in rules:
        validate(rule)
        if rule['rule_id'] in ids:raise ValueError('ID de regla duplicado.')
        ids.add(rule['rule_id'])
    return canonical_hash(rules)

def matches(page,index,total,condition,rule_id,deadline=None):
    scope=condition['scope']
    if scope=='first_page' and index!=0:return []
    if scope=='last_page' and index!=total-1:return []
    wanted=phrase(condition['value']);n=len(wanted);tokens=page.tokens;result=[]
    for i in range(len(tokens)-n+1):
        if deadline is not None and i%512==0 and monotonic()>=deadline:return []
        chunk=tokens[i:i+n]
        if scope=='heading' and chunk[-1].line>=5:continue
        if scope=='same_line' and chunk[0].line!=chunk[-1].line:continue
        if tuple(t.text for t in chunk)!=wanted:continue
        result.append(Evidence(rule_id,index,chunk[0].line,chunk[0].start,chunk[-1].end,
                               scope,page.original[chunk[0].start:chunk[-1].end][:250]))
        if len(result)==3:break
    return result

class RuleEngine(Classifier):
    def suggest(self,document_pages,rule_set,active_catalog,simulation=False,expected_catalog_hash=None,physical_total=None):
        deadline=monotonic()+2.0
        rules_hash=validate_set(rule_set)
        if not isinstance(active_catalog,(set,list,tuple)) or len(active_catalog)>1000 or any(not isinstance(c,str) or not CODE.fullmatch(c) for c in active_catalog):
            raise ValueError('Catálogo inválido.')
        codes=set(active_catalog);catalog_hash=canonical_hash(sorted(codes))
        def answer(candidates=(),reason=None):
            return Suggestion(tuple(candidates),reason,rules_hash,catalog_hash,VERSION,ENGINE_VERSION,
                              any(r['source']['type']=='synthetic_test' for r in rule_set))
        if expected_catalog_hash and expected_catalog_hash!=catalog_hash:return answer(reason='ORIGEN_OBSOLETO')
        if not document_pages:return answer(reason='SIN_TEXTO')
        if len(document_pages)>100:raise ValueError('Máximo 100 páginas por simulación.')
        if sum(len(p.text) for p in document_pages)>500000:raise ValueError('Máximo 500,000 caracteres por simulación.')
        if any(p.status!='OK' for p in document_pages):return answer(reason='ERROR_OCR')
        if len({p.page for p in document_pages})!=len(document_pages) or any(type(p.page) is not int or p.page<0 for p in document_pages):raise ValueError('Páginas inválidas.')
        # No unir resultados de distintos bytes/versiones sin revisión.
        if len({p.original_hash for p in document_pages})!=1:return answer(reason='ORIGEN_OBSOLETO')
        ordered=sorted(document_pages,key=lambda p:p.page)
        if physical_total is not None and (type(physical_total) is not int or physical_total<1 or [p.page for p in ordered]!=[1]):raise ValueError('Alcance físico inválido.')
        total=physical_total if physical_total is not None else len(ordered)
        pages=[normalize(p.text) for p in ordered]
        if not any(p.tokens for p in pages):return answer(reason='SIN_TEXTO')
        found={}; priorities={}; per_page={}; unknown=False; unavailable=False; out_of_scope=False
        for r in rule_set:
            if monotonic()>=deadline:return answer(reason='LIMITE_TIEMPO')
            if r['status']=='retired':continue
            source=r['source']
            allowed=(simulation and source['type']=='synthetic_test') or (r['status']=='published' and source['validation_status']=='validated' and source['type']!='synthetic_test')
            if not allowed:unavailable=True;continue
            groups=r['conditions']
            # NONE veta en cualquier página: no afirmar ausencia en páginas sin leer.
            if physical_total is not None and total>1 and (any(c['scope']=='last_page' for g in groups.values() for c in g) or any(c['scope']!='first_page' for c in groups['none'])):
                out_of_scope=True;continue
            if any(matches(p,i,total,c,r['rule_id'],deadline) for c in groups['none'] for i,p in enumerate(pages)):continue
            for i,p in enumerate(pages):
                if monotonic()>=deadline:return answer(reason='LIMITE_TIEMPO')
                all_hits=[matches(p,i,total,c,r['rule_id'],deadline) for c in groups['all']]
                any_hits=[matches(p,i,total,c,r['rule_id'],deadline) for c in groups['any']]
                if not all(all_hits) or (any_hits and not any(any_hits)):continue
                hits=[v[0] for v in all_hits+any_hits if v]
                # Una coincidencia secundaria aislada no basta aunque otra frase esté en ANY.
                if not any(len(phrase(h.excerpt))>=2 for h in hits):continue
                if r['target_code'] not in codes:unknown=True;continue
                code=r['target_code'];entry=found.setdefault(code,{'score':0,'rules':set(),'evidence':[]})
                if r['rule_id'] not in entry['rules']:entry['score']+=r['weight']
                entry['rules'].add(r['rule_id']);entry['evidence'].extend(hits[:10])
                priorities[code]=max(priorities.get(code,0),r['priority'])
                per_page.setdefault(i,set()).add(code)
        if monotonic()>=deadline:return answer(reason='LIMITE_TIEMPO')
        ranked=sorted(found,key=lambda c:(-found[c]['score'],-priorities[c],c))
        choices=[Candidate(c,found[c]['score'],tuple(sorted(found[c]['rules'])),
                    tuple(Evidence(h.rule_id,ordered[h.page].page,h.line,h.start,h.end,h.condition,h.excerpt) for h in found[c]['evidence'][:20])) for c in ranked[:3]]
        reason=None
        if unknown:reason='CODIGO_NO_VIGENTE'
        elif len(ranked)>1:
            reason='CONFLICTO_MULTIPAGINA' if len(per_page)>1 else ('EMPATE' if found[ranked[0]]['score']==found[ranked[1]]['score'] else 'CONFLICTO')
        elif not ranked:reason='ORIGEN_NO_VALIDADO' if unavailable else ('REGLAS_FUERA_DE_ALCANCE' if out_of_scope else 'EVIDENCIA_INSUFICIENTE')
        return answer(choices,reason)
