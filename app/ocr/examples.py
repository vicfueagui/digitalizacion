"""Ejemplos inventados para probar mecánica; no proceden de Access ni son reglas oficiales."""
EXAMPLES=(('DP-05','Clave Unica de Registro de Poblacion'),
          ('DP-04','Registro Federal de Contribuyentes'),
          ('FP-02','Cedula Profesional'),('FP-01','Titulo Profesional'),
          ('HL-12','Hoja Unica de Servicios'),('HL-13','Formato Unico de Personal'),
          ('HL-34','Solicitud de dias economicos'),('HL-40','Licencia medica'),
          ('HL-16','Licencia con goce de sueldo'))

def synthetic_rules():
    result=[]
    for code,text in EXAMPLES:
        ident='demo-'+code
        result.append(dict(rule_id=ident,revision=1,status='draft',target_code=code,
            source=dict(type='synthetic_test',database_sha256=None,object_name='fixture-inventada',
                        source_key=ident,validation_status='pending'),priority=10,weight=10,
            conditions=dict(all=[dict(type='phrase',value=text,scope='heading')],any=[],
                none=[dict(type='token',value='acompaña',scope='anywhere')]),
            action='SUGGEST_ONLY',tests=[ident+'-positive',ident+'-negative'],
            author='Fixture sintetica',created_at='2026-11-09'))
    return result
