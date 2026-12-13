import pytest

from classificar import cargo_do_titulo, classificar, codigo_do_cargo


@pytest.mark.parametrize('titulo,tipo', [
    ('Comunicado de Divulgação do Gabarito Final e Definitivo da Prova Objetiva', 'gabarito_definitivo'),
    ('Comunicado Divulgação do Gabarito Final e Definito', 'gabarito_definitivo'),
    ('Gabarito pós-recursos', 'gabarito_definitivo'),
    ('Comunicado de Divulgação do Gabarito das Provas Objetivas', 'gabarito_preliminar'),
    ('Gabarito Preliminar', 'gabarito_preliminar'),
    ('Resposta Formalizada_Superior Completo', 'recursos'),
    ('Respostas aos recursos contra o gabarito', 'recursos'),
    ('Edital de Convocação para a Prova Objetiva', 'outro'),
    ('Comunicado de Divulgação do Resultado Final das Provas Objetivas', 'outro'),
    ('Resultado Final da Prova de Títulos', 'outro'),
    ('Edital do Concurso Público nº 01/2026', 'edital'),
    ('Retificação nº 02', 'edital'),
    ('Caderno de Questões - Cargo: Agente Administrativo', 'caderno'),
    ('Prova Objetiva - Professor de Arte', 'caderno'),
    ('Anexo III – Requerimento de Condição Especial', 'outro'),
])
def test_classificar(titulo, tipo):
    assert classificar(titulo) == tipo


def test_classificar_pelo_arquivo():
    assert classificar('', 'https://x.br/files/Gabarito_Definitivo.pdf') == 'gabarito_definitivo'
    assert classificar('Baixar', 'https://x.br/files/prova_101_auxiliar.pdf') == 'caderno'


def test_cargo_e_codigo():
    assert cargo_do_titulo('Caderno de Questões - Cargo: Professor de Arte') == 'Professor de Arte'
    assert cargo_do_titulo('Prova Objetiva - Agente Administrativo') == 'Agente Administrativo'
    assert cargo_do_titulo('Gabarito Definitivo') is None
    assert codigo_do_cargo('101 – Auxiliar de Odontologia') == '101'
    assert codigo_do_cargo('Prova 203 - Escriturário') == '203'
    assert codigo_do_cargo('Auxiliar') is None
