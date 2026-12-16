from bancas.selecao_net import cargo_da_prova


def test_cargo_da_prova():
    assert cargo_da_prova('PROVA OBJETIVA - PROFESSOR I - MATEMÁTICA - TIPO 1 - BRANCA 19/10/2026') == 'PROFESSOR I - MATEMÁTICA'
    assert cargo_da_prova('PROVA OBJETIVA - PROFESSOR I - MATEMÁTICA - TIPO 4 - AZUL 19/10/2026') is None
    assert cargo_da_prova('PROVA OBJETIVA PARA O CARGO DE MOTORISTA 30/11/2026') == 'MOTORISTA'
    assert cargo_da_prova('PROVA OBJETIVA-VIGIA 19/10/2026') == 'VIGIA'
    assert cargo_da_prova('HORÁRIOS E LOCAIS DE PROVA 09/10/2026') is None
