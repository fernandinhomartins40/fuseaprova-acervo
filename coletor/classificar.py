"""Classifica um documento de concurso pelo texto do link e pelo nome do arquivo (puro).

Tipos: edital, caderno, gabarito_preliminar, gabarito_definitivo, recursos, outro.
A regra é conservadora: só é `gabarito_definitivo` quando o texto diz "definitivo", "final",
"oficial" ou "pós-recurso"; um gabarito sem essas palavras é `gabarito_preliminar`.
"""
import re

from rede import nome_do_arquivo
from texto import chave, limpar_espacos

# Documentos que citam "prova" ou "gabarito" mas não são nem um nem outro.
_OUTRO = re.compile(
    r'\b(CONVOCACAO|CONVOCA|RESULTADO|CLASSIFICACAO|HOMOLOGACAO|NOTA(S)? DE CORTE|LOCAL|LOCAIS|'
    r'ENSALAMENTO|INSCRIC|ISENCAO|HETEROIDENTIFICACAO|TITULOS|PRATICA|APTIDAO|TAF|ENTREVISTA|'
    r'CRONOGRAMA|DEFERIMENTO|INDEFERIMENTO|LAUDO|ATENDIMENTO ESPECIAL|NOME SOCIAL|ANEXO)\b')
_GABARITO = re.compile(r'\bGABARITOS?\b|\bGAB\b')
_DEFINITIVO = re.compile(r'\b(DEFINITIV[OA]S?|DEFINITO|FINAL|FINAIS|OFICIAL|POS RECURSOS?|APOS (OS )?RECURSOS?|RETIFICAD[OA])\b')
_PRELIMINAR = re.compile(r'\b(PRELIMINAR(ES)?|PROVISORI[OA]S?)\b')
_CADERNO = re.compile(
    r'\b(CADERNOS?( DE (QUESTOES|PROVAS?))?|PROVAS? OBJETIVAS?|PROVAS? ESCRITAS?|PROVAS?|QUESTOES)\b')
_RECURSOS = re.compile(r'\b(RECURSOS?|RESPOSTAS? (AOS? )?RECURSOS?|RESPOSTA FORMALIZADA|PARECER(ES)?)\b')
_EDITAL = re.compile(r'\b(EDITAL|RETIFICACAO|ERRATA|ADITIVO|EXTRATO)\b')


def classificar(titulo: str, url: str = '') -> str:
    """Tipo do documento pelo título do link (e, sem título útil, pelo nome do arquivo)."""
    k = chave(f'{titulo} {nome_do_arquivo(url) if url else ""}')
    k = re.sub(r'\bPDF\b', ' ', k)
    if _GABARITO.search(k):
        if _RECURSOS.search(k) and not _DEFINITIVO.search(k):
            return 'recursos'
        if _PRELIMINAR.search(k):
            return 'gabarito_preliminar'
        if _DEFINITIVO.search(k):
            return 'gabarito_definitivo'
        return 'gabarito_preliminar'
    if _RECURSOS.search(k):
        return 'recursos'
    if _OUTRO.search(k):
        return 'outro'
    if _CADERNO.search(k):
        return 'caderno'
    if _EDITAL.search(k):
        return 'edital'
    return 'outro'


_CARGO = re.compile(r'(?:CARGO|EMPREGO|FUN[CÇ][AÃ]O|ESPECIALIDADE)\s*[:\-–]\s*(.+)$', re.I)


def cargo_do_titulo(titulo: str) -> str | None:
    """"Caderno de Questões - Cargo: Professor de Arte" -> "Professor de Arte".
    "Prova Objetiva - Agente Administrativo" -> "Agente Administrativo"."""
    t = limpar_espacos(titulo)
    m = _CARGO.search(t)
    if m:
        return limpar_espacos(m.group(1)).rstrip('.') or None
    partes = re.split(r'\s+[-–]\s+', t)
    if len(partes) >= 2 and _CADERNO.search(chave(partes[0])) and not _CADERNO.search(chave(partes[-1])):
        resto = limpar_espacos(re.sub(r'\.pdf$', '', partes[-1], flags=re.I))
        return resto or None
    return None


def codigo_do_cargo(texto: str) -> str | None:
    """Código numérico do cargo/prova ("101 – Auxiliar de Odontologia", "Prova 03", "Cargo 202")."""
    m = re.match(r'\s*(\d{2,4})\s*[–\-.]\s*\S', texto or '')
    if m:
        return m.group(1)
    m = re.search(r'\b(?:CARGO|PROVA|C[OÓ]DIGO)\s*(?:N[º°O.]*\s*)?(\d{2,4})\b', texto or '', re.I)
    return m.group(1) if m else None
