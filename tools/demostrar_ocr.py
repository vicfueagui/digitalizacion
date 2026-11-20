"""Demostración local con TIFF creados aquí; no abre expedientes o bases."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ocr.runtime import TesseractEngine,configuration,digest
from app.ocr.rules import RuleEngine
from app.ocr.examples import synthetic_rules,EXAMPLES


def main():
    from PIL import Image,ImageDraw,ImageFont
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime',required=True)
    args=parser.parse_args()
    config=configuration(args.runtime,6)
    output=[]
    cases=[(['CLAVE UNICA DE REGISTRO DE POBLACION'],'DP-05'),
           (['REGISTRO FEDERAL DE CONTRIBUYENTES'],'DP-04'),
           (['TITULO PROFESIONAL','CEDULA PROFESIONAL'],None),([''],None)]
    with tempfile.TemporaryDirectory(prefix='digitalizacion-ocr-demo-') as folder:
        root=Path(folder);(root/'tmp').mkdir();(root/'source').mkdir()
        engine=TesseractEngine(config,root/'tmp',root/'source')
        for n,(titles,expected) in enumerate(cases,1):
            frames=[]
            for title in titles:
                frame=Image.new('L',(2200,900),255)
                if title:ImageDraw.Draw(frame).text((70,100),title,font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',55),fill=0)
                frames.append(frame)
            source=root/'source'/('ficticio-%s.tif'%n)
            frames[0].save(source,save_all=True,append_images=frames[1:],compression='tiff_deflate')
            for frame in frames:frame.close()
            h=digest(source)
            pages=[engine.read(source,h,page) for page in range(1,len(titles)+1)]
            suggestion=RuleEngine().suggest(pages,synthetic_rules(),[c for c,_ in EXAMPLES],simulation=True)
            proposed=suggestion.candidates[0].code if suggestion.candidates and not suggestion.abstention else None
            if proposed!=expected or digest(source)!=h:raise AssertionError('Demostración no coincide con lo esperado.')
            output.append(dict(case=n,pages=len(titles),proposed=proposed,abstention=suggestion.abstention,
                               original_unchanged=True,elapsed_ms=sum(p.elapsed_ms for p in pages)))
    print(json.dumps(dict(synthetic=True,ok=True,engine=config['engine_version'],language='spa',
                         rules='INVENTADAS_NO_ACCESS',real_accuracy='NO_MEDIDA',auto_apply=False,cases=output),ensure_ascii=False,indent=2))


if __name__=='__main__':main()
