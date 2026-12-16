from bancas.educa_pb import cargo_da_prova


def test_cargo_da_prova():
    assert cargo_da_prova('Prova – Agente Comunitário de Saúde.docx – Agente Comunitário de Saúde') == 'Agente Comunitário de Saúde'
    assert cargo_da_prova('Prova Professor da Educação Básica II – Português') == 'Professor da Educação Básica II – Português'
    for t in ('Formulário Condição Especial de Provas -Santa Terezinha', 'Prova de Títulos', 'Edital nº 12-2023 -Resultado Final – Provas Objetivas',
              'Provas Práticas'):
        assert cargo_da_prova(t) is None
