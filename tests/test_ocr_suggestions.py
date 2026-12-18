"""Regresión del servicio efectivo de sugerencias, sin datos originales."""
import copy
import json
import sqlite3
import unittest
from unittest.mock import patch

from app.ocr.contracts import OCRPage
from app.ocr.policy import SCOPE,PREPROCESSING
from app.ocr.governance import Governance, initialize
from app.ocr.jobs import Jobs, initialize_candidate
from app.ocr.memory import initialize as initialize_memory
from webapp.ocr_actions import suggestion

CAT = [dict(code='DP-01',title='Filiación ficticia',folder='PERSONALES',description=''),
       dict(code='HL-13',title='Formato ficticio',folder='FEDERAL',description='')]


class SuggestionTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        initialize_candidate(self.db)
        initialize_memory(self.db)
        initialize(self.db)
        self.db.execute('CREATE TABLE archivos_tiff(id INTEGER,version_id INTEGER,hash_actual TEXT,codigo TEXT,activo INTEGER)')
        self.store = type('Store',(),{'db':self.db})()
        self.patches = [patch('webapp.ocr_actions.catalog',return_value=copy.deepcopy(CAT)),
                        patch('webapp.ocr_actions.descriptor',return_value={'pages':2})]
        for p in self.patches:p.start()

    def tearDown(self):
        for p in self.patches:p.stop()
        self.db.close()

    def result(self,texts):
        q=Jobs(self.db)
        job=q.enqueue('fixture',1,1,[1,'0'*64,None,1],'config',len(texts))
        leased=q.claim()
        for page,text in enumerate(texts,1):
            q.save_page(job['id'],leased['lease'],page,'page-'+str(page),OCRPage('0'*64,page,text,'fixture','1',configuration=dict(scope=SCOPE,transform=PREPROCESSING)))
        q.finish(job['id'],leased['lease'])
        return suggestion(self.store,job['id'],'fixture')

    def test_text_without_published_rules_is_explained(self):
        out=self.result(['FILIACION DOCUMENTAL'])
        self.assertEqual(out['abstention'],'SIN_REGLAS_ACTIVAS')
        self.assertEqual((out['reading']['expected'],out['reading']['physical_total'],out['reading']['processed'],out['reading']['with_text'],out['reading']['empty_pages']),(1,2,1,1,[]))
        self.assertFalse(out['can_auto_apply'])

    def test_blank_pages_are_not_reported_as_missing_evidence(self):
        out=self.result(['  \n'])
        self.assertEqual(out['abstention'],'SIN_TEXTO')
        self.assertEqual((out['reading']['expected'],out['reading']['processed'],out['reading']['with_text'],out['reading']['empty_pages']),(1,1,0,[1]))

    def test_published_rules_with_old_catalog_are_explained(self):
        self.db.execute("INSERT INTO ocr_rulesets VALUES('old','published','[]','[]','old-catalog',0,'fixture','fixture',NULL,NULL,NULL)")
        self.db.commit()
        self.assertEqual(self.result(['FILIACION DOCUMENTAL'])['abstention'],'CATALOGO_CAMBIADO')

    def test_memory_still_works_without_published_rules(self):
        answer=dict(candidates=[dict(code='DP-01',score=.9,source='memory',examples=['fixture'],evidence=[])],abstention=None,memory_hash='memory',feature_version='1')
        with patch('webapp.ocr_actions.Memory.suggest',return_value=answer):
            out=self.result(['FILIACION DOCUMENTAL'])
        self.assertIsNone(out['abstention'])
        self.assertEqual(out['candidates'][0]['code'],'DP-01')

    def test_worker_configuration_change_invalidates_pending_result(self):
        from webapp.ocr_actions import decide
        out=self.result(['FILIACION DOCUMENTAL'])
        worker=type('Worker',(),{'config_hash':'new-config'})()
        values=dict(suggestion=out['id'],choice='skip',code=None,confirmed=True)
        with self.assertRaisesRegex(ValueError,'configuración'):
            decide(self.store,worker,values,1,'fixture','fixture')


if __name__=='__main__':unittest.main()
