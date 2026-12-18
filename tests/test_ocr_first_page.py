"""Aceptación de alcance y orientación: fuentes exclusivamente inventadas."""
import copy,json,os,sqlite3,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from app.ocr.contracts import OCRPage,OCREngine
from app.ocr.policy import SCOPE,PREPROCESSING,compatible_pages
from app.ocr.runtime import configuration,TesseractEngine,digest,OCRFailure,page_key
from app.ocr.jobs import Jobs
from app.ocr.memory import Memory,features
from app.ocr.rules import RuleEngine,canonical_hash
from app.ocr.examples import synthetic_rules
from webapp.ocr_service import OCRService

def page(text='TITULO PROFESIONAL',number=1):
    return OCRPage('b'*64,number,text,'instrumented','1',configuration=dict(scope=SCOPE,transform=PREPROCESSING))

class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);(self.root/'.web').mkdir()
        self.source=self.root/'fixture.tif';self.source.write_bytes(b'fixture');self.hash=digest(self.source)
        self.db=sqlite3.connect(':memory:');self.store=type('Store',(),{'db':self.db})()
        self.engine=type('Engine',(),{'workspace':self.root,'call':lambda _,actor,fn:fn(self.store)})()
        self.calls=[];self.fail=False;outer=self
        class Instrumented(OCREngine):
            def recognize(self,p,config):
                outer.calls.append(p['page'])
                if outer.fail:raise OCRFailure('ERROR_OCR')
                return OCRPage(p['hash'],p['page'],'TITULO PROFESIONAL','fixture','1',configuration=dict(scope=SCOPE,transform=PREPROCESSING))
        self.worker=OCRService(self.engine,dict(scope=SCOPE,transform=PREPROCESSING),recognizer=Instrumented())
        self.q=Jobs(self.db)
        self.descriptor=patch('webapp.ocr_service.descriptor',return_value=dict(path=str(self.source),hash=self.hash,version=1,pages=5));self.descriptor.start()
    def tearDown(self):self.descriptor.stop();self.db.close();self.temp.cleanup()
    def enqueue(self,config=None,total=1):return self.q.enqueue('fixture',1,1,[1,self.hash,None,1],config or self.worker.config_hash,total)
    def test_five_pages_one_call_one_complete_page(self):
        job=self.enqueue();self.worker.process(self.q.claim())
        self.assertEqual(self.calls,[1]);self.assertEqual([p.page for p in self.q.results(job['id'])],[1])
        self.assertEqual((self.q.row(job['id'])['completed'],self.q.row(job['id'])['total']),(1,1))
    def test_retry_does_not_fall_back_to_second_page(self):
        job=self.enqueue();self.fail=True;self.worker.process(self.q.claim())
        self.assertEqual(self.q.row(job['id'])['completed'],0)
        self.fail=False;self.q.retry(job['id'],'fixture');self.worker.process(self.q.claim())
        self.assertEqual(self.calls,[1,1]);self.assertEqual(self.q.row(job['id'])['state'],'done')
    def test_old_queue_configuration_rejected_without_any_read(self):
        job=self.enqueue('multipage-v1',5);self.worker.process(self.q.claim())
        self.assertEqual(self.calls,[]);self.assertEqual(self.q.row(job['id'])['error'],'CONFIGURACION_OBSOLETA')
    def test_recovered_completed_first_page_cache_no_duplicate_read(self):
        job=self.enqueue();lease=self.q.claim()['lease']
        cached=OCRPage(self.hash,1,'TITULO PROFESIONAL','fixture','1',configuration=dict(scope=SCOPE,transform=PREPROCESSING))
        key=page_key(self.hash,1,1,self.worker.config);self.q.save_page(job['id'],lease,1,key,cached)
        self.q.recover();self.worker.process(self.q.claim())
        self.assertEqual(self.calls,[]);self.assertEqual(self.q.row(job['id'])['state'],'done')
        self.assertEqual(self.db.execute('SELECT count(*) FROM ocr_job_pages').fetchone()[0],1)
    def test_recovered_old_queue_does_not_reprocess_history(self):
        job=self.enqueue('old',5);self.q.claim();self.q.recover();self.worker.process(self.q.claim())
        self.assertEqual(self.calls,[]);self.assertEqual(self.q.row(job['id'])['state'],'failed')
    def test_cache_identity_includes_scope_and_preprocessing(self):
        old=dict(self.worker.config);old.pop('scope');old['transform']='gray-fit2500-v1'
        self.assertNotEqual(page_key(self.hash,1,1,old),page_key(self.hash,1,1,self.worker.config))
    def test_old_multipage_learning_and_suggestion_rejected_before_loading_text(self):
        from webapp.ocr_actions import learn_finished,suggestion
        job=self.enqueue('old-multipage',5)
        with patch.object(Jobs,'results',side_effect=AssertionError('No cargar texto histórico multipágina')):
            with self.assertRaisesRegex(ValueError,'histórico'):learn_finished(self.store,job['id'])
            with patch('webapp.ocr_actions.descriptor',return_value={'pages':5}):
                with self.assertRaisesRegex(ValueError,'histórica'):suggestion(self.store,job['id'],'fixture')
    def test_memory_does_not_use_second_page_or_unproven_old_page(self):
        self.assertEqual(features([page('',1),page('TITULO PROFESIONAL',2)]),[])
        self.assertEqual(features([OCRPage('b'*64,1,'TITULO PROFESIONAL','old','1')]),[])
        self.assertTrue(features([page()]))
    def test_previous_examples_preserved_but_not_eligible(self):
        m=Memory(self.db);row=dict(id=1,version_id='v',hash_actual='b'*64,codigo='FP-01',activo=1)
        with self.db:
            d=m.record('one',1,row,'FP-01','manual','fixture','catalog',True,'job');m.learn(d,[page()],row)
            self.db.execute("UPDATE ocr_examples SET feature_version='document-heading-memory-1'")
        before=list(self.db.iterdump());out=m.suggest([page()],'catalog',['FP-01'])
        self.assertEqual(out['candidates'],[]);self.assertEqual(before,list(self.db.iterdump()))
    def test_last_page_rule_not_reinterpreted_as_first(self):
        r=copy.deepcopy(synthetic_rules()[3]);r['conditions']['none']=[];r['conditions']['all'][0]['scope']='last_page'
        self.assertEqual(RuleEngine().suggest([page()],[r],['FP-01'],simulation=True,physical_total=5).abstention,'REGLAS_FUERA_DE_ALCANCE')
        out=RuleEngine().suggest([page()],[r],['FP-01'],simulation=True,physical_total=1)
        self.assertEqual(out.candidates[0].evidence[0].page,1)
    def test_document_wide_negative_rule_excluded_when_other_pages_unknown(self):
        r=copy.deepcopy(synthetic_rules()[3]);out=RuleEngine().suggest([page()],[r],['FP-01'],simulation=True,physical_total=5)
        self.assertEqual(out.abstention,'REGLAS_FUERA_DE_ALCANCE')
        r['conditions']['none'][0]['scope']='first_page'
        self.assertEqual(RuleEngine().suggest([page()],[r],['FP-01'],simulation=True,physical_total=5).candidates[0].code,'FP-01')
    def test_only_physical_first_page_can_enter_scoped_rules(self):
        with self.assertRaises(ValueError):RuleEngine().suggest([page(number=2)],[synthetic_rules()[3]],['FP-01'],simulation=True,physical_total=5)

