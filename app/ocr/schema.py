"""Extensión OCR 1: migración explícita y atómica, sin cambiar negocio 9/5."""
import sqlite3
from .jobs import SCHEMA as JOBS
from .memory import SCHEMA as MEMORY
from .governance import SCHEMA as GOVERNANCE
VERSION=1
MARKER='CREATE TABLE ocr_schema (id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL)'

def objects(db):
    return {r[0]:r[1] for r in db.execute("SELECT name,sql FROM sqlite_master WHERE name GLOB 'ocr_*' AND sql IS NOT NULL")}

def expected_objects():
    ref=sqlite3.connect(':memory:')
    try:
        ref.executescript(JOBS+MEMORY+GOVERNANCE)
        ref.execute(MARKER)
        return objects(ref)
    finally:ref.close()

def verify(db):
    if objects(db)!=expected_objects():raise ValueError('Esquema OCR incompatible; requiere revisión de actualización.')
    if [tuple(r) for r in db.execute('SELECT id,version FROM ocr_schema')]!=[(1,VERSION)]:raise ValueError('Versión OCR incompatible.')

def migrate(db,after_statement=None):
    if db.in_transaction:raise ValueError('Migración OCR requiere transacción propia.')
    existing=objects(db)
    if existing:
        verify(db);return False
    expected=expected_objects()
    db.execute('BEGIN IMMEDIATE')
    try:
        for index,sql in enumerate(expected.values()):
            db.execute(sql)
            if after_statement:after_statement(index)
        db.execute('INSERT INTO ocr_schema VALUES(1,?)',(VERSION,))
        verify(db)
        if db.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Relaciones inválidas después de ampliar OCR.')
        db.commit()
    except BaseException:db.rollback();raise
    return True
