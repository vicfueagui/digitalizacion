"""Entrada privada del helper. No aceptar ejecución sobre archivos de la web."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import warnings


def main(folder):
    # -I excluye cwd de imports; solo añadir el directorio de este código revisado.
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from windows_limits import contain_current_process
    job_handle = contain_current_process()
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = 20_000_000
    warnings.simplefilter('error',Image.DecompressionBombWarning)
    task = Path(folder).resolve()
    request = json.loads((task/'request.json').read_text(encoding='utf8'))
    config = request['config']
    with Image.open(request['source']) as document:
        if document.format != 'TIFF': return dict(status='FORMATO_NO_PERMITIDO')
        if not 1 <= document.n_frames <= 80: return dict(status='LIMITE_PAGINAS')
        document.seek(request['page']-1)
        if document.width*document.height > 20_000_000: return dict(status='LIMITE_PIXELES')
        original_size = document.size
        with document.convert('L') as gray:
            gray.thumbnail((2500,2500), Image.Resampling.LANCZOS)
            size = gray.size
            gray.save(task/'page.png',format='PNG',dpi=(300,300))
    runtime = Path(config['runtime'])
    command = [str(runtime/'tesseract.exe'),str(task/'page.png'),str(task/'recognized'),
               '--tessdata-dir',str(runtime/'tessdata'),'-l','spa','--oem','1','--psm',str(config['psm']),
               '-c','tessedit_create_txt=1','-c','tessedit_create_tsv=1']
    result = subprocess.run(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                            timeout=40,shell=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode: return dict(status='ERROR_OCR')
    textfile, tsvfile = task/'recognized.txt',task/'recognized.tsv'
    if textfile.stat().st_size > 400_000 or tsvfile.stat().st_size > 2_000_000:
        return dict(status='RESULTADO_DEMASIADO_GRANDE')
    text = textfile.read_text(encoding='utf8')
    words=[]
    with tsvfile.open(encoding='utf8',newline='') as stream:
        for row in csv.DictReader(stream,delimiter='\t',quoting=csv.QUOTE_NONE):
            if row['level'] != '5' or not row['text']: continue
            words.append(dict(text=row['text'],left=int(row['left']),top=int(row['top']),
                              width=int(row['width']),height=int(row['height']),
                              block=int(row['block_num']),paragraph=int(row['par_num']),line=int(row['line_num']),
                              ocr_confidence=float(row['conf']),coordinate_space=list(size),source_size=list(original_size)))
            if len(words)>20_000: return dict(status='RESULTADO_DEMASIADO_GRANDE')
    return dict(status='OK',text=text,words=words)


if __name__ == '__main__':
    target = Path(sys.argv[1])/'result.json'
    try: output = main(sys.argv[1])
    except subprocess.TimeoutExpired: output = dict(status='TIEMPO_AGOTADO')
    except (OSError,ValueError,EOFError,IndexError,RuntimeError,MemoryError): output = dict(status='ERROR_OCR')
    target.write_text(json.dumps(output,ensure_ascii=False),encoding='utf8')
