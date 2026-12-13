import json
import pathlib
import sys

import pytest

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))

from rede import Resposta  # noqa: E402

FIXTURES = AQUI / 'fixtures'


def fixture(nome: str, modo: str = 'r'):
    p = FIXTURES / nome
    return p.read_bytes() if modo == 'rb' else p.read_text(encoding='utf-8')


class TransporteFalso:
    """Responde de um dicionário url -> (status, corpo, cabecalhos) e grava as chamadas."""

    def __init__(self, rotas: dict, padrao=(404, b'', {})):
        self.rotas, self.padrao, self.chamadas = rotas, padrao, []

    def __call__(self, url, cabecalhos, timeout, max_bytes):
        self.chamadas.append((url, cabecalhos))
        r = self.rotas.get(url, self.padrao)
        if isinstance(r, Exception):
            raise r
        if callable(r):
            r = r()
        status, corpo, cab = (r + ({},))[:3] if len(r) == 2 else r
        if isinstance(corpo, str):
            corpo = corpo.encode('utf-8')
        cab = {k.lower(): v for k, v in cab.items()}
        cab.setdefault('content-type', 'text/html; charset=utf-8')
        return Resposta(url, status, cab, corpo)


class Relogio:
    def __init__(self):
        self.t, self.dormidas = 0.0, []

    def __call__(self):
        return self.t

    def dormir(self, s):
        self.dormidas.append(s)
        self.t += s


@pytest.fixture
def relogio():
    return Relogio()


@pytest.fixture
def raiz(tmp_path):
    """Acervo vazio, com bancas.json mínimo."""
    (tmp_path / 'bancas.json').write_text(json.dumps({'bancas': [
        {'slug': 'institutomais', 'nome': 'Instituto Mais', 'site': 'https://www.institutomais.org.br',
         'prioridade': 1, 'verificado': False},
        {'slug': 'teste', 'nome': 'Banca Teste', 'site': 'https://banca.exemplo', 'prioridade': 1,
         'verificado': False, 'coleta': {'listas': ['https://banca.exemplo/encerrados'],
                                          'padrao_certame': '/concurso/(\\d+)'}},
    ]}), encoding='utf-8')
    (tmp_path / 'FILA.json').write_text('[]\n', encoding='utf-8')
    return tmp_path