class OrientationUnitTests(unittest.TestCase):
    def test_osd_rotate_is_clockwise_and_weak_output_does_not_rotate(self):
        from PIL import Image
        from app.ocr.page_process import orient
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'tessdata').mkdir();(root/'tessdata/osd.traineddata').write_bytes(b'fake')
            config=dict(runtime=str(root),osd_model_hash='fake',osd_min_confidence=8.0)
            for confidence,expected in [('20.0',90),('7.9',0)]:
                im=Image.new('L',(30,50),255);im.putpixel((0,0),0)
                result=type('Result',(),{'returncode':0,'stdout':('Rotate: 90\nOrientation confidence: '+confidence+'\n').encode()})()
                with patch('app.ocr.page_process.subprocess.run',return_value=result) as run:
                    corrected,info=orient(im,config,root)
                self.assertEqual(info['rotation_cw'],expected)
                self.assertIn('--psm',run.call_args.args[0]);self.assertEqual(run.call_args.args[0][-1],'0')
                if expected:self.assertEqual(corrected.getpixel((49,0)),0)
                else:self.assertEqual(corrected.getpixel((0,0)),0)
                corrected.close()
    def test_failed_timeout_missing_osd_all_preserve_image(self):
        from PIL import Image
        from app.ocr.page_process import orient
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'tessdata').mkdir();(root/'tessdata/osd.traineddata').write_bytes(b'fake')
            for failure in [subprocess.TimeoutExpired('osd',8),OSError('fixture')]:
                im=Image.new('L',(30,50));config=dict(runtime=str(root),osd_model_hash='fake',osd_min_confidence=8.0)
                with patch('app.ocr.page_process.subprocess.run',side_effect=failure):corrected,info=orient(im,config,root)
                self.assertIs(corrected,im);self.assertEqual(info['status'],'unconfirmed');im.close()
            im=Image.new('L',(30,50));corrected,info=orient(im,dict(runtime=str(root),osd_model_hash=None),root)
            self.assertIs(corrected,im);self.assertEqual(info['status'],'unavailable');im.close()
    def test_helper_never_asks_for_frame_count_or_seeks_later_frame(self):
        from PIL import Image,TiffImagePlugin
        from app.ocr.page_process import main
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=root/'fixture.tif'
            im=Image.new('L',(100,100),255);second=Image.new('L',(100,100),0);im.save(source,save_all=True,append_images=[second]);im.close();second.close()
            (root/'request.json').write_text(json.dumps(dict(source=str(source),page=1,config=dict(scope=SCOPE,transform=PREPROCESSING,runtime=str(root),psm=3,osd_model_hash=None))))
            seeks=[];original=TiffImagePlugin.TiffImageFile.seek
            def seek(obj,frame):
                seeks.append(frame);assert frame==0;return original(obj,frame)
            def recognize(*args,**kwargs):
                (root/'recognized.txt').write_text('fixture');(root/'recognized.tsv').write_text('level\ttext\n');return type('Result',(),{'returncode':0})()
            with patch('app.ocr.windows_limits.contain_current_process',return_value=None),patch('PIL.TiffImagePlugin.TiffImageFile.seek',seek),patch.object(TiffImagePlugin.TiffImageFile,'n_frames',property(lambda _:(_ for _ in ()).throw(AssertionError('n_frames forbidden')))),patch('app.ocr.page_process.subprocess.run',side_effect=recognize):
                # El helper importa windows_limits como módulo local por su -I.
                with patch.dict('sys.modules',{'windows_limits':__import__('app.ocr.windows_limits',fromlist=['contain_current_process'])}):out=main(root)
            self.assertEqual(out['status'],'OK');self.assertTrue(seeks);self.assertEqual(set(seeks),{0})

