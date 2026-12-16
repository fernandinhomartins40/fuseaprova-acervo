import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / 'ferramentas'))
import radar_concursos as r  # noqa: E402


def test_prova_no_edital_ignora_dia_util():
    t = 'A prova objetiva será aplicada no dia 14 de fevereiro de 2027. Gabarito da prova objetiva: data 15/02/2027.'
    assert r.prova_no_edital(t, datetime.date(2027, 1, 20)) == '14/02/2027'
    assert r.prova_no_edital('Gabarito da prova objetiva data 15/02/2027', datetime.date(2027, 1, 20)) is None


def test_da_pagina_corrige_ano_errado():
    c = r.da_pagina('Inscrições:\n02/12/2026 00:00 a 04/01/2027 23:59\nData da prova: 17/01/2026\nR$ 2.949,54')
    assert (c['inicio'], c['fim'], c['prova'], c['maiorSalario']) == ('02/12/2026', '04/01/2027', '17/01/2027', 2949.54)


def test_cronograma_fepese():
    t = '2026 - PM VARGEM | Período de inscrições | 27/11/2026 - 28/12/2026 | Publicação dos locais de prova | 25/01/2027 | Prova Objetiva | 31/01/2027'
    assert r.cronograma_fepese(t) == {'inicio': '27/11/2026', 'fim': '28/12/2026', 'prova': '31/01/2027', 'fonteData': 'página'}
