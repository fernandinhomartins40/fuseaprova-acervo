"""Adaptadores por banca. Cada módulo `bancas/<slug>.py` expõe `catalogar(cliente, banca, log, raiz)`,
que devolve a lista de certames no formato de catalogo/<banca>.json. Bancas sem módulo próprio usam o
adaptador genérico, desde que tenham o campo `coleta` em bancas.json."""
import importlib


def adaptador(slug: str):
    nome = slug.replace('-', '_')
    try:
        return importlib.import_module(f'bancas.{nome}')
    except ModuleNotFoundError as e:
        if e.name != f'bancas.{nome}':
            raise
        return importlib.import_module('bancas.generico')
