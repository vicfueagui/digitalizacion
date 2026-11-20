"""Normalización lexical v1 con offsets al original, sin sustitución O/0 o I/1."""
import unicodedata
from dataclasses import dataclass

VERSION = 'unicode-tokens-1'
MAX_CHARS = 100000

@dataclass(frozen=True)
class Token:
    text: str
    start: int
    end: int
    line: int

@dataclass(frozen=True)
class NormalizedPage:
    original: str
    tokens: tuple
    version: str = VERSION

def normalize(text):
    if not isinstance(text, str) or len(text) > MAX_CHARS:
        raise ValueError('Texto fuera de los límites del normalizador.')
    tokens=[]; letters=[]; start=None; end=0; line=0; token_line=0
    def flush():
        nonlocal letters, start
        if letters:
            tokens.append(Token(''.join(letters), start, end, token_line))
        letters=[];start=None
    for index,char in enumerate(text):
        # NFKD incluye expansión de ligaduras; offsets siguen apuntando al original.
        folded=''.join(c for c in unicodedata.normalize('NFKD',char).upper()
                       if not unicodedata.combining(c))
        if not folded and unicodedata.combining(char):
            if letters:end=index+1
            continue
        for value in folded:
            if value.isalnum():
                if start is None:start=index;token_line=line
                letters.append(value);end=index+1
            else:flush()
        if char=='\n':line+=1
    flush()
    return NormalizedPage(text,tuple(tokens))

def phrase(value):
    return tuple(token.text for token in normalize(value).tokens)
