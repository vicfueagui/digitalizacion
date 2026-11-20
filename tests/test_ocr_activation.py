"""Migración y activación: solo SQLite en memoria y carpetas ficticias."""
import json,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from app.ocr.schema import migrate,verify,objects,expected_objects
from webapp.ocr_activation import load_configuration
from app.ocr.runtime import digest
from app import VERSION

class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.execute('CREATE TABLE business(id INTEGER PRIMARY KEY,code TEXT)')
        self.db.execute("INSERT INTO business VALUES(7,'FP-01')");self.db.commit()
    def tearDown(self):self.db.close()
    def test_preserves_rows_and_schema(self):
        before=list(self.db.execute('SELECT * FROM business'))
        self.assertTrue(migrate(self.db));verify(self.db)
        self.assertEqual(before,list(self.db.execute('SELECT * FROM business')))
        self.assertEqual(self.db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        self.assertFalse(self.db.execute('PRAGMA foreign_key_check').fetchall())
        self.assertEqual(len([x for x in objects(self.db).values() if x.startswith('CREATE TABLE')]),11)
    def test_idempotent(self):
        migrate(self.db);before=self.db.total_changes;self.assertFalse(migrate(self.db));self.assertEqual(before,self.db.total_changes)
    def test_rollback_each_statement(self):
        for point in range(len(expected_objects())):
            def fail(i):
                if i==point:raise RuntimeError('corte ficticio')
            with self.assertRaises(RuntimeError):migrate(self.db,fail)
            self.assertEqual(objects(self.db),{})
            self.assertEqual(list(self.db.execute('SELECT * FROM business')),[(7,'FP-01')])
    def test_partial_schema_rejected(self):
        self.db.execute('CREATE TABLE ocr_jobs(wrong TEXT)')
        with self.assertRaises(ValueError):migrate(self.db)
    def test_changed_schema_rejected(self):
        migrate(self.db);self.db.execute('ALTER TABLE ocr_examples ADD COLUMN wrong TEXT')
        with self.assertRaises(ValueError):verify(self.db)
    def test_wrong_version_rejected(self):
        migrate(self.db);self.db.execute('UPDATE ocr_schema SET version=2')
        with self.assertRaises(ValueError):verify(self.db)
    def test_row_factory(self):
        self.db.row_factory=sqlite3.Row;migrate(self.db);verify(self.db)
    def test_external_transaction_rejected(self):
        self.db.execute('BEGIN')
        with self.assertRaises(ValueError):migrate(self.db)

class ActivationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='ocr-activation-fiction-')
        self.root=Path(self.temp.name).resolve();(self.root/'.web').mkdir();self.runtime=self.root/'runtime';self.runtime.mkdir()
        (self.runtime/'runtime-manifest.json').write_text('{}')
        self.raw=dict(mode='operational',version=VERSION,workspace=str(self.root),release_sha256='a'*64,
            runtime=str(self.runtime),runtime_sha256=digest(self.runtime/'runtime-manifest.json'),psm=3,enabled=True,auto_apply=False,schema=1)
        self.activation=dict(format='web-local-1',workspace=str(self.root),version=VERSION,release_sha256='a'*64)
        self.save()
    def save(self):
        (self.root/'.web/ocr.json').write_text(json.dumps(self.raw))
        (self.root/'.web/activacion.json').write_text(json.dumps(self.activation))
    def tearDown(self):self.temp.cleanup()
    def load(self):
        with patch('webapp.ocr_activation.configuration',return_value={'verified':True}):return load_configuration(self.root,self.root)
    def test_valid_operational(self):self.assertEqual(self.load(),({'verified':True},'operational'))
    def test_copy_not_reactivated(self):
        self.raw['workspace']=str(self.root/'other');self.save()
        with self.assertRaises(ValueError):self.load()
    def test_candidate_not_daily_code(self):
        with self.assertRaises(ValueError):load_configuration(self.root,self.root/'other')
    def test_wrong_release(self):
        self.activation['release_sha256']='b'*64;self.save()
        with self.assertRaises(ValueError):self.load()
    def test_wrong_version(self):
        self.raw['version']='0.8.7-dev';self.save()
        with self.assertRaises(ValueError):self.load()
    def test_runtime_changed(self):
        (self.runtime/'runtime-manifest.json').write_text('{"changed":true}')
        with self.assertRaises(ValueError):self.load()
    def test_disabled(self):
        self.raw['enabled']=False;self.save();self.assertIsNone(self.load())
    def test_auto_application_rejected(self):
        self.raw['auto_apply']=True;self.save()
        with self.assertRaises(ValueError):self.load()
    def test_no_config(self):
        (self.root/'.web/ocr.json').unlink();self.assertIsNone(self.load())
    def test_demo_still_supported(self):
        (self.root/'DEMO.json').write_text('{"demo":true}')
        self.raw=dict(runtime=str(self.runtime),psm=3,enabled=True);self.save()
        self.assertEqual(self.load(),({'verified':True},'demo'))
    def test_unmarked_demo_rejected(self):
        self.raw=dict(runtime=str(self.runtime),psm=3,enabled=True);self.save()
        with self.assertRaises(FileNotFoundError):self.load()
    def test_unexpected_options_rejected(self):
        self.raw['force']=True;self.save()
        with self.assertRaises(ValueError):self.load()

if __name__=='__main__':unittest.main()
