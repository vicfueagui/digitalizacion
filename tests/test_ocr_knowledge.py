import copy
import json
import sqlite3
import unittest
from unittest.mock import patch
from app.ocr.contracts import OCRPage
from app.ocr.normalization import normalize, phrase
from app.ocr.rules import RuleEngine, canonical_hash, validate, validate_set
from app.ocr.knowledge import KnowledgeRepository, initialize_candidate

def rule(code='DP-05',text='Clave Unica de Registro de Poblacion',ident='demo-curp'):
    return dict(rule_id=ident,revision=1,status='draft',target_code=code,
        source=dict(type='synthetic_test',database_sha256=None,object_name='fixture',source_key=ident,validation_status='pending'),
        priority=10,weight=10,conditions={'all':[dict(type='phrase',value=text,scope='heading')],'any':[],'none':[]},
        action='SUGGEST_ONLY',tests=[ident+'-positive',ident+'-negative'],author='Fixture sintetica',created_at='2026-11-09')

def page(text,index=0,**kw):
    return OCRPage('0'*64,index,text,'synthetic','1',**kw)

class NormalizationTests(unittest.TestCase):
    def test_accent_case_and_punctuation(self):
        self.assertEqual(phrase('Cláve, ÚNICA  de\nregistro'),('CLAVE','UNICA','DE','REGISTRO'))
    def test_offsets_and_original(self):
        text='  Ce\u0301dula profesional.';p=normalize(text)
        self.assertEqual(p.original,text)
        self.assertEqual(text[p.tokens[0].start:p.tokens[0].end],'Ce\u0301dula')
        self.assertEqual(p.tokens[0].text,'CEDULA')
    def test_no_digit_replacement(self):
        self.assertNotEqual(phrase('C0D1GO'),phrase('CODIGO'))
    def test_limit(self):
        with self.assertRaises(ValueError):normalize('x'*100001)
    def test_ligature_mapping(self):
        p=normalize('oﬁcio');self.assertEqual(p.tokens[0].text,'OFICIO');self.assertEqual(p.tokens[0].end,6-1)

