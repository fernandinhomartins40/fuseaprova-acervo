"""Adaptador do JR Concursos."""
from bancas import jrconcursos

PAGINA = '''<div class="jr-provas-cargo"><div class="jr-provas-cargo-title">Professor de Matemática</div>
<div class="jr-provas-item"><div class="jr-provas-orgao">Prefeitura Municipal de Guabiruba<br>Edital 008/2019<br>Banca: FURB</div>
<div class="jr-provas-ano">Ano: 2019</div><div class="jr-provas-actions">
<a href="/wp-content/uploads/2025/08/mat.pdf">Prova</a><a href="/wp-content/uploads/2025/08/mat-gabarito.pdf">Gabarito</a>
<a href="https://x/edital.pdf">Edital</a></div></div>
<div class="jr-provas-item"><div class="jr-provas-orgao">Outra<br>Banca: FAU</div><div class="jr-provas-ano">Ano: 2020</div>
<a href="/so-prova.pdf">Prova</a></div></div>'''


def test_le_cargo_banca_ano_e_par_prova_gabarito():
    itens = jrconcursos.itens_da_pagina(PAGINA, 'https://jrconcursos.com.br/provas-x/')
    assert len(itens) == 1  # o segundo não tem gabarito
    c = itens[0]
    assert (c['bancaNome'], c['ano'], c['cargoDaPagina'], c['orgao']) == ('FURB', 2019, 'Professor de Matemática', 'Prefeitura Municipal de Guabiruba')
    assert [d['tipo'] for d in c['documentos']] == ['caderno', 'gabarito_preliminar']
    assert c['documentos'][0]['url'] == 'https://jrconcursos.com.br/wp-content/uploads/2025/08/mat.pdf'


def test_gabarito_oficial_quando_ligado_e_id_estavel():
    a = jrconcursos.itens_da_pagina(PAGINA, 'https://jrconcursos.com.br/provas-x/', True)[0]
    b = jrconcursos.itens_da_pagina(PAGINA, 'https://jrconcursos.com.br/provas-y/', True)[0]
    assert a['documentos'][1]['tipo'] == 'gabarito_definitivo' and a['id'] == b['id']


def test_sitemap_so_paginas_de_provas():
    xml = '<loc>https://jrconcursos.com.br/provas-saude-furb/</loc><loc>https://jrconcursos.com.br/simulado-provas-x/</loc><loc>https://jrconcursos.com.br/guia/</loc>'
    assert jrconcursos.paginas_de_provas(xml) == ['https://jrconcursos.com.br/provas-saude-furb/']
