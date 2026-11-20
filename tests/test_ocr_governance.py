import copy,json,sqlite3,unittest
from app.ocr.governance import initialize,Governance,validate_bundle,evaluation_summary
from app.ocr.examples import synthetic_rules

def fixture():
    r=synthetic_rules()[3];r['source']['type']='approved_human';r['source']['validation_status']='validated'
    positive,negative=r['tests']
    cases=[dict(id=positive,pages=['TITULO PROFESIONAL'],expected_code='FP-01',expected_abstention=None,group='fixture-a',source='invented'),
           dict(id=negative,pages=['CEDULA PROFESIONAL'],expected_code=None,expected_abstention='EVIDENCIA_INSUFICIENTE',group='fixture-b',source='invented')]
    return dict(rules=[r],cases=cases)
CAT=[dict(code='FP-01',title='Título ficticio',folder='PERSONALES',description=''),dict(code='FP-02',title='Cédula ficticia',folder='PERSONALES',description='')]

class GovernanceTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');initialize(self.db);self.repo=Governance(self.db);self.bundle=fixture()
    def tearDown(self):self.db.close()
    def draft(self):return self.repo.draft(self.bundle,CAT,'ficticio','Revisión de fixture inventada')
    def publish(self):
        ident=self.draft();self.repo.test(ident,CAT,'ficticio');self.repo.transition(ident,'approve',CAT,'ficticio','Revisado');self.repo.transition(ident,'publish',CAT,'ficticio','Publicar fixture');return ident
    def test_order_and_publication(self):
        i=self.draft()
        with self.assertRaises(ValueError):self.repo.transition(i,'publish',CAT,'ficticio','Revisado')
        report=self.repo.test(i,CAT,'ficticio');self.assertEqual((report['passed'],report['total']),(2,2));self.assertIsNone(report['real_accuracy'])
        self.repo.transition(i,'approve',CAT,'ficticio','Revisado');self.repo.transition(i,'publish',CAT,'ficticio','Publicar')
        self.assertEqual(self.repo.row(i)['state'],'published')
    def test_idempotent_draft(self):self.assertEqual(self.draft(),self.draft());self.assertEqual(self.db.execute('SELECT count(*) FROM ocr_rulesets').fetchone()[0],1)
    def test_immutable_content(self):
        i=self.publish()
        with self.assertRaises(sqlite3.IntegrityError):self.db.execute("UPDATE ocr_rulesets SET payload='[]' WHERE id=?",(i,))
    def test_history_not_deleted(self):
        i=self.draft()
        with self.assertRaises(sqlite3.IntegrityError):self.db.execute('DELETE FROM ocr_rulesets WHERE id=?',(i,))
    def test_pending_access_blocked(self):
        r=self.bundle['rules'][0];r['source'].update(type='access_table',database_sha256='1'*64,validation_status='pending')
        with self.assertRaises(ValueError):self.draft()
    def test_synthetic_rules_not_publishable(self):
        self.bundle['rules'][0]['source']['type']='synthetic_test'
        with self.assertRaises(ValueError):self.draft()
    def test_unknown_catalog_code(self):
        self.bundle['rules'][0]['target_code']='DP-99'
        with self.assertRaises(ValueError):self.draft()
    def test_missing_negative(self):
        self.bundle['cases'][1].update(expected_code='FP-01',expected_abstention=None)
        with self.assertRaises(ValueError):self.draft()
    def test_failing_regression_cannot_approve(self):
        self.bundle['cases'][1]['pages']=['TITULO PROFESIONAL'];i=self.draft();report=self.repo.test(i,CAT,'ficticio')
        self.assertEqual(report['passed'],1)
        with self.assertRaises(ValueError):self.repo.transition(i,'approve',CAT,'ficticio','Revisar')
    def test_catalog_changed_cannot_approve(self):
        i=self.draft();self.repo.test(i,CAT,'ficticio');changed=copy.deepcopy(CAT);changed[0]['title']='Otro significado'
        with self.assertRaises(ValueError):self.repo.transition(i,'approve',changed,'ficticio','Revisar')
    def test_previous_tests_included_and_conflict_blocked(self):
        self.publish();self.bundle['rules'][0]['revision']+=1
        self.bundle['rules'][0]['conditions']['all'][0]['value']='CEDULA PROFESIONAL'
        i=self.draft()
        with self.assertRaises(ValueError):self.repo.test(i,CAT,'ficticio')
    def test_previous_case_cannot_be_relabelled(self):
        self.publish();self.bundle['rules'][0]['revision']+=1;self.bundle['cases'][0]['pages']=['OTRO TITULO PROFESIONAL']
        i=self.draft()
        with self.assertRaises(ValueError):self.repo.test(i,CAT,'ficticio')
    def test_superseding_preserves_history(self):
        old=self.publish();self.bundle['rules'][0]['revision']+=1;new=self.publish()
        self.assertNotEqual(old,new);self.assertEqual(self.repo.row(old)['state'],'retired');self.assertEqual(self.repo.row(new)['state'],'published')
    def test_retire_explicit(self):
        i=self.publish();self.repo.transition(i,'retire',CAT,'ficticio','Revisión pendiente');self.assertEqual(self.repo.row(i)['state'],'retired')
        self.assertEqual(self.db.execute("SELECT count(*) FROM ocr_ruleset_events WHERE action='retire'").fetchone()[0],1)
    def test_personal_identifier_rejected(self):
        self.bundle['cases'][0]['pages']=['TITULO PROFESIONAL AAAA900101HYNBBB01']
        with self.assertRaises(ValueError):self.draft()
    def test_no_free_code(self):
        self.bundle['rules'][0]['conditions']['all'][0]['type']='python'
        with self.assertRaises(ValueError):self.draft()
    def test_snapshot_current_at_publication(self):
        i=self.draft();self.repo.test(i,CAT,'ficticio');self.repo.transition(i,'approve',CAT,'ficticio','Aprobar')
        self.bundle['rules'][0]['revision']+=1;self.publish()
        with self.assertRaises(ValueError):self.repo.transition(i,'publish',CAT,'ficticio','Publicar obsoleta')
    def test_restore_requires_new_revision_and_tests(self):
        old=self.publish();self.repo.transition(old,'retire',CAT,'ficticio','Retirar')
        self.bundle['rules'][0]['revision']+=1;new=self.draft();self.assertEqual(self.repo.row(new)['state'],'draft')
        with self.assertRaises(ValueError):self.repo.transition(new,'publish',CAT,'ficticio','Volver')
    def test_metrics_keep_denominators_and_abstention(self):
        results=[dict(expected='FP-01',predicted='FP-01',source='invented'),dict(expected='FP-02',predicted='FP-01',source='invented'),dict(expected='FP-02',predicted=None,source='invented')]
        m=evaluation_summary(results)
        self.assertEqual((m['total'],m['answered'],m['correct'],m['abstained']),(3,2,1,1))
        self.assertEqual(m['classes'][0],dict(code='FP-01',reference=1,predicted=2,correct=1))
        self.assertIn(dict(expected='FP-02',predicted='ABSTENCION',count=1),m['matrix'])

if __name__=='__main__':unittest.main()
