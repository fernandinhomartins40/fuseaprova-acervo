"""Adaptadores da plataforma selecao.net.br (Selecon, Igeduc, Indepac), NC-UFPR e IADES
(HTML reduzido, no formato real lido em 13/12/2026) e a detecção do desafio do AWS WAF."""
from bancas import iades, ncufpr, selecao_net
from rede import detectar_bloqueio_html

LISTA_MODELO_1 = '''<a href="/informacoes/3/" class="lista-concurso"><div class="h6"><span class="texto_cliente">Concurso Público - 001/2023/GCM - Guarda Civil Municipal de Lucas do Rio Verde - MT</span></div></a>
<a href="/informacoes/3/"><span>+ Informações</span></a>'''
LISTA_MODELO_2 = '''<li class="item"><a href="/informacoes/145/"><img src="x.png"></a>
<a href="/informacoes/145/"><p><strong>Prefeitura de Timbaúba dos Batistas (RN) - 2026</strong></p></a>
<a href="/informacoes/145/" class="botao">Mais Informações</a></li>'''
PAGINA_SELECAO = '''<title>Selecon</title>
<a href="https://anexos.cdn.selecao.net.br/uploads/1/concursos/10/anexos/a.pdf">21/07/2023 - Clique aqui e acesse o Caderno de Questões das Provas Objetivas - Nível Superior</a>
<a href="https://anexos.cdn.selecao.net.br/uploads/1/concursos/10/anexos/b.pdf">31/07/2023 - Clique aqui e acesse o Gabarito Definitivo das Provas Objetivas</a>
<a href="https://anexos.cdn.selecao.net.br/uploads/1/concursos/10/anexos/c.pdf">21/07/2023 - Clique aqui e acesse o Gabarito Preliminar das Provas Objetivas</a>
<a href="https://anexos.cdn.selecao.net.br/uploads/1/concursos/10/anexos/d.pdf">04/12/2026 - Clique aqui e acesse o Caderno Especial do Concurso</a>
<a href="https://anexos.cdn.selecao.net.br/uploads/1/concursos/10/anexos/e.pdf">04/08/2023 - Clique aqui e acesse o Resultado Final da Prova Objetiva</a>'''

TABELA_NC = '''<table><tr><th>Prova</th><th>Edital</th><th>Download</th></tr>
<tr><td>Agente Administrativo</td><td>02/2023</td><td><a href="https://servicos.nc.ufpr.br/documentos/pmat2023/provas/definitivo/203.pdf">x</a></td></tr>
<tr><td>Sem link</td><td>02/2023</td><td></td></tr></table>'''
CERTAME_NC = '''<a href="/documentos/pmat2023/provas/provisorio/pmat2023_provas_provisorio.html">Provas provisórias</a>
<a href="/documentos/pmat2023/provas/definitivo/pmat2023_provas_definitivo.html">Provas e gabaritos definitivos</a>'''

LISTA_IADES = '''<a class="anet" href='/inscricao/ProcessoSeletivo.aspx?id=aa11'><h2> Prefeitura Municipal de Couto Magalhães </h2>
<strong> Concurso Público <br /> Inscrições:&nbsp; 01/03/2022 a 20/03/2022 </strong></a>
<a class="anet" href='/inscricao/ProcessoSeletivo.aspx?id=bb22'><h2> Prefeitura X </h2><strong> Concurso <br /> Inscrições: 01/03/2026 a 20/03/2026 </strong></a>'''
PAGINA_IADES = '''<a href="/inscricao/upload/1/a.pdf">17/05/2025 - Prova objetiva aplicada em 17/05 - Nível Médio.</a>
<a href="/inscricao/upload/1/b.pdf">25/05/2025 - Gabarito definitivo da prova objetiva.</a>
<a href="/inscricao/upload/1/c.pdf">20/05/2025 - Comunicado - Orientações para a aplicação da Prova Objetiva online</a>'''


