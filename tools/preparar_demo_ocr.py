"""Crear UNA demostración OCR nueva, nunca reutilizar operación ni otro workspace."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

def create(destination,runtime):
    from app.demo import create_demo
    from app.core import Store
    from app.coding import CodingService
    from PIL import Image,ImageDraw,ImageFont
    from iniciar_web import configure
    root=Path(destination).resolve()
    if root.exists():raise ValueError('La demostración ya existe; se conserva sin sobrescribir.')
    root=create_demo(root);configure(root)
    store=Store(workspace=root);files=[]
    try:
        store.save_catalog('documento','FP-01','PERSONALES','Título profesional · demostración')
        store.save_catalog('documento','FP-02','PERSONALES','Cédula profesional · demostración')
        for i,title in enumerate(['TITULO PROFESIONAL','TITULO PROFESIONAL','CEDULA PROFESIONAL','TITULO PROFESIONAL']):
            im=Image.new('L',(1600,1100),255);draw=ImageDraw.Draw(im)
            draw.text((80,100),title,font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',62),fill=0)
            draw.text((80,450),'DOCUMENTO INVENTADO '+str(i+1),font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',40),fill=0)
            path=root/'muestras'/('Ejemplo OCR %d.tif'%(i+1));im.save(path,compression='tiff_deflate');im.close()
            if CodingService(store).import_files(2,[path])['importados']!=1:raise ValueError('No se importó el ejemplo.')
            files.append(CodingService(store).files(2)[-1]['id'])
    finally:store.db.close()
    (root/'.web/ocr.json').write_text(json.dumps(dict(runtime=str(Path(runtime).resolve()),enabled=True,psm=6)),encoding='utf8')
    from django.contrib.auth.models import User
    user=User.objects.create_superuser('ocr_demo',password='DemoOCR_Ficticia_2026!')
    from webapp.preferences import update
    update(user,dict(kind='layout',layout=dict(left=230,right=360,hide_left=False,hide_right=False,advance=False,view='list',thumb_size=120)),set())
    result=dict(workspace=str(root),work=2,files=files,user='ocr_demo',password='DemoOCR_Ficticia_2026!',synthetic=True)
    (root/'GUIA_DEMO_OCR.txt').write_text('DEMOSTRACIÓN FICTICIA, sin datos originales.\nUsuario: ocr_demo\nClave: DemoOCR_Ficticia_2026!\nExpediente 2. Ejemplo OCR 1: elige FP-01 con Recordar marcado. Luego analiza Ejemplo OCR 2 y revisa la sugerencia. Ejemplo 3 es una cédula.\nNo publica reglas Access ni aplica códigos sin confirmación.\n',encoding='utf8')
    return result

if __name__=='__main__':
    print(json.dumps(create(sys.argv[1],sys.argv[2]),ensure_ascii=True))
