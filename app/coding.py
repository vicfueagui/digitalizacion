"""Codificación local de copias TIFF. Nunca modifica el origen seleccionado."""
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import uuid
from pathlib import Path
from . import VERSION
from .core import ROOT, now, js
from .import_policy import visible_name

ALPHABET='ASDFGHJKLQWERTYUIOPZXCVBNM'
SHORTCUTS=[a+b for a in ALPHABET[:8] for b in ALPHABET[:8]]
SHORTCUTS += [a+b for a in ALPHABET for b in ALPHABET if a+b not in SHORTCUTS]
MAX_PIXELS=36000000


class MoveRecoveryRequired(ValueError):
    requires_recovery = True


def pillow():
    try:
        from PIL import Image, TiffImagePlugin
    except ImportError:
        raise ValueError('Falta el visor TIFF. Cierra el programa y ejecuta INSTALAR_VISOR.bat; consulta ACTUALIZACION.html.')
    return Image,TiffImagePlugin


def digest(path):
    h=hashlib.sha256()
    with open(str(path),'rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def page_info(path, decode=False):
    Image,_=pillow();result=[]
    with Image.open(str(path)) as im:
        if im.format!='TIFF':raise ValueError('El archivo no es TIFF: '+Path(path).name)
        for i in range(im.n_frames):
            im.seek(i)
            if im.width*im.height>MAX_PIXELS:
                raise ValueError('La página {} supera 36 millones de píxeles. Usa una copia a menor resolución en este equipo.'.format(i+1))
            if im.mode not in ('1','L','RGB','RGBA','P'):
                raise ValueError('Modo TIFF no admitido para edición: '+im.mode)
            if decode:im.load()
            result.append({'size':im.size,'mode':im.mode,'dpi':im.info.get('dpi',(300,300))})
    if not result:raise ValueError('TIFF sin páginas.')
    return result


def combined_operations(ops):
    result=[]
    for op in ops:
        if op[0]=='rotate':
            angle=float(op[1])
            if not -180<=angle<=180:raise ValueError('Ángulo fuera de -180 a 180 grados.')
            if result and result[-1][0]=='rotate':angle+=result.pop()[1]
            angle=(angle+180)%360-180
            result.append(('rotate',angle))
        else:result.append(op)
    return [op for op in result if op[0]!='rotate' or abs(op[1])>1e-9]


def render_page(path,index,ops=()):
    Image,_=pillow()
    with Image.open(str(path)) as im:
        im.seek(index)
        if im.width*im.height>MAX_PIXELS:raise ValueError('Página demasiado grande para este visor.')
        # Copiar una sola página; Pillow aplica la orientación TIFF al decodificar.
        frame=im.copy()
    for op in combined_operations(ops):
        if op[0]=='crop':
            x1,y1,x2,y2=map(int,op[1:])
            if not (0<=x1<x2<=frame.width and 0<=y1<y2<=frame.height):raise ValueError('Recorte fuera de la imagen.')
            frame=frame.crop((x1,y1,x2,y2))
        elif op[0]=='rotate':
            angle=float(op[1])
            if not (-180<=angle<=180):raise ValueError('Ángulo fuera de -180 a 180 grados.')
            if angle%90==0:
                frame=frame.rotate(angle,expand=True)
            else:
                # Interpolación en gris/color; no convertir texto a blanco/negro con umbral arbitrario.
                mode='RGB' if frame.mode in ('RGB','RGBA','P') else 'L'
                frame=frame.convert(mode).rotate(angle,resample=Image.Resampling.BICUBIC,expand=True,fillcolor='white')
        elif op[0]=='replace_page':
            frame.close();frame=render_page(op[1],int(op[2]))
        else:raise ValueError('Operación desconocida.')
    return frame


def stream_edit(source,target,page,ops):
    """Reescribe todas las páginas con memoria acotada, editando solo la elegida."""
    Image,Tiff=pillow();infos=page_info(source)
    if not 0<=page<len(infos):raise ValueError('Página inexistente.')
    # Pillow 12 hereda de BytesIO y puede volver a llamar close desde su
    # finalizador. Cerrar una sola vez el archivo y el buffer evita buscar
    # offsets en un descriptor ya cerrado; los errores reales se propagan.
    import io
    class ClosingTiffWriter(Tiff.AppendingTiffWriter):
        def close(self):
            if getattr(self,'_closed_once',False):return
            try:
                if hasattr(self,'f') and not self.f.closed:super().close()
            finally:
                self._closed_once=True
                if isinstance(self,io.BytesIO):io.BytesIO.close(self)
    with Image.open(str(source)) as original, ClosingTiffWriter(str(target),True) as writer:
        for index,info in enumerate(infos):
            original.seek(index)
            # Solo etiquetas descriptivas, nunca offsets/compression/orientation heredados.
            tags={tag:original.tag_v2[tag] for tag in (269,270,271,272,285,306,315,33432) if tag in original.tag_v2}
            image=render_page(source,index,ops) if index==page else original.copy()
            dpi=info['dpi']
            if index==page:
                replacement=next((op for op in ops if op[0]=='replace_page'),None)
                if replacement:dpi=page_info(replacement[1])[int(replacement[2])]['dpi']
            if index==page:
                rotation=sum(float(op[1]) for op in ops if op[0]=='rotate')
                if rotation%180 in (90,):dpi=(dpi[1],dpi[0])
            kwargs={'compression':'tiff_deflate','dpi':dpi,'tiffinfo':tags}
            if original.info.get('icc_profile'):kwargs['icc_profile']=original.info['icc_profile']
            image.save(writer,format='TIFF',**kwargs);writer.newFrame();image.close()
    # Comprobar todas las páginas, no solo el encabezado o la primera página.
    if len(page_info(target,True))!=len(infos):raise ValueError('La copia editada perdió páginas; no se aplicará.')
    with Image.open(str(source)) as a,Image.open(str(target)) as b:
        for index in range(len(infos)):
            expected=render_page(source,index,ops) if index==page else None
            a.seek(index);b.seek(index)
            if expected is None:expected=a.copy()
            if expected.size!=b.size or expected.mode!=b.mode or expected.tobytes()!=b.tobytes():
                raise ValueError('La verificación de píxeles falló; no se reemplazó la copia de trabajo.')
            expected.close()


from .coding_v3 import CodingV3

from .content_coding import ContentCoding

class CodingService(ContentCoding, CodingV3):
    def __init__(self,store,root=None):
        self.store=store;self.root=store.workspace.root
        if root is not None and Path(root).resolve()!=self.root:
            raise ValueError('La raíz TIFF debe coincidir con el espacio de la base.')
        self.ensure_shortcuts();self.ensure_numeric()

    def ensure_shortcuts(self):
        missing=self.store.rows("""SELECT c.id FROM catalogos c LEFT JOIN atajos a ON a.catalogo_id=c.id
            WHERE c.tipo='documento' AND a.catalogo_id IS NULL ORDER BY c.codigo,c.id""")
        if not missing:return
        with self.store.db:
            existing=self.store.rows('SELECT secuencia,favorito FROM atajos')
            used={r['secuencia'] for r in existing};favorites={r['favorito'] for r in existing}
            for cat in missing:
                seq=next((s for s in SHORTCUTS if s not in used),None)
                if not seq:continue
                favorite=len(used)+1 if len(used)<9 else None
                if favorite in favorites:favorite=None
                self.store.db.execute('INSERT INTO atajos(catalogo_id,secuencia,favorito) VALUES(?,?,?)',(cat['id'],seq,favorite))
                used.add(seq);favorites.add(favorite)

    def catalog(self):
        self.ensure_shortcuts();self.ensure_numeric()
        return self.store.rows("SELECT c.*,a.secuencia,a.favorito,n.combinacion,n.numero FROM catalogos c LEFT JOIN atajos a ON a.catalogo_id=c.id JOIN atajos_numericos n ON n.catalogo_id=c.id WHERE c.tipo='documento' AND c.activo=1 ORDER BY c.codigo")

    def set_shortcut(self,catalog_id,sequence,favorite=None):
        sequence=sequence.strip().upper()
        if not re.fullmatch('[A-Z]{2}',sequence):raise ValueError('Escribe dos letras A-Z, por ejemplo AS.')
        favorite=int(favorite) if favorite else None
        if favorite is not None and favorite not in range(1,10):raise ValueError('Favorito: 1 a 9 o vacío.')
        with self.store.db:
            before=self.store.rows('SELECT * FROM atajos WHERE catalogo_id=?',(catalog_id,))
            self.store.db.execute('UPDATE atajos SET secuencia=?,favorito=? WHERE catalogo_id=?',(sequence,favorite,catalog_id))
            self.store.audit('atajos',catalog_id,'configurar',before,{'secuencia':sequence,'favorito':favorite},'Preferencia del operador')

    def path(self,relative):return self.store.workspace.path(relative)

    def relative(self,path):return self.store.workspace.relative(path)

    def work_dir(self,work):return self.path('datos/tiff/trabajo_'+str(int(work)))

    def active_work(self,work):
        if self.store.rows("SELECT id FROM operaciones_almacen WHERE estado!='Completada'"):
            raise ValueError('Hay una operación de almacenamiento pendiente. Reanuda su diario antes de cambiar TIFF.')
        if self.store.rows("SELECT id FROM operaciones_tiff WHERE trabajo_id=? AND estado='Preparada'",(work,)):
            raise ValueError('Existe una operación interrumpida. Pulsa Recuperar operación antes de continuar.')
        if not getattr(self,'_resuming_replacement',False) and self.store.rows("SELECT s.id FROM sustituciones_tiff s JOIN correcciones_tiff c ON c.id=s.correccion_id JOIN archivos_tiff a ON a.id=c.archivo_id WHERE a.trabajo_id=? AND s.fase!='Completada'",(work,)):
            raise ValueError('Hay una sustitución interrumpida. Usa Recuperar operación antes de cambiar archivos.')
        w=self.store.one('trabajos',work)
        if not w['activo'] or w['estado']=='Expediente cerrado':raise ValueError('Reactiva o reabre el expediente antes de codificar.')
        return w

    def _recover_legacy(self,work):
        pending=self.store.rows("SELECT * FROM operaciones_tiff WHERE trabajo_id=? AND estado='Preparada' ORDER BY id",(work,))
        recovered=0
        for op in pending:
            info=json.loads(op['detalle'])
            if op['tipo']=='paginas':
                from .pages import PageOperations
                PageOperations(self).recover(op)
                recovered+=1
                continue
            if op['tipo']=='importar':
                # Cuarentena de copias sin registrar; nunca eliminar la fuente externa.
                quarantine=self.path(self.work_dir(work)/'recuperados');quarantine.mkdir(exist_ok=True)
                for key in ('original','copia'):
                    path=self.path(info[key])
                    if path.exists():self.move_file(path,quarantine/(uuid.uuid4().hex+path.suffix))
            else:
                row=self.file(op['archivo_id']);expected=self.path(row['ruta'])
                if expected.exists() and digest(expected)==row['hash_actual']:
                    if op['tipo'] in ('renombrar','organizar'):
                        other=self.path(info['despues'] if op['tipo']=='renombrar' else info['target'])
                        # Interrupción entre link y unlink: el destino es otro enlace al MISMO archivo.
                        if other!=expected and other.exists() and os.path.samefile(str(other),str(expected)):
                            other.unlink()
                else:
                    if op['tipo'] in ('editar','restaurar original'):
                        backup=self.path(info['respaldo'])
                        if not backup.exists() or digest(backup)!=row['hash_actual']:raise ValueError('No se puede recuperar automáticamente. Conserva la carpeta y revisa el registro '+str(op['id']))
                        temp=expected.with_name('.recover_'+uuid.uuid4().hex+'.tmp');shutil.copy2(str(backup),str(temp));os.replace(str(temp),str(expected))
                    else:
                        other=self.path(info['despues']) if op['tipo']=='renombrar' else self.path(info['target'])
                        if expected.exists() or not other.exists() or digest(other)!=row['hash_actual']:raise ValueError('Conflicto durante recuperación. No se sobrescribieron archivos.')
                        self.move_file(other,expected)
            with self.store.db:
                self.finish(op['id'],'Recuperada sin aplicar')
                self.store.audit('operaciones_tiff',op['id'],'recuperar',op,None,'Recuperación conservadora tras interrupción')
            recovered+=1
        return recovered+self.resume_replacements(work)

    def files(self,work,order='Fecha escaneo',reverse=False):
        rows=self.store.rows('SELECT * FROM archivos_tiff WHERE trabajo_id=? AND activo=1',(work,))
        keys={'Fecha escaneo':lambda r:(r['fecha_origen'],r['id']),'Fecha creación':lambda r:(r['creacion_origen'],r['id']),'Nombre':lambda r:visible_name(r).casefold(),'Código':lambda r:(r['codigo'] or '',r['id'])}
        return sorted(rows,key=keys[order],reverse=reverse)

    def file(self,ident):
        rows=self.store.rows('SELECT * FROM archivos_tiff WHERE id=?',(ident,))
        if not rows:raise ValueError('Archivo inexistente.')
        return rows[0]

    def checked(self,ident):
        r=self.file(ident);self.active_work(r['trabajo_id']);p=self.path(r['ruta'])
        if not r['activo']:raise ValueError('El TIFF está retirado. Restáuralo desde Retirados antes de usarlo.')
        if not p.is_file() or digest(p)!=r['hash_actual']:raise ValueError('La copia de trabajo cambió o desapareció fuera del programa. Conserva originales y consulta el historial antes de continuar.')
        return r,p

    def invalidate(self,work):
        self.store.invalidate_inventory(work,'Cambios TIFF pendientes de organizar y validar')

    def log(self,work,ident,kind,detail):
        with self.store.db:
            return self.store.db.execute('INSERT INTO operaciones_tiff(fecha,trabajo_id,archivo_id,tipo,estado,detalle) VALUES(?,?,?,?,?,?)',(now(),work,ident,kind,'Preparada',js(detail))).lastrowid

    def finish(self,op,state):self.store.db.execute('UPDATE operaciones_tiff SET estado=? WHERE id=?',(state,op))

    def copy_new(self, source, target):
        target=self.path(target)
        # Apertura exclusiva: una colisión concurrente nunca trunca el archivo existente.
        with target.open('xb') as out, Path(source).open('rb') as inp:
            shutil.copyfileobj(inp,out,1024*1024)
            out.flush();os.fsync(out.fileno())
        shutil.copystat(str(source),str(target))

    def move_file(self, source, target):
        source=self.path(source);target=self.path(target)
        if source==target:return
        if any(p.name.casefold()==target.name.casefold() for p in target.parent.iterdir()):
            raise ValueError('Colisión de destino; no se sobrescribió: '+target.name)
        # link es atómico y falla si ya existe el destino. Ambos viven en la misma raíz.
        os.link(str(source),str(target))
        try:
            source.unlink()
        except Exception as error:
            try:
                # Solo retirar el enlace que acabamos de crear; nunca un archivo ajeno.
                if not os.path.samefile(str(source),str(target)):
                    raise OSError('El destino cambió durante el movimiento.')
                target.unlink()
            except OSError:
                raise MoveRecoveryRequired('Movimiento interrumpido. Se conservaron los archivos; usa Recuperar operación.') from error
            raise


    @staticmethod
    def free_name(path,exclude=None):
        path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
        occupied={p.name.casefold() for p in path.parent.iterdir() if exclude is None or p.resolve()!=Path(exclude).resolve()}
        candidate=path;n=2
        while candidate.name.casefold() in occupied:
            candidate=path.with_name(path.stem+' ('+str(n)+')'+path.suffix);n+=1
        return candidate

    def code_for_name(self,name):
        match=re.fullmatch(r'((?:DP|FP|HL)-\d{2,3})(?:[ _(-].*)?\.(?:tif|tiff)',name,re.I)
        if not match:return None
        code=match[1].upper()
        return next((c for c in self.catalog() if c['codigo']==code),None)







    def metrics(self,work,items,moved,dest):
        # Esquema explícito idéntico en métricas al original, origen APP identificado sin fingir ejecución BAT.
        p={'VERSION_BAT':'APP_'+VERSION,'VERSION_REGLA':'1P_INDIVIDUAL_2P_MULTI','FECHA':dt.datetime.now().strftime('%d/%m/%Y'),'HORA':dt.datetime.now().strftime('%H:%M:%S')}
        w=self.store.one('trabajos',work);p.update(CURP=w['curp'],DIGITALIZADOR=self.store.operador,HOJAS_FISICAS=w['fisicos'])
        for group,rows in [('MOV',moved),('INV',items)]:
            for suffix,folder in [('P','PERSONALES'),('F','FEDERAL'),('TOTAL',None)]:
                subset=[r for r in rows if folder is None or r['carpeta']==folder];prefix=group+'_'+suffix
                ind=sum(r['paginas']==1 for r in subset);multi=sum(r['paginas']>=2 for r in subset);pages=sum(r['paginas'] for r in subset)
                p[prefix+('_ARCHIVOS_CARPETAS' if prefix=='INV_TOTAL' else '_ARCHIVOS')]=len(subset)
                for key,val in [('INDIVIDUALES',ind),('MULTI',multi),('NO_CLASIFICADOS',0),('PAG_INDIVIDUALES',ind),('PAG_MULTI',pages-ind)]:p[prefix+'_'+key]=val
                p[prefix+('_PAG_CARPETAS' if prefix=='INV_TOTAL' else '_PAG_TOTAL')]=pages
        p.update(INV_P_DP=sum(r['codigo'].startswith('DP') and r['carpeta']=='PERSONALES' for r in items),INV_P_FP=sum(r['codigo'].startswith('FP') and r['carpeta']=='PERSONALES' for r in items),INV_F_HL=sum(r['codigo'].startswith('HL') and r['carpeta']=='FEDERAL' for r in items),TOTAL_DIGITALES_TIFF=len(items),TIFF_RAIZ_CURP=0,PAG_CONOCIDAS_RAIZ=0,TIFF_NO_LEGIBLES_RAIZ=0,TOTAL_PAG_DIGITALES_CONOCIDAS=sum(r['paginas'] for r in items),ESTADO_CONTEO_PAGINAS='COMPLETO',CONFLICTOS=0,ERRORES_MOVIMIENTO=0,ERRORES_LECTURA_TIFF=0,TIFF_SUELTOS_ESCANER=0,TIFF_NO_ESPERADOS_CURP=0,RESULTADO='OK',RUTA_EXPEDIENTE=str(dest),APUNTE_FOLDER='Generado por aplicación; inventario limitado a las copias gestionadas de este trabajo.')
        return p