def test_selecao_lista_nos_dois_modelos_de_cartao():
    assert selecao_net.certames_da_lista(LISTA_MODELO_1, 'https://s.selecao.net.br/index/3/') == [
        ('3', 'https://s.selecao.net.br/informacoes/3/', 'Concurso Público - 001/2023/GCM - Guarda Civil Municipal de Lucas do Rio Verde - MT')]
    (n, u, nome), = selecao_net.certames_da_lista(LISTA_MODELO_2, 'https://s.selecao.net.br/index/3/')
    assert (n, nome) == ('145', 'Prefeitura de Timbaúba dos Batistas (RN) - 2026')


def test_selecao_certame_so_caderno_e_gabaritos():
    c = selecao_net.certame_da_pagina(PAGINA_SELECAO, 'https://s.selecao.net.br/informacoes/10/', 'selecon-10',
                                      'Processo Seletivo - Edital nº 01/2023 - Prefeitura Municipal de Nobres - MT')
    tipos = sorted(d['tipo'] for d in c['documentos'])
    assert tipos == ['caderno', 'gabarito_definitivo', 'gabarito_preliminar']  # sem "Caderno Especial" nem resultado
    caderno = next(d for d in c['documentos'] if d['tipo'] == 'caderno')
    assert caderno['titulo'].startswith('Caderno de Questões') and caderno['cargo'].startswith('Processo Seletivo')
    assert c['ano'] == 2023 and c['uf'] == 'MT'


def test_nc_ufpr_pagina_de_provas_prefere_a_definitiva_e_repete_o_pdf_como_gabarito():
    url, definitivo = ncufpr.pagina_de_provas(CERTAME_NC, 'https://servicos.nc.ufpr.br/PortalNC/Concurso?concurso=PMAT2023')
    assert definitivo and url.endswith('pmat2023_provas_definitivo.html')
    linhas = ncufpr.provas_da_pagina(TABELA_NC, url)
    assert linhas == [('Agente Administrativo', '02/2023', 'https://servicos.nc.ufpr.br/documentos/pmat2023/provas/definitivo/203.pdf')]
    c = ncufpr.certame('PMAT2023', 'Prefeitura de Almirante Tamandaré - Edital 2023', 'u', url, True, linhas)
    assert [d['tipo'] for d in c['documentos']] == ['caderno', 'gabarito_definitivo']
    assert {d['cargo'] for d in c['documentos']} == {'Agente Administrativo'} and c['ano'] == 2023 and c['uf'] == 'PR'


def test_nc_ufpr_lista_do_ano_ignora_revalidacao():
    html = '''<a href="Concurso?concurso=REVALIDA2019">Revalida</a>
    <div class="mu-latest-course-single"><a href="Concurso?concurso=PMAT2023"><img></a>PMAT - 2023 <br> Edital 01 Encerrado</div>'''
    assert ncufpr.concursos_do_ano(html) == [('PMAT2023', 'PMAT - 2023 Edital 01')]
    assert ncufpr.anos_da_lista('ConcursosAndamento?ano=2024 ConcursosAndamento?ano=2022') == [2024, 2022]


def test_iades_lista_e_certame():
    lista = iades.processos_da_lista(LISTA_IADES)
    assert [(i, y) for i, _, y in lista] == [('bb22', 2026), ('aa11', 2022)]
    assert lista[1][1] == 'Prefeitura Municipal de Couto Magalhães - Concurso Público'
    c = iades.certame_da_pagina(PAGINA_IADES, 'https://iades.com.br/inscricao/ProcessoSeletivo.aspx?id=aa11', 'aa11', 'Prefeitura', 2025)
    assert sorted(d['tipo'] for d in c['documentos']) == ['caderno', 'gabarito_definitivo']  # comunicado não é caderno
    assert next(d for d in c['documentos'] if d['tipo'] == 'caderno')['cargo'] == 'Nível Médio'


def test_desafio_do_aws_waf_e_bloqueio():
    assert detectar_bloqueio_html('<script>window.awsWafCookieDomainList = [];</script>')[0] == 'desafio'
