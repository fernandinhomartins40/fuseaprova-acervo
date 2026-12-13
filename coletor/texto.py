"""Utilitários de texto (puros), equivalentes aos de packages/crawler/src/util/texto.ts."""
import hashlib
import re
import unicodedata


def sem_acentos(texto: str) -> str:
    """"Câmara" -> "Camara"."""
    return ''.join(c for c in unicodedata.normalize('NFD', texto) if not unicodedata.combining(c))


def limpar_espacos(texto: str) -> str:
    """Junta espaços repetidos e apara as pontas (inclui NBSP)."""
    return re.sub(r'\s+', ' ', re.sub(r'[   ]', ' ', texto or '')).strip()


def chave(texto: str) -> str:
    """Forma comparável: sem acento, maiúscula, só letras e dígitos separados por espaço."""
    return limpar_espacos(re.sub(r'[^A-Z0-9]+', ' ', sem_acentos(texto or '').upper()))


def slug(texto: str, maximo: int = 80) -> str:
    """"Salgado Filho/PR" -> "salgado-filho-pr"."""
    s = re.sub(r'[^a-z0-9]+', '-', sem_acentos(texto or '').lower()).strip('-')
    return s[:maximo].strip('-') or 'sem-nome'


def similaridade(a: str, b: str) -> float:
    """Jaccard entre os conjuntos de palavras (0 a 1)."""
    pa, pb = set(chave(a).split()), set(chave(b).split())
    if not pa and not pb:
        return 1.0
    return len(pa & pb) / len(pa | pb)


def normalizar_para_hash(texto: str) -> str:
    """Minúsculas, sem acento, sem marcas de estilo e sem espaços extras (regra de deduplicação)."""
    return limpar_espacos(sem_acentos((texto or '').replace('*', '')).lower())


def hash_questao(enunciado: str, alternativas: list) -> str:
    """Hash do enunciado + alternativas normalizados (sha256, hex)."""
    partes = [normalizar_para_hash(enunciado)]
    partes += [normalizar_para_hash(a['texto'] if isinstance(a, dict) else a) for a in alternativas]
    return hashlib.sha256('\n'.join(partes).encode('utf-8')).hexdigest()


def separar_uf(orgao: str):
    """"Pref. Imbituva/PR" -> ("Pref. Imbituva", "PR"); também aceita " - PR" e " / SP"."""
    m = re.search(r'\s*[/-]\s*([A-Z]{2})\s*$', orgao or '')
    if not m:
        return limpar_espacos(orgao or ''), None
    return limpar_espacos(orgao[:m.start()]), m.group(1)


def ano_do_texto(texto: str):
    """Primeiro ano plausível (2000 a 2099) que aparece no texto, ou None."""
    m = re.search(r'(?<!\d)(20\d\d)(?!\d)', texto or '')
    return int(m.group(1)) if m else None
