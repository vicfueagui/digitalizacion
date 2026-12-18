"""TIFF exclusivamente generados en la prueba; ejecución real del motor local."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
from app.ocr.runtime import TesseractEngine, configuration, digest, OCRFailure
from unittest.mock import patch


class TemporaryCleanupTests(unittest.TestCase):
    def test_transient_windows_directory_lock_retried_without_masking_cancellation(self):
        from app.ocr.runtime import temporary_task
        with tempfile.TemporaryDirectory() as parent:
            original=Path.rmdir;calls=[]
            def locked(path):
                calls.append(str(path))
                if len(calls)<3:raise PermissionError('Handle nativo en cierre')
                return original(path)
            with patch.object(Path,'rmdir',locked),patch('app.ocr.runtime.time.sleep'):
                with self.assertRaisesRegex(OCRFailure,'CANCELADO'):
                    with temporary_task(parent) as folder:
                        (folder/'request.json').write_text('{}')
                        raise OCRFailure('CANCELADO')
            self.assertEqual(list(Path(parent).iterdir()),[]);self.assertEqual(len(calls),3)
    def test_unknown_file_is_preserved(self):
        from app.ocr.runtime import remove_task
        with tempfile.TemporaryDirectory() as parent:
            folder=Path(parent)/'ocr-own';folder.mkdir();unknown=folder/'unrecognized.txt';unknown.write_text('fixture')
            with self.assertRaisesRegex(OCRFailure,'TEMPORALES_REQUIEREN_REVISION'):remove_task(folder,parent)
            self.assertEqual(unknown.read_text(),'fixture')
    def test_persistent_lock_is_explicit(self):
        from app.ocr.runtime import remove_task
        with tempfile.TemporaryDirectory() as parent:
            folder=Path(parent)/'ocr-own';folder.mkdir()
            with patch.object(Path,'rmdir',side_effect=PermissionError('locked')),patch('app.ocr.runtime.time.monotonic',side_effect=[0,4]):
                with self.assertRaisesRegex(OCRFailure,'TEMPORALES_REQUIEREN_REVISION'):remove_task(folder,parent)
            self.assertTrue(folder.exists())


@unittest.skipUnless(os.name=='nt' and os.environ.get('OCR_TEST_RUNTIME'), 'Motor aislado Windows requerido')
class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config=configuration(os.environ['OCR_TEST_RUNTIME'],6)

    def setUp(self):
        from PIL import Image, ImageDraw, ImageFont
        self.temp=tempfile.TemporaryDirectory(prefix='ocr-fixture-')
        self.root=Path(self.temp.name)
        (self.root/'tmp').mkdir();(self.root/'source').mkdir()
        frames=[]
        for text in ['TITULO PROFESIONAL','CEDULA PROFESIONAL']:
            frame=Image.new('L',(1600,900),255)
            draw=ImageDraw.Draw(frame)
            font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',55)
            draw.text((80,100),text,font=font,fill=0)
            draw.text((80,240),'DOCUMENTO FICTICIO DE PRUEBA',font=font,fill=0)
            frames.append(frame)
        self.source=self.root/'source'/'document.tif'
        frames[0].save(self.source,save_all=True,append_images=frames[1:],compression='tiff_deflate')
        for frame in frames:frame.close()
        self.hash=digest(self.source)
        self.engine=TesseractEngine(self.config,self.root/'tmp',self.root/'source')

    def tearDown(self):
        self.assertEqual(digest(self.source),self.hash)
        self.assertEqual(list((self.root/'tmp').iterdir()),[])
        self.temp.cleanup()

    def test_real_first_page_text_coordinates_original_unchanged(self):
        from app.ocr.rules import RuleEngine
        from app.ocr.examples import synthetic_rules,EXAMPLES
        pages=[self.engine.read(self.source,self.hash,1,total_pages=2)]
        self.assertIn('TITULO PROFESIONAL',pages[0].text)
        self.assertNotIn('CEDULA PROFESIONAL',pages[0].text)
        self.assertTrue(pages[0].words)
        self.assertTrue(all('left' in w and 'ocr_confidence' in w for w in pages[0].words))
        result=RuleEngine().suggest(pages,synthetic_rules(),[c for c,_ in EXAMPLES],simulation=True)
        self.assertEqual(result.candidates[0].code,'FP-01');self.assertFalse(result.can_auto_apply)

    def test_wrong_hash(self):
        with self.assertRaisesRegex(OCRFailure,'ORIGEN_OBSOLETO'):self.engine.read(self.source,'0'*64,1)

    def test_corrupt_tiff(self):
        broken=self.root/'source'/'broken.tif';broken.write_bytes(b'not a tiff')
        with self.assertRaisesRegex(OCRFailure,'ERROR_OCR'):self.engine.read(broken,digest(broken),1)

    def test_missing_page(self):
        with self.assertRaises(OCRFailure):self.engine.read(self.source,self.hash,3)

    def test_cancellation_before_start(self):
        with self.assertRaisesRegex(OCRFailure,'CANCELADO'):self.engine.read(self.source,self.hash,1,cancel=lambda:True)

    def test_cancellation_during_process(self):
        calls=[0]
        def cancel():calls[0]+=1;return calls[0]>=3
        with self.assertRaisesRegex(OCRFailure,'CANCELADO'):self.engine.read(self.source,self.hash,1,cancel=cancel)

    def test_timeout(self):
        with self.assertRaisesRegex(OCRFailure,'TIEMPO_AGOTADO'):self.engine.read(self.source,self.hash,1,timeout=.001)

    def test_outside_source_denied(self):
        other=self.root/'outside.tif';other.write_bytes(self.source.read_bytes())
        with self.assertRaisesRegex(OCRFailure,'RUTA_NO_PERMITIDA'):self.engine.read(other,self.hash,1)

    def test_missing_engine_controlled(self):
        old=self.engine.config['runtime'];self.engine.config['runtime']=str(self.root/'missing')
        try:
            with self.assertRaisesRegex(OCRFailure,'ERROR_OCR'):self.engine.read(self.source,self.hash,1)
        finally:self.engine.config['runtime']=old

    def test_configuration_no_arbitrary_command(self):
        with self.assertRaises(OCRFailure):configuration(os.environ['OCR_TEST_RUNTIME'],'3 & cmd')

    def test_oversized_dimensions_rejected_before_decode(self):
        from PIL import Image
        large=self.root/'source'/'large.tif'
        with Image.new('1',(5000,5000),1) as im:im.save(large,compression='tiff_deflate')
        with self.assertRaises(OCRFailure):self.engine.read(large,digest(large),1)

    def test_runtime_manifest_tampering_rejected(self):
        folder=self.root/'altered';folder.mkdir()
        manifest={'format':'ocr-runtime-1','version':'5.5.3','files':{'tesseract.exe':'0'*64,'libtesseract-5.dll':'0'*64,'tessdata/spa.traineddata':'0'*64}}
        (folder/'runtime-manifest.json').write_text(json.dumps(manifest),encoding='utf8')
        (folder/'tesseract.exe').write_bytes(b'fake')
        with self.assertRaisesRegex(OCRFailure,'MOTOR_ALTERADO'):configuration(folder)

    def test_windows_memory_limit_is_enforced(self):
        from app.ocr import windows_limits
        script=self.root/'memory_check.py'
        script.write_text('import sys\nsys.path.insert(0,'+repr(str(Path(windows_limits.__file__).parent))+')\nfrom windows_limits import contain_current_process\nh=contain_current_process(128)\ntry:\n x=bytearray(256*1024*1024)\nexcept MemoryError:\n sys.exit(0)\nsys.exit(7)\n',encoding='utf8')
        result=subprocess.run([sys.executable,'-I',str(script)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(result.returncode,0)

    def test_expired_temporary_cleanup_only_known_files(self):
        from app.ocr.runtime import clean_temporary
        old=self.root/'tmp'/'ocr-old';old.mkdir();(old/'page.png').write_bytes(b'fake')
        os.utime(old/'page.png',(1,1));os.utime(old,(1,1))
        self.assertEqual(clean_temporary(self.root/'tmp',now=5000),1)
        suspicious=self.root/'tmp'/'ocr-review';suspicious.mkdir();(suspicious/'unknown.txt').write_text('retain')
        try:
            with self.assertRaisesRegex(OCRFailure,'TEMPORALES_REQUIEREN_REVISION'):clean_temporary(self.root/'tmp',now=5000)
            self.assertTrue((suspicious/'unknown.txt').exists())
        finally:(suspicious/'unknown.txt').unlink();suspicious.rmdir()


if __name__=='__main__':unittest.main()
