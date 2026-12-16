"""FURB: catálogo pelo sitemap, cadernos dentro do zip (só no host liberado) e o coletor abrindo o PDF do zip."""
import io
import json
import zipfile

import coletor
from conftest import TransporteFalso
from bancas import furb
from rede import Cliente
from test_coletor import CADERNO, GABARITO, PDF, ROBOTS

SITE = 'https://concursos.furb.br'
R2 = 'https://anexos-r2.selecao.net.br'
CDN = 'https://anexos.cdn.selecao.net.br'


def zip_bytes(arquivos: dict) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        for nome, dados in arquivos.items():
            z.writestr(nome, dados)
    return b.getvalue()


SITEMAP = f'''<urlset><url><loc>{SITE}</loc></url>
<url><loc>{SITE}/concurso/408-cisamve-2025</loc></url>
<url><loc>{SITE}/concurso/577-prefeitura-municipal-de-itapema-processo-seletivo</loc></url></urlset>'''
PAGINA_NOVA = f'''<html><h1>Prefeitura Municipal de Itapema - Processo Seletivo - Edital n.º 010/2026</h1>
<a href="{R2}/uploads/342/concursos/577/anexos/p.zip">PROVAS 23/11/2026</a>
<a href="{R2}/uploads/342/concursos/577/anexos/g.pdf">GABARITO OFICIAL 05/12/2026</a></html>'''
PAGINA_ANTIGA = f'''<html><h1>CISAMVE - Concurso para Emprego Público - Edital n.º 001/2025</h1>
<a href="{CDN}/uploads/342/concursos/408/anexos/p.zip">PROVAS 28/04/2025</a>
<a href="{CDN}/uploads/342/concursos/408/anexos/g.pdf">GABARITO OFICIAL 19/05/2025</a></html>'''
ZIP = zip_bytes({'170-AGENTE-ADMINISTRATIVO-1-MATRIZ.pdf': CADERNO, 'leia.txt': b'x'})


def rotas():
    return {f'{SITE}/robots.txt': ROBOTS, f'{R2}/robots.txt': (404, ''),
            f'{CDN}/robots.txt': (200, 'User-agent: *\nDisallow: /\n', {'content-type': 'text/plain'}),
            f'{SITE}/sitemap.xml': (200, SITEMAP, {'content-type': 'application/xml'}),
            f'{SITE}/concurso/577-prefeitura-municipal-de-itapema-processo-seletivo': (200, PAGINA_NOVA),
            f'{SITE}/concurso/408-cisamve-2025': (200, PAGINA_ANTIGA),
            f'{R2}/uploads/342/concursos/577/anexos/p.zip': (200, ZIP, {'content-type': 'application/zip'}),
            f'{R2}/uploads/342/concursos/577/anexos/g.pdf': (200, GABARITO, PDF)}


def test_cargo_do_arquivo():
    assert furb.cargo_do_arquivo('168-ADVOGADO-1-MATRIZ.pdf') == 'ADVOGADO'
    assert furb.cargo_do_arquivo('pasta/177-TECNICO-EM-ENFERMAGEM-1-MATRIZ.pdf') == 'TECNICO EM ENFERMAGEM'


def test_catalogo_so_usa_zip_permitido_e_coletor_abre_o_pdf_do_zip(raiz, relogio):
    b = json.loads((raiz / 'bancas.json').read_text(encoding='utf-8'))
    b['bancas'].append({'slug': 'furb', 'nome': 'FURB', 'site': SITE, 'prioridade': 1, 'verificado': False})
    (raiz / 'bancas.json').write_text(json.dumps(b), encoding='utf-8')
    transporte = TransporteFalso(rotas())
    cli = Cliente(transporte=transporte, relogio=relogio, dormir=relogio.dormir)
    logs = []
    assert coletor.main(['catalogar', '--banca', 'furb'], raiz=raiz, cliente=cli, log=logs.append) == 0
    fila = json.loads((raiz / 'FILA.json').read_text(encoding='utf-8'))
    assert [(i['certame'], i['cargo']) for i in fila] == [('furb-577', 'AGENTE ADMINISTRATIVO')]
    assert fila[0]['urlCaderno'].endswith('p.zip#170-AGENTE-ADMINISTRATIVO-1-MATRIZ.pdf')
    assert fila[0]['urlGabarito'].endswith('/577/anexos/g.pdf')
    assert not any(u.startswith(CDN) and not u.endswith('robots.txt') for u, _ in transporte.chamadas)

    c = coletor.Coleta(raiz, 'furb', cliente=cli, cache=raiz / 'cache', log=logs.append)
    caminho, _ = c.pdf_local(fila[0]['urlCaderno'])
    assert caminho.read_bytes() == CADERNO


def test_zip_com_gabarito_oficial_vale_como_definitivo_e_planos_ficam_fora():
    pagina = f'''<a href="{R2}/a.zip">CONSULTA PÚBLICA: PROVA OBJETIVA COM GABARITO OFICIAL 07/12/2026</a>
    <a href="{R2}/b.zip">PLANOS DE GESTÃO ESCOLAR - ESCOLAS 16/10/2026</a><a href="{R2}/c.zip">PROVAS 23/11/2026</a>'''
    assert furb.zips_de_prova(pagina) == {f'{R2}/a.zip': True, f'{R2}/c.zip': False}


def test_resposta_escrita_na_questao_sai_do_texto():
    import extrair
    texto, marcas = extrair.preparar('Questão 01\n(Correta: D)\nEnunciado\n(A) x\nQuestão 02\n(Questão anulada)\nOutro\n(A) y')
    assert marcas == {1: 'D', 2: extrair.ANULADA}
    assert 'Correta' not in texto and 'anulada' not in texto and 'Questão 02' in texto
