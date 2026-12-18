"""Alcance de la asistencia; las páginas físicas posteriores no son entradas OCR."""
SCOPE='physical-first-page-v1'
PREPROCESSING='gray-fit2500-osd-quarterturn-v1'
OSD_MIN_CONFIDENCE=8.0

def compatible_pages(pages):
    return len(pages)==1 and pages[0].page==1 and pages[0].status=='OK' and all(
        pages[0].configuration.get(k)==v for k,v in (('scope',SCOPE),('transform',PREPROCESSING)))
