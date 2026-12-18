"""Compatibilidad manual vigente: contenido inmutable y exportación materializada."""
import unittest
from app.coding import digest,render_page,page_info
from app.delivery import Deliveries,verify_folder
import test_coding as fixture

class ManualCompatibilityTests(unittest.TestCase):
    setUp=fixture.CodingTests.setUp
    tearDown=fixture.CodingTests.tearDown
    make=fixture.CodingTests.make
    load=fixture.CodingTests.load
    def test_manual_rotation_on_later_page_keeps_other_pages_and_original(self):
        ident=self.load(self.make(count=3));old=self.c.file(ident);path=self.c.path(old['ruta']);h=digest(path)
        first=render_page(path,0).tobytes();self.c.save_edit(ident,2,[('rotate',90)])
        current=self.c.file(ident);newpath=self.c.path(current['ruta'])
        self.assertEqual(digest(path),h);self.assertEqual(len(page_info(newpath,True)),3)
        self.assertEqual(render_page(newpath,0).tobytes(),first)
        self.assertEqual(current['documento_id'],old['documento_id']);self.assertNotEqual(current['version_id'],old['version_id'])
    def test_manual_code_delivery_and_export_preserve_all_physical_pages(self):
        ident=self.load(self.make(count=3));old=self.c.file(ident);self.c.assign(ident,'DP-01');current=self.c.file(ident)
        self.assertEqual(current['version_id'],old['version_id']);self.assertEqual(current['paginas'],3)
        service=Deliveries(self.s);ident=service.prepare(self.w);manifest=service.verify(ident)
        self.assertEqual(sum(item['paginas'] for item in manifest['items']),3)
        out=service.export_copy(ident,self.root/'exportada')
        verified=verify_folder(out);self.assertEqual(verified,manifest)
        self.assertEqual(len(list(out.rglob('*.tif'))),1)
        self.assertEqual(len(page_info(next(out.rglob('*.tif')),True)),3)
        self.assertEqual(digest(self.c.path(current['ruta'])),current['hash_actual'])

if __name__=='__main__':unittest.main()
