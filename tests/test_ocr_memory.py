import json,sqlite3,unittest
from types import SimpleNamespace
from app.ocr.contracts import OCRPage
from app.ocr.policy import SCOPE,PREPROCESSING
from app.ocr.memory import Memory,initialize,features,atomic_store,catalog_snapshot
from app.ocr.rules import canonical_hash


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.execute('PRAGMA foreign_keys=ON');initialize(self.db)
        self.m=Memory(self.db);self.h='a'*64
        self.row=dict(id=1,version_id='v1',hash_actual='b'*64,codigo='FP-01',activo=1)
    def tearDown(self):self.db.close()
    def pages(self,text='TITULO PROFESIONAL\nNombre: Persona Ficticia\nFecha: 2026-11-10'):
        return [OCRPage('b'*64,1,text,'fake','1',configuration=dict(scope=SCOPE,transform=PREPROCESSING))]
    def learn(self,code='FP-01',text='TITULO PROFESIONAL',file_id=1,ticket='one'):
        row=dict(self.row,id=file_id,codigo=code)
        with self.db:
            ident=self.m.record(ticket,1,row,code,'manual','operador',self.h,True,'job')
            self.m.learn(ident,self.pages(text),row)
        return ident
    def test_next_similar_document_remembers_first_choice(self):
        self.learn()
        r=self.m.suggest(self.pages('TÍTULO PROFESIONAL\nNombre: Otra Persona\nFecha: 2021-01-02'),self.h,['FP-01'],exclude_file=2)
        self.assertEqual(r['candidates'][0]['code'],'FP-01');self.assertIsNone(r['abstention'])
    def test_near_class_not_confused(self):
        self.learn();self.assertFalse(self.m.suggest(self.pages('CEDULA PROFESIONAL'),self.h,['FP-01'])['candidates'])
    def test_names_and_identifiers_not_stored(self):
        value=features(self.pages('TITULO PROFESIONAL\nNombre: PERSONA FICTICIA\nAAAA900101HYNBBB01\n123456789'))
        payload=json.dumps(value)
        for secret in ('PERSONA','FICTICIA','AAAA','123456','900101'):self.assertNotIn(secret,payload)
    def test_unknown_words_do_not_become_patterns(self):
        self.assertEqual(features(self.pages('PERSONA PARTICULAR\nARCHIVO MISTERIOSO')),[])
    def test_one_word_insufficient(self):self.assertEqual(features(self.pages('CONSTANCIA')),[])
    def test_no_learning_when_disabled(self):
        with self.db:
            ident=self.m.record('off',1,self.row,'FP-01','manual','operador',self.h,False)
            self.assertFalse(self.m.learn(ident,self.pages(),self.row))
    def test_stale_manual_decision_not_learned(self):
        with self.db:
            ident=self.m.record('stale',1,self.row,'FP-01','manual','operador',self.h,True,'job')
            self.assertFalse(self.m.learn(ident,self.pages(),dict(self.row,codigo='FP-02')))
    def test_same_decision_and_completion_idempotent(self):
        first=self.learn();second=self.learn()
        self.assertEqual(first,second)
        self.assertEqual(self.db.execute('SELECT count(*) FROM ocr_examples').fetchone()[0],1)
    def test_latest_conscious_choice_supersedes_pending_learning(self):
        with self.db:
            first=self.m.record('first',1,self.row,'FP-01','manual','operador',self.h,True,'job')
            latest=self.m.record('latest',1,self.row,'FP-01','manual','operador',self.h,True,'job')
            self.assertFalse(self.m.learn(first,self.pages(),self.row))
            self.assertTrue(self.m.learn(latest,self.pages(),self.row))
        self.assertEqual(self.db.execute('SELECT count(*) FROM ocr_examples WHERE active=1').fetchone()[0],1)
    def test_correcting_document_retires_previous_example(self):
        self.learn();self.learn('FP-02',ticket='correction')
        self.assertEqual(self.db.execute('SELECT count(*) FROM ocr_examples WHERE active=1').fetchone()[0],1)
        r=self.m.suggest(self.pages(),self.h,['FP-01','FP-02']);self.assertEqual(r['candidates'][0]['code'],'FP-02')
    def test_contradictory_examples_abstain(self):
        self.learn();self.learn('FP-02',file_id=3,ticket='two')
        self.assertEqual(self.m.suggest(self.pages(),self.h,['FP-01','FP-02'])['abstention'],'CONFLICTO_EJEMPLOS')
    def test_retiring_example_preserves_audit(self):
        self.learn();eid=self.db.execute('SELECT id FROM ocr_examples').fetchone()[0]
        with self.db:self.m.retire(eid,'responsable','Ejemplo mal codificado')
        self.assertFalse(self.m.suggest(self.pages(),self.h,['FP-01'])['candidates'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM ocr_memory_events').fetchone()[0],2)
    def test_catalog_semantic_change_invalidates_memory(self):
        self.learn();self.assertFalse(self.m.suggest(self.pages(),'changed',['FP-01'])['candidates'])
        a=canonical_hash(catalog_snapshot([dict(codigo='FP-01',titulo='Título',carpeta='PERSONALES')]))
        b=canonical_hash(catalog_snapshot([dict(codigo='FP-01',titulo='Otro',carpeta='PERSONALES')]))
        self.assertNotEqual(a,b)
    def test_removed_source_not_eligible(self):
        self.learn();self.assertFalse(self.m.suggest(self.pages(),self.h,['FP-01'],eligible=set())['candidates'])
    def test_no_vs_with_pay_abstains(self):
        self.learn('HL-16','LICENCIA CON GOCE DE SUELDO')
        self.assertFalse(self.m.suggest(self.pages('LICENCIA SIN GOCE DE SUELDO'),self.h,['HL-16'])['candidates'])
    def test_canonical_nested_context_cannot_commit_partial_decision(self):
        store=SimpleNamespace(db=self.db)
        with self.assertRaises(RuntimeError):
            with atomic_store(store):
                with store.db:Memory(store.db).record('rollback',1,self.row,'FP-01','manual','actor',self.h,False)
                raise RuntimeError('fallo después del servicio canónico')
        self.assertIs(store.db,self.db)
        self.assertEqual(self.db.execute('SELECT count(*) FROM ocr_decisions').fetchone()[0],0)
    def test_backup_preserves_learning_and_retractions(self):
        self.learn();other=sqlite3.connect(':memory:')
        try:
            self.db.backup(other)
            self.assertEqual(Memory(other).suggest(self.pages(),self.h,['FP-01']),self.m.suggest(self.pages(),self.h,['FP-01']))
        finally:other.close()

if __name__=='__main__':unittest.main()
