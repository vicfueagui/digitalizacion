import csv,io,json,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from app.core import Store
from app.coding import CodingService
from app.workflow_facts import Workflow
from app.operations import Operations
from webapp.csv_reports import build,configuration,selection,csv_text,DEFAULTS,LABELS
from django.http import QueryDict


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'oficina'
        self.s=Store(workspace=self.root);self.f=self.s.save_folio('001/2026','2026-11-20')
        self.w=self.s.save_work(self.f,'AAAA900101HYNBBB01','Ángeles; ficticio',1,digitalizador='Digitalizador ficticio')
        self.s.save_work(self.f,'AAAA900101HYNBBB01','Ángeles; ficticio',2)
        self.s.add_count(self.w,7);self.s.confirm_count(self.w)
        self.s.save_catalog('documento','DP-01','PERSONALES','Acta ficticia')
        from PIL import Image
        p=self.root/'muestra.tif';a=Image.new('L',(30,40),255);b=Image.new('L',(30,40),0)
        a.save(p,save_all=True,append_images=[b],compression='tiff_deflate');a.close();b.close()
        self.c=CodingService(self.s);self.c.import_files(self.w,[p]);self.file=self.c.files(self.w)[0]['id']
        self.c.assign(self.file,'DP-01')
        with self.s.db:
            self.s.db.execute("UPDATE prestamo_items SET sistema_declarado='Sistema ficticio' WHERE id=(SELECT prestamo_item_id FROM trabajos WHERE id=?)",(self.w,))
    def tearDown(self):self.s.db.close();self.tmp.cleanup()
    def result(self,**kw):return build(self.s,{},configuration(self.params(**kw)))
    def params(self,**kw):
        q=QueryDict('',mutable=True,encoding='utf-8');q.update(kw);return q
    def row(self):return next(r for r in self.result()['rows'] if r['id']==self.w)
    def test_default_headers_and_units(self):
        r=self.row();self.assertEqual((r['cantidad_digitales'],r['cantidad_paginas'],r['cantidad_fisicos']),(1,2,7))
        self.assertEqual(r['sistema'],'Sistema ficticio');self.assertEqual(r['fecha_folio'],'2026-11-20')
        self.assertTrue(r['fecha_fisicos']);self.assertTrue(r['fecha_codificado']);self.assertEqual(r['fecha_digitales'],'')
        rows=list(csv.reader(io.StringIO(csv_text([r],DEFAULTS).lstrip('\ufeff')),delimiter=';'))
        self.assertEqual(rows[0],['ID','Folio','Fecha_folio','Digitalizador','Sistema','Nombre','Curp','legajo','Fecha_fisicos','cantidad_fisicos','Fecha_digitales','cantidad_digitales','Fecha codificado','cantidad paginas'])
        self.assertEqual(rows[1][1],'001/2026');self.assertEqual(rows[1][5],'Ángeles; ficticio')
    def test_unknown_counts_are_not_zero(self):
        other=next(r for r in self.result()['rows'] if r['id']!=self.w)
        self.assertIsNone(other['cantidad_fisicos']);self.assertEqual(other['fecha_fisicos'],'')
    def test_unconfirmed_count_clears_date(self):
        with self.s.db:self.s.dirty_count(self.w)
        self.assertIsNone(self.row()['cantidad_fisicos']);self.assertEqual(self.row()['fecha_fisicos'],'')
    def test_missing_coding_audit_not_invented(self):
        with self.s.db:self.s.db.execute("DELETE FROM auditoria WHERE entidad='archivos_tiff'")
        self.assertEqual(self.row()['fecha_codificado'],'')
    def test_inactive_catalogue_is_not_complete_coding(self):
        with self.s.db:self.s.db.execute("UPDATE catalogos SET activo=0 WHERE codigo='DP-01'")
        r=self.row();self.assertEqual((r['fecha_codificado'],r['tiff_pendientes'],r['tiff_codificados']),('',1,0))
    def test_removed_file_not_counted(self):
        self.c.exclude(self.file,'Prueba ficticia de retiro')
        self.assertEqual((self.row()['cantidad_digitales'],self.row()['cantidad_paginas'],self.row()['fecha_codificado']),(0,0,''))
    def test_scan_date_only_if_confirmation_matches_current_inventory(self):
        stage=Workflow(self.s).snapshot(self.w)
        with self.s.db:Workflow(self.s).record(self.w,'escaneo_confirmado',stage['scan_basis'],'Confirmación ficticia')
        self.assertTrue(self.row()['fecha_digitales'])
        with self.s.db:self.s.db.execute('UPDATE archivos_tiff SET paginas=3 WHERE id=?',(self.file,))
        self.assertEqual(self.row()['fecha_digitales'],'')
    def test_filters_and_inclusive_dates(self):
        self.assertEqual(self.result(sistema='SÍSTEMA',legajo='1')['total'],1)
        self.assertEqual(self.result(desde='2026-11-20',hasta='2026-11-20')['total'],2)
        self.assertEqual(self.result(desde='2026-11-21')['total'],0)
        self.assertEqual(build(self.s,{'q':'angeles','digitalizador':'ficticio'},configuration(self.params()))['total'],1)
    def test_missing_dates_excluded_from_range(self):
        result=self.result(fecha_campo='fecha_digitales',desde='2026-01-01')
        self.assertEqual((result['total'],result['missing_dates']),(0,2))
    def test_no_images_no_writes(self):
        self.s.db.execute('PRAGMA query_only=ON');before=self.s.db.total_changes
        with patch('PIL.Image.open',side_effect=AssertionError('No abrir TIFF')):self.assertEqual(self.result()['total'],2)
        self.assertEqual(self.s.db.total_changes,before)
    def test_selection_whitelist_and_order(self):
        self.assertEqual(selection(self.params()),DEFAULTS)
        q=self.params(columnas='1');q.setlist('col',['curp','id']);self.assertEqual(selection(q),('curp','id'))
        for bad in ([],['id','id'],['password'],['id;DROP TABLE trabajos']):
            q.setlist('col',bad)
            with self.assertRaises(ValueError):selection(q)
    def test_invalid_filters_fail_closed(self):
        for kw in ({'legajo':'0'},{'legajo':'1 OR 1=1'},{'desde':'2026-02-30'},{'desde':'2026-12-01','hasta':'2026-01-01'},{'fecha_campo':'password'},{'orden':'SQL'}):
            with self.assertRaises(ValueError):configuration(self.params(**kw))
    def test_formula_and_multiline_cells(self):
        for text in ('=SUM(A1)',' +cmd','\t-cmd','@sum','\ufeff=cmd'):
            value=list(csv.reader(io.StringIO(csv_text([dict(nombre=text)],['nombre']).lstrip('\ufeff')),delimiter=';'))[1][0]
            self.assertEqual(value,"'"+text)
        text='Ángela; "dato"\nsegunda línea'
        parsed=list(csv.reader(io.StringIO(csv_text([dict(nombre=text)],['nombre']).lstrip('\ufeff')),delimiter=';'))
        self.assertEqual(parsed[1],[text])
    def test_principal_is_chosen_before_historical_folio_filter(self):
        folio=self.s.save_folio('NUEVO/2026','2026-12-01')
        new=self.s.save_work(folio,'AAAA900101HYNBBB01','Ángeles; ficticio',1)
        self.s.prefer(new,'Elección ficticia del principal')
        result=build(self.s,{'folio':'001/2026'},configuration(self.params()))
        row=next(r for r in result['rows'] if r['legajo']==1)
        self.assertEqual((row['id'],row['folio'],row['cantidad_digitales']),(new,'NUEVO/2026',0))
        self.assertEqual(len([r for r in result['rows'] if r['legajo']==1]),1)
    def test_new_integration_does_not_borrow_old_confirmation_date(self):
        current=self.s.rows('SELECT * FROM integraciones WHERE trabajo_id=?',(self.w,))[0]
        current.pop('id');current.update(numero=1,fisicos=4)
        with self.s.db:
            ident=self.s.db.execute('INSERT INTO integraciones('+','.join(current)+') VALUES('+','.join('?' for _ in current)+')',tuple(current.values())).lastrowid
            self.s.db.execute('UPDATE trabajos SET integracion_actual_id=?,fisicos=11 WHERE id=?',(ident,self.w))
        row=self.row()
        self.assertEqual((row['cantidad_fisicos'],row['cantidad_digitales'],row['cantidad_paginas']),(11,1,2))
        self.assertEqual(row['fecha_fisicos'],'')
    def test_directory_system_is_preferred_to_declared_text(self):
        from app.directory import Directory
        ident=Directory(self.s).ensure('sistema','Sistema normalizado')
        with self.s.db:self.s.db.execute('UPDATE prestamo_items SET sistema_id=? WHERE id=(SELECT prestamo_item_id FROM trabajos WHERE id=?)',(ident,self.w))
        self.assertEqual(self.row()['sistema'],'Sistema normalizado')
    def test_malformed_audit_is_not_a_date(self):
        with self.s.db:self.s.db.execute("UPDATE auditoria SET despues='invalid' WHERE accion IN ('renombrar','confirmar conteo')")
        row=self.row();self.assertEqual((row['fecha_codificado'],row['fecha_fisicos']),('',''))
    def test_literal_search_does_not_expand_scope(self):
        result=build(self.s,{'q':"%' OR 1=1 --"},configuration(self.params()))
        self.assertEqual(result['total'],0)
    def test_stage_column_keys_and_defaults(self):
        from webapp.csv_reports import COLUMNS,DATE_FIELDS
        self.assertEqual(len(COLUMNS),len(dict(COLUMNS)))
        self.assertIn('etapa_revision_en_curso_primera_entrada',dict(COLUMNS))
        self.assertIn('etapa_revision_en_curso_primera_entrada',DATE_FIELDS)
        self.assertEqual(len(DEFAULTS),14)
    def test_stage_intervals_multiple_visits(self):
        from webapp.stage_reports import history_columns
        rows=[dict(estado='Revisión en curso',inicio='2026-12-15T08:00:00-06:00',fin='2026-12-15T09:30:00-06:00',motivo='Cotejo'),
              dict(estado='Revisión en curso',inicio='2026-12-15T10:00:00-06:00',fin=None,motivo='Revisión nueva')]
        r=history_columns(rows,'Revisión en curso','Revisión en curso')
        self.assertEqual(r['etapa_revision_en_curso_entradas'],2)
        self.assertEqual(r['etapa_revision_en_curso_horas_cerradas'],1.5)
        self.assertEqual(r['etapa_revision_en_curso_intervalos_cronometrados'],1)
        self.assertEqual(r['inicio_etapa_actual'],rows[-1]['inicio'])
        self.assertEqual(r['etapa_revision_en_curso_ultima_salida'],rows[0]['fin'])
    def test_technical_history_and_unknown_durations_are_not_facts(self):
        from webapp.stage_reports import history_columns
        rows=[dict(estado='Recibido',inicio='2026-12-15T08:00:00-06:00',fin=None,motivo='Alta técnica por importación')]
        r=history_columns(rows,'Recibido','Recibido')
        self.assertEqual(r['etapa_recibido_entradas'],0)
        self.assertEqual(r['etapa_recibido_primera_entrada'],'')
        self.assertIsNone(r['etapa_recibido_horas_cerradas'])
    def test_invalid_or_mixed_zone_intervals_not_summed(self):
        from webapp.stage_reports import history_columns
        rows=[dict(estado='Recibido',inicio='2026-12-15T10:00:00-06:00',fin='2026-12-15T09:00:00-06:00',motivo='Registro'),
              dict(estado='Recibido',inicio='2026-12-15T10:00:00',fin='2026-12-15T11:00:00-06:00',motivo='Registro')]
        r=history_columns(rows,'Recibido','Recibido')
        self.assertEqual(r['etapa_recibido_intervalos_cronometrados'],0);self.assertIsNone(r['etapa_recibido_horas_cerradas'])
    def test_zero_duration_is_known_zero_and_no_current_date_is_guessed(self):
        from webapp.stage_reports import history_columns
        rows=[dict(estado='Recibido',inicio='2026-12-15T10:00:00-06:00',fin='2026-12-15T10:00:00-06:00',motivo='Registro')]
        r=history_columns(rows,'Conteo en curso','Recibido')
        self.assertEqual(r['etapa_recibido_horas_cerradas'],0)
        self.assertEqual(r['etapa_recibido_intervalos_cronometrados'],1);self.assertEqual(r['inicio_etapa_actual'],'')
    def test_stage_datetime_range_includes_entire_end_day(self):
        with self.s.db:self.s.db.execute("UPDATE historial SET inicio='2026-12-15T23:59:59-06:00' WHERE trabajo_id=?",(self.w,))
        r=self.result(fecha_campo='etapa_recibido_primera_entrada',desde='2026-12-15',hasta='2026-12-15')
        self.assertIn(self.w,[w['id'] for w in r['rows']])
    def test_stage_quantities_do_not_count_delivery_snapshots_as_active(self):
        f=self.c.file(self.file)
        with self.s.db:
            for n in (1,2):
                ident='fixture-entrega-'+str(n)
                self.s.db.execute("INSERT INTO entregas(id,trabajo_id,numero,creado,operador,estado,ruta) VALUES(?,?,?,'2026-12-15T10:00:00-06:00','Ficticio','Preparada','datos/ficticio')",(ident,self.w,n))
                self.s.db.execute("INSERT INTO entrega_items(entrega_id,documento_id,version_id,archivo_id,nombre,codigo,carpeta,sha256,bytes,paginas,modalidad,ruta) VALUES(?,?,?,?,?,'DP-01','PERSONALES',?,1,2,'Copia','ficticio.tif')",(ident,f['documento_id'],f['version_id'],f['id'],'ficticio.tif',f['hash_actual']))
        r=self.row();self.assertEqual((r['cantidad_digitales'],r['cantidad_paginas'],r['paginas_codificadas']),(1,2,2))
        self.assertEqual((r['entregas_registradas'],r['ultima_entrega_numero'],r['ultima_entrega_paginas']),(2,2,2))
    def test_desk_technical_read_does_not_provision_shortcuts(self):
        from webapp.desk import state
        with self.s.db:self.s.db.execute('DELETE FROM atajos');self.s.db.execute('DELETE FROM atajos_numericos')
        self.s.db.execute('PRAGMA query_only=ON');before=self.s.db.total_changes
        data=state(self.s,self.w,read_only=True)
        self.assertTrue(data['catalog']);self.assertEqual(self.s.db.total_changes,before)
        self.assertIsNone(data['catalog'][0]['number'])
    def test_normal_desk_keeps_existing_shortcut_setup(self):
        from webapp.desk import state
        with self.s.db:self.s.db.execute('DELETE FROM atajos');self.s.db.execute('DELETE FROM atajos_numericos')
        self.assertTrue(state(self.s,self.w)['catalog'][0]['number'])


if __name__=='__main__':unittest.main()
