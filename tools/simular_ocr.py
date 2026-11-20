"""Demostración offline exclusivamente ficticia. No abre bases ni TIFF ni escribe códigos."""
import json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ocr.examples import EXAMPLES, synthetic_rules
from app.ocr.contracts import OCRPage
from app.ocr.rules import RuleEngine

def main():
    rules=synthetic_rules();codes=[c for c,_ in EXAMPLES];engine=RuleEngine();results=[]
    cases=[(code,text) for code,text in EXAMPLES]+[
        (None,''),(None,'Documento sin titulo con sello borroso'),
        (None,'Se anexan CURP y RFC, ademas de una carta de traslado.'),
        (None,'La cedula profesional acompaña al titulo y las constancias de estudio.'),
        (None,'Titulo profesional\nCedula profesional')]
    for i,(expected,text) in enumerate(cases,1):
        s=engine.suggest([OCRPage('0'*64,0,text,'SINTETICO','1')],rules,codes,simulation=True)
        code=s.candidates[0].code if s.candidates and not s.abstention else None
        assert code==expected,(i,code,expected)
        results.append(dict(case=i,proposed=code,reason=s.abstention,score=s.candidates[0].score if s.candidates else None))
    print(json.dumps(dict(synthetic=True,real_accuracy='NO_MEDIDA',rules_source='INVENTADAS_NO_ACCESS',
                         auto_apply=False,ok=True,cases=results),ensure_ascii=True,indent=2))
if __name__=='__main__':main()
