import json
import sqlite3
import unittest
from app.ocr.jobs import Jobs, initialize_candidate
from app.ocr.contracts import OCRPage
from app.ocr.runtime import page_key


class JobsTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.execute('PRAGMA foreign_keys=ON')
        initialize_candidate(self.db)
        self.now=1000
        self.q=Jobs(self.db,lambda:self.now)
        self.expected=['version-1','a'*64,None,1]

    def tearDown(self): self.db.close()

    def enqueue(self, file_id=1, owner='1', total=1):
        return self.q.enqueue(owner,1,file_id,self.expected,'b'*64,total)

    def result(self, page=1):
        return OCRPage('a'*64,page,'Documento ficticio','tesseract','5.5.3')

    def test_double_click_same_job_and_event(self):
        one=self.enqueue();two=self.enqueue()
        self.assertEqual(one,two)
        self.assertEqual(self.db.execute('SELECT count(*) FROM ocr_job_events').fetchone()[0],1)

    def test_changed_version_new_job(self):
        first=self.enqueue();self.expected[0]='version-2'
        self.assertNotEqual(first['id'],self.enqueue()['id'])

    def test_owners_have_separate_jobs(self):
        self.assertNotEqual(self.enqueue()['id'],self.enqueue(owner='2')['id'])

    def test_other_owner_denied(self):
        ident=self.enqueue()['id']
        with self.assertRaises(ValueError):self.q.cancel(ident,'2')
        self.assertEqual(self.q.row(ident)['state'],'queued')

    def test_queue_bounded(self):
        for i in range(32):self.enqueue(i)
        with self.assertRaises(ValueError):self.enqueue(33)

    def test_single_worker(self):
        self.enqueue();self.enqueue(2)
        self.assertIsNotNone(self.q.claim());self.assertIsNone(self.q.claim())

    def test_cancel_before_start(self):
        ident=self.enqueue()['id'];self.q.cancel(ident,'1')
        self.assertIsNone(self.q.claim())

    def test_cancel_running_discards_late_result(self):
        ident=self.enqueue()['id'];job=self.q.claim();self.q.cancel(ident,'1')
        self.assertFalse(self.q.save_page(ident,job['lease'],1,'key',self.result()))
        self.assertFalse(self.q.finish(ident,job['lease']))
        self.assertIsNone(self.q.cached('key'))

    def test_crash_recovers_pages_and_new_lease(self):
        ident=self.enqueue(total=2)['id'];old=self.q.claim()
        self.q.save_page(ident,old['lease'],1,'key',self.result())
        self.assertEqual(self.q.recover(),1)
        new=self.q.claim()
        self.assertNotEqual(old['lease'],new['lease'])
        self.assertEqual(new['completed'],1)
        self.assertFalse(self.q.save_page(ident,old['lease'],2,'two',self.result(2)))
        self.q.save_page(ident,new['lease'],2,'two',self.result(2))
        self.q.finish(ident,new['lease'])
        self.assertEqual(len(self.q.results(ident)),2)

    def test_no_infinite_recovery(self):
        ident=self.enqueue()['id']
        for i in range(3):self.q.claim();self.q.recover()
        self.assertEqual(self.q.row(ident)['state'],'failed')
        with self.assertRaises(ValueError):self.q.retry(ident,'1')

    def test_retry_is_explicit(self):
        ident=self.enqueue()['id'];job=self.q.claim()
        self.q.finish(ident,job['lease'],'TIEMPO_AGOTADO')
        self.assertIsNone(self.q.claim())
        self.q.retry(ident,'1');self.assertEqual(self.q.claim()['attempts'],2)

    def test_cache_expires(self):
        ident=self.enqueue()['id'];job=self.q.claim()
        self.q.save_page(ident,job['lease'],1,'key',self.result());self.q.finish(ident,job['lease'])
        self.now+=8*24*3600
        self.assertIsNone(self.q.cached('key'))
        with self.assertRaises(ValueError):self.q.results(ident)

    def test_hash_page_config_and_version_all_change_key(self):
        base=page_key('a'*64,'v',1,{'psm':3,'runtime_hash':'c','transform':'v1'})
        others=[page_key('b'*64,'v',1,{'psm':3,'runtime_hash':'c','transform':'v1'}),
                page_key('a'*64,'v2',1,{'psm':3,'runtime_hash':'c','transform':'v1'}),
                page_key('a'*64,'v',2,{'psm':3,'runtime_hash':'c','transform':'v1'}),
                page_key('a'*64,'v',1,{'psm':6,'runtime_hash':'c','transform':'v1'}),
                page_key('a'*64,'v',1,{'psm':3,'runtime_hash':'new','transform':'v1'}),
                page_key('a'*64,'v',1,{'psm':3,'runtime_hash':'c','transform':'v2'})]
        self.assertNotIn(base,others);self.assertEqual(len(set(others)),6)

    def test_expired_cache_can_be_reanalyzed_explicitly(self):
        ident=self.enqueue()['id'];job=self.q.claim()
        self.q.save_page(ident,job['lease'],1,'key',self.result());self.q.finish(ident,job['lease'])
        self.now+=8*24*3600
        self.assertEqual(self.enqueue()['state'],'queued')
        self.assertEqual(self.q.row(ident)['completed'],0)

    def test_wrong_source_result_rejected_atomically(self):
        ident=self.enqueue()['id'];job=self.q.claim()
        wrong=OCRPage('c'*64,1,'','tesseract','5.5.3')
        with self.assertRaises(ValueError):self.q.save_page(ident,job['lease'],1,'key',wrong)
        self.assertEqual(self.q.row(ident)['completed'],0);self.assertIsNone(self.q.cached('key'))

    def test_finish_requires_all_pages(self):
        ident=self.enqueue(total=2)['id'];job=self.q.claim()
        with self.assertRaises(ValueError):self.q.finish(ident,job['lease'])
        self.assertEqual(self.q.row(ident)['state'],'running')

    def test_duplicate_page_does_not_inflate_progress(self):
        ident=self.enqueue()['id'];job=self.q.claim()
        for i in range(2):self.q.save_page(ident,job['lease'],1,'key',self.result())
        self.assertEqual(self.q.row(ident)['completed'],1)

    def test_private_text_not_in_status_or_event(self):
        ident=self.enqueue()['id'];job=self.q.claim()
        self.q.save_page(ident,job['lease'],1,'key',self.result());self.q.finish(ident,job['lease'])
        self.assertNotIn('Documento ficticio',json.dumps(self.q.public(ident,'1')))
        self.assertNotIn('Documento ficticio',str(self.db.execute('SELECT * FROM ocr_job_events').fetchall()))

    def test_backup_restore_queue_cache_and_events(self):
        ident=self.enqueue()['id'];job=self.q.claim()
        self.q.save_page(ident,job['lease'],1,'key',self.result());self.q.finish(ident,job['lease'])
        other=sqlite3.connect(':memory:')
        try:
            self.db.backup(other)
            self.assertEqual(Jobs(other,lambda:self.now).results(ident),self.q.results(ident))
            self.assertEqual(list(other.iterdump()),list(self.db.iterdump()))
        finally:other.close()


if __name__=='__main__': unittest.main()
