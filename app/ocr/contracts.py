"""Contratos sin Django ni dependencias nuevas; compatibles con Python 3.8."""
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

@dataclass(frozen=True)
class OCRPage:
    original_hash: str
    page: int
    text: str
    engine: str
    engine_version: str
    language: str = 'spa'
    status: str = 'OK'
    words: tuple = ()
    elapsed_ms: int = 0
    configuration: dict = field(default_factory=dict)

@dataclass(frozen=True)
class Evidence:
    rule_id: str
    page: int
    line: int
    start: int
    end: int
    condition: str
    # Solo fragmento coincidente, nunca toda la página. Tratar como privado.
    excerpt: str

@dataclass(frozen=True)
class Candidate:
    code: str
    score: int
    rule_ids: Tuple[str, ...]
    evidence: Tuple[Evidence, ...]

@dataclass(frozen=True)
class Suggestion:
    candidates: Tuple[Candidate, ...]
    abstention: Optional[str]
    ruleset_hash: str
    catalog_hash: str
    normalizer_version: str
    engine_version: str
    synthetic: bool
    can_auto_apply: bool = False

class OCREngine:
    def recognize(self, page, configuration):
        raise NotImplementedError

class Classifier:
    def suggest(self, document_pages, rule_set, active_catalog):
        raise NotImplementedError
