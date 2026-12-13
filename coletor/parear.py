"""Junta o caderno ao bloco certo do gabarito definitivo (por código do cargo, nome do cargo e
número de questões) e compara com o preliminar, quando a banca publicou os dois."""
from __future__ import annotations

from classificar import codigo_do_cargo
from gabarito import ErroGabarito, escolher_gabarito


def bloco_do_caderno(gab: dict, cargo_item: str | None, cargo_capa: str | None, total: int) -> dict:
    """Bloco de respostas do gabarito para este caderno. Tenta o cargo da capa e o da página."""
    codigo = codigo_do_cargo(cargo_capa or '') or codigo_do_cargo(cargo_item or '')
    erros = []
    for cargo in list(dict.fromkeys(c for c in (cargo_capa, cargo_item) if c)) + [None]:
        try:
            return escolher_gabarito(gab, cargo, total, codigo)
        except ErroGabarito as e:
            erros.append(str(e))
    raise ErroGabarito(erros[0])


def divergencias_sem_marca(definitivo: dict, preliminar: dict) -> list:
    """Números em que o definitivo traz outra letra que o preliminar sem dizer que alterou nem anular."""
    saida = []
    for n, d in definitivo.items():
        p = preliminar.get(n)
        if not p or d.get('anulada') or d.get('alterada'):
            continue
        if p.get('letra') and d.get('letra') and p['letra'] != d['letra']:
            saida.append(n)
    return saida
