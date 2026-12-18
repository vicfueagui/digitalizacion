"""Pruebas ficticias de reportes, exportador y compatibilidad OCR/manual.

Uso: python -B tools/probar_respaldo_0811.py --resultado RUTA_NUEVA.json
No requiere Tesseract: el contrato OCR usa un motor de prueba.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parent.parent

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resultado',required=True)
    args=parser.parse_args();destination=Path(args.resultado).resolve()
    if destination.exists():raise ValueError('Usar una ruta nueva para el resultado')
    sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
    with tempfile.TemporaryDirectory(prefix='digitalizacion-pruebas-0811-') as sandbox:
        base=Path(sandbox).resolve();tempfile.tempdir=str(base)
        os.environ['CONTEXTO_TEST_DIR']=str(base)
        os.environ['DIGITALIZACION_PROBAR_FUENTES_PRIVADAS']='0'
        def guard(event,values):
            if event not in ('open','sqlite3.connect') or not values or not isinstance(values[0],(str,bytes,os.PathLike)):return
            name=os.fsdecode(values[0])
            if name==':memory:':return
            path=Path(name).resolve()
            protected=event=='sqlite3.connect' or path.suffix.lower() in ('.sqlite3','.sqlite','.db','.accdb','.mdb','.tif','.tiff')
            if protected and path!=base and base not in path.parents:
                raise PermissionError('El ensayo solo admite bases e imagenes de su carpeta temporal')
        sys.addaudithook(guard)
        from django.conf import settings
        if not settings.configured:settings.configure(DEFAULT_CHARSET='utf-8',DATA_UPLOAD_MAX_NUMBER_FIELDS=1000)
        suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(name) for name in
            ('test_csv_reports','test_exportar_contexto','test_ocr_worker_contract','test_first_page_manual'))
        result=unittest.TextTestRunner(verbosity=2).run(suite)
        outcome=dict(ok=result.wasSuccessful(),tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),synthetic=True,guard_enabled=True)
        with destination.open('x',encoding='utf8') as output:json.dump(outcome,output,indent=2)
        return 0 if result.wasSuccessful() else 1

if __name__=='__main__':sys.exit(main())