@unittest.skipUnless(os.name=='nt' and os.environ.get('OCR_TEST_RUNTIME'),'Runtime Windows aislado requerido')
class RealOrientationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config=configuration(os.environ['OCR_TEST_RUNTIME'],3)
        from PIL import Image,ImageDraw,ImageFont
        cls.base=Image.new('L',(1800,1900),255);d=ImageDraw.Draw(cls.base);font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',38)
        lines=['DOCUMENTO FICTICIO PARA PRUEBAS DE ORIENTACION','SECRETARIA DE EDUCACION Y ADMINISTRACION PUBLICA','CONSTANCIA DE SERVICIOS DEL PERSONAL DOCENTE','La presente certificacion describe un tramite de ejemplo.','El expediente contiene documentos de referencia inventados.','La informacion permite comprobar una lectura en castellano.','Se requiere verificar la fecha y la autoridad que firma.','Este texto no corresponde a ninguna persona real.','El operador conserva siempre la decision y el archivo original.','La solicitud incluye una copia para su revision documental.','La oficina responsable entrega el formato completamente legible.','FILIACION DEL EMPLEADO DOCUMENTO DE PRUEBA','La primera pagina mantiene su posicion fisica dentro del archivo.','Todos los datos de este ejercicio son completamente ficticios.']
        for i,line in enumerate(lines):d.text((60,80+i*110),line,font=font,fill=0)
        cls.measurements=[]
    @classmethod
    def tearDownClass(cls):
        cls.base.close()
        if os.environ.get('OCR_FIRST_PAGE_REPORT'):Path(os.environ['OCR_FIRST_PAGE_REPORT']).write_text(json.dumps(cls.measurements,indent=2),encoding='utf8')
    def read(self,first,total=1,tag=1,config=None):
        from PIL import Image,ImageDraw,ImageFont
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'tmp').mkdir();source=root/'fixture.tif'
            other=Image.new('L',(1800,1900),255);d=ImageDraw.Draw(other);d.text((80,100),'CEDULA PROFESIONAL SEGUNDA PAGINA',font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',65),fill=0)
            first.save(source,save_all=True,append_images=[other]*(total-1),compression='tiff_deflate',dpi=(300,300),tiffinfo={274:tag});other.close()
            before=digest(source);engine=TesseractEngine(config or self.config,root/'tmp',root)
            out=engine.read(source,before,1,total_pages=total)
            self.assertEqual(digest(source),before);self.assertEqual(list((root/'tmp').iterdir()),[])
            self.assertEqual(out.page,1);self.assertNotIn('CEDULA PROFESIONAL SEGUNDA',out.text)
            self.measurements.append(dict(pages=total,tag=tag,milliseconds=out.elapsed_ms,orientation=out.configuration['orientation'],hash_unchanged=True,characters=len(out.text)))
            return out
    def test_real_0_90_180_270_corrective_direction_and_spanish_text(self):
        for cw in (0,90,180,270):
            with self.subTest(clockwise=cw):
                im=self.base.rotate(-cw,expand=True)
                try:out=self.read(im)
                finally:im.close()
                self.assertEqual(out.configuration['orientation']['rotation_cw'],(360-cw)%360)
                self.assertEqual(out.configuration['orientation']['status'],'confirmed')
                self.assertIn('CONSTANCIA DE SERVICIOS',out.text);self.assertIn('FILIACION DEL EMPLEADO',out.text)
    def test_multipage_same_first_image_only_one_page_result(self):
        out=self.read(self.base,total=5);self.assertIn('FILIACION DEL EMPLEADO',out.text)
        self.assertEqual(out.configuration['physical_total'],5)
    def test_tiff_orientation_tag_not_applied_twice(self):
        for tag,raw_cw in [(3,180),(6,270),(8,90)]:
            with self.subTest(tag=tag):
                im=self.base.rotate(-raw_cw,expand=True)
                try:out=self.read(im,tag=tag)
                finally:im.close()
                self.assertEqual(out.configuration['orientation']['rotation_cw'],0)
                self.assertIn('CONSTANCIA DE SERVICIOS',out.text)
    def test_blank_first_page_never_uses_legible_second(self):
        from PIL import Image
        im=Image.new('L',(1800,1900),255)
        try:out=self.read(im,total=2)
        finally:im.close()
        self.assertFalse(out.text.strip());self.assertEqual(out.configuration['orientation']['status'],'unconfirmed')
    def test_sparse_text_and_missing_osd_keep_spanish_available(self):
        from PIL import Image,ImageDraw,ImageFont
        im=Image.new('L',(1200,700),255);ImageDraw.Draw(im).text((70,100),'TITULO PROFESIONAL',font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',50),fill=0)
        try:out=self.read(im)
        finally:im.close()
        self.assertIn('TITULO PROFESIONAL',out.text);self.assertEqual(out.configuration['orientation']['status'],'unconfirmed')
        original=Path(os.environ['OCR_TEST_RUNTIME']).parents[2]/'unused' # La referencia sin OSD se recibe explícitamente.
        config=configuration(os.environ['OCR_TEST_RUNTIME_WITHOUT_OSD'],3)
        out=self.read(self.base,config=config)
        self.assertEqual(out.configuration['orientation']['status'],'unavailable');self.assertIn('CONSTANCIA DE SERVICIOS',out.text)

if __name__=='__main__':unittest.main()
