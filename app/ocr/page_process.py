"""Entrada privada del helper. No aceptar ejecución sobre archivos de la web."""
import csv
import json
import os
from pathlib import Path
import subprocess
import struct
import sys
import warnings
import re
import math


def orient(gray,config,task):
    """PSM0 separado; nunca puntuar texto reconocido ni probar otras páginas."""
    runtime=Path(config['runtime']);image=task/'page.png'
    gray.save(image,format='PNG',dpi=(300,300))
    info=dict(status='unconfirmed',rotation_cw=0,confidence=None)
    if not config.get('osd_model_hash') or not (runtime/'tessdata/osd.traineddata').is_file():
        return gray,dict(info,status='unavailable')
    command=[str(runtime/'tesseract.exe'),str(image),'stdout','--tessdata-dir',str(runtime/'tessdata'),'-l','osd','--psm','0']
    try:
        result=subprocess.run(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            timeout=8,shell=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode or len(result.stdout)>65536:return gray,info
        output=result.stdout.decode('utf8',errors='replace')
        rotation=re.search(r'^Rotate:\s*(0|90|180|270)\s*$',output,re.M)
        confidence=re.search(r'^Orientation confidence:\s*([0-9.]+)\s*$',output,re.M)
        if not rotation or not confidence:return gray,info
        value=float(confidence.group(1))
        if not math.isfinite(value):return gray,info
        info['confidence']=value
        if value<config['osd_min_confidence']:return gray,info
        degrees=int(rotation.group(1));info.update(status='confirmed',rotation_cw=degrees)
        if degrees:
            corrected=gray.rotate(-degrees,expand=True);gray.close();gray=corrected
            gray.save(image,format='PNG',dpi=(300,300))
        return gray,info
    except (OSError,ValueError,subprocess.TimeoutExpired):return gray,info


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
    if type(request.get('page')) is not int or request['page']!=1:return dict(status='SOLO_PRIMERA_PAGINA')
    if config.get('scope')!='physical-first-page-v1' or config.get('transform')!='gray-fit2500-osd-quarterturn-v1':return dict(status='CONFIGURACION_OBSOLETA')
    with Image.open(request['source']) as document:
        if document.format != 'TIFF': return dict(status='FORMATO_NO_PERMITIDO')
        # No n_frames ni seek posterior: el total llega del metadato ya importado.
        document.seek(0)
        if document.width*document.height > 20_000_000: return dict(status='LIMITE_PIXELES')
        original_size = document.size
        tiff_orientation=document.getexif().get(274,1)
        gray=document.convert('L')  # Pillow aplica la orientación TIFF al decodificar.
        try:
            gray.thumbnail((2500,2500), Image.Resampling.LANCZOS)
            gray,orientation=orient(gray,config,task)
            orientation['tiff_tag']=tiff_orientation
            size = gray.size
        finally:gray.close()
    runtime = Path(config['runtime'])
    command = [str(runtime/'tesseract.exe'),str(task/'page.png'),str(task/'recognized'),
               '--tessdata-dir',str(runtime/'tessdata'),'-l','spa','--oem','1','--psm',str(config['psm']),
               '-c','tessedit_create_txt=1','-c','tessedit_create_tsv=1']
    result = subprocess.run(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                            timeout=32,shell=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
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
    return dict(status='OK',text=text,words=words,orientation=orientation)


if __name__ == '__main__':
    target = Path(sys.argv[1])/'result.json'
    try: output = main(sys.argv[1])
    except subprocess.TimeoutExpired: output = dict(status='TIEMPO_AGOTADO')
    except (OSError,ValueError,EOFError,IndexError,RuntimeError,MemoryError): output = dict(status='ERROR_OCR')
    output['python']=dict(executable=sys.executable,version=sys.version,bits=struct.calcsize('P')*8)
    target.write_text(json.dumps(output,ensure_ascii=False),encoding='utf8')