class RulesTests(unittest.TestCase):
    def setUp(self):self.engine=RuleEngine();self.cat=['DP-04','DP-05','FP-01','FP-02','HL-13','HL-14','HL-16','HL-40']
    def suggest(self,texts,rules=None,**kw):
        return self.engine.suggest([page(t,i) for i,t in enumerate(texts)],rules or [rule()],self.cat,simulation=True,**kw)
    def test_heading_with_evidence(self):
        s=self.suggest(['  CLAVE ÚNICA de Registro de Población'])
        self.assertIsNone(s.abstention);self.assertEqual(s.candidates[0].code,'DP-05');self.assertFalse(s.can_auto_apply)
        self.assertEqual(s.candidates[0].evidence[0].start,2);self.assertTrue(s.synthetic)
    def test_no_text(self):self.assertEqual(self.suggest(['   ']).abstention,'SIN_TEXTO')
    def test_unknown(self):self.assertEqual(self.suggest(['Documento borroso']).abstention,'EVIDENCIA_INSUFICIENTE')
    def test_heading_not_footer(self):self.assertFalse(self.suggest(['\n'*5+'Clave Unica de Registro de Poblacion']).candidates)
    def test_token_boundaries(self):self.assertFalse(self.suggest(['preClave Unica de Registro de Poblacion']).candidates)
    def test_negative_document_scope(self):
        r=rule();r['conditions']['none']=[dict(type='phrase',value='NO VALIDO',scope='anywhere')]
        self.assertFalse(self.suggest(['Clave Unica de Registro de Poblacion','NO VALIDO'],[r]).candidates)
    def test_all_same_page(self):
        r=rule();r['conditions']['all'].append(dict(type='phrase',value='Copia certificada',scope='anywhere'))
        self.assertFalse(self.suggest(['Clave Unica de Registro de Poblacion','Copia certificada'],[r]).candidates)
    def test_any(self):
        r=rule();r['conditions']['any']=[dict(type='phrase',value='Documento oficial',scope='anywhere')]
        self.assertFalse(self.suggest(['Clave Unica de Registro de Poblacion'],[r]).candidates)
        self.assertTrue(self.suggest(['Clave Unica de Registro de Poblacion\nDocumento oficial'],[r]).candidates)
    def test_near_classes_four_pairs(self):
        pairs=[('DP-04','Registro Federal de Contribuyentes','DP-05','Clave Unica de Registro de Poblacion'),
               ('FP-01','Titulo Profesional','FP-02','Cedula Profesional'),
               ('HL-16','Licencia con goce de sueldo','HL-40','Licencia Medica'),
               ('HL-13','Formato Unico de Personal','HL-14','Aviso de alta ISSSTE')]
        for a,x,b,y in pairs:
            rs=[rule(a,x,'demo-'+a),rule(b,y,'demo-'+b)]
            self.assertEqual(self.suggest([x],rs).candidates[0].code,a)
            self.assertEqual(self.suggest([y],rs).candidates[0].code,b)
            self.assertEqual(self.suggest([x+'\n'+y],rs).abstention,'EMPATE')
    def test_multi_page_conflict(self):
        s=self.suggest(['Titulo profesional','Cedula profesional'],[rule('FP-01','Titulo profesional','demo-title'),rule('FP-02','Cedula profesional','demo-license')])
        self.assertEqual(s.abstention,'CONFLICTO_MULTIPAGINA');self.assertFalse(s.can_auto_apply)
    def test_priority_does_not_hide_conflict(self):
        a=rule('FP-01','Titulo Profesional','demo-title');b=rule('FP-02','Cedula Profesional','demo-license');a['weight']=90;a['priority']=999
        self.assertEqual(self.suggest(['Titulo Profesional y Cedula Profesional'],[a,b]).abstention,'CONFLICTO')
    def test_unknown_code(self):
        self.assertEqual(self.suggest(['Clave Unica de Registro de Poblacion'],[rule('DP-99')]).abstention,'CODIGO_NO_VIGENTE')
    def test_ocr_error(self):
        self.assertEqual(self.engine.suggest([page('',status='ERROR_OCR')],[rule()],self.cat,simulation=True).abstention,'ERROR_OCR')
    def test_stale_catalog(self):self.assertEqual(self.suggest(['Texto'],expected_catalog_hash='f'*64).abstention,'ORIGEN_OBSOLETO')
    def test_no_synthetic_outside_simulation(self):
        self.assertEqual(self.engine.suggest([page('Clave Unica de Registro de Poblacion')],[rule()],self.cat).abstention,'ORIGEN_NO_VALIDADO')
    def test_access_not_invented(self):
        r=rule();r['source'].update(type='access_table',database_sha256='a'*64)
        self.assertEqual(self.suggest(['Clave Unica de Registro de Poblacion'],[r]).abstention,'ORIGEN_NO_VALIDADO')
    def test_reject_executable_and_unknown_fields(self):
        for update in ({'action':'APPLY'}, {'python':'print(1)'}, {'weight':True}):
            r=rule();r.update(update)
            with self.assertRaises(ValueError):validate(r)
        r=rule();r['conditions']['all'][0]['type']='safe_regex'
        with self.assertRaises(ValueError):validate(r)
    def test_reject_empty_or_single_word(self):
        for r in (rule(text='CURP'),rule()):
            if r['conditions']['all'][0]['value']!='CURP':r['conditions']['all']=[]
            with self.assertRaises(ValueError):validate(r)
    def test_duplicate_rule_ids(self):
        with self.assertRaises(ValueError):validate_set([rule(),rule()])
    def test_rules_hash_changes(self):
        a=rule();b=copy.deepcopy(a);b['revision']=2
        self.assertNotEqual(validate_set([a]),validate_set([b]))
    def test_same_line_scope(self):
        r=rule(text='Cedula Profesional');r['conditions']['all'][0]['scope']='same_line'
        self.assertFalse(self.suggest(['Cedula\nProfesional'],[r]).candidates)
    def test_cap_three(self):
        rules=[rule(c,'Documento tipo '+c,'demo-'+c) for c in self.cat[:4]]
        s=self.suggest(['\n'.join(r['conditions']['all'][0]['value'] for r in rules)],rules)
        self.assertEqual(len(s.candidates),3);self.assertIsNotNone(s.abstention)
    def test_deadline_returns_no_partial_suggestion(self):
        with patch('app.ocr.rules.monotonic',side_effect=[0,3]):
            s=self.suggest(['Clave Unica de Registro de Poblacion'])
        self.assertEqual(s.abstention,'LIMITE_TIEMPO');self.assertFalse(s.candidates)
    def test_document_total_quota(self):
        with self.assertRaises(ValueError):self.suggest(['x'*100000]*6)
    def test_date_required(self):
        r=rule();r['created_at']='no-es-fecha'
        with self.assertRaises(ValueError):validate(r)

class ImportTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.execute('PRAGMA foreign_keys=ON');initialize_candidate(self.db)
        self.repo=KnowledgeRepository(self.db);self.rules=[rule()];self.codes=['DP-05'];self.source='a'*64
    def tearDown(self):self.db.close()
    def apply(self,rules=None):
        rules=rules or self.rules;p=self.repo.preview(self.source,rules,self.codes)
        return self.repo.apply(self.source,rules,self.codes,canonical_hash(p),'operador-ficticio')
    def test_idempotent_exact_source(self):
        self.assertEqual(self.apply()['created'],1);self.assertEqual(self.apply()['created'],0)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM ocr_drafts').fetchone()[0],1)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM ocr_knowledge_events').fetchone()[0],1)
    def test_unknown_code_quarantined(self):
        self.assertEqual(self.apply([rule('DP-99')])['quarantined'],1)
        self.assertEqual(self.db.execute('SELECT status FROM ocr_drafts').fetchone()[0],'quarantined')
    def test_same_diff_hash(self):
        self.assertEqual(canonical_hash(self.repo.preview(self.source,self.rules,self.codes)),canonical_hash(self.repo.preview(self.source,self.rules,self.codes)))
    def test_stale_diff(self):
        p=self.repo.preview(self.source,self.rules,self.codes)
        changed=copy.deepcopy(self.rules);changed[0]['weight']=20
        with self.assertRaises(ValueError):self.repo.apply(self.source,changed,self.codes,canonical_hash(p),'fixture')
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM ocr_imports').fetchone()[0],0)
    def test_conflicting_rule_not_overwritten(self):
        self.apply();r=rule();r['revision']=2;r['weight']=20
        with self.assertRaises(ValueError):self.apply([r])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM ocr_drafts').fetchone()[0],1)
    def test_conflicting_conditions_not_silently_merged(self):
        with self.assertRaises(ValueError):self.apply([rule(),rule('DP-04',ident='demo-other')])
    def test_revert_keeps_history(self):
        p=self.apply();self.assertTrue(self.repo.revert(p['id'],'fixture','Reversion de ensayo'))
        self.assertFalse(self.repo.revert(p['id'],'fixture','Otra vez'))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM ocr_drafts').fetchone()[0],1)
        self.assertTrue(self.apply()['reverted']);self.assertEqual(self.apply()['created'],0)
    def test_immutable_payload(self):
        self.apply()
        with self.assertRaises(sqlite3.IntegrityError):self.db.execute("UPDATE ocr_drafts SET payload='{}'")
        self.db.rollback()
    def test_atomic_failure(self):
        self.db.execute("CREATE TRIGGER fail_ocr BEFORE INSERT ON ocr_drafts BEGIN SELECT RAISE(ABORT,'fixture failure'); END")
        with self.assertRaises(sqlite3.IntegrityError):self.apply()
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM ocr_imports').fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM ocr_knowledge_events').fetchone()[0],0)
    def test_publication_disabled(self):
        with self.assertRaises(ValueError):self.repo.publish('fixture')
    def test_roundtrip_sqlite_backup(self):
        self.apply();copydb=sqlite3.connect(':memory:');self.db.backup(copydb)
        self.assertEqual(list(self.db.iterdump()),list(copydb.iterdump()));copydb.close()

if __name__=='__main__':unittest.main()
