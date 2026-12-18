"""El worker usa OCREngine por página; una lectura parcial no se clasifica."""
import sqlite3
import tempfile
import threading
from pathlib import Path
import unittest
from unittest.mock import patch
from app.ocr.contracts import OCREngine,OCRPage
from app.ocr.policy import SCOPE,PREPROCESSING
from app.ocr.jobs import Jobs
from app.ocr.runtime import OCRFailure
from webapp.ocr_service import OCRService


class WorkerContractTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        (self.root/'.web').mkdir()
        self.db=sqlite3.connect(':memory:')
        self.store=type('Store',(),{'db':self.db})()
        self.engine=type('Engine',(),{'workspace':self.root,'call':lambda _,actor,fn:fn(self.store)})()
        self.calls=[]

    def tearDown(self):self.db.close();self.temp.cleanup()

    def process(self,fail_page=None):
        calls=self.calls
        class AlternateEngine(OCREngine):
            def recognize(self,page,configuration):
                calls.append((page,configuration))
                if page['page']==fail_page:raise OCRFailure('ERROR_OCR')
                return OCRPage(page['hash'],page['page'],'DOCUMENTO FICTICIO','alternate-fixture','1',configuration=dict(scope=SCOPE,transform=PREPROCESSING))
        service=OCRService(self.engine,dict(engine='alternate-fixture',engine_version='1',scope=SCOPE,transform=PREPROCESSING),recognizer=AlternateEngine())
        q=Jobs(self.db)
        queued=q.enqueue('fixture',1,1,[1,'0'*64,None,1],service.config_hash,1)
        job=q.claim()
        with patch('webapp.ocr_service.descriptor',return_value=dict(path='fixture.tif',hash='0'*64,version=1,pages=2)):
            service.process(job)
        return q,queued['id']

    def test_engine_contract_and_page_budget(self):
        q,ident=self.process()
        self.assertEqual(q.row(ident)['state'],'done')
        self.assertEqual([p.page for p in q.results(ident)],[1])
        self.assertEqual([p['page'] for p,c in self.calls],[1])
        self.assertTrue(all(0<c['timeout']<=45 and callable(c['cancel']) for p,c in self.calls))

    def test_first_page_failure_blocks_suggestion_without_fallback(self):
        q,ident=self.process(fail_page=1)
        public=q.public(ident,'fixture')
        self.assertEqual((public['state'],public['completed'],public['total'],public['error']),('failed',0,1,'ERROR_OCR'))
        with self.assertRaises(ValueError):q.results(ident)

    def test_missing_engine_diagnostic_is_public_and_redacted(self):
        from webapp.ocr_service import attach
        with patch('webapp.ocr_activation.load_configuration',side_effect=FileNotFoundError('private-path')):
            attach(self.engine)
        self.assertIsNone(self.engine.ocr)
        self.assertEqual(self.engine.ocr_error,'MOTOR_NO_ENCONTRADO')
        from webapp.ocr_diagnostics import unavailable
        code,message=unavailable(self.engine.ocr_error)
        self.assertIn('manual',message)
        self.assertNotIn('private-path',message)

    def test_maintenance_verifies_without_recovering_or_claiming_jobs(self):
        from app.ocr.schema import migrate
        migrate(self.db)
        q=Jobs(self.db)
        queued=q.enqueue('fixture',1,1,[1,'0'*64,None,1],'config',1)
        q.claim()
        before=list(self.db.iterdump())
        service=OCRService(self.engine,dict(engine='fixture',engine_version='1'),mode='operational',
                           recognizer=object(),maintenance=True)
        service.start()
        try:self.assertTrue(service.thread.is_alive())
        finally:service.close()
        self.assertEqual(q.row(queued['id'])['state'],'running')
        self.assertEqual(before,list(self.db.iterdump()))


if __name__=='__main__':unittest.main()
